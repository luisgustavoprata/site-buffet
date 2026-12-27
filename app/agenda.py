"""Ligação com a Agenda da equipe: pedido fechado aqui vira evento lá, com os garçons avisados.

O fechamento é gravado antes do envio. Se a Agenda estiver desligada, o pedido fica com o envio
pendente: o site tenta de novo sozinho, e a administração também pode tentar pelo painel. Repetir é
seguro: a Agenda reconhece o pedido pelo código (`agenda_ref`) e não duplica nem avisa duas vezes,
e pela versão (`agenda_version`) não deixa um envio antigo desfazer um novo.

Quem exclui a conta também some da Agenda: até ela confirmar, o site guarda só o código do pedido
(`AgendaErasure`). E, de tempos em tempos, o site copia de lá os dias com evento e os cancelados.
"""

import http.client
import json
import logging
import secrets
import threading
import time
import urllib.error
import urllib.request
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from app import reviews
from app.config import Settings
from app.deps import get_today
from app.models import AgendaDay, AgendaErasure, Quote, QuoteStatus
from app.schemas import AgendaOut, ClosingIn

log = logging.getLogger(__name__)

TIMEOUT = 6  # segundos: a administração está esperando na tela
MAX_ANSWER = 4 * 1024 * 1024  # a lista de cancelados cresce com os anos
OFFLINE = "A Agenda não respondeu: ela pode estar desligada. O site tenta de novo sozinho."
REFUSED = (409, 422)  # o problema é o conteúdo: repetir daria na mesma
STOP = (None, 401, 404, 429)  # sem resposta ou sem acesso: os outros pedidos também falhariam
REFUSALS = {
    401: "A Agenda recusou a senha da ligação. Confira se o INTEGRATION_TOKEN é igual nos dois.",
    404: "A ligação não está ativada na Agenda (falta o INTEGRATION_TOKEN nela).",
    429: "A Agenda recebeu muitas tentativas. Aguarde alguns minutos.",
}

# Um envio por vez, sempre com a situação atual do pedido: fechar e reabrir em seguida não chega
# trocado do outro lado.
_sending = threading.Lock()


class AgendaError(Exception):
    def __init__(self, message: str, code: str | None = None, status: int | None = None):
        super().__init__(message)
        self.code = code
        self.status = status  # nulo: não houve resposta da Agenda


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A senha da ligação só vai para o endereço configurado, nunca para onde ele apontar."""

    def redirect_request(self, *_args, **_kwargs) -> None:
        return None


_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def describe(quote: Quote, settings: Settings) -> AgendaOut:
    return AgendaOut(
        enabled=settings.agenda_enabled,
        state="cancelled"
        if quote.agenda_cancelled and quote.agenda_state == "sent"
        else quote.agenda_state,
        note=quote.agenda_note,
        event=json.loads(quote.agenda_data) if quote.agenda_data else None,
    )


def change_status(
    quote: Quote, new: QuoteStatus, event: ClosingIn | None, settings: Settings
) -> bool:
    """Muda a situação e devolve True se a Agenda precisa saber."""
    was_closed, closing = quote.status == QuoteStatus.CLOSED, new == QuoteStatus.CLOSED
    if event is not None and not closing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Só um pedido fechado leva os dados do evento."
        )
    if (
        closing
        and settings.agenda_enabled
        and event is None
        and not (was_closed or quote.agenda_data)
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Informe os horários e a quantidade de garçons para fechar.",
        )
    quote.status = new
    if event is not None:
        quote.agenda_data = event.model_dump_json()
        quote.event_date = event.date  # o cliente vê a data combinada, não a que pediu
    if closing:
        needed = settings.agenda_enabled and quote.agenda_data and (event or not was_closed)
    else:
        needed = was_closed and quote.agenda_ref
    if needed:
        quote.agenda_ref = quote.agenda_ref or secrets.token_hex(16)
        quote.agenda_state, quote.agenda_note = "pending", None
        quote.agenda_version = _next_version(quote.agenda_version)
        quote.agenda_refused = False
    return bool(needed)


def send(db: Session, quote: Quote, settings: Settings) -> AgendaError | None:
    """Deixa a Agenda igual à situação atual do pedido. Falha vira envio pendente, não erro."""
    with _sending:
        # Envio pendente de antes de existir a versão ganha uma agora.
        db.execute(
            update(Quote)
            .where(Quote.id == quote.id, Quote.agenda_version == 0)
            .values(agenda_version=_next_version(0))
            .execution_options(synchronize_session=False)
        )
        db.refresh(quote)
        closed = quote.status == QuoteStatus.CLOSED
        event = _event(quote) if closed else None
        version = quote.agenda_version
        db.commit()  # nada de transação aberta enquanto a Agenda responde
        failure = None
        try:
            _forget(db, quote.agenda_ref, settings)  # antes: depois, apagaria os dados novos
            answer = _call(settings, quote.agenda_ref, version, event)
            warning = answer.get("warning")
            state, note, refused = "sent", str(warning) if warning else None, False
        except AgendaError as exc:
            failure = exc
            # Evento que já aconteceu não se cancela: continua lá, e não há o que tentar de novo.
            settled = not closed and exc.code == "ended"
            state, note = "sent" if settled else "pending", str(exc)
            refused = not settled and exc.status in REFUSED
        # Se o pedido mudou enquanto a Agenda respondia, o resultado não vale para a versão nova.
        db.execute(
            update(Quote)
            .where(Quote.id == quote.id, Quote.agenda_version == version)
            .values(
                agenda_state=state,
                agenda_note=note and note[:300],
                agenda_refused=refused,
                agenda_cancelled=False,
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()
        db.refresh(quote)
        return failure


def retry_pending(session_factory: sessionmaker, settings: Settings) -> None:
    """Reenvia sozinho o que ficou pendente, menos o que a Agenda recusou."""
    with session_factory() as db:
        pending = db.scalars(
            select(Quote.id)
            .where(
                Quote.agenda_state == "pending",
                Quote.agenda_refused.is_(False),
                Quote.agenda_ref.is_not(None),
                # Fechado sem os dados do evento (conta excluída) não tem o que enviar.
                or_(Quote.status != QuoteStatus.CLOSED, Quote.agenda_data.is_not(None)),
            )
            .order_by(Quote.id)
        ).all()
    for quote_id in pending:
        try:
            with session_factory() as db:
                quote = db.get(Quote, quote_id)
                failure = send(db, quote, settings) if quote else None
        except Exception:  # um pedido com problema não segura os outros
            log.exception("Falha ao reenviar o pedido %s para a Agenda", quote_id)
            continue
        if failure and failure.status in STOP:
            return


def forget_later(db: Session, quote: Quote) -> None:
    """O cliente saiu do site: a Agenda precisa apagar os dados dele, mesmo que esteja desligada."""
    if quote.agenda_ref:
        version = _next_version(quote.agenda_version)
        db.merge(AgendaErasure(reference=quote.agenda_ref, version=version))
        quote.agenda_version = version + 1  # um cancelamento ainda pendente vai depois


def forget_pending(session_factory: sessionmaker, settings: Settings) -> None:
    with session_factory() as db:
        for reference in db.scalars(select(AgendaErasure.reference)).all():
            try:
                with _sending:
                    _forget(db, reference, settings)
            except AgendaError as exc:
                if exc.status in STOP:
                    return


def _forget(db: Session, reference: str, settings: Settings) -> None:
    waiting = db.get(AgendaErasure, reference, populate_existing=True)
    db.commit()
    if waiting is None:
        return
    try:
        _call(settings, reference, waiting.version, None, action="forget")
    except AgendaError as exc:
        if exc.code != "stale":  # "stale": já apagou, e a confirmação se perdeu no caminho
            raise
    db.execute(
        delete(AgendaErasure).where(
            AgendaErasure.reference == reference, AgendaErasure.version == waiting.version
        )
    )
    db.commit()


def sync(session_factory: sessionmaker, settings: Settings) -> None:
    """Copia da Agenda os dias com evento e os pedidos cancelados lá. Sem resposta, nada muda."""
    with _sending:
        try:
            answer = _request(settings, "GET", "/api/integration/status", expected="days")
        except AgendaError as exc:
            log.warning("Não foi possível conferir a Agenda: %s", exc)
            return
        today = get_today(settings)
        days, gone = {date.fromisoformat(day) for day in answer["days"]}, set(answer["cancelled"])
        with session_factory.begin() as db:
            db.execute(delete(AgendaDay))
            db.add_all(AgendaDay(day=day) for day in days)
            sent = select(Quote).where(
                Quote.status == QuoteStatus.CLOSED, Quote.agenda_state == "sent"
            )
            for quote in db.scalars(sent):
                quote.event_date = reviews.event_date(quote)  # fechado antes de a data vir junto
                # A Agenda não cancela evento que já passou: ali só se exclui o lançamento.
                quote.agenda_cancelled = quote.agenda_ref in gone and (
                    quote.agenda_cancelled or quote.event_date >= today
                )


def _next_version(previous: int) -> int:
    """A hora em segundos, sempre maior que a anterior (mesmo com o relógio atrasado)."""
    return max(previous + 1, int(time.time()))


def _event(quote: Quote) -> dict:
    data = json.loads(quote.agenda_data)
    phone = data.pop("phone")
    return data | {
        "client_name": quote.client.name,
        "client_email": None if quote.client.deleted else quote.client.email,
        "client_phone": phone,
    }


def _call(
    settings: Settings, reference: str, version: int, event: dict | None, action: str = "cancel"
) -> dict:
    """PUT com o evento ou, sem evento, a ação: cancelar, ou esquecer o cliente ("forget")."""
    path = f"/api/integration/events/{reference}"
    headers = {"X-Agenda-Version": str(version)}
    if event:
        return _request(settings, "PUT", path, event, headers)
    return _request(settings, "POST", f"{path}/{action}", {}, headers)


def _request(
    settings: Settings,
    method: str,
    path: str,
    body: dict | None = None,
    headers: dict | None = None,
    expected: str = "status",
) -> dict:
    if not settings.agenda_enabled:
        raise AgendaError("A ligação com a Agenda não está configurada neste site.")
    request = urllib.request.Request(
        settings.agenda_url + path,
        data=None if body is None else json.dumps(body).encode(),
        method=method,
        headers={
            "Authorization": f"Bearer {settings.integration_token}",
            "Content-Type": "application/json",
            "X-Agenda": "1",
            **(headers or {}),
        },
    )
    try:
        with _opener.open(request, timeout=TIMEOUT) as response:
            answer = _json(response.read(MAX_ANSWER))
    except urllib.error.HTTPError as exc:
        try:
            with exc:
                answer = _json(exc.read(MAX_ANSWER))
        except (OSError, http.client.HTTPException):  # caiu no meio: vale só o código
            answer = {}
        log.warning("A Agenda recusou o envio (código %s)", exc.code)
        raise AgendaError(_reason(exc.code, answer), answer.get("code"), exc.code) from None
    except (OSError, ValueError, http.client.HTTPException) as exc:
        log.warning("Sem resposta da Agenda (%s)", type(exc).__name__)
        raise AgendaError(OFFLINE) from None
    if expected not in answer:  # outro programa respondeu nesse endereço: nada foi lançado
        raise AgendaError("O endereço configurado (AGENDA_URL) não é o da Agenda.")
    return answer


def _json(raw: bytes) -> dict:
    try:
        answer = json.loads(raw)
    except ValueError:
        return {}
    return answer if isinstance(answer, dict) else {}


def _reason(code: int, answer: dict) -> str:
    if code in REFUSALS:
        return REFUSALS[code]
    if code == 422 and isinstance(answer.get("errors"), list):
        found = [str(e.get("message", "")) for e in answer["errors"] if isinstance(e, dict)]
        return " ".join(["A Agenda não aceitou os dados.", *found])
    if code == 409 and isinstance(answer.get("detail"), str):
        return answer["detail"]
    return f"A Agenda não aceitou o envio (código {code}). Tente de novo mais tarde."
