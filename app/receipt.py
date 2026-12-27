"""Leitura de cupom fiscal por foto: OCR (Tesseract, no próprio servidor) e extração dos itens.

A foto não é guardada. O OCR erra com fotos tortas ou escuras, por isso o resultado é só uma
sugestão que a pessoa confere e corrige antes de gravar qualquer coisa.
"""

import contextlib
import difflib
import io
import re
import shutil
import subprocess
import threading
import unicodedata
from datetime import date

from PIL import Image, ImageFilter, ImageOps

from app.images import ALLOWED_FORMATS

MAX_PIXELS = 40_000_000
_slots = threading.BoundedSemaphore(2)  # o OCR é pesado: no máximo dois ao mesmo tempo

UNITS = {
    "KG": "kg", "G": "g", "GR": "g", "L": "L", "LT": "L", "LTS": "L", "ML": "ml", "CX": "cx",
    "PCT": "pct", "DZ": "dz", "FD": "fd", "UN": "un", "UND": "un", "UNID": "un", "PC": "un",
    "PÇ": "un", "SC": "sc", "BD": "bd", "PT": "un",
}  # fmt: skip
NUM = r"\d+(?:[.,]\d+)?"
QTY_LINE = re.compile(
    rf"(?P<qty>{NUM})\s*(?P<un>{'|'.join(sorted(UNITS, key=len, reverse=True))})\b\.?"
    rf"\s*[xX*×]?\s*(?P<pu>{NUM})(?:\s+(?P<tot>{NUM}))?\S{{0,4}}\s*$",
    re.I,
)
MONEY_END = re.compile(r"(\d{1,3}(?:\.\d{3})*,\d{2}|\d+[.,]\d{2})\s*$")
SKIP = re.compile(
    r"\b(TOTAL|SUBTOTAL|DINHEIRO|TROCO|CART[AÃ]O|CR[EÉ]DITO|D[EÉ]BITO|PIX|CNPJ|CPF|CHAVE|TRIBUT|"
    r"ICMS|DESCONTO|ACR[EÉ]SCIMO|FORMA|PAGAMENTO|CONSUMIDOR|PROTOCOLO|S[EÉ]RIE|EMISS[AÃ]O|"
    r"ENDERE[CÇ]O|FONE|TEL|QTD|ITEM|C[OÓ]DIGO|DESCRI[CÇ][AÃ]O|VL|UNIT|DOCUMENTO|AUXILIAR|"
    r"NFC-?E|DANFE|EXTRATO|CAIXA|OPERADOR|VENDEDOR|OBRIGADO|VOLTE)\b",
    re.I,
)  # fmt: skip


class ReceiptUnavailable(Exception):
    """O leitor de texto (Tesseract) não está instalado neste servidor."""


def norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def number(text: str) -> float:
    """'1.234,56' e '87,5' viram float; o ponto sozinho conta como decimal ('1.250')."""
    text = text.strip()
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    return float(text)


def prepare(data: bytes) -> bytes:
    """Imagem em tons de cinza, de bom tamanho e com contraste, para o OCR ler melhor."""
    too_big = ValueError("A foto é grande demais. Tire de novo com menos resolução.")
    try:
        with Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS) as im:
            if im.width * im.height > MAX_PIXELS:
                raise too_big
            im = ImageOps.exif_transpose(im).convert("L")
    except Image.DecompressionBombError:
        raise too_big from None
    if im.width < 1400 or im.width > 2400:
        im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
    im = ImageOps.autocontrast(im, cutoff=2).filter(ImageFilter.UnsharpMask(2, 120, 3))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def ocr(data: bytes, psm: int = 6) -> str:
    if shutil.which("tesseract") is None:
        raise ReceiptUnavailable
    with _slots:
        run = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "por", "--psm", str(psm)],
            input=prepare(data),
            capture_output=True,
            timeout=60,
            check=False,
        )
    return run.stdout.decode("utf-8", "replace")


def _unit(raw: str) -> str:
    return UNITS.get(raw.upper(), "un")


def _description(text: str) -> str:
    """Tira o número do item e o código de barras do começo da linha."""
    text = re.sub(r"^\s*\d{1,3}\s+", "", text)
    text = re.sub(r"^\d{4,14}\s+", "", text)
    return re.sub(r"\s+", " ", text).strip(" -.:|")


def parse(text: str) -> dict:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    items: list[dict] = []
    pending = ""
    for line in lines:
        match = QTY_LINE.search(line)
        if match:
            desc = _description(line[: match.start()]) or pending
            qty, price = number(match["qty"]), number(match["pu"])
            total = number(match["tot"]) if match["tot"] else round(qty * price, 2)
            if len(re.findall(r"[A-Za-zÀ-ú]", desc)) >= 3:
                items.append(
                    {"name": desc.title(), "qty": qty, "unit": _unit(match["un"]),
                     "unit_price": price, "total": total}
                )  # fmt: skip
            pending = ""
            continue
        if SKIP.search(line):
            continue
        letters = len(re.findall(r"[A-Za-zÀ-ú]", line))
        money = MONEY_END.search(line)
        numbered = re.match(r"^\s*\d{1,3}\s+\S", line)
        if numbered and letters >= 3 and money:
            price = number(money[1])
            desc = _description(line[: money.start()])
            if len(re.findall(r"[A-Za-zÀ-ú]", desc)) >= 3:
                items.append(
                    {
                        "name": desc.title(),
                        "qty": 1.0,
                        "unit": "un",
                        "unit_price": price,
                        "total": price,
                    }
                )
            pending = ""
        elif numbered and letters >= 3:
            pending = _description(line)  # item em duas linhas: a quantidade vem na linha seguinte
    for it in items:
        it["warn"] = abs(it["qty"] * it["unit_price"] - it["total"]) > max(0.05, it["total"] * 0.02)

    found_date = re.search(r"\b(\d{2})/(\d{2})/(\d{4})\b", text)
    day = None
    if found_date:
        with contextlib.suppress(ValueError):
            day = date(int(found_date[3]), int(found_date[2]), int(found_date[1])).isoformat()
    supplier = next(
        (
            ln
            for ln in lines[:8]
            if len(re.findall(r"[A-Za-zÀ-ú]", ln)) >= 5 and not SKIP.search(ln)
        ),
        "",
    )
    total = None
    for ln in lines:
        if re.search(r"\b(VALOR\s+)?TOTAL\b", ln, re.I) and not re.search(
            r"SUB|QTD|ITENS", ln, re.I
        ):
            found = MONEY_END.search(ln)
            if found:
                total = number(found[1])
    invoice = re.search(r"(?:NFC-?E|NF-?E|NOTA|EXTRATO|CUPOM)[^\d]{0,20}(\d{3,9})\b", text, re.I)
    return {
        "supplier": re.sub(r"\s+", " ", supplier).strip().title()[:120],
        "date": day,
        "invoice": invoice[1] if invoice else "",
        "total": total,
        "items": items,
    }


def match_items(items: list[dict], stock: list) -> None:
    """Sugere o insumo do estoque que mais se parece com cada linha do cupom."""
    known = [(s.id, norm(s.name)) for s in stock]
    for it in items:
        wanted = norm(it["name"])
        best, score = None, 0.0
        for item_id, name in known:
            ratio = difflib.SequenceMatcher(None, wanted, name).ratio()
            shared = set(wanted.split()) & set(name.split())
            ratio = max(ratio, 0.5 + 0.2 * len(shared)) if shared else ratio
            if ratio > score:
                best, score = item_id, ratio
        it["item_id"] = best if score >= 0.6 else None
