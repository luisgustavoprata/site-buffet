"""O conteúdo de demonstração (textos e fotos) chega ao site mesmo depois do primeiro deploy."""

from datetime import date

from app.models import SiteContent
from app.seed import DEMO_SEED_VERSION, seed_demo
from app.services import SITE_ID

TODAY = date(2030, 1, 7)


def test_demo_photo_and_texts_reach_a_site_seeded_before_this_version(client, app, settings):  # noqa: ARG001
    with app.state.session_factory.begin() as db:
        seed_demo(db, TODAY, settings.password_iterations)  # cria a demonstração (versão atual)
        site = db.get(SiteContent, SITE_ID)
        site.demo_seed_version = 0  # simula um site publicado antes desta versão existir
        site.owner_image_id = None  # e sem a foto (o caso relatado)
        site.business_name = (
            "Brunoise Gastronomia velho"  # texto antigo, para confirmar que atualiza
        )

    with app.state.session_factory.begin() as db:
        seed_demo(db, TODAY, settings.password_iterations)  # novo deploy, sem apagar nada
        site = db.get(SiteContent, SITE_ID)
        assert site.owner_image_id is not None
        assert site.business_name == "Brunoise Gastronomia"
        assert site.demo_seed_version == DEMO_SEED_VERSION

    with app.state.session_factory.begin() as db:  # já na versão atual: não mexe mais
        site = db.get(SiteContent, SITE_ID)
        site.business_name = "Nome que a dona escolheu"
        site.owner_image_id = None

    with app.state.session_factory.begin() as db:
        seed_demo(db, TODAY, settings.password_iterations)
        site = db.get(SiteContent, SITE_ID)
        assert site.business_name == "Nome que a dona escolheu"
        assert site.owner_image_id is None
