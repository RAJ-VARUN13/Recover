"""Simulation-only voicebot compliance state machine (outbound calling disabled by default)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from recoverflow.core.config import Settings
from recoverflow.core.exceptions import RecoverFlowError
from recoverflow.services.audit_service import append_audit_entry

IST = timezone(timedelta(hours=5, minutes=30))


def _simulate_fsm_turns(
    *,
    scenario_name: str,
    customer_name: str,
    amount_paise: int,
    call_hour_ist: int,
) -> Dict[str, Any]:
    """Run deterministic compliance gate checks for simulated voice outreach."""
    decisions: List[Dict[str, str]] = []

    if not (8 <= call_hour_ist < 19):
        decisions.append({
            "action": "calling_window_check",
            "rule_fired": "rbi_calling_window_08_19_ist",
            "reason": f"Call at {call_hour_ist:02d}:30 IST blocked outside 08:00-19:00 IST window.",
        })
        return {
            "final_state": "CALL_FAILED",
            "sub_reason": "window_violation",
            "decisions": decisions,
        }

    decisions.append({
        "action": "generic_disclosure",
        "rule_fired": "generic_identity_before_rpv",
        "reason": "Disclosed call recording and generic financial entity before Right-Party Verification.",
    })

    if scenario_name == "rpv_failed":
        decisions.append({
            "action": "rpv_check",
            "rule_fired": "rpv_failed_no_debt_disclosure",
            "reason": "Right-party verification failed; terminated call without disclosing debt.",
        })
        return {"final_state": "CALL_FAILED", "sub_reason": "rpv_failed", "decisions": decisions}

    decisions.append({
        "action": "rpv_verified",
        "rule_fired": "rpv_passed_disclose_amount",
        "reason": f"Verified {customer_name}; disclosed pending amount ₹{amount_paise / 100:,.2f}.",
    })

    terminal_map = {
        "human_escalation_requested": ("HUMAN_ESCALATION", "human_escalation", "Transferred to human operator."),
        "dispute_logged": ("DISPUTE_LOGGED", "disputed", "Customer disputed charge; automated outreach paused."),
        "opt_out_callback": ("OPT_OUT_RECORDED", "opted_out", "Customer opted out; added to suppression list."),
    }
    if scenario_name in terminal_map:
        state, sub, msg = terminal_map[scenario_name]
        decisions.append({"action": scenario_name, "rule_fired": sub, "reason": msg})
        return {"final_state": state, "sub_reason": sub, "decisions": decisions}

    decisions.append({
        "action": "complete_call",
        "rule_fired": "payment_link_agreed",
        "reason": "Simulated payment link commitment recorded.",
    })
    return {"final_state": "CALL_COMPLETE", "sub_reason": None, "decisions": decisions}


def run_simulated_voice_flow(
    db: Session,
    *,
    scenario_name: str,
    case_id: str,
    customer_name: str,
    phone: str,
    amount_paise: int,
    settings: Settings,
    call_hour_ist: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute simulated voice compliance flow (live outbound calling disabled)."""
    if settings.enable_outbound_comms:
        raise RecoverFlowError(
            "Live outbound voice calling is disabled unless explicitly authorized.",
            code="OUTBOUND_COMMS_DISABLED",
            status_code=403,
        )

    hour = 11 if call_hour_ist is None else call_hour_ist
    sim = _simulate_fsm_turns(
        scenario_name=scenario_name,
        customer_name=customer_name,
        amount_paise=amount_paise,
        call_hour_ist=hour,
    )

    append_audit_entry(
        db,
        case_id=case_id,
        actor="voice_simulator",
        action="voice_fsm_simulated",
        rule_fired=f"voice_scenario_{scenario_name}",
        reason=f"Simulated voicebot FSM finished in state {sim['final_state']} (mode=simulation_only).",
        details={"final_state": sim["final_state"], "sub_reason": sim["sub_reason"], "simulated": True},
    )
    db.commit()

    return {
        "simulated": True,
        "scenario": scenario_name,
        "case_id": case_id,
        "final_state": sim["final_state"],
        "sub_reason": sim["sub_reason"],
        "decisions": sim["decisions"],
    }
