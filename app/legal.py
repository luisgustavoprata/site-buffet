"""LGPD: aceite dos termos, exportação e exclusão de dados e prazos de retenção."""

import secrets
from datetime import timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app import agenda, reviews
from app.config import Settings
from app.models import (
    EventComment,
    EventLike,
    FinanceEvent,
    Image,
    Message,
    PasswordReset,
    PushDevice,
    Quote,
    QuoteStatus,
    Role,
    User,
    utcnow,
)

# Mude a data quando os termos ou a política mudarem de verdade: o aceite guarda esta versão.
TERMS_VERSION = "2026-12-26"


def export_user(db: Session, user: User) -> dict:
    """Tudo o que o site guarda sobre a pessoa, para o pedido de acesso (LGPD, art. 18)."""
    quotes = list(db.scalars(select(Quote).where(Quote.client_id == user.id).order_by(Quote.id)))
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    return {
        "conta": {
            "nome": user.name,
            "email": user.email,
            "telefone": user.phone,
            "cidade": user.city,
            "criada_em": iso(user.created_at),
            "termos_aceitos_em": iso(user.terms_accepted_at),
            "versao_dos_termos": user.terms_version,
            "aceita_novidades_por_notificacao": user.marketing_consent,
            "novidades_alterado_em": iso(user.marketing_consent_at),
        },
        "pedidos_de_orcamento": [
            {
                "tipo": q.event_type,
                "data_do_evento": iso(q.event_date),
                "convidados": q.guests,
                "local": q.location,
                "faixa_de_investimento": q.budget,
                "detalhes": q.details,
                "situacao": q.status.value,
                "criado_em": iso(q.created_at),
                "mensagens": [
                    {
                        "de": "buffet" if m.from_owner else "voce",
                        "texto": m.body,
                        "com_foto": m.image_id is not None,
                        "enviada_em": iso(m.created_at),
                    }
                    for m in q.messages
                ],
            }
            for q in quotes
        ],
        "avaliacoes": [
            {
                "nota": r.rating,
                "texto": r.text,
                "autorizou_publicar": r.publish_consent,
                "publicada_no_site": r.published,
                "enviada_em": iso(r.created_at),
                "alterada_em": iso(r.updated_at),
            }
            for q in quotes
            if (r := reviews.of_quote(db, q.id))
        ],
        "comentarios": [
            {"evento_id": c.event_id, "texto": c.body, "em": iso(c.created_at)}
            for c in db.scalars(select(EventComment).where(EventComment.user_id == user.id))
        ],
        "coracoes": db.scalar(select(func.count(EventLike.id)).where(EventLike.user_id == user.id)),
        "aparelhos_com_notificacao": db.scalar(
            select(func.count(PushDevice.id)).where(PushDevice.user_id == user.id)
        ),
    }


def _delete_messages(db: Session, ids: list[int]) -> None:
    images = list(
        db.scalars(
            select(Message.image_id).where(Message.quote_id.in_(ids), Message.image_id.is_not(None))
        )
    )
    db.execute(delete(Message).where(Message.quote_id.in_(ids)))
    if images:
        db.execute(delete(Image).where(Image.id.in_(images)))


def _forget_elsewhere(db: Session, quote: Quote) -> None:
    """O que foi copiado do pedido: a Agenda e o local, na anotação do lançamento financeiro."""
    agenda.forget_later(db, quote)
    db.execute(
        update(FinanceEvent)
        .where(FinanceEvent.quote_id == quote.id, FinanceEvent.notes == quote.location)
        .values(notes="")
    )


def delete_quotes(db: Session, quotes: list[Quote]) -> None:
    """Apaga pedidos, conversas e fotos daqui, e os dados do cliente na Agenda."""
    if not quotes:
        return
    reviews.remove_for_quotes(db, [q.id for q in quotes])
    _delete_messages(db, [q.id for q in quotes])
    for quote in quotes:
        _forget_elsewhere(db, quote)
        db.delete(quote)
    db.flush()


def delete_user(db: Session, user: User) -> None:
    """Exclui a conta e o que ela criou. O pedido fechado fica anonimizado: é o registro do evento.
    Os lançamentos financeiros do buffet (valores e nome do evento) ficam: a contabilidade os exige
    por prazo legal."""
    reviews.lock_site(db)  # mesma ordem de quem avalia (site, depois pedido): nada escapa
    # A trava segura um pedido que a administração esteja fechando neste instante.
    mine = select(Quote).where(Quote.client_id == user.id).with_for_update(of=Quote)
    kept, gone = [], []
    for quote in db.scalars(mine):
        # O cancelamento que a Agenda ainda não recebeu também fica, para o buffet reenviar.
        keep = quote.status == QuoteStatus.CLOSED or quote.agenda_state == "pending"
        (kept if keep else gone).append(quote)
    delete_quotes(db, gone)
    for model in (EventComment, EventLike, PushDevice, PasswordReset):
        db.execute(delete(model).where(model.user_id == user.id))
    if not kept:
        db.delete(user)
        db.flush()
        return
    reviews.remove_for_quotes(db, [q.id for q in kept])
    _delete_messages(db, [q.id for q in kept])
    for quote in kept:
        _forget_elsewhere(db, quote)
        quote.location = quote.details = ""
        quote.agenda_data = quote.agenda_note = None
        if quote.status != QuoteStatus.CLOSED:
            quote.status = QuoteStatus.DECLINED
        elif quote.agenda_state == "pending":
            quote.agenda_state = None  # não há mais o que reenviar: a dona preenche de novo
    user.role, user.password_hash = Role.DELETED, ""  # "" não é o hash de senha nenhuma
    user.name, user.phone, user.city = "Conta excluída", None, None
    user.email = f"{secrets.token_hex(16)}@conta.invalid"
    user.marketing_consent = False
    user.terms_accepted_at = user.terms_version = user.marketing_consent_at = None
    db.flush()


def purge_expired(db: Session, settings: Settings) -> dict:
    """Aplica os prazos de retenção (meses; 0 desliga a regra)."""
    now = utcnow()
    months = lambda n: now - timedelta(days=30 * n)  # noqa: E731
    counts = {"pedidos_nao_fechados": 0, "pedidos_antigos": 0, "contas_sem_uso": 0}
    if settings.retention_declined_months:
        old = list(
            db.scalars(
                select(Quote).where(
                    Quote.status == QuoteStatus.DECLINED,
                    Quote.last_message_at < months(settings.retention_declined_months),
                )
            )
        )
        delete_quotes(db, old)
        counts["pedidos_nao_fechados"] = len(old)
    if settings.retention_closed_months:
        old = list(
            db.scalars(
                select(Quote).where(
                    Quote.status == QuoteStatus.CLOSED,
                    Quote.last_message_at < months(settings.retention_closed_months),
                )
            )
        )
        delete_quotes(db, old)
        counts["pedidos_antigos"] = len(old)
    if settings.retention_idle_account_months:
        idle = db.scalars(
            select(User).where(
                User.role == Role.CLIENT,
                User.created_at < months(settings.retention_idle_account_months),
                ~User.id.in_(select(Quote.client_id)),
                ~User.id.in_(select(EventComment.user_id)),
                ~User.id.in_(select(EventLike.user_id)),
            )
        )
        for user in list(idle):
            delete_user(db, user)
            counts["contas_sem_uso"] += 1
    # Conta já excluída cujo último pedido fechado venceu o prazo: não sobra mais nada dela.
    db.execute(delete(User).where(User.role == Role.DELETED, ~User.id.in_(select(Quote.client_id))))
    return counts
