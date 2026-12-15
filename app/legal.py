"""LGPD: aceite dos termos, exportação e exclusão de dados e prazos de retenção."""

from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import (
    EventComment,
    EventLike,
    Image,
    Message,
    PushDevice,
    Quote,
    QuoteStatus,
    Role,
    User,
    utcnow,
)

# Mude a data quando os termos ou a política mudarem de verdade: o aceite guarda esta versão.
TERMS_VERSION = "2026-12-15"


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
        "comentarios": [
            {"evento_id": c.event_id, "texto": c.body, "em": iso(c.created_at)}
            for c in db.scalars(select(EventComment).where(EventComment.user_id == user.id))
        ],
        "coracoes": db.scalar(select(func.count(EventLike.id)).where(EventLike.user_id == user.id)),
        "aparelhos_com_notificacao": db.scalar(
            select(func.count(PushDevice.id)).where(PushDevice.user_id == user.id)
        ),
    }


def delete_quotes(db: Session, quotes: list[Quote]) -> None:
    """Apaga pedidos, conversas e as fotos enviadas nelas."""
    ids = [q.id for q in quotes]
    if not ids:
        return
    images = [
        i
        for i in db.scalars(
            select(Message.image_id).where(Message.quote_id.in_(ids), Message.image_id.is_not(None))
        )
    ]
    for quote in quotes:
        db.delete(quote)  # as mensagens saem junto (cascade)
    db.flush()
    if images:
        db.execute(delete(Image).where(Image.id.in_(images)))


def delete_user(db: Session, user: User) -> None:
    """Exclui a conta e o que ela criou. Os lançamentos financeiros do buffet (valores e
    nome do evento) ficam: a contabilidade os exige por prazo legal."""
    delete_quotes(db, list(db.scalars(select(Quote).where(Quote.client_id == user.id))))
    for model in (EventComment, EventLike, PushDevice):
        db.execute(delete(model).where(model.user_id == user.id))
    db.delete(user)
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
    return counts
