import re
import time
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, StrictBool

from rules import evaluate_fssai

app = FastAPI(title="Desk — FSSAI Navigator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # restrict to your frontend's origin in production
    allow_methods=["*"],
    allow_headers=["*"],
)

DocStatus = Literal["confirmed", "claimed", "missing"]


class BusinessState(BaseModel):
    business_name: str = "BhaloBites Kitchen"
    entity_type: str = "sole_proprietorship"
    location: str = "Kolkata, West Bengal"
    kind_of_business: str = "cloud_kitchen"
    annual_turnover_inr: Optional[int] = Field(default=None, ge=0)
    turnover_status: Literal["confirmed", "estimated", "self_reported", "missing"] = "missing"
    premises_proof: DocStatus = "missing"
    id_proof: DocStatus = "missing"
    cross_border: StrictBool = False
    ecommerce_role: Literal["none", "seller", "platform", "ambiguous"] = "none"
    product_category: str = ""
    record_conflict: StrictBool = False


class UtteranceRequest(BaseModel):
    text: str = Field(max_length=2000)
    state: BusinessState


AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*(crores?|cr|koti|lakhs?|lacs?)\b")
UNITS = {"c": 10_000_000, "k": 10_000_000, "l": 100_000}
MONTHLY = re.compile(r"\b(monthly|per month|a month|every month|mahine|mase)\b")
NEGATION = re.compile(r"\b(no|not|never|without|missing|nahi|nei|nai)\b|n['’]t\b|\bdont\b")
PLATFORMS = re.compile(r"\b(swiggy|zomato|ondc|aggregator|delivery app|marketplace)\b")
CROSS_BORDER = re.compile(r"\b(imports?|importing|exports?|exporting|foreign|abroad)\b")
PREMISES = re.compile(r"\b(rent agreement|noc|utility bill|bill|premises proof|missing agreement|no rent)\b")
HAVE = re.compile(r"\b(have|ache|hai|ready|uploaded)\b")
CONFLICT = re.compile(r"\b(conflict|mismatch|ledger alag|alag amount)\b")


def find_amounts(text: str) -> List[int]:
    """Amounts in INR. '1 crore 20 lakh' counts as one amount."""
    amounts: List[int] = []
    prev_end, prev_unit = None, 0
    for m in AMOUNT.finditer(text):
        unit = UNITS[m.group(2)[0]]
        value = int(Decimal(m.group(1)) * unit)
        joined = (prev_end is not None and unit < prev_unit
                  and text[prev_end:m.start()].strip() in ("", "and"))
        if joined:
            amounts[-1] += value
        else:
            amounts.append(value)
        prev_end, prev_unit = m.end(), unit
    return amounts


def parse_text(text: str, state: Dict[str, Any]) -> tuple:
    updated = dict(state)
    changes: List[str] = []
    warnings: List[str] = []

    def change(key: str, value: Any) -> None:
        if updated[key] != value:
            changes.append(f"{key}: {updated[key]} -> {value}")
            updated[key] = value

    text = text.lower()
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # 1,50 -> 150
    clauses = [c for c in re.split(r"[;!?,]|\.(?!\d)|\bbut\b|\blekin\b|\bkintu\b", text) if c.strip()]

    amounts = set(find_amounts(text))
    if amounts:
        if MONTHLY.search(text):
            warnings.append("Amount looks monthly. Please state annual turnover.")
        elif len(amounts) > 1:
            warnings.append("Several amounts heard. Please state only annual turnover.")
        else:
            value = amounts.pop()
            old = updated["annual_turnover_inr"]
            if updated["turnover_status"] == "confirmed" and old is not None:
                if value != old:
                    change("record_conflict", True)
                    warnings.append(f"Stated amount {value} differs from confirmed {old}.")
            else:
                change("annual_turnover_inr", value)
                change("turnover_status", "self_reported")

    for clause in clauses:
        negated = bool(NEGATION.search(clause))

        if PLATFORMS.search(clause) and not negated and updated["ecommerce_role"] == "none":
            change("ecommerce_role", "ambiguous")

        # Only ever raises the flag; clearing it needs an explicit state edit.
        if CROSS_BORDER.search(clause) and not negated:
            change("cross_border", True)

        if PREMISES.search(clause) or "proof uploaded" in clause:
            if "id proof" in clause:
                pass
            elif negated:
                change("premises_proof", "missing")
            elif HAVE.search(clause) and updated["premises_proof"] != "confirmed":
                change("premises_proof", "claimed")

        if CONFLICT.search(clause) and not negated:
            change("record_conflict", True)

    return updated, changes, warnings


def elapsed_ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 2)


@app.get("/")
def health():
    return {"status": "ok", "service": "Desk FSSAI Navigator"}


@app.post("/evaluate")
def evaluate(state: BusinessState):
    t0 = time.perf_counter()
    result = evaluate_fssai(state.model_dump())
    return {
        "result": result,
        "telemetry": {"rule_latency_ms": elapsed_ms(t0), "estimated_cost_inr": 0.0},
    }


@app.post("/parse-utterance")
def parse_utterance(req: UtteranceRequest):
    t0 = time.perf_counter()
    updated, changes, warnings = parse_text(req.text, req.state.model_dump())
    evaluation = evaluate_fssai(updated)
    return {
        "updated_state": updated,
        "changes": changes,
        "warnings": warnings,
        "evaluation": evaluation,
        "telemetry": {"parse_and_rule_latency_ms": elapsed_ms(t0), "estimated_cost_inr": 0.0},
    }