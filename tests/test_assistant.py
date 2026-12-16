"""Assistente da dona (modo simples): período, assunto, estimativa e lista de compras."""

from datetime import date

from app.assistant import norm, parse_guests, parse_period
from tests.test_gestao import G, gestao  # noqa: F401  (fixture reaproveitada)

TODAY = date(2030, 1, 7)  # segunda-feira


def ask(client, owner, question):
    response = client.post(f"{G}/assistente", json={"question": question}, headers=owner)
    assert response.status_code == 200, response.json()
    return response.json()


def test_only_the_owner_can_ask(client, ana, owner):
    assert client.post(f"{G}/assistente", json={"question": "oi"}).status_code == 401
    assert client.post(f"{G}/assistente", json={"question": "oi"}, headers=ana).status_code == 403
    assert client.post(f"{G}/assistente", json={"question": ""}, headers=owner).status_code == 422


def test_periods_are_understood():
    def period(text):
        return parse_period(norm(text), TODAY)

    assert period("eventos hoje")[:2] == (TODAY, TODAY)
    assert period("o que tem amanhã?")[0] == date(2030, 1, 8)
    assert period("esta semana")[:2] == (date(2030, 1, 7), date(2030, 1, 13))
    assert period("semana que vem")[0] == date(2030, 1, 14)
    assert period("em março de 2031")[:2] == (date(2031, 3, 1), date(2031, 3, 31))
    assert period("neste mês")[:2] == (date(2030, 1, 1), date(2030, 1, 31))
    assert period("mês passado")[:2] == (date(2029, 12, 1), date(2029, 12, 31))
    assert period("ano passado")[:2] == (date(2029, 1, 1), date(2029, 12, 31))
    assert period("dia 20/12")[0] == date(2030, 12, 20)
    assert period("quanto faturei em 2029")[3] == "year"
    assert period("bom dia") is None
    assert parse_guests(norm("para 1.500 convidados")) == 1500
    assert parse_guests(norm("evento de 80 pessoas")) == 80


def test_events_by_day_week_and_month(client, owner, gestao):  # noqa: F811
    gestao.event(event_date="2030-01-10", client="Família Andrade")
    gestao.event(event_date="2030-02-14", client="Marina Souza", event_type="Aniversário")
    week = ask(client, owner, "Quais eventos temos esta semana?")
    assert "1 evento" in week["answer"]
    assert week["rows"][0][1] == "Família Andrade"
    assert "quinta" in week["rows"][0][0]
    assert "Não encontrei" in ask(client, owner, "eventos hoje")["answer"]
    assert ask(client, owner, "eventos em fevereiro")["rows"][0][1] == "Marina Souza"
    upcoming = ask(client, owner, "quais os próximos eventos?")
    assert len(upcoming["rows"]) == 2
    assert ask(client, owner, "evento da Marina")["rows"][0][1] == "Marina Souza"


def test_finance_question_uses_the_dre(client, owner, gestao):  # noqa: F811
    gestao.event(event_date="2030-01-10", guests=100, price_per_guest=150)
    answer = ask(client, owner, "Quanto faturei este mês?")
    assert "R$ 15.000,00" in answer["answer"]
    labels = [row[0] for row in answer["rows"]]
    assert "Lucro líquido" in labels and "Ticket médio por convidado" in labels
    assert "Ainda não há lançamentos" in ask(client, owner, "lucro em março de 2029")["answer"]
    week = ask(client, owner, "faturamento desta semana")
    assert week["note"] and "mês inteiro" in week["note"]


def test_low_stock_and_item_lookup(client, owner, gestao):  # noqa: F811
    item = gestao.item()  # 20 kg, mínimo 15
    event = gestao.event()
    gestao.post(
        "/saidas",
        entry_date="2030-01-10",
        item_id=item["id"],
        quantity=10,
        kind="evento",
        event_id=event["id"],
    )
    low = ask(client, owner, "O que está com estoque baixo?")
    assert low["rows"][0][1] == "Picanha bovina"
    assert "1 insumo" in low["answer"]
    one = ask(client, owner, "qual o saldo de picanha?")
    assert one["rows"][0][2] == "10 kg"


def test_estimate_and_shopping_list_are_linked_to_stock(client, owner, gestao):  # noqa: F811
    item = gestao.item()  # 20 kg a R$ 85
    event = gestao.event(guests=100, price_per_guest=150)
    gestao.post(
        "/saidas",
        entry_date="2030-01-10",
        item_id=item["id"],
        quantity=30,
        kind="evento",
        event_id=event["id"],
    )  # CMV 2.550, saldo passa a -10
    same = ask(client, owner, "Quanto custa um evento para 100 convidados?")
    assert "mesmo número de convidados" in same["answer"]
    assert "R$ 2.550,00" in same["answer"]
    assert "aproximado" in same["note"]
    big = ask(client, owner, "Quanto custa um casamento para 200 convidados?")
    assert big["purchase"]["cmv"] == 5100
    assert big["purchase"]["revenue"] == 30000
    row = big["purchase"]["items"][0]
    assert (row["needed"], row["to_buy"], row["cost"]) == (
        60,
        60,
        5100,
    )  # estoque negativo não abate
    shopping = ask(client, owner, "Lista de compras para 50 convidados")
    assert shopping["rows"][0][1] == "Picanha bovina"
    assert shopping["purchase"]["items"][0]["needed"] == 15
    assert shopping["purchase"]["items"][0]["to_buy"] == 15


def test_estimate_without_a_reference_event_explains_what_to_do(client, owner, gestao):  # noqa: F811
    gestao.event()
    answer = ask(client, owner, "quanto custa para 80 convidados")
    assert "saída de estoque" in answer["answer"]
    assert answer["purchase"] is None


def test_unknown_questions_get_examples(client, owner):
    answer = ask(client, owner, "qual a capital da França")
    assert answer["answer"].startswith("Não entendi")
    assert len(answer["suggestions"]) >= 5


def test_expenses_purchases_and_losses(client, owner, gestao):  # noqa: F811
    cats = gestao.get("/categorias")
    gestao.post("/despesas", entry_date="2030-01-05", category_id=cats[0]["id"], amount=1000)
    gestao.post("/despesas", entry_date="2030-01-06", category_id=cats[1]["id"], amount=500)
    out = ask(client, owner, "Quanto gastei por categoria este mês?")
    assert "R$ 1.500,00" in out["answer"]
    assert out["rows"][0][2] == "67%"
    item = gestao.item()
    gestao.post(
        "/compras",
        entry_date="2030-01-04",
        item_id=item["id"],
        quantity=10,
        unit_cost=90,
        supplier="Frigorífico Boi Bom",
    )
    buy = ask(client, owner, "Quanto comprei por fornecedor este mês?")
    assert "R$ 900,00" in buy["answer"] and buy["rows"][0][0] == "Frigorífico Boi Bom"
    gestao.post("/saidas", entry_date="2030-01-06", item_id=item["id"], quantity=2, kind="perda")
    assert "Perdas em este mês" in ask(client, owner, "Quais foram as perdas do mês?")["answer"]
    assert "Não há perdas" in ask(client, owner, "perdas em março de 2029")["answer"]


def test_ranking_next_event_and_waiting_messages(client, owner, gestao):  # noqa: F811
    gestao.event(event_date="2030-01-10", client="Família Andrade", guests=100)
    gestao.event(event_date="2030-01-20", client="Marina Souza", guests=50, status="confirmado")
    best = ask(client, owner, "Qual foi o evento mais lucrativo do ano?")
    assert "Família Andrade" in best["answer"]
    top = ask(client, owner, "Quais são os melhores clientes?")
    assert top["rows"][0][0] == "Família Andrade"
    nxt = ask(client, owner, "Qual o próximo evento?")
    assert "Família Andrade" in nxt["answer"] and "3 dia(s)" in nxt["answer"]
    assert "Nenhum cliente" in ask(client, owner, "clientes esperando resposta")["answer"]


def test_purchase_spreadsheet_is_an_a4_xlsx_with_logo(client, owner, ana, gestao):  # noqa: F811
    item = gestao.item()
    event = gestao.event(guests=100)
    gestao.post(
        "/saidas",
        entry_date="2030-01-10",
        item_id=item["id"],
        quantity=30,
        kind="evento",
        event_id=event["id"],
    )
    url = f"{G}/assistente/planilha"
    assert client.post(url, json={"guests": 50}, headers=ana).status_code == 403
    out = client.post(url, json={"guests": 50}, headers=owner)
    assert out.status_code == 200 and out.content[:2] == b"PK"
    import io
    import zipfile

    z = zipfile.ZipFile(io.BytesIO(out.content))
    assert any(n.startswith("xl/media/") for n in z.namelist())  # logo
    sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert 'paperSize="9"' in sheet and 'fitToHeight="0"' in sheet
    assert "Picanha bovina" in z.read("xl/sharedStrings.xml").decode()
