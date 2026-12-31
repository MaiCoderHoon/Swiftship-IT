"""A short diagnosis of one exception: what happened, the figures, the next step.

Gemini writes it. grounding_problems() then rejects any dollar figure, date, time, ID or
count that is not in the exception's own record, and a template built from that record is
used instead. The model calculates nothing: every figure it is given was formatted in Python.

Needs GEMINI_API_KEY (environment or .env). Without it every diagnosis is the template.
LLM_MODEL picks the model.
"""
import json
import logging
import os
import re
import urllib.request
from decimal import Decimal

from dotenv import load_dotenv

from api.figure_check import DATE, read_date

load_dotenv()
log = logging.getLogger(__name__)

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
TIMEOUT_SECONDS = 10

SYSTEM = """You write a diagnosis of one logistics exception for an operations person.
Use only the record you are given. Write three short sentences in plain text, with no markdown:
what happened, the figures, and the next step.
Copy every ID, date, time and dollar amount exactly as the record writes it.
Do not calculate, add up, convert, round or count anything yourself.
Write no number that is not in the record.
Call at_risk "at risk" and value_exposed "value exposed". Never call either one disputed or credited.
A date belongs only to the event, order or invoice it is listed with in the record."""


# ---------- the source record ----------

def source_record(detail):
    """Everything a diagnosis may draw on, from dashboard.exception_detail(). Text as shown on
    screen. The two counts are here so that a count in the diagnosis can be checked."""
    events = detail["tracking"]["events"]
    invoices = detail["invoice"]["invoices"]
    return {
        **{key: detail[key] for key in ("order_id", "type_label", "carrier", "tier", "detail",
                                        "rule", "money_basis", "fix", "at_risk", "value_exposed")},
        "erp": {f["label"]: f["value"] for f in detail["erp"]["fields"]},
        "tracking_events": [{"status": e["status"], "time": e["time"]} for e in events],
        "invoices": [{key: i[key] for key in ("invoice_id", "kind", "carrier", "amount", "date")}
                     for i in invoices],
        "tracking_event_count": len(events),
        "invoice_count": len(invoices),
    }


def _values(item):
    if isinstance(item, dict):
        item = list(item.values())
    if isinstance(item, list):
        return [v for child in item for v in _values(child)]
    return [] if item is None else [str(item)]


# ---------- the grounding check ----------

# A currency before or after the number. A trailing letter is kept, so "$5k" is not read as "$5".
MONEY = re.compile(r"(?:(?P<before>\$|€|£|\b(?:USD|EUR|GBP))\s*(?P<a>\.?\d[\d,]*(?:\.\d+)?)"
                   r"|\b(?P<b>\d[\d,]*(?:\.\d+)?)\s*(?P<after>(?:USD|EUR|GBP|dollars?|euros?|pounds?)\b))"
                   r"(?P<tail>[A-Za-z]*)", re.I)
ID = re.compile(r"\b(?:(?:ORD|INV|EVT)-\w+(?:-\w+)*|[A-Z]{2,}[-_]?\d+\b)", re.I)
TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?::\d{2})?")
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
WORDS = {word: n for n, word in enumerate(
    "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty".split(), start=2)}
WORDS.update(zero=0, twice=2, thrice=3, thirty=30, forty=40, fifty=50, sixty=60, seventy=70,
             eighty=80, ninety=90, dozen=12, hundred=100, thousand=1000, million=1000000)
WORD = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.I)
# "one" is usually a pronoun ("this one"), so it counts only before something countable.
ONE = re.compile(r"\bone\b(?=\s+(?:\w+\s+)?(?:invoice|charge|event|order|shipment|day|hour|minute)s?\b)", re.I)

KINDS = ("dollar figure", "date", "time", "ID", "number")


def _figures(text):
    """{kind: {value: as written}}. Each match is blanked once read, so the digits of a date
    or an ID can never stand in for a count."""
    found = {kind: {} for kind in KINDS}

    def take(pattern, kind, value):
        nonlocal text
        for m in pattern.finditer(text):
            found[kind][value(m)] = m.group().strip()
        text = pattern.sub(" | ", text)

    def money(m):
        currency = (m["before"] or m["after"]).upper()
        currency = "USD" if currency in ("$", "USD", "DOLLAR", "DOLLARS") else currency
        number = Decimal((m["a"] or m["b"]).replace(",", ""))
        return (currency, number, m["tail"].lower())

    take(MONEY, "dollar figure", money)
    take(ID, "ID", lambda m: m.group().upper())  # before dates, or "ORD-1044 may" reads as 44 May
    take(DATE, "date", lambda m: read_date(m) or m.group().lower())  # unreadable: exact words only
    take(TIME, "time", lambda m: (int(m[1]), int(m[2])))
    take(NUMBER, "number", lambda m: Decimal(m.group().replace(",", "")))
    take(WORD, "number", lambda m: Decimal(WORDS[m.group().lower()]))
    take(ONE, "number", lambda m: Decimal(1))
    return found


def grounding_problems(text, record) -> list:
    """What the text states that the record does not. An empty list means it is grounded.
    This checks that each value is in the record, not that the sentence uses it correctly."""
    allowed = _figures(" | ".join(_values(record)))
    said = _figures(text)
    return [f"{kind} '{written}' is not in the record"
            for kind in KINDS
            for value, written in said[kind].items() if value not in allowed[kind]]


# ---------- the two writers ----------

def template(record):
    return (f"What happened: {record['order_id']}, {record['detail']}. "
            f"Figures: {record['at_risk']} at risk, {record['value_exposed']} value exposed. "
            f"Next step: {record['fix']}.")


def ask_gemini(record, key, model):
    """One call to the Interactions API. store=False: Google does not keep it for later retrieval."""
    body = {"model": model, "system_instruction": SYSTEM, "input": json.dumps(record, indent=1),
            "store": False, "generation_config": {"max_output_tokens": 2000, "thinking_level": "low"}}
    request = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "x-goog-api-key": key, "Content-Type": "application/json", "Api-Revision": "2026-05-20"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        answer = json.load(response)
    if answer.get("status") != "completed":  # e.g. "incomplete": cut off part way
        raise ValueError(f"status {answer.get('status')}")
    text = "".join(part["text"]
                   for step in answer.get("steps", []) if step.get("type") == "model_output"
                   for part in step.get("content", []) if part.get("type") == "text").strip()
    if not text:
        raise ValueError("no text in the answer")
    return text


def diagnose(detail, ask=ask_gemini):
    """{'source': 'LLM' or 'Template', 'text': ...} for one exception. Never raises for the model."""
    record = source_record(detail)
    fallback = {"source": "Template", "text": template(record)}
    name = f"{record['order_id']} ({record['type_label']})"
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        log.warning("%s: GEMINI_API_KEY is not set, using the template", name)
        return fallback
    try:
        text = ask(record, key, os.environ.get("LLM_MODEL") or DEFAULT_MODEL)
    except Exception as e:
        # Type and HTTP status only: some error messages repeat the request headers, key included.
        log.warning("%s: Gemini call failed (%s %s), using the template",
                    name, type(e).__name__, getattr(e, "code", ""))
        return fallback
    problems = grounding_problems(text, record)
    if problems:
        log.warning("%s: grounding check failed: %s. Using the template", name, "; ".join(problems))
        return fallback
    return {"source": "LLM", "text": text}
