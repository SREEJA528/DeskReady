import math
from typing import Any, Dict, List

BASIC_MAX_INR = 15_000_000       # ₹1.5 Cr
STATE_MAX_INR = 500_000_000      # ₹50 Cr

ECOM_ROLES = {"none", "seller", "platform", "ambiguous"}


def _parse_turnover(value: Any) -> Any:
    """Return a finite, non-negative number, or None if unusable."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return value


def _parse_flag(value: Any) -> Any:
    """Return True/False, or None if the value is not a real boolean."""
    if value is None:
        return False
    return value if isinstance(value, bool) else None


def evaluate_fssai(state: Dict[str, Any]) -> Dict[str, Any]:
    turnover = _parse_turnover(state.get("annual_turnover_inr"))
    turnover_status = state.get("turnover_status", "missing")
    premises = state.get("premises_proof", "missing")
    id_proof = state.get("id_proof", "missing")
    ecom = state.get("ecommerce_role", "none")
    cross_border = _parse_flag(state.get("cross_border"))
    conflict = _parse_flag(state.get("record_conflict"))
    product_category = str(state.get("product_category") or "").strip()

    blockers: List[str] = []
    unresolved: List[str] = []
    escalations: List[str] = []
    citations: List[str] = [
        "FSSAI Revised Turnover Thresholds (effective 1 April 2026): Basic <= ₹1.5 Cr, "
        "State > ₹1.5 Cr to ₹50 Cr, Central > ₹50 Cr."
    ]

    # 1. Input validation (fail closed)
    if ecom not in ECOM_ROLES:
        ecom = "ambiguous"
    if cross_border is None:
        unresolved.append("cross_border")
        escalations.append("Cross-border flag is not a true/false value. Confirm it.")
    if conflict is None:
        conflict = True

    turnover_usable = turnover is not None and turnover_status != "missing"
    if not turnover_usable:
        unresolved.append("annual_turnover_inr")
    elif turnover_status != "confirmed":
        unresolved.append("turnover_confirmation")
        escalations.append("Turnover is not confirmed. Verify it before drafting.")

    if conflict:
        unresolved.append("turnover_record_conflict")
        escalations.append(
            "Turnover records conflict or could not be checked. Human officer review required."
        )

    # 2. Pathway: activity-based rules override turnover
    if cross_border:
        pathway = "central_license_check"
        unresolved.append("import_export_eligibility")
        escalations.append(
            "Import/export or cross-border food activity requires Central License / IEC check."
        )
        citations.append("Import/export activity can require a Central License regardless of turnover.")
    elif ecom == "platform":
        pathway = "central_license"
        citations.append("E-commerce food platforms require a Central License regardless of turnover.")
    elif cross_border is None or ecom == "ambiguous" or conflict or not turnover_usable:
        pathway = "unresolved"
    elif turnover <= BASIC_MAX_INR:
        pathway = "basic_registration"
    elif turnover <= STATE_MAX_INR:
        pathway = "state_license"
    else:
        pathway = "central_license"

    if ecom == "ambiguous":
        unresolved.append("ecommerce_role")
        escalations.append(
            "Clarify whether business is a listed FBO or an e-commerce platform operator."
        )
        citations.append(
            "Listed sellers and platform operators carry distinct licensing obligations."
        )
    elif ecom == "seller":
        unresolved.append("ecommerce_seller_category")
        escalations.append("Verify the FoSCoS Kind of Business for an online food seller.")

    # 3. Missing prerequisites: anything not confirmed blocks the draft
    if premises != "confirmed":
        blockers.append("premises_proof")
    if id_proof != "confirmed":
        blockers.append("id_proof")
    if not product_category:
        blockers.append("product_category")

    # 4. Checklist
    def doc_status(ok: bool) -> str:
        return "applicable" if ok else "missing"

    if ecom == "ambiguous":
        ecom_status = "unresolved"
    else:
        ecom_status = "inapplicable" if ecom == "none" else "applicable"

    if cross_border is False:
        iec_status = "inapplicable"
    else:
        iec_status = "unresolved"

    checklist = [
        {"item": "Identity & Address Proof (PAN / Aadhaar)",
         "status": doc_status(id_proof == "confirmed")},
        {"item": "Premises Proof (Rent Agreement / NOC / Utility Bill)",
         "status": doc_status(premises == "confirmed")},
        {"item": "Menu / Food Product Category List",
         "status": doc_status(bool(product_category))},
        {"item": "E-commerce / Aggregator Role Declaration", "status": ecom_status},
        {"item": "IEC / Import-Export Compliance Certificate", "status": iec_status},
    ]

    if blockers:
        readiness = "blocked"
    elif escalations or unresolved:
        readiness = "escalate"
    else:
        readiness = "ready_for_draft"

    return {
        "pathway": pathway,
        "readiness": readiness,
        "turnover_confidence": turnover_status,
        "blockers": blockers,
        "unresolved": unresolved,
        "escalations": escalations,
        "checklist": checklist,
        "citations": citations,
        "disclaimer": "DRAFT ONLY — NOT AN OFFICIAL FOSCOS SUBMISSION OR REGULATORY APPROVAL.",
    }