"""Channel reliability, circuit-breaker state, and simulated degradation service."""

from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from recoverflow.core.exceptions import ResourceNotFoundError
from recoverflow.db.models import ChannelHealthState

DEFAULT_CHANNELS = [
    {
        "rail_id": "hdfc_netbanking",
        "name": "HDFC Bank Netbanking",
        "method": "netbanking",
        "issuer": "HDFC",
        "baseline_sr": 84.0,
        "current_sr": 84.0,
        "avg_latency_ms": 1250,
        "fallback_rail": "upi_intent",
    },
    {
        "rail_id": "sbi_upi",
        "name": "SBI UPI Switch (NPCI)",
        "method": "upi",
        "issuer": "SBI",
        "baseline_sr": 88.0,
        "current_sr": 88.0,
        "avg_latency_ms": 950,
        "fallback_rail": "icici_cards",
    },
    {
        "rail_id": "icici_cards",
        "name": "ICICI Card Gateway",
        "method": "card",
        "issuer": "ICICI",
        "baseline_sr": 91.0,
        "current_sr": 91.0,
        "avg_latency_ms": 820,
        "fallback_rail": "upi_intent",
    },
    {
        "rail_id": "axis_netbanking",
        "name": "Axis Bank Netbanking",
        "method": "netbanking",
        "issuer": "AXIS",
        "baseline_sr": 82.0,
        "current_sr": 82.0,
        "avg_latency_ms": 1400,
        "fallback_rail": "upi_intent",
    },
    {
        "rail_id": "upi_intent",
        "name": "UPI Intent (Multi-PSP)",
        "method": "upi",
        "issuer": "NPCI",
        "baseline_sr": 94.0,
        "current_sr": 94.0,
        "avg_latency_ms": 640,
        "fallback_rail": "icici_cards",
    },
]


def ensure_default_channels(db: Session) -> List[ChannelHealthState]:
    """Seed default simulated channel states if table is empty."""
    existing = list(db.execute(select(ChannelHealthState)).scalars().all())
    if existing:
        return existing

    for item in DEFAULT_CHANNELS:
        db.add(
            ChannelHealthState(
                rail_id=item["rail_id"],
                name=item["name"],
                method=item["method"],
                issuer=item["issuer"],
                status="HEALTHY",
                circuit_state="CLOSED",
                is_degraded=False,
                is_simulated=True,
                current_sr=item["current_sr"],
                baseline_sr=item["baseline_sr"],
                avg_latency_ms=item["avg_latency_ms"],
                failure_streak=0,
                fallback_rail=item["fallback_rail"],
            )
        )
    db.commit()
    return list(db.execute(select(ChannelHealthState)).scalars().all())


def toggle_channel_degradation(
    db: Session,
    *,
    rail_id: str,
    degraded: bool,
    root_cause: Optional[str] = None,
) -> ChannelHealthState:
    """Simulate or clear channel degradation and update circuit-breaker state."""
    ensure_default_channels(db)
    channel = db.execute(
        select(ChannelHealthState).where(ChannelHealthState.rail_id == rail_id)
    ).scalar_one_or_none()
    if channel is None:
        raise ResourceNotFoundError("ChannelHealthState", rail_id)

    channel.is_degraded = degraded
    channel.is_simulated = True
    if degraded:
        channel.status = "DEGRADED"
        channel.circuit_state = "OPEN"
        channel.current_sr = round(channel.baseline_sr * 0.38, 1)
        channel.avg_latency_ms = 8900
        channel.failure_streak = 5
        channel.root_cause = root_cause or "Simulated issuer switch timeout / elevated error rate"
    else:
        channel.status = "HEALTHY"
        channel.circuit_state = "CLOSED"
        channel.current_sr = channel.baseline_sr
        channel.avg_latency_ms = 980
        channel.failure_streak = 0
        channel.root_cause = None

    db.commit()
    db.refresh(channel)
    return channel


def evaluate_channel_for_payment(db: Session, *, method: str, rail: str) -> Dict[str, Any]:
    """Check whether the target payment channel is healthy or needs circuit-breaker failover."""
    channels = ensure_default_channels(db)
    rail_upper = (rail or "").upper()
    method_lower = (method or "").lower()

    matched = next(
        (
            c
            for c in channels
            if c.rail_id == rail.lower() or (c.issuer.upper() == rail_upper and c.method == method_lower)
        ),
        None,
    )
    if matched is None:
        matched = next((c for c in channels if c.method == method_lower), None)

    if matched and (matched.is_degraded or matched.circuit_state == "OPEN"):
        return {
            "healthy": False,
            "rail_id": matched.rail_id,
            "circuit_state": matched.circuit_state,
            "is_simulated": matched.is_simulated,
            "fallback_rail": matched.fallback_rail or "upi_intent",
            "reason": f"Channel {matched.name} circuit {matched.circuit_state} (SR {matched.current_sr}%, {matched.avg_latency_ms}ms).",
        }

    return {
        "healthy": True,
        "rail_id": matched.rail_id if matched else "default",
        "circuit_state": matched.circuit_state if matched else "CLOSED",
        "is_simulated": matched.is_simulated if matched else True,
        "fallback_rail": None,
        "reason": "Primary payment channel healthy.",
    }

