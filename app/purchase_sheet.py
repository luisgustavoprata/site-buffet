"""Lista de compras em planilha .xlsx, formatada para imprimir em uma folha A4."""

from io import BytesIO
from pathlib import Path

from PIL import Image
from xlsxwriter import Workbook

from app.assistant import DISCLAIMER

LOGO = Path(__file__).parent / "static" / "marca-clara.png"
WINE, COPPER, SAND, INK, MUTED = "#7A1D14", "#B4703E", "#F7EFE8", "#2A1614", "#7A6A64"
COLUMNS = [  # título, largura
    ("", 4), ("Código", 9), ("Insumo", 31), ("Unid.", 7), ("Precisa", 10),
    ("Em estoque", 11), ("Comprar", 10), ("Custo unit.", 12), ("Valor", 13),
]  # fmt: skip


def build(data: dict, business: str, today_label: str) -> bytes:
    """`data` é o dicionário de `assistant.plan`."""
    out = BytesIO()
    wb = Workbook(out, {"in_memory": True})
    ws = wb.add_worksheet("Lista de compras")

    def fmt(*bases, **kw):
        style = {"font_name": "Calibri", "font_color": INK, "valign": "vcenter"}
        for part in (*bases, kw):
            style.update(part)
        return wb.add_format(style)

    brl = "R$ #,##0.00;[Red]-R$ #,##0.00"

    for col, (_, width) in enumerate(COLUMNS):
        ws.set_column(col, col, width)
    ws.hide_gridlines(2)

    # Cabeçalho: logo à esquerda, título à direita e filete cobre.
    ws.set_row(0, 58)
    with Image.open(LOGO) as im:
        scale = 52 / im.height
    ws.insert_image(
        "A1",
        str(LOGO),
        {"x_scale": scale, "y_scale": scale, "x_offset": 4, "y_offset": 3, "object_position": 1},
    )
    ws.merge_range(
        "F1:I1",
        "LISTA DE COMPRAS",
        fmt(
            font_name="Georgia",
            font_size=20,
            bold=True,
            font_color=WINE,
            align="right",
            bottom=2,
            bottom_color=COPPER,
        ),
    )
    for col in range(0, 5):
        ws.write_blank(0, col, None, fmt(bottom=2, bottom_color=COPPER))
    ref = data["reference"]
    ws.set_row(1, 22)
    info = (
        f"Evento para {data['guests']} convidados  ·  base: {ref['code']} "
        f"({ref['client']}, {ref['guests']} convidados)  ·  emitida em {today_label}"
    )
    ws.merge_range("A2:I2", info, fmt(font_size=10, font_color=MUTED, indent=1))

    # Três indicadores.
    items = data["items"]
    to_buy = [i for i in items if i["to_buy"] > 0]
    ws.set_row(3, 16)
    ws.set_row(4, 30)
    cards = [
        ("A1:C1", "Convidados", data["guests"], "0"),
        ("D1:G1", "Itens a comprar", len(to_buy), "0"),
        ("H1:I1", "Total estimado", data["to_buy_total"], brl),
    ]
    for cells, label, value, numfmt in cards:
        first, last = cells.split(":")
        c0, c1 = ord(first[0]) - 65, ord(last[0]) - 65
        ws.merge_range(
            3,
            c0,
            3,
            c1,
            label.upper(),
            fmt(
                font_size=8,
                bold=True,
                font_color=MUTED,
                bg_color=SAND,
                align="left",
                indent=1,
                top=1,
                top_color=COPPER,
            ),
        )
        ws.merge_range(
            4,
            c0,
            4,
            c1,
            value,
            fmt(
                font_name="Georgia",
                font_size=18,
                bold=True,
                font_color=WINE,
                bg_color=SAND,
                align="left",
                indent=1,
                num_format=numfmt,
            ),
        )

    # Tabela.
    head_row = 6
    ws.set_row(head_row, 24)
    head = fmt(
        bold=True,
        font_color="#FFFFFF",
        bg_color=WINE,
        font_size=10,
        align="center",
        border=1,
        border_color=WINE,
        text_wrap=True,
    )
    for col, (title, _) in enumerate(COLUMNS):
        ws.write(head_row, col, title or "OK", head)
    first = head_row + 1
    for n, it in enumerate(items):
        r = first + n
        ws.set_row(r, 21)
        band = SAND if n % 2 else "#FFFFFF"
        dim = it["to_buy"] <= 0
        base = {
            "bg_color": band,
            "bottom": 1,
            "bottom_color": "#E6D8CC",
            "font_size": 10,
            "font_color": MUTED if dim else INK,
        }
        ws.write(r, 0, "✓" if dim else "☐", fmt(base, align="center", font_size=13))
        ws.write(r, 1, it["code"], fmt(base, align="center"))
        ws.write(r, 2, it["name"], fmt(base, indent=1))
        ws.write(r, 3, it["unit"], fmt(base, align="center"))
        qty = "#,##0.###"
        ws.write_number(r, 4, it["needed"], fmt(base, num_format=qty, align="right"))
        ws.write_number(r, 5, max(it["balance"], 0), fmt(base, num_format=qty, align="right"))
        ws.write_number(r, 6, it["to_buy"], fmt(base, num_format=qty, align="right", bold=not dim))
        ws.write_number(r, 7, it["unit_cost"], fmt(base, num_format=brl, align="right"))
        ws.write_formula(
            r,
            8,
            f"=G{r + 1}*H{r + 1}",
            fmt(base, num_format=brl, align="right", bold=not dim),
            it["cost"],
        )
    last = first + len(items) - 1
    tot = head_row + len(items) + 1
    ws.set_row(tot, 26)
    ws.merge_range(
        tot,
        0,
        tot,
        7,
        "TOTAL ESTIMADO DA COMPRA",
        fmt(bold=True, font_color="#FFFFFF", bg_color=WINE, align="right", indent=1),
    )
    ws.write_formula(
        tot,
        8,
        f"=SUM(I{first + 1}:I{last + 1})",
        fmt(
            bold=True,
            font_color="#FFFFFF",
            bg_color=WINE,
            num_format=brl,
            align="right",
            font_size=12,
        ),
        data["to_buy_total"],
    )

    # Observações e assinatura.
    note = tot + 2
    ws.set_row(note, 44)
    ws.merge_range(
        note,
        0,
        note,
        8,
        "Quantidades proporcionais ao evento-base e já descontado o estoque atual. "
        + DISCLAIMER
        + " Itens marcados com ✓ já estão no estoque.",
        fmt(font_size=9, italic=True, font_color=MUTED, text_wrap=True, valign="top", indent=1),
    )
    sign = note + 2
    line = fmt(bottom=1, bottom_color=INK)
    lab = fmt(font_size=9, font_color=MUTED)
    ws.set_row(sign, 26)
    ws.merge_range(sign, 0, sign, 4, "", line)
    ws.merge_range(sign, 6, sign, 8, "", line)
    ws.merge_range(sign + 1, 0, sign + 1, 4, "Responsável pela compra", lab)
    ws.merge_range(sign + 1, 6, sign + 1, 8, "Data", lab)

    # Impressão: A4 retrato, uma página de largura, cabeçalho da tabela repetido.
    ws.set_paper(9)
    ws.set_portrait()
    ws.fit_to_pages(1, 0)
    ws.set_margins(left=0.4, right=0.4, top=0.5, bottom=0.65)
    ws.center_horizontally()
    ws.repeat_rows(head_row)
    ws.print_area(0, 0, sign + 1, 8)
    ws.set_footer(f"&L&8{business}&C&8Página &P de &N&R&8Emitida em &D")
    ws.set_default_row(18)
    wb.set_properties(
        {"title": f"Lista de compras para {data['guests']} convidados", "author": business}
    )
    wb.close()
    return out.getvalue()
