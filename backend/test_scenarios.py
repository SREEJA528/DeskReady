import pytest

from rules import evaluate_fssai


def base_state():
    return {
        "business_name": "BhaloBites Kitchen",
        "annual_turnover_inr": 11_000_000,
        "turnover_status": "confirmed",
        "premises_proof": "confirmed",
        "id_proof": "confirmed",
        "cross_border": False,
        "ecommerce_role": "none",
        "product_category": "cooked_meals_non_high_risk",
        "record_conflict": False,
    }


def evaluate(**overrides):
    return evaluate_fssai({**base_state(), **overrides})


def test_1_pathway_shift():
    assert evaluate()["pathway"] == "basic_registration"
    assert evaluate(annual_turnover_inr=24_000_000)["pathway"] == "state_license"


def test_2_missing_proof():
    res = evaluate(premises_proof="missing")
    assert res["readiness"] == "blocked"
    assert "premises_proof" in res["blockers"]


def test_3_ambiguous_ecommerce():
    res = evaluate(ecommerce_role="ambiguous")
    assert res["pathway"] == "unresolved"
    assert "ecommerce_role" in res["unresolved"]
    assert res["readiness"] == "escalate"


def test_4_unmet_cross_border():
    res = evaluate(cross_border=True)
    assert res["pathway"] == "central_license_check"
    assert "import_export_eligibility" in res["unresolved"]
    assert res["readiness"] == "escalate"


def test_5_conflict_escalation():
    res = evaluate(record_conflict=True)
    assert res["pathway"] == "unresolved"
    assert "turnover_record_conflict" in res["unresolved"]
    assert res["readiness"] == "escalate"


@pytest.mark.parametrize("turnover, pathway", [
    (15_000_000, "basic_registration"),
    (15_000_001, "state_license"),
    (500_000_000, "state_license"),
    (500_000_001, "central_license"),
])
def test_6_threshold_boundaries(turnover, pathway):
    assert evaluate(annual_turnover_inr=turnover)["pathway"] == pathway


def test_7_platform_is_central():
    assert evaluate(ecommerce_role="platform")["pathway"] == "central_license"


@pytest.mark.parametrize("field", ["premises_proof", "id_proof"])
def test_8_claimed_document_blocks(field):
    res = evaluate(**{field: "claimed"})
    assert res["readiness"] == "blocked"
    assert field in res["blockers"]


def test_9_unconfirmed_turnover_escalates():
    assert evaluate(turnover_status="self_reported")["readiness"] == "escalate"


def test_10_empty_state_fails_closed():
    res = evaluate_fssai({})
    assert res["pathway"] == "unresolved"
    assert res["readiness"] == "blocked"