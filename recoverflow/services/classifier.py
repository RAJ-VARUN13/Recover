"""Deterministic payment failure classifier with safety overrides."""

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class ClassificationResult:
    category: str
    decline_class: str
    confidence: float
    reason: str
    recommended_action: str
    retry_eligible: bool
    human_review_required: bool


# Explicit mapping from gateway error_reason -> (category, decline_class, confidence, action, retry_eligible, reason)
FAILURE_RULES: Dict[str, Tuple[str, str, float, str, bool, str]] = {
    "card_expired": (
        "hard_decline",
        "hard",
        0.99,
        "request_payment_method_update",
        False,
        "Card is expired (ISO 8583 Cat 1). Retrying incurs card-network penalties.",
    ),
    "debit_instrument_blocked": (
        "hard_decline",
        "hard",
        0.99,
        "request_alternate_instrument",
        False,
        "Instrument is blocked by issuer or holder. Zero retries permitted.",
    ),
    "card_not_enrolled": (
        "hard_decline",
        "hard",
        0.97,
        "offer_upi_payment_link",
        False,
        "Card is not enrolled for online transactions.",
    ),
    "card_disabled_for_online_payments": (
        "hard_decline",
        "hard",
        0.97,
        "offer_upi_payment_link",
        False,
        "Online payments disabled on this card.",
    ),
    "payment_risk_check_failed": (
        "hard_decline",
        "hard",
        0.95,
        "escalate_risk_review",
        False,
        "Issuer risk check rejected authorization.",
    ),
    "card_number_invalid": (
        "invalid_payment_info",
        "hard",
        0.99,
        "request_payment_method_update",
        False,
        "Card number failed format/Luhn validation.",
    ),
    "incorrect_cvv": (
        "invalid_payment_info",
        "soft",
        0.92,
        "send_checkout_retry_link",
        True,
        "Incorrect CVV entered; customer re-entry required via secure link.",
    ),
    "authentication_failed": (
        "invalid_payment_info",
        "soft",
        0.90,
        "send_checkout_retry_link",
        True,
        "OTP/3DS authentication failed; customer can retry authentication.",
    ),
    "insufficient_funds": (
        "soft_decline",
        "soft",
        0.93,
        "schedule_bayesian_retry",
        True,
        "Temporary balance shortfall; eligible for liquidity-timed retry.",
    ),
    "transaction_limit_exceeded": (
        "soft_decline",
        "soft",
        0.91,
        "schedule_next_day_retry",
        True,
        "Daily card/UPI limit reached; retry after daily quota reset.",
    ),
    "payment_cancelled": (
        "soft_decline",
        "soft",
        0.88,
        "send_checkout_retry_link",
        True,
        "Customer cancelled checkout flow; send recovery link.",
    ),
    "gateway_technical_error": (
        "gateway_error",
        "technical",
        0.92,
        "retry_with_channel_check",
        True,
        "Payment gateway reported a transient technical error.",
    ),
    "payment_timed_out": (
        "network_failure",
        "technical",
        0.89,
        "retry_with_backoff",
        True,
        "Upstream authorization timed out.",
    ),
    "bank_technical_error": (
        "bank_downtime",
        "technical",
        0.94,
        "failover_to_healthy_rail",
        True,
        "Issuer bank switch reported downtime or maintenance.",
    ),
    "debit_instrument_inactive": (
        "bank_downtime",
        "technical",
        0.84,
        "send_alternate_rail_link",
        True,
        "Issuer instrument temporarily inactive.",
    ),
    "payment_failed": (
        "unknown",
        "soft",
        0.65,
        "manual_review_or_link",
        False,
        "Generic payment failure with low diagnostic specificity.",
    ),
}


def classify_failure(
    *,
    error_reason: str,
    amount_paise: int,
    case_type: str = "payment",
    is_disputed: bool = False,
    confidence_threshold: float = 0.80,
    high_value_paise: int = 5_000_000,
    afa_ceiling_paise: int = 1_500_000,
) -> ClassificationResult:
    """Classify a payment failure deterministically and apply safety rules."""
    normalized = (error_reason or "unknown").strip().lower()
    rule = FAILURE_RULES.get(normalized)

    if rule is None:
        category = "unknown"
        decline_class = "soft"
        confidence = 0.55
        action = "manual_review"
        retry_eligible = False
        reason = f"Unmapped error_reason '{normalized}'; held for operator review."
    else:
        category, decline_class, confidence, action, retry_eligible, reason = rule

    # Deterministic safety rules always override uncertain scores
    human_review = False
    if is_disputed:
        human_review = True
        retry_eligible = False
        action = "halt_and_escalate_dispute"
        reason = f"{reason} Disputed transaction: automated recovery halted."
    elif confidence < confidence_threshold:
        human_review = True
    elif amount_paise > high_value_paise:
        human_review = True
    elif case_type == "mandate" and amount_paise > afa_ceiling_paise:
        human_review = True

    return ClassificationResult(
        category=category,
        decline_class=decline_class,
        confidence=confidence,
        reason=reason,
        recommended_action=action,
        retry_eligible=retry_eligible,
        human_review_required=human_review,
    )

