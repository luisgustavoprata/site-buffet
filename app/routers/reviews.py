"""Avaliações: o cliente envia depois do evento; a administração decide o que vai para o site."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app import reviews
from app.deps import CurrentUser, OwnerUser, SessionDep, TodayDep
from app.models import Quote, Review, User, as_utc, utcnow
from app.schemas import ErrorResponse, ReviewAdminOut, ReviewIn, ReviewOut, ReviewPublish

router = APIRouter(tags=["Orçamentos"])

ERRORS = {404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}}


@router.put(
    "/quotes/{quote_id}/review",
    response_model=ReviewOut,
    summary="O cliente avalia o evento (ou edita, enquanto não publicada)",
    responses={**ERRORS, 403: {"model": ErrorResponse}},
)
def save_review(
    quote_id: int, data: ReviewIn, db: SessionDep, user: CurrentUser, today: TodayDep
) -> Review:
    if user.is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o cliente avalia o evento.")
    reviews.lock_site(db)  # antes de ler: o pedido e a avaliação não mudam no meio
    client = db.get(User, user.id, populate_existing=True)  # pode ter excluído a conta agora
    if client is None or client.deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    quote = db.get(Quote, quote_id)
    if quote is None or quote.client_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    if not reviews.eligible(quote, today):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A avaliação abre no dia seguinte ao evento de um pedido fechado.",
        )
    review = reviews.of_quote(db, quote.id)
    if review is None:
        review = Review(quote=quote)
        db.add(review)
    elif review.published:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Sua avaliação já está no site. Para mudar, fale com o buffet pela conversa.",
        )
    for field, value in data.model_dump().items():
        setattr(review, field, value)
    review.updated_at = utcnow()
    db.flush()
    return review


def _admin_out(review: Review) -> ReviewAdminOut:
    quote = review.quote
    return ReviewAdminOut(
        **ReviewOut.model_validate(review).model_dump(exclude={"created_at", "updated_at"}),
        created_at=as_utc(review.created_at),
        updated_at=as_utc(review.updated_at),
        quote_id=quote.id,
        client_name=quote.client.name,
        event_type=quote.event_type,
        event_date=reviews.event_date(quote),
        public_name=review.public_name or reviews.short_name(quote.client.name),
    )


@router.get(
    "/admin/reviews",
    response_model=list[ReviewAdminOut],
    summary="Todas as avaliações (só a administração)",
)
def list_reviews(db: SessionDep, _owner: OwnerUser) -> list[ReviewAdminOut]:
    query = select(Review).order_by(Review.created_at.desc(), Review.id.desc())
    return [_admin_out(r) for r in db.scalars(query).unique()]


def _locked(db: SessionDep, review_id: int):
    site = reviews.lock_site(db)
    review = db.get(Review, review_id)
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Avaliação não encontrada.")
    return site, review


@router.post(
    "/admin/reviews/{review_id}/publish",
    response_model=ReviewAdminOut,
    summary="Publica nos depoimentos do site (só com o consentimento do cliente)",
    responses=ERRORS,
)
def publish(
    review_id: int, data: ReviewPublish, db: SessionDep, _owner: OwnerUser
) -> ReviewAdminOut:
    site, review = _locked(db, review_id)
    if not review.publish_consent:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "O cliente não autorizou publicar esta avaliação."
        )
    if as_utc(review.updated_at) != as_utc(data.updated_at):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "O cliente mudou a avaliação. Atualize a página e leia de novo antes de publicar.",
        )
    if not review.published:
        if data.public_name != reviews.short_name(review.quote.client.name):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "O nome do cliente mudou. Atualize a página e confira antes de publicar.",
            )
        reviews.publish(db, site, review)
    return _admin_out(review)


@router.post(
    "/admin/reviews/{review_id}/unpublish",
    response_model=ReviewAdminOut,
    summary="Tira a avaliação do site",
    responses=ERRORS,
)
def unpublish(review_id: int, db: SessionDep, _owner: OwnerUser) -> ReviewAdminOut:
    site, review = _locked(db, review_id)
    reviews.unpublish(site, review)
    return _admin_out(review)


@router.delete(
    "/admin/reviews/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Apaga a avaliação (e tira do site)",
    responses=ERRORS,
)
def remove(review_id: int, db: SessionDep, _owner: OwnerUser) -> None:
    site, review = _locked(db, review_id)
    reviews.unpublish(site, review)
    db.delete(review)
