"""Ligação com a Agenda da equipe, contra um servidor de verdade que faz o papel dela."""

import json
import logging
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from sqlalchemy import inspect, text

from app.agenda import retry_pending
from app.config import Settings, check_url
from app.database import Base, add_missing_columns, make_engine
from tests.conftest import PASSWORD

TOKEN = "senha-da-ligacao-so-para-os-testes-0001"
EVENT = {
    "title": "Casamento de Ana",
    "date": "2030-03-20",
    "arrives": "16:00",
    "starts": "18:00",
    "ends": "01:00",
    "staff_needed": 4,
    "guests": 110,
    "address": "Chácara em Valinhos",
    "phone": "(11) 98765-4321",
}


class FakeAgenda:
    """Guarda os pedidos recebidos e responde o que o teste mandar."""

    def __init__(self):
        self.calls: list[tuple[str, str, dict, dict]] = []
        self.answer: tuple[int, object] = (200, {"status": "created", "warning": None})
        self.headers: dict[str, str] = {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self):
                size = int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(size) or b"{}")
                fake.calls.append((self.command, self.path, dict(self.headers), body))
                code, content = fake.answer
                raw = content if isinstance(content, bytes) else json.dumps(content).encode()
                self.send_response(code)
                for name, value in fake.headers.items():
                    self.send_header(name, value)
                self.send_header("content-length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_PUT = do_POST = do_GET = _reply

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def agenda():
    fake = FakeAgenda()
    yield fake
    fake.stop()


@pytest.fixture
def settings(settings, agenda):
    return replace(
        settings,
        agenda_url=agenda.url,
        integration_token=TOKEN,
        agenda_public_url="https://agenda.exemplo.com",
    )


@pytest.fixture
def quote(api, ana):
    return api.quote(ana)


def change(client, quote, headers, status="fechado", **body):
    return client.patch(
        f"/admin/quotes/{quote['id']}", json={"status": status} | body, headers=headers
    )


def close(client, quote, owner, **fields) -> dict:
    response = change(client, quote, owner, event=EVENT | fields)
    assert response.status_code == 200, response.text
    return response.json()


def retry(client, quote, headers):
    return client.post(f"/admin/quotes/{quote['id']}/agenda", headers=headers)


def test_closing_sends_the_whole_event(client, quote, owner, agenda):
    body = close(client, quote, owner)
    assert body["status"] == "fechado" and body["agenda"]["state"] == "sent"
    ((method, path, headers, sent),) = agenda.calls
    assert method == "PUT" and path.startswith("/api/integration/events/")
    assert headers["Authorization"] == f"Bearer {TOKEN}" and headers["X-Agenda"] == "1"
    assert sent["client_name"] == "Ana Souza" and sent["client_email"] == "ana@exemplo.com"
    assert (sent["starts"], sent["staff_needed"], sent["guests"]) == ("18:00:00", 4, 110)
    assert not [key for key in sent if "cents" in key or "pay" in key]
    assert TOKEN not in json.dumps(body)


def test_same_reference_in_every_send(client, api, quote, ana, owner, agenda):
    close(client, quote, owner)
    close(client, quote, owner, staff_needed=6)
    change(client, quote, owner, "em_conversa")
    close(client, quote, owner)
    methods = [(method, path.endswith("/cancel")) for method, path, *_ in agenda.calls]
    assert methods == [("PUT", False), ("PUT", False), ("POST", True), ("PUT", False)]
    assert len({path.split("/")[4] for _, path, *_ in agenda.calls}) == 1
    other = api.quote(ana)
    close(client, other, owner)
    assert len({path.split("/")[4] for _, path, *_ in agenda.calls}) == 2


def test_only_the_owner_closes_and_sees_the_connection(client, quote, ana, owner, agenda):
    assert change(client, quote, ana, event=EVENT).status_code == 403
    assert change(client, quote, {}, event=EVENT).status_code == 401
    assert retry(client, quote, ana).status_code == 403
    assert agenda.calls == []
    close(client, quote, owner)
    for path in ("/quotes", f"/quotes/{quote['id']}"):
        body = client.get(path, headers=ana).json()
        assert (body[0] if isinstance(body, list) else body)["agenda"] is None
    assert (
        client.get(f"/quotes/{quote['id']}", headers=owner).json()["agenda"]["event"]["guests"]
        == 110
    )


def test_agenda_off_keeps_the_closing_and_waits(client, quote, owner, agenda):
    agenda.stop()
    body = close(client, quote, owner)
    assert body["status"] == "fechado" and body["agenda"]["state"] == "pending"
    assert "desligada" in body["agenda"]["note"]
    saved = client.get(f"/quotes/{quote['id']}", headers=owner).json()
    assert (saved["status"], saved["agenda"]["state"]) == ("fechado", "pending")
    assert retry(client, quote, owner).json()["agenda"]["state"] == "pending"


def test_retry_sends_what_was_pending(client, quote, owner, agenda):
    assert retry(client, quote, owner).status_code == 409  # nada a enviar ainda
    agenda.answer = (503, b"<html>")
    assert close(client, quote, owner)["agenda"]["state"] == "pending"
    agenda.answer = (200, {"status": "created", "warning": "Já têm outro evento: Ana."})
    sent = retry(client, quote, owner).json()["agenda"]
    assert (sent["state"], sent["note"]) == ("sent", "Já têm outro evento: Ana.")
    assert agenda.calls[0][1] == agenda.calls[1][1] and agenda.calls[0][3] == agenda.calls[1][3]


def test_reopening_cancels_even_after_a_failure(client, quote, owner, agenda):
    close(client, quote, owner)
    agenda.answer = (503, {})
    body = change(client, quote, owner, "nao_fechado").json()
    assert body["status"] == "nao_fechado" and body["agenda"]["state"] == "pending"
    agenda.answer = (200, {"status": "cancelled"})
    assert retry(client, quote, owner).json()["agenda"]["state"] == "sent"
    assert agenda.calls[-1][1].endswith("/cancel")


def test_finished_event_stays_and_is_not_retried(client, quote, owner, agenda):
    close(client, quote, owner)
    agenda.answer = (409, {"detail": "Este evento já terminou.", "code": "ended"})
    body = change(client, quote, owner, "em_conversa").json()["agenda"]
    assert (body["state"], body["note"]) == ("sent", "Este evento já terminou.")


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ((401, {"detail": "x"}), "INTEGRATION_TOKEN"),
        ((404, {"detail": "x"}), "não está ativada"),
        ((409, {"detail": "Há 3 na equipe.", "code": "too_few_seats"}), "Há 3 na equipe."),
        ((422, {"errors": [{"field": "date", "message": "Data inválida."}]}), "Data inválida."),
        ((422, {"errors": "x"}), "código 422"),
        ((500, b"erro"), "código 500"),
        ((200, b"<html>outro programa</html>"), "não é o da Agenda"),
    ],
)
def test_refusals_are_explained_without_the_token(
    client, quote, owner, agenda, caplog, answer, expected
):
    caplog.set_level(logging.DEBUG)
    agenda.answer = answer
    body = close(client, quote, owner)
    assert body["agenda"]["state"] == "pending" and expected in body["agenda"]["note"]
    assert TOKEN not in json.dumps(body) and TOKEN not in caplog.text


def test_token_never_follows_a_redirect(client, quote, owner, agenda):
    other = FakeAgenda()
    agenda.headers = {"Location": f"{other.url}/roubo"}
    for code in (301, 302, 303, 307, 308):
        agenda.answer = (code, b"")
        assert close(client, quote, owner)["agenda"]["state"] == "pending"
    agenda.answer = (302, b"")  # o cancelamento é POST, que o urllib redirecionaria
    assert change(client, quote, owner, "em_conversa").json()["agenda"]["state"] == "pending"
    other.stop()
    assert len(agenda.calls) == 6 and other.calls == []


def test_event_data_is_checked_before_closing(client, quote, owner, agenda):
    assert change(client, quote, owner).status_code == 422  # sem horários não fecha
    wrong = (
        {"starts": None},
        {"ends": "18:00"},
        {"arrives": "05:00"},
        {"arrives": "19:00"},
        {"staff_needed": 0},
        {"guests": 0},
        {"address": ""},
        {"phone": "123"},
        {"date": "1999-01-01"},
        {"pay_cents": 1},
    )
    for fields in wrong:
        assert change(client, quote, owner, event=EVENT | fields).status_code == 422, fields
    assert change(client, quote, owner, "em_conversa", event=EVENT).status_code == 422
    assert client.get(f"/quotes/{quote['id']}", headers=owner).json()["status"] == "novo"
    assert agenda.calls == []
    eve = {"arrives": "22:00", "starts": "00:30", "ends": "05:00"}  # chega na véspera
    assert close(client, quote, owner, **eve)["agenda"]["state"] == "sent"


def test_team_link(client, owner):
    assert client.get("/site").json()["team_url"] == "https://agenda.exemplo.com"
    saved = client.patch("/admin/site", json={"tagline": "Oi"}, headers=owner)
    assert saved.json()["team_url"] == "https://agenda.exemplo.com"


def test_configuration(monkeypatch):
    monkeypatch.setenv("AGENDA_URL", "https://agenda.exemplo.com/")
    monkeypatch.setenv("INTEGRATION_TOKEN", TOKEN)
    settings = Settings.from_env()
    assert settings.agenda_enabled and settings.agenda_public_url == "https://agenda.exemplo.com"
    assert TOKEN not in repr(settings)
    monkeypatch.setenv("INTEGRATION_TOKEN", "curta")
    with pytest.raises(RuntimeError, match="INTEGRATION_TOKEN"):
        Settings.from_env()
    assert check_url("X", "http://127.0.0.1:8000", secret=True)
    for wrong in (
        "http://agenda.com",
        "ftp://a.com",
        "agenda.com",
        "https://u:p@a.com",
        "https://a.com?x",
    ):
        with pytest.raises(RuntimeError):
            check_url("X", wrong, secret=True)


def test_existing_database_gains_the_columns(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'antigo.db'}")
    Base.metadata.create_all(engine)
    names = {"agenda_ref", "agenda_data", "agenda_state", "agenda_note"}
    names |= {"agenda_version", "agenda_refused"}
    with engine.begin() as connection:
        for name in names:
            connection.execute(text(f"ALTER TABLE quotes DROP COLUMN {name}"))
    for _ in range(2):
        add_missing_columns(engine)
    assert names <= {column["name"] for column in inspect(engine).get_columns("quotes")}


def test_double_click_sends_one_reference(client, quote, owner, agenda, monkeypatch):
    def slow(_size):  # os outros cliques chegam enquanto o primeiro ainda sorteia o código
        time.sleep(0.2)
        return next(codes)

    codes = (f"pedido-{n:04}" for n in range(100))
    monkeypatch.setattr("app.agenda.secrets.token_hex", slow)
    with ThreadPoolExecutor(8) as pool:
        answers = list(
            pool.map(lambda _: change(client, quote, owner, event=EVENT).status_code, range(8))
        )
    assert set(answers) == {200}
    assert len({path for _, path, _, _ in agenda.calls}) == 1


def test_not_even_http_in_the_answer(client, quote, owner):
    """Outro programa na porta da Agenda: o pedido fecha e o envio fica pendente."""
    with socket.create_server(("127.0.0.1", 0)) as server:

        def answer():
            connection, _ = server.accept()
            with connection:
                connection.recv(65536)
                connection.sendall(b"SSH-2.0-qualquer\r\n")

        threading.Thread(target=answer, daemon=True).start()
        url = f"http://127.0.0.1:{server.getsockname()[1]}"
        client.app.state.settings = replace(client.app.state.settings, agenda_url=url)
        assert close(client, quote, owner)["agenda"]["state"] == "pending"


def test_long_warning_fits_in_the_database(client, quote, owner, agenda):
    agenda.answer = (200, {"status": "updated", "warning": "x" * 900})
    result = close(client, quote, owner)["agenda"]
    assert (result["state"], len(result["note"])) == ("sent", 300)


def test_deleting_the_account_keeps_what_the_agenda_still_needs(
    client, api, quote, ana, owner, agenda
):
    """Evento lançado continua cancelável; cancelamento que não chegou continua reenviável."""
    waiting = api.quote(ana)
    close(client, quote, owner)
    close(client, waiting, owner)
    agenda.answer = (503, {})
    change(client, waiting, owner, "em_conversa")
    gone = client.post("/auth/me/delete", json={"password": PASSWORD}, headers=ana)
    assert gone.status_code == 204
    agenda.answer = (200, {"status": "cancelled"})
    assert retry(client, waiting, owner).json()["agenda"]["state"] == "sent"
    saved = client.get(f"/quotes/{quote['id']}", headers=owner).json()
    assert (saved["agenda"]["state"], saved["agenda"]["event"]) == ("sent", None)
    assert saved["location"] == ""  # o formulário vem vazio e não troca o endereço real na Agenda
    again = close(client, quote, owner, guests=90)
    assert again["agenda"]["state"] == "sent"
    sent = agenda.calls[-1][3]
    assert (sent["client_name"], sent["client_email"]) == ("Conta excluída", None)
    change(client, quote, owner, "nao_fechado")
    assert agenda.calls[-1][1].endswith("/cancel")


def test_deleting_the_account_with_a_closing_that_never_arrived(client, quote, ana, owner, agenda):
    agenda.answer = (503, {})
    close(client, quote, owner)
    client.post("/auth/me/delete", json={"password": PASSWORD}, headers=ana)
    assert retry(client, quote, owner).status_code == 409  # sem os dados, nada a reenviar
    agenda.answer = (200, {"status": "created"})
    assert close(client, quote, owner)["agenda"]["state"] == "sent"


# ---------- Reenvio automático ----------


def retry_all(client):
    state = client.app.state
    retry_pending(state.session_factory, state.settings)


def state_of(client, quote, owner):
    return client.get(f"/quotes/{quote['id']}", headers=owner).json()["agenda"]["state"]


def versions(agenda):
    return [int(headers["X-Agenda-Version"]) for _, _, headers, _ in agenda.calls]


def test_each_change_has_a_higher_version(client, quote, owner, agenda, monkeypatch):
    monkeypatch.setattr("app.agenda.time.time", lambda: 1_000.0)  # relógio parado
    close(client, quote, owner)
    close(client, quote, owner, guests=90)
    change(client, quote, owner, "em_conversa")
    retry(client, quote, owner)  # repetir sem mudança mantém a versão
    assert versions(agenda) == [1000, 1001, 1002, 1002]


def test_pending_goes_by_itself(client, quote, owner, agenda):
    agenda.answer = (503, {})
    close(client, quote, owner)
    agenda.answer = (200, {"status": "created"})
    retry_all(client)
    assert state_of(client, quote, owner) == "sent"
    assert versions(agenda)[0] == versions(agenda)[1]
    retry_all(client)
    assert len(agenda.calls) == 2


@pytest.mark.parametrize("code", [409, 422])
def test_a_refusal_is_not_repeated_until_something_changes(client, quote, owner, agenda, code):
    agenda.answer = (code, {"detail": "Não.", "code": "paid", "errors": []})
    close(client, quote, owner)
    retry_all(client)
    assert len(agenda.calls) == 1
    retry(client, quote, owner)  # o botão do painel continua valendo
    assert len(agenda.calls) == 2
    agenda.answer = (503, {})
    close(client, quote, owner, guests=90)
    retry_all(client)
    assert len(agenda.calls) == 4


@pytest.mark.parametrize(("code", "calls"), [(401, 1), (404, 1), (429, 1), (500, 2), (503, 2)])
def test_when_the_round_stops(client, api, quote, ana, owner, agenda, code, calls):
    agenda.answer = (503, {})
    close(client, quote, owner)
    close(client, api.quote(ana), owner)
    agenda.calls.clear()
    agenda.answer = (code, {})
    retry_all(client)
    assert len(agenda.calls) == calls


def test_round_skips_what_has_nothing_to_send(client, quote, ana, owner, agenda):
    agenda.answer = (503, {})
    close(client, quote, owner)
    client.post("/auth/me/delete", json={"password": PASSWORD}, headers=ana)
    agenda.calls.clear()
    retry_all(client)
    assert agenda.calls == []


def test_answer_for_an_old_version_is_not_recorded(client, quote, owner, agenda, monkeypatch):
    def changed_meanwhile(*_args):
        with client.app.state.session_factory.begin() as db:
            db.execute(text("UPDATE quotes SET agenda_version = agenda_version + 1"))
        return {"status": "created"}

    monkeypatch.setattr("app.agenda._call", changed_meanwhile)
    assert close(client, quote, owner)["agenda"]["state"] == "pending"


def test_pending_from_before_the_version_gets_one(client, quote, owner, agenda):
    agenda.answer = (503, {})
    close(client, quote, owner)
    with client.app.state.session_factory.begin() as db:
        db.execute(text("UPDATE quotes SET agenda_version = 0"))
    retry_all(client)
    assert versions(agenda)[-1] > 0
