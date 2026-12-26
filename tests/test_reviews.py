"""Avaliação do cliente depois do evento."""

from urllib.parse import unquote

import pytest
from sqlalchemy import event, select

from app import reviews
from app.deps import get_today
from app.legal import delete_quotes, delete_user
from app.models import Quote, Review
from tests.conftest import PASSWORD, TODAY

LATER = TODAY.replace(month=6)  # depois do evento (2030-03-20)
GOOD = {"rating": 5, "text": "Tudo perfeito!", "publish_consent": True}


@pytest.fixture
def past(app, client, api, ana, owner) -> int:
    """Pedido fechado cujo evento já passou."""
    quote_id = api.quote(ana)["id"]
    client.patch(f"/admin/quotes/{quote_id}", json={"status": "fechado"}, headers=owner)
    app.dependency_overrides[get_today] = lambda: LATER
    return quote_id


def send(client, headers, quote_id, **change):
    return client.put(f"/quotes/{quote_id}/review", json=GOOD | change, headers=headers)


def publish(client, owner, review, name="Ana S."):
    body = {"updated_at": review["updated_at"], "public_name": name}
    return client.post(f"/admin/reviews/{review['id']}/publish", json=body, headers=owner)


def testimonials(client):
    return client.get("/site").json()["testimonials"]


def test_only_after_the_day_of_a_closed_quote(app, client, api, ana, owner):
    quote_id = api.quote(ana)["id"]
    app.dependency_overrides[get_today] = lambda: LATER
    assert send(client, ana, quote_id).status_code == 409  # não fechado
    client.patch(f"/admin/quotes/{quote_id}", json={"status": "fechado"}, headers=owner)
    app.dependency_overrides[get_today] = lambda: TODAY.replace(month=3, day=20)
    assert send(client, ana, quote_id).status_code == 409  # no próprio dia
    app.dependency_overrides[get_today] = lambda: TODAY.replace(month=3, day=21)
    assert send(client, ana, quote_id).status_code == 200


def test_only_the_client_of_the_quote(client, api, owner, past):
    other = api.headers("bia@exemplo.com", "Bia Lima")
    assert send(client, other, past).status_code == 404
    assert send(client, owner, past).status_code == 403
    assert send(client, {}, past).status_code == 401
    assert client.get("/admin/reviews", headers=other).status_code == 403
    assert client.delete("/admin/reviews/1", headers=other).status_code == 403


@pytest.mark.parametrize(
    "bad", [{"rating": 0}, {"rating": 6}, {"rating": True}, {"text": " a "}, {"text": "x" * 601}]
)
def test_validation(client, ana, past, bad):
    assert send(client, ana, past, **bad).status_code == 422


def test_one_review_editable_until_published(client, ana, owner, past):
    first = send(client, ana, past).json()
    second = send(client, ana, past, rating=4).json()
    assert second["id"] == first["id"] and second["rating"] == 4
    assert testimonials(client) == []  # nada é publicado sozinho
    assert publish(client, owner, first).status_code == 409  # versão antiga
    assert publish(client, owner, second).json()["published"] is True
    assert publish(client, owner, second).status_code == 200
    assert testimonials(client) == [
        {"name": "Ana S.", "event": "Casamento", "text": "Tudo perfeito!"}
    ]
    assert send(client, ana, past).status_code == 409
    detail = client.get(f"/quotes/{past}", headers=ana).json()
    assert detail["can_review"] is False and detail["review"]["published"] is True
    out = client.post(f"/admin/reviews/{second['id']}/unpublish", headers=owner)
    assert out.json()["published"] is False and testimonials(client) == []
    assert send(client, ana, past).status_code == 200


def test_without_consent_it_is_never_published(client, ana, owner, past):
    review = send(client, ana, past, publish_consent=False).json()
    assert publish(client, owner, review).status_code == 409
    assert testimonials(client) == []


def test_limit_of_twelve_and_owner_delete(client, ana, owner, past):
    manual = [{"name": f"Pessoa {i}", "text": "Muito bom"} for i in range(12)]
    save_list(client, owner, manual, [])
    review = send(client, ana, past).json()
    full = publish(client, owner, review)
    assert full.status_code == 409 and "12" in full.json()["detail"]
    save_list(client, owner, manual[:11], manual)
    assert publish(client, owner, review).status_code == 200
    assert client.delete(f"/admin/reviews/{review['id']}", headers=owner).status_code == 204
    assert len(testimonials(client)) == 11
    assert client.get("/admin/reviews", headers=owner).json() == []


def test_panel_edit_of_the_list(client, ana, owner, past):
    publish(client, owner, send(client, ana, past).json())
    mine = testimonials(client)[0]
    manual = {"name": "João", "event": "", "text": "Ótimo"}

    def save(items):
        return save_list(client, owner, items, testimonials(client))

    assert save([manual, mine]).status_code == 200  # reordenar e acrescentar
    assert save([mine | {"name": "Outra P."}]).status_code == 422  # o mesmo texto, outro nome
    assert save([manual]).status_code == 200  # tirar vale como tirar do ar
    assert client.get("/admin/reviews", headers=owner).json()[0]["published"] is False


@pytest.mark.parametrize("how", ["account", "retention"])
def test_leaving_removes_review_and_testimonial(app, client, ana, owner, past, how):
    publish(client, owner, send(client, ana, past).json())
    export = client.get("/auth/me/export", headers=ana).json()
    assert export["avaliacoes"][0]["texto"] == "Tudo perfeito!"
    if how == "account":
        gone = client.post("/auth/me/delete", json={"password": PASSWORD}, headers=ana)
        assert gone.status_code == 204
    else:
        with app.state.session_factory.begin() as db:
            delete_quotes(db, [db.get(Quote, past)])
    assert testimonials(client) == []
    with app.state.session_factory() as db:
        assert db.scalars(select(Review)).unique().all() == []


def test_whatsapp_text_only_for_the_owner_while_missing(client, ana, owner, past):
    asked = client.get(f"/quotes/{past}", headers=owner).json()["review_request"]
    assert asked["whatsapp_url"].startswith("https://wa.me/5511987654321?text=")
    assert unquote(asked["whatsapp_url"].split("text=")[1]) == asked["message"]
    assert f"/#/conta/pedidos/{past}" in asked["message"]
    mine = client.get(f"/quotes/{past}", headers=ana).json()
    assert mine["review_request"] is None and mine["can_review"] is True
    send(client, ana, past)
    assert client.get(f"/quotes/{past}", headers=owner).json()["review_request"] is None


def test_old_database_gets_the_table_on_startup(app, settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(app):
        Review.__table__.drop(app.state.engine)
    again = create_app(settings)
    with TestClient(again), again.state.session_factory() as db:
        assert db.scalars(select(Review)).unique().all() == []


# ---------- Correções da avaliação ----------


def save_list(client, owner, items, base):
    body = {"testimonials": items, "testimonials_base": base}
    return client.patch("/admin/site", json=body, headers=owner)


def test_stale_list_neither_revives_nor_erases(client, ana, owner, past):
    old = {"name": "João", "event": "", "text": "Ótimo"}
    assert save_list(client, owner, [old], []).status_code == 200
    assert save_list(client, owner, [], [old]).status_code == 200  # excluído noutra aba
    assert save_list(client, owner, [old], [old]).status_code == 409
    assert testimonials(client) == []
    publish(client, owner, send(client, ana, past).json())
    assert save_list(client, owner, [old], []).status_code == 409
    assert [t["name"] for t in testimonials(client)] == ["Ana S."]
    bare = client.patch("/admin/site", json={"testimonials": []}, headers=owner)
    assert bare.status_code == 422


@pytest.mark.parametrize("text", ["ok\x1c", "\ufeff\ufeffa", "\x00\x00\x00"])
def test_control_characters_do_not_count_as_text(client, ana, past, text):
    assert send(client, ana, past, text=text).status_code == 422


@pytest.mark.parametrize("name", ["A\x1c\x1c", "\x1c\x1c\x1c", "\ufeff\ufeff\ufeff"])
def test_control_characters_do_not_count_as_name(client, api, ana, name):
    assert api.register(email="x@exemplo.com", name=name).status_code == 422
    assert client.patch("/auth/me", json={"name": name}, headers=ana).status_code == 422


def test_text_keeps_line_breaks_and_loses_controls(client, ana, past):
    saved = send(client, ana, past, text="Muito\x1c bom\n\tmesmo\ufeff").json()
    assert saved["text"] == "Muito bom\n\tmesmo"


@pytest.mark.parametrize("name", ["\x1c\x1c\x1c", "A\x1c\x1c"])
def test_old_names_with_controls_do_not_break(app, client, ana, owner, past, name):
    review = send(client, ana, past).json()
    with app.state.session_factory.begin() as db:
        db.get(Quote, past).client.name = name
    listed = client.get("/admin/reviews", headers=owner)
    assert listed.status_code == 200
    assert client.get(f"/quotes/{past}", headers=owner).status_code == 200
    assert publish(client, owner, review, listed.json()[0]["public_name"]).status_code == 200
    assert client.get("/site").status_code == 200


def test_publish_refuses_a_name_that_changed(client, ana, owner, past):
    review = send(client, ana, past).json()
    client.patch("/auth/me", json={"name": "Outra Pessoa"}, headers=ana)
    assert publish(client, owner, review, "Ana S.").status_code == 409
    assert testimonials(client) == []
    assert publish(client, owner, review, "Outra P.").status_code == 200


def test_account_deletion_locks_the_site_before_the_quotes(app, client, ana, past):
    seen = []
    listener = lambda *args: seen.append(" ".join(args[2].split()))  # noqa: E731
    event.listen(app.state.engine, "before_cursor_execute", listener)
    client.post("/auth/me/delete", json={"password": PASSWORD}, headers=ana)
    event.remove(app.state.engine, "before_cursor_execute", listener)
    site = next(i for i, sql in enumerate(seen) if sql.startswith("UPDATE site_content"))
    quotes = next(i for i, sql in enumerate(seen) if "FROM quotes" in sql)
    assert site < quotes


def test_review_of_an_account_deleted_meanwhile(app, client, ana, past, monkeypatch):
    real = reviews.lock_site

    def deleted_while_waiting(db):
        monkeypatch.setattr("app.reviews.lock_site", real)
        with app.state.session_factory.begin() as other:
            delete_user(other, other.get(Quote, past).client)
        return real(db)

    monkeypatch.setattr("app.reviews.lock_site", deleted_while_waiting)
    assert send(client, ana, past).status_code == 404
    with app.state.session_factory() as db:
        assert db.scalars(select(Review)).unique().all() == []


def test_manual_testimonial_with_the_same_name_is_accepted(client, ana, owner, past):
    publish(client, owner, send(client, ana, past).json())
    mine = testimonials(client)[0]
    manual = {"name": mine["name"], "event": "", "text": "Outro depoimento"}
    assert save_list(client, owner, [manual], [mine]).status_code == 422  # seria reescrever
    assert save_list(client, owner, [mine, manual], [mine]).status_code == 200
    assert client.get("/admin/reviews", headers=owner).json()[0]["published"] is True
