"""Avaliação do cliente depois do evento. Nada vai para o site sem a administração publicar."""

import json
from datetime import date
from urllib.parse import quote as url_quote

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Quote, QuoteStatus, Review, SiteContent
from app.services import get_site

MAX_TESTIMONIALS = 12  # o mesmo teto de SiteUpdate


def event_date(quote: Quote) -> date:
    """A data combinada ao fechar vale mais que a do pedido."""
    if quote.agenda_data:
        return date.fromisoformat(json.loads(quote.agenda_data)["date"])
    return quote.event_date


def eligible(quote: Quote, today: date) -> bool:
    held = quote.status == QuoteStatus.CLOSED and not quote.agenda_cancelled
    return held and event_date(quote) < today


def of_quote(db: Session, quote_id: int) -> Review | None:
    return db.scalar(select(Review).where(Review.quote_id == quote_id))


def lock_site(db: Session) -> SiteContent:
    """Publicar, tirar, editar e apagar avaliações passam um por vez, até o commit."""
    site = get_site(db)
    db.execute(
        update(SiteContent)
        .where(SiteContent.id == site.id)
        .values(updated_at=SiteContent.updated_at)
        .execution_options(synchronize_session=False)
    )
    db.refresh(site)
    return site


def short_name(name: str) -> str:
    """ "Ana Maria Souza" vira "Ana S."."""
    parts = name.split()
    if len(parts) > 1:
        return f"{parts[0][:70]} {parts[-1][0].upper()}."
    # Cadastro antigo só com caracteres de controle: o site pede nome de 2 letras ou mais.
    first = parts[0][:70] if parts else ""
    return first if len(first) > 1 else "Cliente"


def _key(item: dict) -> tuple[str, ...]:
    return tuple(" ".join(str(item.get(f) or "").split()) for f in ("name", "event", "text"))


def _entry(review: Review) -> dict:
    return {
        "name": review.public_name,
        "event": review.public_event,
        "text": " ".join(review.text.split()),
    }


def check_base(current: list[dict], base: list[dict]) -> None:
    """Uma lista carregada antes de outra mudança traria de volta ou apagaria depoimentos."""
    if [_key(item) for item in current] != [_key(item) for item in base]:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Os depoimentos mudaram desde que você abriu a página. Atualize e tente de novo.",
        )


def publish(db: Session, site: SiteContent, review: Review) -> None:
    items = list(site.testimonials or [])
    if len(items) >= MAX_TESTIMONIALS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"O site já mostra {MAX_TESTIMONIALS} depoimentos (o máximo). "
            "Tire um do ar antes de publicar este.",
        )
    review.public_name = short_name(review.quote.client.name)
    review.public_event = review.quote.event_type
    site.testimonials = [*items, _entry(review)]


def unpublish(site: SiteContent, review: Review) -> None:
    if review.public_name is None:
        return
    items = list(site.testimonials or [])
    wanted = _key(_entry(review))
    for index, item in enumerate(items):
        if _key(item) == wanted:
            del items[index]
            break
    site.testimonials = items
    review.public_name = review.public_event = None


def remove_for_quotes(db: Session, quote_ids: list[int]) -> None:
    """Apaga as avaliações destes pedidos e tira do site as publicadas."""
    if not quote_ids:
        return
    query = select(Review).where(Review.quote_id.in_(quote_ids))
    if db.scalar(query.limit(1)) is None:
        return
    site = lock_site(db)
    for review in db.scalars(query.execution_options(populate_existing=True)).unique():
        unpublish(site, review)
        db.delete(review)
    db.flush()


def reconcile(db: Session, old: list[dict], new: list[dict]) -> None:
    """A administração editou a lista no painel. Tirar um depoimento de cliente vale como
    "tirar do ar"; mudar as palavras dele não pode (o consentimento foi para aquele texto)."""
    kept = [_key(item) for item in new]
    added = list(kept)
    for item in old:
        if _key(item) in added:
            added.remove(_key(item))
    query = select(Review).where(Review.public_name.is_not(None))
    for review in db.scalars(query).unique():
        wanted = _key(_entry(review))
        if wanted in kept:
            kept.remove(wanted)
            continue
        # Mesmo nome ou mesmo texto num item novo é o depoimento dele reescrito, não um removido.
        if any(name == wanted[0] or text == wanted[2] for name, _, text in added):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "Depoimento enviado por cliente não pode ser alterado. Você pode tirá-lo do ar.",
            )
        review.public_name = review.public_event = None


def request_message(quote: Quote, base_url: str) -> dict:
    """Texto pronto para a administração mandar pelo WhatsApp. O site não envia nada."""
    first = (quote.client.name.split() or ["cliente"])[0]
    link = f"{base_url}/#/conta/pedidos/{quote.id}"
    message = (
        f"Olá, {first}! Foi um prazer fazer parte do seu evento. "
        f"Pode contar para a gente como foi? Sua avaliação leva um minutinho: {link}"
    )
    digits = "".join(c for c in quote.client.phone or "" if c.isdigit())
    number = f"55{digits}" if len(digits) in (10, 11) else ""
    return {
        "message": message,
        "whatsapp_url": f"https://wa.me/{number}?text={url_quote(message, safe='')}",
    }
