"""Assistente da dona do buffet (modo simples, sem serviço externo).

Entende perguntas comuns em português sobre eventos, finanças, estoque, pedidos e estimativa de
custo por número de convidados, e responde com os dados da gestão (app/finance.py).
Não usa IA generativa: reconhece o assunto por palavras-chave e o período por expressões como
"hoje", "esta semana", "outubro de 2030" ou "20/12". Frases livres demais caem na ajuda.
"""

import re
import unicodedata
from calendar import monthrange
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import finance
from app.models import Expense, FinanceEvent, Message, Quote, QuoteStatus, StockIn, StockOut

DISCLAIMER = (
    "Valor aproximado: o preço dos insumos muda com frequência. Confirme com cotações atuais "
    "antes de fechar o preço ou fazer as compras."
)
MONTHS = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
    "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}  # fmt: skip
MONTH_NAMES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]  # fmt: skip
WEEKDAYS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
STATUS = {
    "orcamento": "Orçamento",
    "confirmado": "Confirmado",
    "realizado": "Realizado",
    "cancelado": "Cancelado",
}
STOP = {
    "evento", "eventos", "festa", "festas", "casamento", "aniversario", "corporativo",
    "formatura", "batizado", "confirmado", "realizado", "orcamento", "cancelado", "convidados",
    "semana", "proximos", "quais", "quantos", "dados", "mes", "ano", "para",
}  # fmt: skip
HELP = [
    "Quais eventos temos esta semana?",
    "Eventos em dezembro",
    "Quanto faturei este mês?",
    "Qual foi o lucro do ano passado?",
    "O que está com estoque baixo?",
    "Quanto custa um evento para 150 convidados?",
    "Lista de compras para 120 convidados",
    "Tem pedido de orçamento novo?",
    "Qual o próximo evento?",
    "Quais clientes estão esperando resposta?",
    "Quanto gastei por categoria este mês?",
    "Quanto comprei por fornecedor este mês?",
    "Quais foram as perdas do mês passado?",
    "Qual foi o evento mais lucrativo do ano?",
    "Quais são os melhores clientes?",
]


def norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def brl(value: float) -> str:
    sign = "-" if value < 0 else ""
    text = f"{abs(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sign}R$ {text}"


def fdate(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def qty(value: float) -> str:
    return (
        f"{value:,.3f}".rstrip("0")
        .rstrip(".")
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


# ---------- Período ----------


def _month_range(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def _add_months(d: date, n: int) -> date:
    index = d.year * 12 + d.month - 1 + n
    return date(index // 12, index % 12 + 1, 1)


def parse_period(q: str, today: date):
    """(início, fim, rótulo, grão) ou None. `q` já sem acento e em minúsculas."""
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", q)
    if m:
        day, month = int(m[1]), int(m[2])
        year = int(m[3]) if m[3] else today.year
        year += 2000 if year < 100 else 0
        try:
            d = date(year, month, day)
            return d, d, fdate(d), "day"
        except ValueError:
            pass
    if "depois de amanha" in q:
        d = today + timedelta(days=2)
        return d, d, f"depois de amanhã ({fdate(d)})", "day"
    for word, delta, name in (("hoje", 0, "hoje"), ("amanha", 1, "amanhã"), ("ontem", -1, "ontem")):
        if re.search(rf"\b{word}\b", q):
            d = today + timedelta(days=delta)
            return d, d, f"{name} ({fdate(d)})", "day"
    monday = today - timedelta(days=today.weekday())
    if re.search(r"semana (que vem|seguinte)|proxima semana", q):
        s = monday + timedelta(days=7)
        return s, s + timedelta(days=6), "semana que vem", "week"
    if re.search(r"semana passada|ultima semana", q):
        s = monday - timedelta(days=7)
        return s, s + timedelta(days=6), "semana passada", "week"
    if re.search(r"\bsemana\b", q):
        return monday, monday + timedelta(days=6), "esta semana", "week"
    for name, number in MONTHS.items():
        m = re.search(rf"\b{name}\b(?:\s*(?:de|/)?\s*(20\d{{2}}))?", q)
        if m:
            year = int(m[1]) if m[1] else today.year
            s, e = _month_range(year, number)
            return s, e, f"{MONTH_NAMES[number - 1]} de {year}", "month"
    if re.search(r"mes (que vem|seguinte)|proximo mes", q):
        s, e = _month_range(*(lambda d: (d.year, d.month))(_add_months(today, 1)))
        return s, e, "mês que vem", "month"
    if re.search(r"mes passado|ultimo mes", q):
        s, e = _month_range(*(lambda d: (d.year, d.month))(_add_months(today, -1)))
        return s, e, "mês passado", "month"
    if re.search(r"\bmes\b", q):
        s, e = _month_range(today.year, today.month)
        return s, e, "este mês", "month"
    if re.search(r"ano passado|ultimo ano", q):
        y = today.year - 1
        return date(y, 1, 1), date(y, 12, 31), str(y), "year"
    m = re.search(r"\b(20\d{2})\b", q)
    if m:
        y = int(m[1])
        return date(y, 1, 1), date(y, 12, 31), str(y), "year"
    if re.search(r"\bano\b", q):
        return date(today.year, 1, 1), date(today.year, 12, 31), str(today.year), "year"
    m = re.search(r"\bdia (\d{1,2})\b", q)
    if m:
        try:
            d = date(today.year, today.month, int(m[1]))
            return d, d, fdate(d), "day"
        except ValueError:
            pass
    return None


def parse_guests(q: str) -> int | None:
    m = re.search(r"(\d[\d.]*)\s*(?:convidados?|pessoas?|pax|convivas)", q) or re.search(
        r"\bpara\s+(\d[\d.]*)\b", q
    )
    if not m:
        return None
    n = int(m[1].replace(".", ""))
    return n if 1 <= n <= 20000 else None


# ---------- Respostas ----------


def _reply(answer: str, columns=None, rows=None, purchase=None, note=None) -> dict:
    return {
        "answer": answer,
        "columns": columns or [],
        "rows": rows or [],
        "purchase": purchase,
        "note": note,
        "suggestions": [],
    }


def _client_filter(q: str, events: list[FinanceEvent]) -> list[FinanceEvent]:
    words = set(re.findall(r"[a-z]{4,}", q)) - STOP
    if not words:
        return events
    hit = [e for e in events if words & (set(re.findall(r"[a-z]{4,}", norm(e.client))) - STOP)]
    return hit or events


def events_answer(db: Session, q: str, today: date) -> dict:
    period = parse_period(q, today)
    query = select(FinanceEvent)
    if period:
        start, end, label, _grain = period
        query = query.where(FinanceEvent.event_date.between(start, end))
        rows = list(db.scalars(query.order_by(FinanceEvent.event_date, FinanceEvent.id)))
    else:
        label = "próximos eventos"
        rows = list(
            db.scalars(
                query.where(FinanceEvent.event_date >= today, FinanceEvent.status != "cancelado")
                .order_by(FinanceEvent.event_date, FinanceEvent.id)
                .limit(30)
            )
        )
    for key, name in (
        ("confirmad", "confirmado"),
        ("realizad", "realizado"),
        ("cancelad", "cancelado"),
    ):
        if key in q:
            rows = [e for e in rows if e.status == name]
    rows = _client_filter(q, rows) if period is None or len(rows) > 1 else rows
    if not rows:
        return _reply(f"Não encontrei eventos para {label}.")
    total_guests = sum(e.guests for e in rows)
    total_value = sum(e.guests * e.price_per_guest - e.discount for e in rows)
    table = [
        [
            f"{fdate(e.event_date)} ({WEEKDAYS[e.event_date.weekday()]})",
            e.client,
            e.event_type,
            e.guests,
            STATUS.get(e.status, e.status),
            brl(e.guests * e.price_per_guest - e.discount),
        ]
        for e in rows
    ]
    plural = "evento" if len(rows) == 1 else "eventos"
    return _reply(
        f"{len(rows)} {plural} ({label}), {total_guests} convidados no total, "
        f"valor somado de {brl(total_value)}.",
        ["Data", "Cliente", "Tipo", "Convidados", "Situação", "Valor"],
        table,
    )


def _dre_metrics(db: Session, year: int):
    values = finance.dre_values(finance.dre(db, year))

    def get(key: str, month: int | None) -> float:
        row = values.get(key)
        if row is None:
            return 0.0
        return row["months"][month - 1] if month else row["total"]

    return get


def finance_answer(db: Session, q: str, today: date) -> dict:
    period = parse_period(q, today) or (*_month_range(today.year, today.month), "este mês", "month")
    start, _end, label, grain = period
    month = start.month if grain != "year" else None
    note = None
    if grain in ("day", "week"):
        label = f"{MONTH_NAMES[start.month - 1]} de {start.year}"
        note = "Os números financeiros são fechados por mês; mostrei o mês inteiro."
    get = _dre_metrics(db, start.year)
    lines = [
        ("Receita bruta (eventos realizados)", get("gross", month)),
        ("Receita líquida", get("net", month)),
        ("CMV (insumos consumidos nos eventos)", -get("cmv", month)),
        ("Custos diretos dos eventos", -get("direct", month)),
        ("Despesas operacionais", -get("opex", month)),
        ("Lucro líquido", get("net_profit", month)),
    ]
    events = int(get("events", month))
    guests = int(get("guests", month))
    ticket = get("ticket", month)
    purchases = get("purchases", month)
    table = [[name, brl(value)] for name, value in lines]
    table += [
        ["Eventos realizados", str(events)],
        ["Convidados atendidos", str(guests)],
        ["Ticket médio por convidado", brl(ticket)],
        ["Compras de insumos (não entram no resultado)", brl(purchases)],
    ]
    focus = {
        "lucro": ("Lucro líquido", lines[5][1]),
        "resultado": ("Lucro líquido", lines[5][1]),
        "despesa": ("Despesas operacionais", lines[4][1]),
        "gasto": ("Despesas operacionais", lines[4][1]),
        "cmv": ("CMV", lines[2][1]),
        "ticket": ("Ticket médio por convidado", ticket),
        "compra": ("Compras de insumos", purchases),
        "imposto": ("Impostos sobre o faturamento", -get("taxes", month)),
    }
    name, value = next(((n, v) for k, (n, v) in focus.items() if k in q), lines[0])
    if events == 0 and not purchases and not lines[4][1]:
        return _reply(f"Ainda não há lançamentos em {label}.", note=note)
    return _reply(f"{name} em {label}: {brl(value)}.", ["Item", "Valor"], table, note=note)


def stock_answer(db: Session, q: str) -> dict:
    positions = finance.stock_positions(db)
    positions = [p for p in positions if p["active"]]
    low_words = ("baixo", "falta", "faltando", "repor", "acabando", "minimo", "critico", "comprar")
    words = set(re.findall(r"[a-z0-9]{4,}", q)) - STOP
    named = [p for p in positions if words & set(re.findall(r"[a-z0-9]{4,}", norm(p["name"])))]
    if named and not any(w in q for w in low_words):
        rows = [
            [
                p["code"],
                p["name"],
                f"{qty(p['balance'])} {p['unit']}",
                brl(p["avg_cost"]),
                p["status"],
            ]
            for p in named
        ]
        return _reply(
            f"Encontrei {len(named)} insumo(s) no estoque.",
            ["Código", "Insumo", "Saldo", "Custo médio", "Situação"],
            rows,
        )
    if any(w in q for w in low_words):
        low = [p for p in positions if p["status"] != "OK"]
        if not low:
            return _reply("Nenhum insumo está abaixo do estoque mínimo.")
        rows = [
            [
                p["code"],
                p["name"],
                f"{qty(p['balance'])} {p['unit']}",
                f"{qty(p['min_stock'])} {p['unit']}",
                f"{qty(p['suggestion'])} {p['unit']}",
                brl(p["suggestion"] * p["avg_cost"]),
            ]
            for p in low
        ]
        total = sum(p["suggestion"] * p["avg_cost"] for p in low)
        return _reply(
            f"{len(low)} insumo(s) abaixo do mínimo. Repor tudo custa cerca de {brl(total)} "
            "(pelo custo médio atual).",
            ["Código", "Insumo", "Saldo", "Mínimo", "Sugestão de compra", "Valor"],
            rows,
            note=DISCLAIMER,
        )
    value = sum(p["value"] for p in positions)
    low = sum(1 for p in positions if p["status"] != "OK")
    return _reply(
        f"O estoque tem {len(positions)} insumos, valor total de {brl(value)}. "
        f"{low} estão abaixo do mínimo."
    )


def quotes_answer(db: Session) -> dict:
    rows = list(
        db.scalars(
            select(Quote)
            .where(Quote.status.in_([QuoteStatus.NEW, QuoteStatus.TALKING, QuoteStatus.PROPOSAL]))
            .order_by(Quote.event_date)
        )
    )
    if not rows:
        return _reply("Não há pedidos de orçamento em aberto.")
    labels = {
        QuoteStatus.NEW: "Novo",
        QuoteStatus.TALKING: "Em conversa",
        QuoteStatus.PROPOSAL: "Proposta enviada",
    }
    new = sum(1 for r in rows if r.status == QuoteStatus.NEW)
    table = [
        [fdate(r.event_date), r.client.name, r.event_type, r.guests, labels[r.status]] for r in rows
    ]
    return _reply(
        f"{len(rows)} pedido(s) em aberto, {new} novo(s).",
        ["Data do evento", "Cliente", "Tipo", "Convidados", "Situação"],
        table,
    )


# ---------- Estimativa e lista de compras ----------


def _reference(db: Session, guests: int, event_type: str | None, exclude_id: int | None):
    """Evento já lançado, com saídas de estoque, mais parecido (tipo e nº de convidados)."""
    ids = {
        e for e in db.scalars(select(StockOut.event_id).where(StockOut.kind == "evento")) if e
    } - {exclude_id}
    if not ids:
        return None
    candidates = list(db.scalars(select(FinanceEvent).where(FinanceEvent.id.in_(ids))))
    results = finance.event_results(db, candidates)
    candidates = [e for e in candidates if results[e.id]["cmv"] > 0 and e.guests > 0]
    if not candidates:
        return None
    candidates.sort(
        key=lambda e: (
            0 if event_type and e.event_type.lower() == event_type.lower() else 1,
            abs(e.guests - guests),
            -e.event_date.toordinal(),
        )
    )
    return candidates[0], results[candidates[0].id]


def plan(db: Session, guests: int, event_type: str | None = None, exclude_id: int | None = None):
    """Estimativa de custo variável e lista de compras, escalando um evento parecido."""
    found = _reference(db, guests, event_type, exclude_id)
    if found is None:
        return None
    ref, result = found
    scale = guests / ref.guests
    positions = {p["id"]: p for p in finance.stock_positions(db)}
    needed: dict[int, float] = {}
    for row in db.scalars(
        select(StockOut).where(StockOut.event_id == ref.id, StockOut.kind == "evento")
    ):
        needed[row.item_id] = needed.get(row.item_id, 0.0) + row.quantity * scale
    items = []
    for item_id, need in needed.items():
        pos = positions.get(item_id)
        if pos is None:
            continue
        balance = max(0.0, pos["balance"])
        to_buy = max(0.0, need - balance)
        items.append(
            {
                "code": pos["code"],
                "name": pos["name"],
                "unit": pos["unit"],
                "needed": round(need, 3),
                "balance": round(pos["balance"], 3),
                "to_buy": round(to_buy, 3),
                "unit_cost": round(pos["avg_cost"], 4),
                "cost": round(to_buy * pos["avg_cost"], 2),
            }
        )
    items.sort(key=lambda i: (-i["cost"], i["name"]))
    return {
        "reference": {
            "code": ref.code,
            "client": ref.client,
            "type": ref.event_type,
            "date": ref.event_date.isoformat(),
            "guests": ref.guests,
            "price_per_guest": ref.price_per_guest,
        },
        "guests": guests,
        "cmv": round(result["cmv"] * scale, 2),
        "direct": round(result["direct_costs"] * scale, 2),
        "revenue": round(ref.price_per_guest * guests, 2),
        "items": items,
        "to_buy_total": round(sum(i["cost"] for i in items), 2),
    }


def _event_type_in(db: Session, q: str) -> str | None:
    types = finance.ensure_defaults(db).event_types or []
    return next((t for t in types if norm(t) in q), None)


def estimate_answer(db: Session, q: str, guests: int) -> dict:
    event_type = _event_type_in(db, q)
    data = plan(db, guests, event_type)
    if data is None:
        return _reply(
            "Ainda não tenho um evento com saída de estoque lançada para servir de base. "
            "Lance as saídas de insumos de um evento realizado (aba Saídas) e eu calculo.",
        )
    ref = data["reference"]
    variable = data["cmv"] + data["direct"]
    same = (
        "o mesmo número de convidados" if ref["guests"] == guests else f"{ref['guests']} convidados"
    )
    text = (
        f"Base: evento {ref['code']} ({ref['client']}, {ref['type']}, "
        f"{fdate(date.fromisoformat(ref['date']))}) "
        f"com {same}. Para {guests} convidados, o custo variável estimado é de {brl(variable)}: "
        f"insumos {brl(data['cmv'])} e custos diretos {brl(data['direct'])}. "
        f"Cobrando o mesmo valor por convidado ({brl(ref['price_per_guest'])}), a receita seria "
        f"{brl(data['revenue'])}, sobrando {brl(data['revenue'] - variable)} "
        "antes das despesas fixas e dos impostos."
    )
    table = [
        ["Insumos (CMV)", brl(data["cmv"])],
        ["Custos diretos (mão de obra extra, locações, frete)", brl(data["direct"])],
        ["Custo variável total", brl(variable)],
        ["Receita com o mesmo valor por convidado", brl(data["revenue"])],
        ["Falta comprar (pelo estoque atual)", brl(data["to_buy_total"])],
    ]
    return _reply(text, ["Item", "Valor estimado"], table, purchase=data, note=DISCLAIMER)


def shopping_answer(db: Session, q: str, today: date, guests: int | None) -> dict:
    event = None
    if guests is None:
        upcoming = list(
            db.scalars(
                select(FinanceEvent)
                .where(FinanceEvent.event_date >= today, FinanceEvent.status != "cancelado")
                .order_by(FinanceEvent.event_date)
            )
        )
        named = _client_filter(q, upcoming)
        event = (
            named[0] if upcoming and (len(named) < len(upcoming) or len(upcoming) == 1) else None
        )
        if event is None and upcoming:
            event = upcoming[0]
        if event is None:
            return _reply(
                "Diga para quantos convidados, por exemplo: lista de compras para 120 convidados."
            )
        guests = event.guests
    data = plan(
        db,
        guests,
        event.event_type if event else _event_type_in(db, q),
        event.id if event else None,
    )
    if data is None:
        return _reply(
            "Ainda não tenho um evento com saída de estoque lançada para servir de base. "
            "Lance as saídas de insumos de um evento realizado (aba Saídas) e eu monto a lista."
        )
    ref = data["reference"]
    who = f" do evento {event.code} ({event.client}, {fdate(event.event_date)})" if event else ""
    rows = [
        [i["code"], i["name"], f"{qty(i['needed'])} {i['unit']}",
         f"{qty(i['balance'])} {i['unit']}",
         f"{qty(i['to_buy'])} {i['unit']}", brl(i["cost"])]
        for i in data["items"]
    ]  # fmt: skip
    text = (
        f"Lista de compras{who} para {guests} convidados, baseada no evento {ref['code']} "
        f"({ref['client']}, {ref['guests']} convidados) e descontando o estoque atual. "
        f"Falta comprar cerca de {brl(data['to_buy_total'])}."
    )
    return _reply(
        text,
        ["Código", "Insumo", "Precisa", "Em estoque", "Comprar", "Valor"],
        rows,
        purchase=data,
        note=DISCLAIMER,
    )


# ---------- Mais perguntas: despesas, compras, perdas, ranking, próximo evento ----------


def _month_or(q: str, today: date):
    period = parse_period(q, today)
    if period:
        return period[0], period[1], period[2]
    s, e = _month_range(today.year, today.month)
    return s, e, "este mês"


def _group(rows, key, amount):
    totals: dict[str, float] = {}
    for r in rows:
        totals[key(r) or "Sem informação"] = totals.get(key(r) or "Sem informação", 0.0) + amount(r)
    return sorted(totals.items(), key=lambda kv: -kv[1])


def expenses_answer(db: Session, q: str, today: date) -> dict:
    start, end, label = _month_or(q, today)
    rows = list(db.scalars(select(Expense).where(Expense.entry_date.between(start, end))))
    if not rows:
        return _reply(f"Não há despesas lançadas em {label}.")
    total = sum(r.amount for r in rows)
    by_cat = _group(rows, lambda r: r.category.name, lambda r: r.amount)
    return _reply(
        f"Despesas em {label}: {brl(total)}. A maior categoria é {by_cat[0][0]} "
        f"({brl(by_cat[0][1])}).",
        ["Categoria", "Valor", "% do total"],
        [[n, brl(v), f"{v / total * 100:.0f}%"] for n, v in by_cat],
    )


def purchases_answer(db: Session, q: str, today: date) -> dict:
    start, end, label = _month_or(q, today)
    rows = list(db.scalars(select(StockIn).where(StockIn.entry_date.between(start, end))))
    if not rows:
        return _reply(f"Não há compras de insumos lançadas em {label}.")
    total = sum(r.quantity * r.unit_cost for r in rows)
    by_sup = _group(rows, lambda r: r.supplier, lambda r: r.quantity * r.unit_cost)
    return _reply(
        f"Compras de insumos em {label}: {brl(total)} em {len(rows)} lançamentos. "
        f"Maior fornecedor: {by_sup[0][0]} ({brl(by_sup[0][1])}).",
        ["Fornecedor", "Valor", "% do total"],
        [[n, brl(v), f"{v / total * 100:.0f}%"] for n, v in by_sup],
    )


def losses_answer(db: Session, q: str, today: date) -> dict:
    start, end, label = _month_or(q, today)
    rows = list(
        db.scalars(
            select(StockOut).where(
                StockOut.kind == "perda", StockOut.entry_date.between(start, end)
            )
        )
    )
    if not rows:
        return _reply(f"Não há perdas ou desperdício lançados em {label}.")
    total = sum(r.quantity * r.unit_cost for r in rows)
    table = [
        [fdate(r.entry_date), r.item.name, f"{qty(r.quantity)} {r.item.unit}",
         brl(r.quantity * r.unit_cost), r.note]
        for r in rows
    ]  # fmt: skip
    return _reply(
        f"Perdas em {label}: {brl(total)} em {len(rows)} lançamentos.",
        ["Data", "Insumo", "Quantidade", "Valor", "Observação"],
        table,
    )


def ranking_answer(db: Session, q: str, today: date) -> dict:
    period = parse_period(q, today)
    query = select(FinanceEvent).where(FinanceEvent.status == "realizado")
    label = "todos os eventos realizados"
    if period:
        query = query.where(FinanceEvent.event_date.between(period[0], period[1]))
        label = period[2]
    events = list(db.scalars(query))
    if not events:
        return _reply(f"Não há eventos realizados para {label}.")
    results = finance.event_results(db, events)
    if re.search(r"cliente|contratou|fidel", q):
        by = _group(events, lambda e: e.client, lambda e: results[e.id]["gross"])
        counts = {n: sum(1 for e in events if e.client == n) for n, _ in by}
        return _reply(
            f"Clientes que mais geraram receita ({label}): {by[0][0]} lidera com {brl(by[0][1])}.",
            ["Cliente", "Eventos", "Receita bruta"],
            [[n, counts[n], brl(v)] for n, v in by[:10]],
        )
    ranked = sorted(events, key=lambda e: -results[e.id]["contribution"])[:10]

    def cost(e):
        r = results[e.id]
        return r["cmv"] + r["direct_costs"]

    table = [
        [e.code, fdate(e.event_date), e.client, e.guests, brl(results[e.id]["gross"]), brl(cost(e)),
         brl(results[e.id]["contribution"]),
         f"{results[e.id]['contribution'] / results[e.id]['gross'] * 100:.0f}%"
         if results[e.id]["gross"] else "-"]
        for e in ranked
    ]  # fmt: skip
    best = ranked[0]
    return _reply(
        f"Evento mais lucrativo ({label}): {best.code}, {best.client}. Receita "
        f"{brl(results[best.id]['gross'])}, custo do evento {brl(cost(best))} (insumos e custos "
        f"diretos), sobrou {brl(results[best.id]['contribution'])}, antes das despesas fixas "
        "e dos impostos.",
        [
            "Evento",
            "Data",
            "Cliente",
            "Convidados",
            "Receita bruta",
            "Custo do evento",
            "Sobrou",
            "Margem",
        ],
        table,
    )


def next_event_answer(db: Session, today: date) -> dict:
    e = db.scalars(
        select(FinanceEvent)
        .where(FinanceEvent.event_date >= today, FinanceEvent.status != "cancelado")
        .order_by(FinanceEvent.event_date, FinanceEvent.id)
    ).first()
    if e is None:
        return _reply("Não há eventos futuros cadastrados.")
    days = (e.event_date - today).days
    when = "hoje" if days == 0 else f"em {days} dia(s)"
    return _reply(
        f"O próximo evento é {when}: {e.client} ({e.event_type}), "
        f"{fdate(e.event_date)} ({WEEKDAYS[e.event_date.weekday()]}), {e.guests} convidados, "
        f"situação {STATUS.get(e.status, e.status).lower()}."
    )


def _snippet(m) -> str:
    if m is None:
        return "Sem mensagem"
    return m.body[:60] + ("…" if len(m.body) > 60 else "")


def messages_answer(db: Session) -> dict:
    waiting = []
    for quote in db.scalars(
        select(Quote).where(
            Quote.status.in_([QuoteStatus.NEW, QuoteStatus.TALKING, QuoteStatus.PROPOSAL])
        )
    ):
        last = db.scalars(
            select(Message).where(Message.quote_id == quote.id).order_by(Message.id.desc())
        ).first()
        if last is None or not last.from_owner:
            waiting.append((quote, last))
    if not waiting:
        return _reply("Nenhum cliente está esperando resposta.")
    table = [
        [q.client.name, fdate(q.event_date), q.event_type,
         _snippet(last)]
        for q, last in waiting
    ]  # fmt: skip
    return _reply(
        f"{len(waiting)} cliente(s) esperando resposta.",
        ["Cliente", "Evento", "Tipo", "Última mensagem"],
        table,
    )


# ---------- Entrada ----------


def ask(db: Session, question: str, today: date) -> dict:
    q = norm(question.strip())
    guests = parse_guests(q)
    has = lambda *words: any(w in q for w in words)  # noqa: E731
    if has(
        "lista de compra", "o que comprar", "comprar para", "compras para", "planilha de compra"
    ):
        out = shopping_answer(db, q, today, guests)
    elif has("proximo evento", "proxima festa", "quando e o proximo"):
        out = next_event_answer(db, today)
    elif has("esperando resposta", "sem resposta", "nao respondi", "mensagem", "mensagens"):
        out = messages_answer(db)
    elif has("lucrativ", "melhor evento", "melhores eventos", "melhores clientes", "mais contratou",
             "clientes que mais", "ranking"):  # fmt: skip
        out = ranking_answer(db, q, today)
    elif has("perda", "perdas", "desperdicio", "estragou"):
        out = losses_answer(db, q, today)
    elif has("fornecedor", "fornecedores", "comprei", "compras de insumo") and "estoque" not in q:
        out = purchases_answer(db, q, today)
    elif has("categoria", "onde gastei", "maiores despesas", "despesas por", "quanto gastei"):
        out = expenses_answer(db, q, today)
    elif guests and has(
        "custa", "custo", "estimat", "calcul", "valor", "quanto", "orcamento", "preco"
    ):
        out = estimate_answer(db, q, guests)
    elif has("estoque", "insumo", "saldo", "falta", "repor", "acabando"):
        out = stock_answer(db, q)
    elif has("pedido", "solicitac") or (
        "orcamento" in q and has("novo", "aberto", "pendente", "chegou")
    ):
        out = quotes_answer(db)
    elif has(
        "faturamento", "faturei", "receita", "lucro", "despesa", "gasto", "resultado", "cmv",
        "dre", "imposto", "ticket", "margem", "financeir", "compras de insumo", "quanto ganhei",
    ):  # fmt: skip
        out = finance_answer(db, q, today)
    elif has(
        "evento",
        "festa",
        "agenda",
        "casamento",
        "aniversario",
        "formatura",
        "batizado",
        "corporativo",
        "proximos",
        "semana",
        "hoje",
        "amanha",
    ) or parse_period(q, today):
        out = events_answer(db, q, today)
    else:
        out = _reply(
            "Não entendi essa pergunta. Eu respondo sobre eventos (por dia, semana, mês ou ano), "
            "finanças, estoque, pedidos de orçamento, estimativa de custo por número de "
            "convidados e lista de compras. Veja alguns exemplos abaixo."
        )
    out["suggestions"] = HELP if out["answer"].startswith("Não entendi") else []
    return out
