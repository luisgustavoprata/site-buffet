"""Pedidos de orçamento e a conversa entre o cliente e a administração do buffet.

O cliente só enxerga os próprios pedidos; a administração enxerga todos. As mensagens novas
chegam por consulta periódica (`GET /quotes/{id}/messages?after=`), sem WebSocket: funciona
em qualquer hospedagem, inclusive no plano gratuito do Render.
"""

import secrets
import threading
from contextlib import contextmanager
from datetime import date, timedelta
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import and_, exists, func, or_, select, true, update
from sqlalchemy.orm import Session

from app import agenda, recovery, reviews
from app.config import Settings
from app.deps import CurrentUser, OwnerUser, SessionDep, SettingsDep, TodayDep
from app.models import AgendaDay, FinanceEvent, Message, Quote, QuoteStatus, Role, User, utcnow
from app.notifications import alert_message, alert_new_quote, run_alert
from app.schemas import (
    BusyDate,
    ClientSummary,
    ErrorResponse,
    MessageCreate,
    MessageOut,
    QuoteCreate,
    QuoteDetail,
    QuoteOut,
    QuoteStatusUpdate,
    ReviewOut,
    ReviewRequest,
    SortQuotes,
    TemporaryPassword,
    Unread,
)
from app.services import store_upload

router = APIRouter(tags=["Orçamentos"])

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Pedido não encontrado."}}

# Limites para o cliente (a administração não tem): evitam encher o painel de spam.
QUOTES_PER_DAY = 5
MESSAGES_PER_WINDOW = 30
MESSAGE_WINDOW = timedelta(minutes=10)
PHOTOS_PER_HOUR = 20  # as fotos ficam guardadas no banco: limite próprio
PHOTOS_PER_QUOTE = 60


def _lock_user(db: Session, user: User) -> None:
    """Uma requisição por vez por cliente até o commit: rajadas paralelas não furam os limites.
    (No SQLite, que já serializa as gravações, o comando não tem efeito.)"""
    db.execute(select(User.id).where(User.id == user.id).with_for_update())


_SQLITE_GATES: dict[int, threading.Lock] = {}
_GATES_GUARD = threading.Lock()


@contextmanager
def _one_at_a_time(db: Session, user: User):
    """No SQLite não existe FOR UPDATE: duas requisições do mesmo cliente liam a contagem juntas
    e passavam do limite. Aqui o trecho "contar e gravar" roda uma por vez por cliente. No
    PostgreSQL, quem trava é o `_lock_user` (linha do usuário), então não faz nada."""
    if db.get_bind().dialect.name != "sqlite":
        yield
        return
    with _GATES_GUARD:
        gate = _SQLITE_GATES.setdefault(user.id, threading.Lock())
    with gate:
        yield


def _too_many(db: Session, query, limit: int, message: str) -> None:
    if (db.scalar(query) or 0) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)


def _unread_filter(user: User):
    """Mensagens que este usuário ainda não leu (as do outro lado, depois da última lida)."""
    if user.is_owner:
        return and_(Message.from_owner.is_(False), Message.id > Quote.owner_read_id)
    return and_(Message.from_owner.is_(True), Message.id > Quote.client_read_id)


def _visible(user: User):
    return true() if user.is_owner else Quote.client_id == user.id


def _get_quote(db: Session, quote_id: int, user: User) -> Quote:
    quote = db.get(Quote, quote_id)
    # Pedido de outro cliente responde 404, e não 403: não revela que ele existe.
    if quote is None or (not user.is_owner and quote.client_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    return quote


def _lock_quote(db: Session, quote: Quote) -> None:
    """Segura o pedido até gravar: dois cliques em "Fechar" não viram dois eventos na Agenda."""
    db.execute(
        update(Quote)
        .where(Quote.id == quote.id)
        .values(status=Quote.status)
        .execution_options(synchronize_session=False)
    )
    db.refresh(quote)


def _summaries(db: Session, quotes: list[Quote], user: User, settings: Settings) -> list[QuoteOut]:
    ids = [q.id for q in quotes]
    unread: dict[int, int] = {}
    last: dict[int, str] = {}
    if ids:
        unread = dict(
            db.execute(
                select(Message.quote_id, func.count())
                .join(Quote, Quote.id == Message.quote_id)
                .where(Message.quote_id.in_(ids), _unread_filter(user))
                .group_by(Message.quote_id)
            ).all()
        )
        newest = (
            select(func.max(Message.id)).where(Message.quote_id.in_(ids)).group_by(Message.quote_id)
        )
        rows = db.execute(
            select(Message.quote_id, Message.body, Message.image_id).where(Message.id.in_(newest))
        )
        last = {qid: body or ("📷 Foto" if image_id else "") for qid, body, image_id in rows}
    out = []
    for quote in quotes:
        item = QuoteOut.model_validate(quote)
        item.unread = unread.get(quote.id, 0)
        item.last_message = last.get(quote.id)
        item.agenda = agenda.describe(quote, settings) if user.is_owner else None
        out.append(item)
    return out


@router.post(
    "/quotes",
    response_model=QuoteDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Pede um orçamento (abre a conversa)",
    responses={403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def create_quote(
    data: QuoteCreate,
    db: SessionDep,
    user: CurrentUser,
    today: TodayDep,
    request: Request,
    tasks: BackgroundTasks,
):
    if user.role != Role.CLIENT:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "A administração não pede orçamento para si mesma."
        )
    if data.event_date < today:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "A data do evento já passou. Confira a data."
        )
    with _one_at_a_time(db, user):
        _lock_user(db, user)
        _too_many(
            db,
            select(func.count(Quote.id)).where(
                Quote.client_id == user.id, Quote.created_at >= utcnow() - timedelta(days=1)
            ),
            QUOTES_PER_DAY,
            "Você já enviou vários pedidos hoje. Continue a conversa nos pedidos que já abriu.",
        )
        quote = Quote(client_id=user.id, **data.model_dump())
        db.add(quote)
        db.flush()
        db.refresh(quote)
        db.commit()  # o aviso roda numa sessão própria: precisa enxergar o que foi salvo
    tasks.add_task(run_alert, request.app.state, alert_new_quote, quote.id)
    return QuoteDetail.model_validate(quote)


@router.get("/quotes", response_model=list[QuoteOut], summary="Pedidos de orçamento")
def list_quotes(
    db: SessionDep,
    user: CurrentUser,
    settings: SettingsDep,
    status_filter: QuoteStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, max_length=80, description="Nome ou e-mail do cliente."),
    sort: SortQuotes = "recentes",
) -> list[QuoteOut]:
    query = select(Quote).where(_visible(user))
    if status_filter:
        query = query.where(Quote.status == status_filter)
    if q and user.is_owner:
        term = f"%{q.strip().lower()}%"
        query = query.join(User, User.id == Quote.client_id).where(
            or_(func.lower(User.name).like(term), func.lower(User.email).like(term))
        )
    if sort == "evento":
        query = query.order_by(Quote.event_date, Quote.id)
    else:
        query = query.order_by(Quote.last_message_at.desc(), Quote.id.desc())
    return _summaries(db, list(db.scalars(query.limit(200)).unique()), user, settings)


@router.get("/quotes/unread", response_model=Unread, summary="Contagem para o aviso de novidades")
def unread(db: SessionDep, user: CurrentUser) -> Unread:
    count = db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Quote, Quote.id == Message.quote_id)
        .where(_visible(user), _unread_filter(user))
    )
    new_quotes = 0
    if user.is_owner:
        new_quotes = db.scalar(
            select(func.count()).select_from(Quote).where(Quote.status == QuoteStatus.NEW)
        )
    return Unread(unread=count or 0, new_quotes=new_quotes or 0)


@router.get(
    "/quotes/data-ocupada",
    response_model=BusyDate,
    summary="Avisa se já há evento do buffet na data (sem mostrar de quem)",
)
def busy_date(data: date, db: SessionDep, _user: CurrentUser, settings: SettingsDep) -> BusyDate:
    cancelled = exists().where(Quote.id == FinanceEvent.quote_id, Quote.agenda_cancelled)
    taken = db.scalar(
        select(func.count(FinanceEvent.id)).where(
            FinanceEvent.event_date == data,
            FinanceEvent.status.in_(("confirmado", "realizado")),
            ~cancelled,
        )
    ) or db.scalar(
        select(func.count(Quote.id)).where(
            Quote.event_date == data,
            Quote.status == QuoteStatus.CLOSED,
            Quote.agenda_cancelled.is_(False),
        )
    )
    if not taken and settings.agenda_enabled:  # os lançados direto na Agenda
        taken = db.get(AgendaDay, data) is not None
    return BusyDate(busy=bool(taken))


@router.get(
    "/quotes/{quote_id}",
    response_model=QuoteDetail,
    summary="Um pedido com toda a conversa (marca como lida)",
    responses=NOT_FOUND,
)
def read_quote(
    quote_id: int,
    db: SessionDep,
    user: CurrentUser,
    settings: SettingsDep,
    today: TodayDep,
    request: Request,
) -> QuoteDetail:
    quote = _get_quote(db, quote_id, user)
    _mark_read(quote, user)
    detail = QuoteDetail.model_validate(quote)
    detail.agenda = agenda.describe(quote, settings) if user.is_owner else None
    review = reviews.of_quote(db, quote.id)
    detail.review = ReviewOut.model_validate(review) if review else None
    eligible = reviews.eligible(quote, today)
    if not user.is_owner:
        detail.can_review = eligible and not (review and review.published)
    elif eligible and not review and not quote.client.deleted:
        base = settings.public_url or str(request.base_url).rstrip("/")
        if request.headers.get("x-forwarded-proto") == "https":
            base = base.replace("http://", "https://", 1)
        detail.review_request = ReviewRequest(**reviews.request_message(quote, base))
    return detail


@router.get(
    "/quotes/{quote_id}/messages",
    response_model=list[MessageOut],
    summary="Mensagens novas da conversa (marca como lidas)",
    responses=NOT_FOUND,
)
def new_messages(
    quote_id: int,
    db: SessionDep,
    user: CurrentUser,
    after: int = Query(default=0, ge=0, description="Id da última mensagem que você já tem."),
) -> list[Message]:
    quote = _get_quote(db, quote_id, user)
    messages = list(
        db.scalars(
            select(Message)
            .where(Message.quote_id == quote.id, Message.id > after)
            .order_by(Message.id)
        )
    )
    if messages:
        _mark_read(quote, user, messages[-1].id)
    return messages


def _mark_read(quote: Quote, user: User, last_id: int | None = None) -> None:
    if last_id is None:
        last_id = quote.messages[-1].id if quote.messages else 0
    if user.is_owner:
        quote.owner_read_id = max(quote.owner_read_id, last_id)
    else:
        quote.client_read_id = max(quote.client_read_id, last_id)


@router.post(
    "/quotes/{quote_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Envia uma mensagem na conversa",
    responses={**NOT_FOUND, 409: {"model": ErrorResponse}},
)
def send_message(
    quote_id: int,
    data: MessageCreate,
    db: SessionDep,
    user: CurrentUser,
    request: Request,
    tasks: BackgroundTasks,
) -> Message:
    quote = _get_quote(db, quote_id, user)
    with _one_at_a_time(db, user):
        message = _post(db, quote, user, body=data.body)
        db.commit()  # o aviso roda numa sessão própria: precisa enxergar o que foi salvo
    tasks.add_task(run_alert, request.app.state, alert_message, message.id)
    return message


@router.post(
    "/quotes/{quote_id}/photos",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Envia uma foto na conversa (com legenda opcional)",
    description="A foto só abre para quem participa da conversa: o endereço leva uma chave.",
    responses={
        **NOT_FOUND,
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def send_photo(
    quote_id: int,
    file: Annotated[UploadFile, File(description="A foto (JPG, PNG ou WebP).")],
    db: SessionDep,
    user: CurrentUser,
    settings: SettingsDep,
    request: Request,
    tasks: BackgroundTasks,
    caption: Annotated[str, Form(max_length=4000, description="Legenda.")] = "",
) -> Message:
    quote = _get_quote(db, quote_id, user)
    if not user.is_owner:  # antes de gastar CPU e espaço com a foto
        _lock_user(db, user)
        _too_many(
            db,
            select(func.count(Message.id)).where(
                Message.sender_id == user.id,
                Message.image_id.is_not(None),
                Message.created_at >= utcnow() - timedelta(hours=1),
            ),
            PHOTOS_PER_HOUR,
            "Muitas fotos em pouco tempo. Tente de novo daqui a pouco.",
        )
        _too_many(
            db,
            select(func.count(Message.id)).where(
                Message.quote_id == quote.id, Message.image_id.is_not(None)
            ),
            PHOTOS_PER_QUOTE,
            "Esta conversa já tem muitas fotos. Fale com o buffet para enviar mais.",
        )
    image = await store_upload(db, file, settings, access_key=secrets.token_urlsafe(24))
    message = _post(db, quote, user, body=caption.strip(), image=image)
    db.commit()  # o aviso roda numa sessão própria: precisa enxergar o que foi salvo
    tasks.add_task(run_alert, request.app.state, alert_message, message.id)
    return message


def _post(db: Session, quote: Quote, user: User, **fields) -> Message:
    if quote.client.deleted:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este cliente excluiu a conta.")
    if not user.is_owner:
        _lock_user(db, user)
        _too_many(
            db,
            select(func.count(Message.id)).where(
                Message.sender_id == user.id, Message.created_at >= utcnow() - MESSAGE_WINDOW
            ),
            MESSAGES_PER_WINDOW,
            "Muitas mensagens em pouco tempo. Aguarde alguns minutos e tente de novo.",
        )
    message = Message(quote=quote, sender_id=user.id, from_owner=user.is_owner, **fields)
    db.add(message)
    quote.last_message_at = utcnow()
    if user.is_owner and quote.status == QuoteStatus.NEW:
        quote.status = QuoteStatus.TALKING  # a primeira resposta tira o pedido de "novo"
    db.flush()
    _mark_read(quote, user, message.id)
    return message


@router.patch(
    "/admin/quotes/{quote_id}",
    response_model=QuoteOut,
    summary="Muda a situação de um pedido",
    description="Ao fechar, `event` leva os dados do evento, que segue sozinho para a Agenda.",
    responses=NOT_FOUND,
)
def update_status(
    quote_id: int, data: QuoteStatusUpdate, db: SessionDep, owner: OwnerUser, settings: SettingsDep
) -> QuoteOut:
    quote = _get_quote(db, quote_id, owner)
    _lock_quote(db, quote)
    if agenda.change_status(quote, data.status, data.event, settings):
        db.commit()  # o fechamento vale mesmo que a Agenda não responda
        agenda.send(db, quote, settings)
    return _summaries(db, [quote], owner, settings)[0]


@router.post(
    "/admin/quotes/{quote_id}/agenda",
    response_model=QuoteOut,
    summary="Tenta de novo o envio pendente para a Agenda",
    responses={**NOT_FOUND, 409: {"model": ErrorResponse}},
)
def resend(quote_id: int, db: SessionDep, owner: OwnerUser, settings: SettingsDep) -> QuoteOut:
    quote = _get_quote(db, quote_id, owner)
    if quote.agenda_state is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este pedido não tem envio pendente.")
    agenda.send(db, quote, settings)
    return _summaries(db, [quote], owner, settings)[0]


@router.get(
    "/admin/clients",
    response_model=list[ClientSummary],
    summary="Clientes cadastrados, com a quantidade de pedidos",
)
def list_clients(
    db: SessionDep,
    _owner: OwnerUser,
    q: str | None = Query(default=None, max_length=80, description="Nome, e-mail ou cidade."),
) -> list[ClientSummary]:
    stats = (
        select(
            Quote.client_id,
            func.count(Quote.id).label("quotes"),
            func.max(Quote.created_at).label("last_quote_at"),
        )
        .group_by(Quote.client_id)
        .subquery()
    )
    query = (
        select(User, stats.c.quotes, stats.c.last_quote_at)
        .outerjoin(stats, stats.c.client_id == User.id)
        .where(User.role == Role.CLIENT)
        .order_by(User.created_at.desc(), User.id.desc())
    )
    if q:
        term = f"%{q.strip().lower()}%"
        query = query.where(
            or_(
                func.lower(User.name).like(term),
                func.lower(User.email).like(term),
                func.lower(User.city).like(term),
            )
        )
    return [
        ClientSummary(
            id=user.id,
            name=user.name,
            email=user.email,
            phone=user.phone,
            city=user.city,
            created_at=user.created_at,
            quotes=quotes or 0,
            last_quote_at=last,
        )
        for user, quotes, last in db.execute(query.limit(500))
    ]


# Sem letras e números parecidos (l/1, O/0): a senha vai ser lida e digitada no celular.
PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


@router.post(
    "/admin/clients/{client_id}/password",
    response_model=TemporaryPassword,
    summary="Cria uma senha provisória para um cliente que esqueceu a dele",
    description="A senha antiga para de valer e o cliente sai de todos os aparelhos. "
    "Mande a senha provisória pelo WhatsApp; ele troca em Minha conta → Trocar senha.",
    responses=NOT_FOUND,
)
def reset_client_password(
    client_id: int, db: SessionDep, settings: SettingsDep, _owner: OwnerUser
) -> TemporaryPassword:
    client = db.get(User, client_id)
    if client is None or client.role != Role.CLIENT:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente não encontrado.")
    parts = ["".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(4)) for _ in range(3)]
    password = "-".join(parts)
    recovery.set_password(db, client, password, settings)
    return TemporaryPassword(password=password)


@router.post(
    "/quotes/{quote_id}/desistir",
    response_model=QuoteOut,
    summary="O cliente desiste do pedido",
    responses=NOT_FOUND,
)
def withdraw(
    quote_id: int,
    db: SessionDep,
    user: CurrentUser,
    settings: SettingsDep,
    request: Request,
    tasks: BackgroundTasks,
) -> QuoteOut:
    quote = _get_quote(db, quote_id, user)
    if user.is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o cliente pode desistir do pedido.")
    _lock_user(db, user)
    _lock_quote(db, quote)  # desistir e fechar ao mesmo tempo: vale o que chegar primeiro
    if quote.status in (QuoteStatus.CLOSED, QuoteStatus.DECLINED):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Este pedido já foi encerrado. Fale com o buffet pela conversa.",
        )
    message = _post(db, quote, user, body="Desisti deste pedido. Obrigado(a) pela atenção!")
    quote.status = QuoteStatus.DECLINED
    db.commit()
    tasks.add_task(run_alert, request.app.state, alert_message, message.id)
    return _summaries(db, [quote], user, settings)[0]
