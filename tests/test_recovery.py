"""Esqueci a senha por e-mail, contra um servidor SMTP de verdade (local), e a ordem da gravação."""

import re
import socketserver
import threading
from dataclasses import replace
from datetime import timedelta
from email import message_from_bytes, policy

import pytest
from sqlalchemy import func, select, update

from app import recovery
from app.config import Settings
from app.models import PasswordReset, User, as_utc, utcnow
from tests.conftest import OWNER_EMAIL, PASSWORD

NEW = "senha-nova-456"


class FakeSmtp(socketserver.ThreadingTCPServer):
    """Fala o mínimo de SMTP e guarda (destinatário, mensagem)."""

    allow_reuse_address = daemon_threads = True

    def __init__(self):
        self.inbox = []
        super().__init__(("127.0.0.1", 0), Session)
        threading.Thread(target=self.serve_forever, daemon=True).start()


class Session(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 teste\r\n")
        to = ""
        for line in self.rfile:
            command = line.strip().upper()
            if command.startswith(b"RCPT TO:"):
                to = line.decode().split(":", 1)[1].split(">")[0].strip(" <")
            if command == b"DATA":
                self.wfile.write(b"354 pode mandar\r\n")
                lines = iter(self.rfile.readline, b".\r\n")
                raw = b"".join(li[1:] if li.startswith(b"..") else li for li in lines)
                self.server.inbox.append((to, message_from_bytes(raw, policy=policy.default)))
            self.wfile.write(b"221 tchau\r\n" if command == b"QUIT" else b"250 ok\r\n")


@pytest.fixture
def smtp():
    with FakeSmtp() as server:
        yield server
        server.shutdown()


@pytest.fixture
def settings(settings, smtp):
    return replace(
        settings,
        smtp_host="127.0.0.1",
        smtp_port=smtp.server_address[1],
        smtp_from="contato@buffet.com",
        public_url="https://site.exemplo.com",
    )


def wait_queue():
    recovery.worker.submit(lambda: None).result()


def forgot(client, email="ana@exemplo.com", **headers):
    response = client.post("/auth/forgot", json={"email": email}, headers=headers)
    wait_queue()
    return response


def reset(client, code, password=NEW):
    return client.post("/auth/reset", json={"token": code, "new_password": password})


def code_in(smtp) -> str:
    text = smtp.inbox[-1][1].get_content()
    return re.search(r"https://site\.exemplo\.com/#/nova-senha\?codigo=(\S+)", text)[1]


def test_the_link_changes_the_password_once_and_ends_every_session(client, api, ana, smtp):
    assert client.get("/site").json()["reset_by_email"] is True
    sent = forgot(client, " Ana@Exemplo.com ", host="ladrao.com")  # o Host não entra no link
    assert sent.status_code == 202
    ((to, message),) = smtp.inbox
    assert to == "ana@exemplo.com" and "contato@buffet.com" in message["From"]
    code = code_in(smtp)
    with client.app.state.session_factory() as db:
        assert db.scalar(select(PasswordReset.token_hash)) not in ("", code)

    assert reset(client, code, "curta").status_code == 422  # não gasta o link
    assert reset(client, code).status_code == 204
    assert reset(client, code).status_code == 400
    assert client.get("/auth/me", headers=ana).status_code == 401
    assert api.login("ana@exemplo.com").status_code == 401
    assert api.login("ana@exemplo.com", NEW).status_code == 200


def test_the_answer_never_tells_if_the_account_exists(client, ana, smtp):
    known, unknown = forgot(client), forgot(client, "ninguem@exemplo.com")
    assert (known.status_code, known.content) == (unknown.status_code, unknown.content)
    assert [to for to, _ in smtp.inbox] == ["ana@exemplo.com"]
    # A resposta também não espera pelo envio: com a fila parada, ela sai do mesmo jeito.
    gate = threading.Event()
    recovery.worker.submit(gate.wait, 10)
    assert client.post("/auth/forgot", json={"email": "ana@exemplo.com"}).status_code == 202
    assert len(smtp.inbox) == 1
    gate.set()
    wait_queue()
    assert len(smtp.inbox) == 2


def test_the_link_expires(client, ana, smtp):
    forgot(client)
    with client.app.state.session_factory.begin() as db:
        db.execute(update(PasswordReset).values(expires_at=utcnow() - timedelta(seconds=1)))
    assert reset(client, code_in(smtp)).status_code == 400
    forgot(client)
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count(PasswordReset.id))) == 1  # o vencido foi apagado
        left = as_utc(db.scalar(select(PasswordReset.expires_at))) - utcnow()
    assert timedelta(minutes=29) < left <= timedelta(minutes=30)


def test_any_password_change_cancels_the_links(client, api, ana, owner, smtp):
    forgot(client)
    first = code_in(smtp)
    forgot(client)
    changed = {"current_password": PASSWORD, "new_password": NEW}
    fresh = client.post("/auth/me/password", json=changed, headers=ana).json()["access_token"]
    assert reset(client, first).status_code == reset(client, code_in(smtp)).status_code == 400
    forgot(client)
    ana_id = client.get("/auth/me", headers={"Authorization": f"Bearer {fresh}"}).json()["id"]
    assert client.post(f"/admin/clients/{ana_id}/password", headers=owner).status_code == 200
    assert reset(client, code_in(smtp)).status_code == 400


def test_requests_are_limited_by_email_and_by_address(client, ana, smtp):
    codes = [
        forgot(client, **{"cf-connecting-ip": f"200.1.1.{n}"}).status_code for n in range(1, 5)
    ]
    assert codes == [202, 202, 202, 429] and len(smtp.inbox) == 3
    codes = [
        forgot(client, f"p{n}@exemplo.com", **{"cf-connecting-ip": "200.2.2.2"}).status_code
        for n in range(11)
    ]
    assert codes == [202] * 10 + [429]


def test_who_was_locked_out_can_enter_after_the_reset(client, api, ana, smtp):
    for _ in range(5):
        api.login("ana@exemplo.com", "errada-123")
    assert api.login("ana@exemplo.com").status_code == 429
    forgot(client)
    reset(client, code_in(smtp))
    assert api.login("ana@exemplo.com", NEW).status_code == 200


def test_the_owner_can_recover_too(client, api, owner, smtp):
    forgot(client, OWNER_EMAIL)
    assert reset(client, code_in(smtp)).status_code == 204
    assert client.get("/auth/me", headers=api.token_headers(OWNER_EMAIL, NEW)).json()["role"] == (
        "owner"
    )


def test_nothing_goes_out_without_encryption(client, ana, smtp, monkeypatch, caplog):
    monkeypatch.setattr(recovery, "LOCAL_HOSTS", set())  # como se fosse um servidor da internet
    assert forgot(client).status_code == 202
    assert smtp.inbox == [] and "SMTPNotSupportedError" in caplog.text
    assert "ana@exemplo.com" not in caplog.text


def test_without_smtp_the_whatsapp_path_stays(client, ana):
    client.app.state.settings = replace(client.app.state.settings, smtp_host="")
    assert client.get("/site").json()["reset_by_email"] is False
    assert forgot(client).status_code == 404


def test_configuration(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.exemplo.com")
    monkeypatch.setenv("SMTP_USER", "contato@buffet.com")
    monkeypatch.setenv("SMTP_PASSWORD", "segredo do e-mail")
    for wrong in ("", "http://site.com", "site.com"):
        monkeypatch.setenv("PUBLIC_URL", wrong)
        with pytest.raises(RuntimeError, match="PUBLIC_URL"):
            Settings.from_env()
    monkeypatch.setenv("PUBLIC_URL", "https://site.com/")
    settings = Settings.from_env()
    assert settings.reset_by_email and settings.smtp_from == "contato@buffet.com"
    assert settings.public_url == "https://site.com" and "segredo" not in repr(settings)


def test_the_answer_only_leaves_after_the_data_is_saved(client, api):
    saved = []

    async def spy(scope, receive, send):
        async def watch(message):
            if message["type"] == "http.response.start":
                with client.app.state.session_factory() as db:  # outra conexão: só vê o gravado
                    saved.append(db.scalar(select(User.id).where(User.email == "ana@exemplo.com")))
            await send(message)

        await client.app(scope, receive, watch)

    original, client._transport.app = client._transport.app, spy
    try:
        body = api.register().json()
    finally:
        client._transport.app = original
    assert saved == [body["id"]]
