"""Apresentação do buffet (textos e fotos) e envio de imagens."""

from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi import Path as PathParam
from sqlalchemy import func, select

from app import reviews
from app.config import Settings
from app.deps import OwnerUser, SessionDep, SettingsDep
from app.models import BioPhoto, Event, EventPhoto, Image
from app.schemas import (
    BioPhotoCreate,
    BioPhotoOut,
    ErrorResponse,
    ImageOut,
    QuickRepliesIn,
    QuickReply,
    SiteOut,
    SiteStats,
    SiteUpdate,
)
from app.services import delete_unused_images, get_site, require_images, store_upload

router = APIRouter(tags=["Site"])

IMAGE_FIELDS = ("hero_image_id", "owner_image_id", "history_image_id")


def site_out(db, settings: Settings) -> SiteOut:
    out = SiteOut.model_validate(get_site(db))
    out.team_url = settings.agenda_public_url or None
    out.reset_by_email = settings.reset_by_email
    photos = db.scalars(select(BioPhoto).order_by(BioPhoto.position, BioPhoto.id))
    out.bio_photos = [BioPhotoOut.model_validate(photo) for photo in photos]
    events, guests = db.execute(select(func.count(Event.id), func.sum(Event.guests))).one()
    out.stats = SiteStats(
        events=events or 0,
        guests=guests or 0,
        photos=db.scalar(select(func.count(EventPhoto.id))) or 0,
    )
    return out


@router.get("/site", response_model=SiteOut, summary="Textos e fotos da apresentação")
def read_site(db: SessionDep, settings: SettingsDep) -> SiteOut:
    return site_out(db, settings)


@router.patch(
    "/admin/site",
    response_model=SiteOut,
    summary="Edita a apresentação (só a administração)",
    description="Envie só o que muda. Fotos: primeiro envie em `POST /admin/images`.",
)
def update_site(
    data: SiteUpdate, db: SessionDep, settings: SettingsDep, _owner: OwnerUser
) -> SiteOut:
    changes = data.model_dump(exclude_unset=True, exclude={"testimonials_base"})
    if changes.get("testimonials") is None:
        site = get_site(db)
    else:
        site = reviews.lock_site(db)
        base = [item.model_dump() for item in data.testimonials_base]
        reviews.check_base(site.testimonials or [], base)
        reviews.reconcile(db, site.testimonials or [], changes["testimonials"])
    require_images(db, [changes[f] for f in IMAGE_FIELDS if changes.get(f)])
    replaced = [getattr(site, f) for f in IMAGE_FIELDS if f in changes]
    for field, value in changes.items():
        if value is None and field not in (*IMAGE_FIELDS, "founded_year"):
            continue  # textos não viram "nulo"; para apagar, envie ""
        setattr(site, field, value)
    delete_unused_images(db, replaced)
    return site_out(db, settings)


@router.post(
    "/admin/site/bio-photos",
    response_model=SiteOut,
    status_code=status.HTTP_201_CREATED,
    summary="Adiciona uma foto à seção Sobre mim",
)
def add_bio_photo(
    data: BioPhotoCreate, db: SessionDep, settings: SettingsDep, _owner: OwnerUser
) -> SiteOut:
    require_images(db, [data.image_id])
    position = (db.scalar(select(func.max(BioPhoto.position))) or 0) + 1
    db.add(BioPhoto(image_id=data.image_id, caption=data.caption, position=position))
    db.flush()
    return site_out(db, settings)


@router.delete(
    "/admin/site/bio-photos/{photo_id}",
    response_model=SiteOut,
    summary="Tira uma foto da seção Sobre mim",
    responses={404: {"model": ErrorResponse}},
)
def remove_bio_photo(
    photo_id: int, db: SessionDep, settings: SettingsDep, _owner: OwnerUser
) -> SiteOut:
    photo = db.get(BioPhoto, photo_id)
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    image_id = photo.image_id
    db.delete(photo)
    delete_unused_images(db, [image_id])
    return site_out(db, settings)


@router.post(
    "/admin/images",
    response_model=ImageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Envia uma foto (JPG, PNG ou WebP)",
    description="A foto é reduzida para no máximo 1920 px e perde os dados de GPS/EXIF.",
    responses={413: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def upload_image(
    file: Annotated[UploadFile, File(description="A foto.")],
    db: SessionDep,
    settings: SettingsDep,
    _owner: OwnerUser,
) -> Image:
    return await store_upload(db, file, settings)


@router.get(
    "/media/{image_id}",
    summary="Arquivo de uma foto",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}, "image/webp": {}}}, 404: {}},
)
def read_image(
    image_id: Annotated[int, PathParam(ge=1)],
    db: SessionDep,
    k: Annotated[
        str | None, Query(max_length=64, description="Chave das fotos da conversa.")
    ] = None,
) -> Response:
    row = db.execute(
        select(Image.data, Image.content_type, Image.access_key).where(Image.id == image_id)
    ).first()
    # Foto da conversa sem a chave certa responde como se não existisse.
    if row is None or (row.access_key and not compare_digest(row.access_key, k or "")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    # Cada foto tem um id próprio e nunca muda: o navegador pode guardar por um ano.
    scope = "private" if row.access_key else "public"
    return Response(
        content=row.data,
        media_type=row.content_type,
        headers={"Cache-Control": f"{scope}, max-age=31536000, immutable"},
    )


@router.get(
    "/admin/quick-replies",
    response_model=list[QuickReply],
    summary="Respostas prontas da dona (não aparecem no site)",
)
def get_quick_replies(db: SessionDep, _owner: OwnerUser) -> list:
    return get_site(db).quick_replies or []


@router.put(
    "/admin/quick-replies", response_model=list[QuickReply], summary="Salva as respostas prontas"
)
def put_quick_replies(data: QuickRepliesIn, db: SessionDep, _owner: OwnerUser) -> list:
    site = get_site(db)
    site.quick_replies = [item.model_dump() for item in data.items]
    return site.quick_replies
