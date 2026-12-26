"""Falhas achadas na auditoria: cada teste repete o ataque que passava antes da correção."""

import asyncio
import struct
import threading
from base64 import urlsafe_b64encode
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from app import services, webpush
from app.images import InvalidImage, process_upload
from app.notifications import TEST_MESSAGE, deliver
from tests.conftest import png_bytes

KEYS = {
    "p256dh": webpush.Vapid.generate("mailto:a@b.co").public_b64,
    "auth": urlsafe_b64encode(b"0" * 16).decode(),
}


# ---------- Entrar e cadastrar ----------


def login(client, email, password="errada-123", **headers):
    form = {"username": email, "password": password}
    return client.post("/auth/token", data=form, headers=headers).status_code


def test_parallel_attempts_do_not_escape_the_limit(client, settings, ana):
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda _: login(client, "ana@email.com"), range(12)))
    assert codes.count(401) == settings.login_max_attempts


def test_one_address_cannot_try_every_account(client):
    codes = [
        login(client, f"alguem{n}@email.com", **{"cf-connecting-ip": f"2001:db8:1:2::{n:x}"})
        for n in range(1, 40)
    ]
    assert codes[0] == 401 and codes[-1] == 429


# ---------- Envios ----------


def test_broken_photo_is_refused(client, owner):
    exif = b"Exif\0\0II*\0" + struct.pack("<IH", 8, 2)
    exif += struct.pack("<HHI4s", 0x0100, 2, 1, b"A") + struct.pack("<HHI4s", 0x0112, 3, 1, b"\x06")
    raw = png_bytes(fmt="JPEG", exif=exif + bytes(4))
    sent = client.post("/admin/images", files={"file": raw}, headers=owner)
    assert sent.status_code == 422
    with pytest.raises(InvalidImage):  # formato fora da lista não chega a ser lido
        process_upload(png_bytes(fmt="GIF"))


def test_photo_work_does_not_freeze_the_site(monkeypatch, settings):
    seen = []
    monkeypatch.setattr(
        services, "process_upload", lambda raw: seen.append(threading.current_thread()) or 1 / 0
    )

    class Upload:
        async def read(self, _size):
            return b"x"

    with pytest.raises(ZeroDivisionError):
        asyncio.run(services.store_upload(None, Upload(), settings))
    assert seen[0] is not threading.main_thread()


# ---------- Notificações ----------


def add_device(client, headers, endpoint):
    data = {"endpoint": endpoint, "keys": KEYS}
    return client.post("/push/devices", json=data, headers=headers).status_code


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://fcm.googleapis.com:22/x",
        "https://alguem@fcm.googleapis.com/x",
        "https://127.0.0.1\t.fcm.googleapis.com/x",
    ],
)
def test_strange_push_addresses_are_refused(client, ana, endpoint):
    assert add_device(client, ana, endpoint) == 422


def test_a_broken_device_does_not_stop_the_others(client):
    def sender(device, *_args):
        if device.endpoint == "ruim":
            raise ValueError("Invalid EC key.")
        return 201

    devices = [
        SimpleNamespace(id=n, endpoint=name, p256dh="", auth="", user=None, last_sent_at=None)
        for n, name in enumerate(("ruim", "bom"))
    ]
    with client.app.state.session_factory() as db:
        assert deliver(db, devices, TEST_MESSAGE, None, sender) == 1


def test_push_never_follows_a_redirect(monkeypatch):
    paths = []

    class Redirect(BaseHTTPRequestHandler):
        def do_POST(self):
            paths.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/interno")
            self.end_headers()

        do_GET = do_POST

        def log_message(self, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Redirect)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(webpush, "is_push_service", lambda _endpoint: True)
    device = webpush.Device(f"http://127.0.0.1:{server.server_port}/push", **KEYS)
    try:
        code = webpush.send(device, {}, webpush.Vapid.generate("mailto:a@b.co"))
    finally:
        server.shutdown()
        server.server_close()
    assert (code, paths) == (302, ["/push"])


# ---------- Respostas ----------


def test_impossible_number_is_not_a_server_error(client):
    assert client.get(f"/events/{10**30}").status_code in (404, 422)
    assert client.get(f"/media/{10**30}").status_code in (404, 422)


def test_private_answers_stay_out_of_the_cache(client, ana):
    assert client.get("/quotes", headers=ana).headers["cache-control"] == "no-store"
    assert "cache-control" not in client.get("/site").headers
