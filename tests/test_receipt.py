"""Cupom fiscal por foto: extração dos itens, sugestão de insumo e gravação em lote."""

import io
import shutil

import pytest
from PIL import Image, ImageDraw

from app import receipt
from tests.conftest import png_bytes
from tests.test_gestao import G, gestao  # noqa: F401

CUPOM = """SUPERMERCADO BOM PRECO LTDA
CNPJ: 12.345.678/0001-90
NFC-e No 004512 Serie 1 15/12/2026 10:42
001 7891000100103 PICANHA BOVINA KG
1,250 KG x 87,52 109,40
002 7894900011517 COCA COLA 2L
6 UN x 11,33 67,98
003 SAL REFINADO 1KG 4,50
GUARANA ANTARCTICA 2L 3 UN x 9,27 27,€
SUBTOTAL R$ 208,38
VALOR TOTAL R$ 208,38
DINHEIRO 300,00
TROCO 91,62"""


def test_parse_reads_items_date_and_total():
    r = receipt.parse(CUPOM)
    assert r["supplier"] == "Supermercado Bom Preco Ltda"
    assert (r["date"], r["invoice"], r["total"]) == ("2026-12-15", "004512", 208.38)
    by_name = {i["name"]: i for i in r["items"]}
    picanha = by_name["Picanha Bovina Kg"]
    assert (picanha["qty"], picanha["unit"], picanha["unit_price"], picanha["total"]) == (
        1.25,
        "kg",
        87.52,
        109.4,
    )
    assert not picanha["warn"]
    assert by_name["Sal Refinado"]["total"] == 4.5
    assert by_name["Guarana Antarctica 2L"]["warn"]  # total ilegível: sinaliza para conferir
    assert not any("TROCO" in n.upper() or "DINHEIRO" in n.upper() for n in by_name)


def test_numbers_and_matching():
    assert receipt.number("1.234,56") == 1234.56 and receipt.number("87,5") == 87.5

    class Row:
        def __init__(self, id, name):
            self.id, self.name = id, name

    items = [{"name": "Picanha Bovina Kg"}, {"name": "Xpto Zzz"}]
    receipt.match_items(items, [Row(1, "Picanha bovina"), Row(2, "Sal refinado")])
    assert items[0]["item_id"] == 1 and items[1]["item_id"] is None


def save(client, owner, **extra):
    body = {"entry_date": "2030-01-05", "supplier": "Bom Preço", "invoice": "4512", **extra}
    return client.post(f"{G}/cupom/gravar", json=body, headers=owner)


def test_save_creates_purchases_and_new_items(client, owner, gestao):  # noqa: F811
    picanha = gestao.item("Picanha bovina")
    before = next(i for i in gestao.get("/insumos") if i["id"] == picanha["id"])["balance"]
    r = save(
        client,
        owner,
        items=[
            {"item_id": picanha["id"], "quantity": 2, "unit_cost": 90},
            {
                "new_name": "Cebola",
                "new_category": "Hortifruti",
                "new_unit": "kg",
                "quantity": 3,
                "unit_cost": 5,
            },
        ],
    )
    assert r.status_code == 201, r.json()
    assert r.json() == {"compras": 2, "insumos_novos": 1, "total": 195.0}
    items = {i["name"]: i for i in gestao.get("/insumos")}
    assert items["Picanha bovina"]["balance"] == before + 2
    assert items["Cebola"]["balance"] == 3
    assert {c["supplier"] for c in gestao.get("/compras")} == {"Bom Preço"}


def test_save_is_all_or_nothing_and_validated(client, owner, gestao):  # noqa: F811
    picanha = gestao.item("Picanha bovina")
    bad = save(
        client,
        owner,
        items=[
            {"item_id": picanha["id"], "quantity": 1, "unit_cost": 1},
            {"item_id": 99999, "quantity": 1, "unit_cost": 1},
        ],
    )
    assert bad.status_code == 404
    assert gestao.get("/compras") == []
    assert (
        save(client, owner, items=[{"quantity": 1, "unit_cost": 1}]).status_code == 422
    )  # sem insumo
    assert save(client, owner, items=[]).status_code == 422


def test_only_the_owner_uses_receipts(client, ana):
    assert client.post(f"{G}/cupom/gravar", json={}).status_code == 401
    assert (
        client.post(f"{G}/cupom/ler", headers=ana, files={"photo": ("a.png", b"x")}).status_code
        == 403
    )


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract não instalado")
def test_reading_a_photo_end_to_end(client, owner, gestao):  # noqa: F811
    gestao.item("Picanha bovina")
    im = Image.new("RGB", (900, 420), "white")
    draw = ImageDraw.Draw(im)
    from PIL import ImageFont

    font = ImageFont.load_default(size=28)
    for n, line in enumerate(
        [
            "MERCADO BOM PRECO",
            "15/12/2026",
            "001 PICANHA BOVINA KG",
            "1,250 KG x 87,52 109,40",
            "VALOR TOTAL R$ 109,40",
        ]
    ):
        draw.text((30, 30 + n * 60), line, font=font, fill="black")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    r = client.post(
        f"{G}/cupom/ler", headers=owner, files={"photo": ("c.png", buf.getvalue(), "image/png")}
    )
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["date"] == "2026-12-15" and got["total"] == 109.4
    assert (
        got["items"] and got["items"][0]["item_id"]
    )  # os dígitos podem sair errados: por isso a conferência


def test_only_photo_formats_are_opened():
    """Foto de celular (JPEG, também o duplo), captura de tela (PNG) e imagem do WhatsApp (WebP)."""
    for fmt in ("JPEG", "MPO", "PNG", "WEBP"):
        assert receipt.prepare(png_bytes(fmt=fmt)).startswith(b"\x89PNG")
    for fmt in ("GIF", "BMP", "TIFF", "PPM", "ICO"):
        with pytest.raises(OSError):
            receipt.prepare(png_bytes(fmt=fmt))


def test_not_an_image_is_rejected(client, owner):
    r = client.post(f"{G}/cupom/ler", headers=owner, files={"photo": ("a.txt", b"nao sou foto")})
    assert r.status_code in (422, 503)


def test_huge_dimensions_are_refused_not_a_server_error(client, owner):
    import struct
    import zlib

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    png = b"\x89PNG\r\n\x1a\n" + chunk(
        b"IHDR", struct.pack(">IIBBBBB", 30000, 30000, 8, 0, 0, 0, 0)
    )
    png += chunk(b"IDAT", zlib.compress(b"\x00" * 30001)) + chunk(b"IEND", b"")
    r = client.post(f"{G}/cupom/ler", headers=owner, files={"photo": ("c.png", png, "image/png")})
    assert r.status_code in (422, 503), r.text  # 503 se o Tesseract não estiver instalado
    if r.status_code == 422:
        assert "grande demais" in r.json()["detail"]
