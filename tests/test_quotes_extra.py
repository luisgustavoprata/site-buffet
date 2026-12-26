"""Data ocupada, desistir do pedido e respostas prontas."""

from tests.test_gestao import G, gestao  # noqa: F401

QUOTE = {
    "event_type": "Aniversário",
    "event_date": "2030-03-10",
    "guests": 50,
    "location": "Rio Verde",
}


def test_busy_date_only_says_yes_or_no(client, ana, owner, gestao):  # noqa: F811
    assert client.get(
        "/quotes/data-ocupada", params={"data": "2030-03-10"}, headers=ana
    ).json() == {"busy": False}
    gestao.event(event_date="2030-03-10", status="confirmado")
    assert client.get(
        "/quotes/data-ocupada", params={"data": "2030-03-10"}, headers=ana
    ).json() == {"busy": True}
    gestao.event(event_date="2030-03-11", status="cancelado")
    assert client.get(
        "/quotes/data-ocupada", params={"data": "2030-03-11"}, headers=ana
    ).json() == {"busy": False}
    assert client.get("/quotes/data-ocupada", params={"data": "2030-03-10"}).status_code == 401


def test_client_can_withdraw_once(client, ana, owner):
    quote = client.post("/quotes", json=QUOTE, headers=ana).json()
    done = client.post(f"/quotes/{quote['id']}/desistir", headers=ana)
    assert done.status_code == 200 and done.json()["status"] == "nao_fechado"
    assert client.post(f"/quotes/{quote['id']}/desistir", headers=ana).status_code == 409
    assert client.post(f"/quotes/{quote['id']}/desistir", headers=owner).status_code == 403


def test_quick_replies_are_private_to_the_owner(client, ana, owner):
    items = [{"title": "Data livre", "text": "A data está disponível!"}]
    assert client.put("/admin/quick-replies", json={"items": items}, headers=ana).status_code == 403
    assert client.put("/admin/quick-replies", json={"items": items}, headers=owner).json() == items
    assert client.get("/admin/quick-replies", headers=owner).json() == items
    assert "quick_replies" not in client.get("/site").json()
