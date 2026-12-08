"""Explainable recovery timing and window prioritization service."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

IST = timezone(timedelta(hours=5, minutes=30))


def is_cbs_blackout(dt: datetime) -> bool:
    """Core Banking System maintenance window: 23:30-03:30 IST."""
    if dt.hour in {0, 1, 2}:
        return True
    if dt.hour == 23 and dt.minute >= 30:
        return True
    if dt.hour == 3 and dt.minute <= 30:
        return True
    return False


def is_within_rbi_window(dt: datetime) -> bool:
    """Permitted customer outreach hours: 08:00-19:00 IST."""
    return 8 <= dt.hour < 19


def next_safe_retry_time(dt: datetime) -> datetime:
    """Advance timestamp forward out of CBS blackout without ever moving backward."""
    if is_cbs_blackout(dt):
        if dt.hour >= 23:
            next_day = dt + timedelta(days=1)
            return next_day.replace(hour=10, minute=30, second=0, microsecond=0)
        return dt.replace(hour=10, minute=30, second=0, microsecond=0)
    return dt


def next_rbi_window_time(dt: datetime) -> datetime:
    """Advance timestamp forward to next 08:30 IST if outside 08:00-19:00 IST."""
    if is_within_rbi_window(dt):
        return dt
    if dt.hour >= 19:
        next_day = dt + timedelta(days=1)
        return next_day.replace(hour=8, minute=30, second=0, microsecond=0)
    return dt.replace(hour=8, minute=30, second=0, microsecond=0)


def recommend_recovery_window(
    *,
    created_at: datetime,
    failure_category: str,
    method: str,
    attempt: int = 1,
    history: List[Dict[str, Any]] | None = None,
    comm_opt_out: bool = False,
) -> Dict[str, Any]:
    """Compute bounded exponential-backoff / Empirical-Bayes recovery window with explanation."""
    ist_dt = created_at.astimezone(IST) if created_at.tzinfo else created_at.replace(tzinfo=IST)
    hist = history or []
    captured = [h for h in hist if h.get("status") == "captured"]
    days = [datetime.fromtimestamp(h["created_at"], tz=IST).day for h in captured if "created_at" in h]
    modal_day = Counter(days).most_common(1)[0][0] if days else 1

    n_events = len(hist)
    weight = round(n_events / (n_events + 5.0), 4)
    target_day = max(1, min(28, round((1.0 - weight) * 1 + weight * modal_day)))

    if failure_category in ("gateway_error", "network_failure", "bank_downtime"):
        # Bounded exponential backoff in hours for transient infra issues
        delay_hours = min(24, 2 ** (attempt - 1))
        strategy = "bounded_exponential_backoff"
    elif failure_category == "soft_decline":
        days_ahead = (target_day - ist_dt.day) % 28
        delay_hours = max(4, (days_ahead * 24) + (10 - ist_dt.hour)) if attempt == 1 else min(72, 24 * attempt)
        strategy = "empirical_bayes_liquidity_window"
    else:
        delay_hours = 4 * attempt
        strategy = "link_or_manual_followup"

    scheduled = next_safe_retry_time(ist_dt + timedelta(hours=delay_hours))
    comm_window = next_rbi_window_time(scheduled)

    # Prefer low-cost auto-retry / UPI link before voice
    estimated_cost_inr = 0.0 if method in ("card", "upi", "emandate") else 0.25
    explanation = (
        f"Strategy={strategy}; tenure={n_events} (shrinkage_w={weight}); "
        f"modal_day={modal_day} -> target_day={target_day}; "
        f"delay={delay_hours}h; CBS_safe={not is_cbs_blackout(scheduled)}; "
        f"comm_eligible={not comm_opt_out}"
    )

    return {
        "strategy": strategy,
        "tenure": n_events,
        "shrinkage_weight": weight,
        "modal_day": modal_day,
        "target_day": target_day,
        "delay_hours": delay_hours,
        "scheduled_iso": scheduled.isoformat(),
        "comm_window_iso": comm_window.isoformat(),
        "estimated_cost_inr": estimated_cost_inr,
        "cbs_safe": not is_cbs_blackout(scheduled),
        "rbi_window_safe": is_within_rbi_window(comm_window),
        "explanation": explanation,
    }

