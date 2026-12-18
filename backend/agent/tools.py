import json
import math
import requests
from langchain_core.tools import tool
from typing import Dict
from rag.llm import extract_text, get_llm
from logger import GLOBAL_LOGGER as log


# ==========================================
# INTERNAL LLM HELPER
# ==========================================

def _ask_llm(prompt: str) -> str:
    """Invoke the configured LLM and return the text content."""
    try:
        response = get_llm().invoke(prompt)
        return extract_text(response.content)
    except Exception as e:
        return f"LLM_ERROR: {str(e)}"


# ==========================================
# STEP 1: DEFINE DYNAMIC TOOLSETS
# ==========================================

# --- Agent 1 Tools: Risk & Compliance ---

@tool
def check_sanctions_list(vendor_name: str) -> str:
    """Checks if a vendor is on global restricted/sanctioned entities lists."""
    prompt = f"""You are a compliance screening system. Your job is to check whether the 
vendor name below appears on any major global sanctions or restricted-entity lists based 
on your training knowledge.

Check against these lists:
- US OFAC SDN (Specially Designated Nationals) List
- EU Consolidated Sanctions List
- UN Security Council Sanctions List
- UK HMT Sanctions List
- Any other major international sanctions or embargo lists

Vendor to screen: "{vendor_name}"

INSTRUCTIONS:
- If the vendor name matches or closely resembles ANY known sanctioned entity, respond 
  with: RED ALERT: [reason and which list they appear on]
- If the vendor is NOT found on any known sanctions list, respond with: 
  CLEARED: Vendor not found on known global sanctions lists.
- If the name is suspicious or could be a shell company for a sanctioned entity, note 
  that concern.
- Be precise. Do not fabricate matches — only flag if you have genuine knowledge.

Respond in a single concise paragraph starting with either "RED ALERT:" or "CLEARED:"."""

    result = _ask_llm(prompt)
    if result.startswith("LLM_ERROR"):
        return f"SYSTEM WARNING: Sanctions check unavailable — {result}. Manual review required."
    return result


@tool
def get_vendor_credit_score(vendor_name: str) -> str:
    """Retrieves vendor creditworthiness assessment based on publicly known financial health signals."""
    prompt = f"""You are a financial credit assessment system. Provide a credit score 
estimate (0-100) for the vendor below based on your training knowledge.

Vendor: "{vendor_name}"

ASSESSMENT CRITERIA:
- Company size, age, and market presence
- Industry reputation and stability
- Any known financial difficulties, bankruptcies, or controversies
- Public financial data or credit ratings if known (e.g., Dun & Bradstreet, S&P)
- Country of incorporation and regulatory environment

RESPONSE FORMAT (strict JSON):
{{
    "score": <integer 0-100>,
    "risk_level": "<LOW/MODERATE/HIGH>",
    "reasoning": "<brief explanation of score factors>"
}}

SCORING GUIDE:
- 75-100: Well-known, financially stable company → LOW risk
- 50-74: Mid-tier or limited public data → MODERATE risk  
- 0-49: Unknown, controversial, or financially distressed → HIGH risk

If the vendor is completely unknown, assign a score of 45 (MODERATE-HIGH risk) and note 
that insufficient data is available.

Respond ONLY with the JSON object, no other text."""

    result = _ask_llm(prompt)
    if result.startswith("LLM_ERROR"):
        return f"SYSTEM WARNING: Credit check unavailable — {result}. Manual review required."

    # Try to parse and format nicely
    try:
        # Strip markdown code fences if present
        cleaned = result.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]  # Remove first line
            cleaned = cleaned.rsplit("```", 1)[0]  # Remove last fence
            cleaned = cleaned.strip()
        data = json.loads(cleaned)
        score = data.get("score", "N/A")
        risk = data.get("risk_level", "UNKNOWN")
        reasoning = data.get("reasoning", "No details available")
        return f"CREDIT SCORE: {score}/100 | RISK: {risk} | {reasoning}"
    except (json.JSONDecodeError, KeyError):
        # Return raw LLM response if parsing fails
        return result


# --- Agent 2 Tools: Tax & Treasury ---

def _manual_tax_review(route: str, reason: str) -> Dict:
    """Return an explicit review state without inventing a tax amount or rate."""
    return {
        "status": "manual_review_required",
        "route": route,
        "error": reason,
        "requires_manual_verification": True,
    }


@tool
def calculate_cross_border_tax(amount: float, origin: str, destination: str) -> Dict:
    """Return a clearly labelled tax estimate, or request manual review if it is unreliable."""
    route = f"{origin}_{destination}"
    if not math.isfinite(amount) or amount <= 0:
        return _manual_tax_review(route, "Transaction amount must be a positive finite number.")

    prompt = f"""You are assisting with a DEMONSTRATION procurement tax estimate, not providing legal or tax advice.

Transaction amount: {amount:,.2f}
Origin country code: {origin}
Destination country code: {destination}

Estimate the destination VAT/GST and import duty only when you have a defensible basis.
Do not invent tax rates, customs classifications, exemptions, treaty benefits, or current legal rules.
If the required product classification, customs value, VAT registration status, origin evidence,
or current tariff information is missing or uncertain, clearly say that manual review is required.
State the assumptions and uncertainties in trade_agreement_notes.

Return one JSON object with these numeric fields:
- tax_rate: combined estimated tax rate as a decimal
- vat_gst_rate: estimated VAT/GST rate as a decimal
- import_duty_rate: estimated import duty rate as a decimal
- tax_amount: transaction amount multiplied by tax_rate
- vat_gst_amount: transaction amount multiplied by vat_gst_rate
- import_duty_amount: transaction amount multiplied by import_duty_rate
- total_cost: transaction amount plus tax_amount
- trade_agreement_notes: string explaining assumptions, missing information and uncertainty
- route: "{route}"

All rates must be between 0 and 1. All amounts must be non-negative.
This output is an estimate only and MUST be independently verified against current official sources
and the transaction's actual tariff classification before any payment or accounting decision.
Respond with JSON only."""

    result = _ask_llm(prompt)
    if result.startswith("LLM_ERROR"):
        return _manual_tax_review(route, "The tax estimation service is unavailable.")

    try:
        cleaned = result.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            cleaned = cleaned.rsplit("```", 1)[0].strip()
        data = json.loads(cleaned)
        if not isinstance(data, dict):
            return _manual_tax_review(route, "The tax estimation response was not a JSON object.")
    except (json.JSONDecodeError, IndexError):
        return _manual_tax_review(route, "The tax estimation response was not valid JSON.")

    required_numeric = (
        "tax_rate",
        "vat_gst_rate",
        "import_duty_rate",
        "tax_amount",
        "vat_gst_amount",
        "import_duty_amount",
        "total_cost",
    )
    missing = [key for key in required_numeric if key not in data]
    if missing:
        return _manual_tax_review(
            route,
            f"The tax estimation response omitted required fields: {', '.join(missing)}.",
        )

    for key in required_numeric:
        value = data[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return _manual_tax_review(route, f"The tax estimation field '{key}' was not a finite number.")
        if value < 0:
            return _manual_tax_review(route, f"The tax estimation field '{key}' was negative.")

    for key in ("tax_rate", "vat_gst_rate", "import_duty_rate"):
        if data[key] > 1:
            return _manual_tax_review(route, f"The tax estimation rate '{key}' was outside the range 0 to 1.")

    if not isinstance(data.get("trade_agreement_notes"), str):
        return _manual_tax_review(route, "The tax estimation response did not include textual assumptions.")

    expected_tax = amount * data["tax_rate"]
    expected_vat = amount * data["vat_gst_rate"]
    expected_duty = amount * data["import_duty_rate"]
    expected_total = amount + data["tax_amount"]
    calculations = (
        ("tax_amount", data["tax_amount"], expected_tax),
        ("vat_gst_amount", data["vat_gst_amount"], expected_vat),
        ("import_duty_amount", data["import_duty_amount"], expected_duty),
        ("total_cost", data["total_cost"], expected_total),
    )
    for field, actual, expected in calculations:
        if not math.isclose(actual, expected, rel_tol=1e-3, abs_tol=0.02):
            return _manual_tax_review(
                route,
                f"The tax estimation response contained an inconsistent '{field}' calculation.",
            )

    return {
        **data,
        "rate": data["tax_rate"],
        "route": route,
        "status": "estimate_only",
        "requires_manual_verification": True,
    }


@tool
def validate_fx_hedge(currency_pair: str, rate_used: float) -> str:
    """Compare an invoice rate with a live API rate; never treat an LLM guess as market data."""
    parts = currency_pair.strip().upper().replace("/", "_").replace("-", "_").split("_")
    if len(parts) != 2 or any(len(code) != 3 or not code.isalpha() for code in parts):
        return (
            f"FX WARNING: Currency pair '{currency_pair}' is invalid. "
            "Use two three-letter currency codes; manual Treasury review required."
        )

    if not math.isfinite(rate_used) or rate_used <= 0:
        return "FX WARNING: The invoice FX rate must be a positive finite number. Manual Treasury review required."

    base, quote = parts
    try:
        response = requests.get(
            f"https://api.frankfurter.dev/v1/latest?base={base}&symbols={quote}",
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        market_rate = payload.get("rates", {}).get(quote)
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return (
            f"FX WARNING: A live market rate for {base}/{quote} could not be retrieved. "
            "No model-generated substitute was used; manual Treasury review required."
        )

    if (
        isinstance(market_rate, bool)
        or not isinstance(market_rate, (int, float))
        or not math.isfinite(market_rate)
        or market_rate <= 0
    ):
        return (
            f"FX WARNING: The live rate response for {base}/{quote} was missing or invalid. "
            "Manual Treasury review required."
        )

    variance = abs(rate_used - market_rate) / market_rate
    if variance > 0.05:
        return (
            f"FX ALERT: Invoice rate ({rate_used}) vs live market rate ({market_rate:.4f}) — "
            f"variance {variance:.2%} exceeds the 5% hedge band. "
            "Audit required before payment release."
        )
    return (
        f"FX SUCCESS: Invoice rate ({rate_used}) vs live market rate ({market_rate:.4f}) — "
        f"variance {variance:.2%} is within the 5% hedge band."
    )


# --- Agent 3 Tools: Financial Control ---

@tool
def categorize_expense(amount: float, item_description: str) -> str:
    """Determines if the expense is Capital Expenditure (CapEx) or Operational (OpEx) using accounting standards."""
    prompt = f"""You are a financial controller applying GAAP/IFRS accounting standards.
Classify the following expense:

- Amount: {amount:,.2f}
- Item Description: "{item_description}"

CLASSIFICATION RULES (GAAP/IFRS):
- CapEx: Assets with useful life > 1 year, that provide future economic benefit.
  Examples: servers, machinery, buildings, vehicles, large software licenses.
  → Must be capitalized on the balance sheet and depreciated.
  
- OpEx: Day-to-day operational costs consumed within the period.
  Examples: office supplies, SaaS subscriptions, repairs, utilities, travel.
  → Deducted immediately in the P&L.

ADDITIONAL CHECKS:
- If CapEx and amount > 500,000: Flag for additional CFO sign-off
- If classified as OpEx but amount > 100,000: Flag as possible misclassification
- Suggest depreciation period if CapEx (standard periods: IT equipment 3-5 years, 
  machinery 5-10 years, buildings 20-40 years)

RESPONSE FORMAT:
CLASSIFICATION: [CapEx / OpEx]
REASONING: [why this classification applies]
DEPRECIATION: [if CapEx: X years | if OpEx: N/A]
FLAGS: [any anomaly flags or sign-off requirements, or "None"]

Respond in this exact format, nothing else."""

    result = _ask_llm(prompt)
    if result.startswith("LLM_ERROR"):
        # Conservative fallback: use simple heuristic
        if amount > 50000 or any(
            kw in item_description.lower()
            for kw in ["server", "machine", "vehicle", "building", "equipment", "hardware"]
        ):
            return "CLASSIFICATION: CapEx (Depreciate over 3 years) — [Fallback: LLM unavailable, heuristic used]"
        return "CLASSIFICATION: OpEx (Immediate deduction) — [Fallback: LLM unavailable, heuristic used]"
    return result
