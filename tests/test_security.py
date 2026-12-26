"""Falhas achadas na auditoria: cada teste repete o ataque que passava antes da correção."""

import asyncio
import struct
import threading
from base64 import urlsafe_b64encode
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from app import images, services, webpush
from app.images import InvalidImage, process_upload
from app.notifications import TEST_MESSAGE, deliver
from app.routers.push import MAX_DEVICES, _last_test
from app.routers.quotes import PHOTOS_LIMIT, QUOTES_LIMIT
from tests.conftest import PASSWORD, png_bytes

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


def test_registrations_are_limited(client, settings):
    person = {"name": "Ana Souza", "phone": "(11) 98765-4321", "city": "Itu", "password": PASSWORD}
    codes = [
        client.post("/auth/register", json=person | {"email": f"p{n}@email.com"}).status_code
        for n in range(settings.ip_max_attempts + 1)
    ]
    assert codes[-2:] == [201, 429]


# ---------- Envios ----------


def test_client_floods_are_limited(client, api, ana):
    quote = api.quote(ana)
    url = f"/quotes/{quote['id']}/photos"
    codes = [
        client.post(url, files={"file": png_bytes((4, 4))}, headers=ana).status_code
        for _ in range(PHOTOS_LIMIT + 1)
    ]
    assert codes[-2:] == [201, 429]
    for _ in range(QUOTES_LIMIT - 1):
        api.quote(ana)
    body = {"event_type": "Casamento", "event_date": "2030-05-01", "guests": 9, "location": "Itu"}
    assert client.post("/quotes", json=body, headers=ana).status_code == 429


def test_huge_body_is_refused_before_reading(client):
    big = client.post("/auth/token", content=b"x" * (4 * 1024 * 1024))
    assert big.status_code == 413
    assert client.post("/auth/token", content=iter([b"x"])).status_code == 411
    photo = {"file": b"x" * (2 * 1024 * 1024)}
    assert client.post("/admin/images", files=photo).status_code == 413  # nem precisa entrar


def test_broken_or_huge_photo_is_refused(client, owner):
    exif = b"Exif\0\0II*\0" + struct.pack("<IH", 8, 2)
    exif += struct.pack("<HHI4s", 0x0100, 2, 1, b"A") + struct.pack("<HHI4s", 0x0112, 3, 1, b"\x06")
    raw = png_bytes(fmt="JPEG", exif=exif + bytes(4))
    sent = client.post("/admin/images", files={"file": raw}, headers=owner)
    assert sent.status_code == 422
    with pytest.raises(InvalidImage):
        process_upload(png_bytes((5_000, 5_000), 0, "L"))
    big_jpeg = process_upload(png_bytes((5_000, 5_000), 0, "L", "JPEG"))
    assert big_jpeg.width == images.MAX_SIDE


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


def test_devices_per_person_are_capped(client, ana):
    for n in range(MAX_DEVICES + 3):
        assert add_device(client, ana, f"https://fcm.googleapis.com/x/{n}") == 201
    _last_test.clear()
    client.app.state.push_sender = lambda *_args: 201
    assert client.post("/push/test", headers=ana).json()["devices"] == MAX_DEVICES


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


def test_private_answers_and_pages_are_protected(client, ana):
    assert client.get("/quotes", headers=ana).headers["cache-control"] == "no-store"
    assert "cache-control" not in client.get("/site").headers
    assert "unsafe-inline" not in _scripts(client.get("/"))
    assert "unsafe-inline" in _scripts(client.get("/_seguranca"))  # o script está no HTML
    secure = client.get("/health", headers={"x-forwarded-proto": "https"})
    assert "max-age" in secure.headers["strict-transport-security"]


def _scripts(response) -> str:
    policy = response.headers["content-security-policy"]
    return next(part for part in policy.split(";") if "script-src" in part)
