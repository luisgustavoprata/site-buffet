"""LGPD: aceite dos termos, novidades, exportação, exclusão e retenção."""

from datetime import timedelta

from sqlalchemy import select

from app.legal import TERMS_VERSION, purge_expired
from app.models import Message, Quote, QuoteStatus, User, utcnow
from tests.conftest import PASSWORD


def quote_payload():
    return {
        "event_type": "Casamento",
        "event_date": "2030-06-01",
        "guests": 80,
        "location": "Rio Verde",
        "budget": "",
        "details": "Jantar",
    }


def test_signup_requires_the_terms_and_records_the_acceptance(client, api):
    assert api.register(accept_terms=False).status_code == 422
    body = api.register(email="nova@ex.com").json()
    assert body["marketing_consent"] is False  # novidades nunca vêm marcadas
    headers = api.token_headers("nova@ex.com")
    data = client.get("/auth/me/export", headers=headers).json()["conta"]
    assert data["versao_dos_termos"] == TERMS_VERSION and data["termos_aceitos_em"]


def test_marketing_is_a_separate_choice_that_can_be_withdrawn(client, api):
    api.register(marketing_consent=True)
    headers = api.token_headers("ana@exemplo.com")
    assert client.get("/auth/me", headers=headers).json()["marketing_consent"] is True
    off = client.patch("/auth/me", json={"marketing_consent": False}, headers=headers)
    assert off.json()["marketing_consent"] is False


def test_export_has_the_quotes_and_messages(client, ana):
    quote = client.post("/quotes", json=quote_payload(), headers=ana).json()
    client.post(f"/quotes/{quote['id']}/messages", json={"body": "Olá!"}, headers=ana)
    out = client.get("/auth/me/export", headers=ana)
    assert "attachment" in out.headers["content-disposition"]
    assert out.json()["pedidos_de_orcamento"][0]["detalhes"] == "Jantar"


def test_delete_account_needs_the_password_and_removes_everything(app, client, ana, owner):
    client.post("/quotes", json=quote_payload(), headers=ana)
    assert (
        client.post("/auth/me/delete", json={"password": "errada123"}, headers=ana).status_code
        == 401
    )
    assert (
        client.post("/auth/me/delete", json={"password": PASSWORD}, headers=ana).status_code == 204
    )
    assert client.get("/auth/me", headers=ana).status_code == 401
    with app.state.session_factory() as db:
        assert db.scalar(select(User).where(User.email == "ana@exemplo.com")) is None
        assert db.scalars(select(Quote)).first() is None
        assert db.scalars(select(Message)).first() is None
    assert client.post("/auth/me/delete", json={"password": "x"}, headers=owner).status_code == 403


def test_retention_deletes_only_what_is_past_its_deadline(app, client, ana, settings):
    old = client.post("/quotes", json=quote_payload(), headers=ana).json()["id"]
    new = client.post("/quotes", json=quote_payload(), headers=ana).json()["id"]
    with app.state.session_factory.begin() as db:
        a, b = db.get(Quote, old), db.get(Quote, new)
        a.status = QuoteStatus.DECLINED
        a.last_message_at = utcnow() - timedelta(days=30 * 13)
        b.status = QuoteStatus.DECLINED
        b.last_message_at = utcnow() - timedelta(days=30 * 3)
        counts = purge_expired(db, settings)
    assert counts["pedidos_nao_fechados"] == 1
    with app.state.session_factory() as db:
        assert [q.id for q in db.scalars(select(Quote))] == [new]


def test_site_exposes_the_company_identification(client, owner):
    data = {
        "legal_name": "Brunoise Gastronomia Ltda",
        "cnpj": "12.345.678/0001-90",
        "address": "Rua A, 10, Rio Verde - GO",
    }
    assert client.patch("/admin/site", json=data, headers=owner).status_code == 200
    site = client.get("/site").json()
    assert site["cnpj"] == data["cnpj"] and site["address"] == data["address"]


def test_security_headers_do_not_allow_third_party_fonts(client):
    csp = client.get("/site").headers["content-security-policy"]
    assert "googleapis" not in csp and "gstatic" not in csp
