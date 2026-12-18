import json

import pytest

from agent import tools


def test_tax_tool_requests_manual_review_when_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(tools, "_ask_llm", lambda prompt: "LLM_ERROR: unavailable")

    result = tools.calculate_cross_border_tax.invoke(
        {"amount": 100.0, "origin": "JP", "destination": "DE"}
    )

    assert result["status"] == "manual_review_required"
    assert result["route"] == "JP_DE"
    assert result["requires_manual_verification"] is True
    assert "tax_amount" not in result


def test_tax_tool_requests_manual_review_for_invalid_json(monkeypatch):
    monkeypatch.setattr(tools, "_ask_llm", lambda prompt: "not json")

    result = tools.calculate_cross_border_tax.invoke(
        {"amount": 100.0, "origin": "JP", "destination": "DE"}
    )

    assert result["status"] == "manual_review_required"
    assert "not valid JSON" in result["error"]
    assert "tax_rate" not in result


def test_tax_tool_requests_manual_review_when_required_fields_are_missing(monkeypatch):
    monkeypatch.setattr(tools, "_ask_llm", lambda prompt: json.dumps({"tax_rate": 0.15}))

    result = tools.calculate_cross_border_tax.invoke(
        {"amount": 100.0, "origin": "JP", "destination": "DE"}
    )

    assert result["status"] == "manual_review_required"
    assert "omitted required fields" in result["error"]


@pytest.mark.parametrize(
    "response",
    [
        {
            "tax_rate": 0.15,
            "vat_gst_rate": 0.10,
            "import_duty_rate": 0.05,
            "tax_amount": 10.0,
            "vat_gst_amount": 10.0,
            "import_duty_amount": 5.0,
            "total_cost": 110.0,
            "trade_agreement_notes": "Demo assumptions.",
        },
        {
            "tax_rate": 1.2,
            "vat_gst_rate": 1.2,
            "import_duty_rate": 0.0,
            "tax_amount": 120.0,
            "vat_gst_amount": 120.0,
            "import_duty_amount": 0.0,
            "total_cost": 220.0,
            "trade_agreement_notes": "Invalid rate.",
        },
    ],
)
def test_tax_tool_requests_manual_review_for_invalid_calculations(monkeypatch, response):
    monkeypatch.setattr(tools, "_ask_llm", lambda prompt: json.dumps(response))

    result = tools.calculate_cross_border_tax.invoke(
        {"amount": 100.0, "origin": "JP", "destination": "DE"}
    )

    assert result["status"] == "manual_review_required"
    assert "tax_amount" not in result


def test_tax_tool_returns_labelled_estimate_only_for_consistent_response(monkeypatch):
    response = {
        "tax_rate": 0.21,
        "vat_gst_rate": 0.19,
        "import_duty_rate": 0.02,
        "tax_amount": 21.0,
        "vat_gst_amount": 19.0,
        "import_duty_amount": 2.0,
        "total_cost": 121.0,
        "trade_agreement_notes": "Illustrative assumptions only.",
    }
    monkeypatch.setattr(tools, "_ask_llm", lambda prompt: json.dumps(response))

    result = tools.calculate_cross_border_tax.invoke(
        {"amount": 100.0, "origin": "JP", "destination": "DE"}
    )

    assert result["status"] == "estimate_only"
    assert result["tax_amount"] == 21.0
    assert result["rate"] == 0.21
    assert result["route"] == "JP_DE"
    assert result["requires_manual_verification"] is True


def test_tax_tool_rejects_nonpositive_transaction_amount():
    result = tools.calculate_cross_border_tax.invoke(
        {"amount": 0.0, "origin": "JP", "destination": "DE"}
    )

    assert result["status"] == "manual_review_required"
    assert "positive finite number" in result["error"]
