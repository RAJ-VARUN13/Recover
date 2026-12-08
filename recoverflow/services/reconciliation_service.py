"""Deterministic transaction reconciliation engine across internal, gateway, settlement, and bank-credit ledgers."""

import csv
import io
import json
import uuid
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from recoverflow.core.exceptions import RecoverFlowError, ResourceNotFoundError
from recoverflow.db.models import ReconciliationBatch, ReconciliationRecord
from recoverflow.services.audit_service import append_audit_entry

VALID_SOURCES = {"internal", "gateway", "settlement", "bank_credit"}


def parse_reconciliation_csv(csv_text: str) -> List[Dict[str, Any]]:
    """Parse and validate CSV rows into structured reconciliation inputs."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    required = {"source_type", "external_ref", "amount_paise"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise RecoverFlowError(
            f"CSV must include columns: {sorted(required)}",
            code="INVALID_RECONCILIATION_CSV",
            status_code=400,
        )

    rows: List[Dict[str, Any]] = []
    for idx, row in enumerate(reader, start=1):
        source = (row.get("source_type") or "").strip().lower()
        if source not in VALID_SOURCES:
            raise RecoverFlowError(
                f"Row {idx}: invalid source_type '{source}'",
                code="INVALID_RECONCILIATION_CSV",
                status_code=400,
            )
        try:
            amount_paise = int(row["amount_paise"])
        except (TypeError, ValueError) as exc:
            raise RecoverFlowError(
                f"Row {idx}: amount_paise must be an integer",
                code="INVALID_RECONCILIATION_CSV",
                status_code=400,
            ) from exc

        rows.append(
            {
                "source_type": source,
                "external_ref": (row.get("external_ref") or "").strip(),
                "payment_id": (row.get("payment_id") or "").strip() or None,
                "order_id": (row.get("order_id") or "").strip() or None,
                "amount_paise": amount_paise,
                "currency": (row.get("currency") or "INR").strip() or "INR",
                "record_status": (row.get("record_status") or "settled").strip().lower() or "settled",
                "settled_at": (row.get("settled_at") or "").strip() or None,
            }
        )
    if not rows:
        raise RecoverFlowError("CSV contains no data rows", code="EMPTY_RECONCILIATION_CSV", status_code=400)
    return rows


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def run_reconciliation_batch(
    db: Session,
    *,
    name: str,
    records: List[Dict[str, Any]],
    amount_tolerance_paise: int = 0,
    settlement_delay_hours: int = 48,
    match_on_order_id: bool = True,
) -> ReconciliationBatch:
    """Compare internal, gateway, settlement, and bank-credit records and store a report."""
    if not records:
        raise RecoverFlowError("Reconciliation batch requires at least one record", code="EMPTY_BATCH", status_code=400)

    batch_id = f"rec_{uuid.uuid4().hex[:12]}"
    rules = {
        "amount_tolerance_paise": amount_tolerance_paise,
        "settlement_delay_hours": settlement_delay_hours,
        "match_on_order_id": match_on_order_id,
    }

    # Index records by source and detect duplicates within the same source
    dup_counter = Counter(
        (r["source_type"], r.get("payment_id") or r.get("order_id") or r["external_ref"])
        for r in records
    )

    by_source: Dict[str, Dict[str, List[Dict[str, Any]]]] = {s: {} for s in VALID_SOURCES}
    for r in records:
        key = r.get("payment_id") or (r.get("order_id") if match_on_order_id else None) or r["external_ref"]
        by_source[r["source_type"]].setdefault(key, []).append(r)

    matched_count = 0
    unmatched_count = 0
    duplicate_count = 0
    discrepancy_count = 0
    pending_settlement_count = 0

    stored_records: List[ReconciliationRecord] = []

    for r in records:
        src = r["source_type"]
        key = r.get("payment_id") or (r.get("order_id") if match_on_order_id else None) or r["external_ref"]
        amt = int(r["amount_paise"])
        rec_status = r.get("record_status", "settled")

        if dup_counter[(src, key)] > 1:
            category = "duplicate_transaction"
            matched_ref = key
            discrepancy = 0
            explanation = f"Duplicate {src} entry for key '{key}' ({dup_counter[(src, key)]} occurrences)."
            duplicate_count += 1
        elif src == "bank_credit":
            gw_matches = by_source["gateway"].get(key, []) + by_source["settlement"].get(key, []) + by_source["internal"].get(key, [])
            if not gw_matches:
                category = "unmatched_bank_credit"
                matched_ref = None
                discrepancy = amt
                explanation = f"Bank credit '{r['external_ref']}' has no matching internal, gateway, or settlement record."
                unmatched_count += 1
            else:
                ref_rec = gw_matches[0]
                diff = abs(amt - int(ref_rec["amount_paise"]))
                if diff == 0:
                    category = "exact_match"
                    matched_ref = ref_rec["external_ref"]
                    discrepancy = 0
                    explanation = f"Bank credit matches {ref_rec['source_type']} '{matched_ref}' exactly."
                    matched_count += 1
                elif diff <= amount_tolerance_paise:
                    category = "partial_match"
                    matched_ref = ref_rec["external_ref"]
                    discrepancy = diff
                    explanation = f"Matched within tolerance ({diff}p <= {amount_tolerance_paise}p)."
                    matched_count += 1
                else:
                    category = "amount_mismatch"
                    matched_ref = ref_rec["external_ref"]
                    discrepancy = amt - int(ref_rec["amount_paise"])
                    explanation = f"Amount mismatch vs {ref_rec['source_type']} '{matched_ref}': delta {discrepancy} paise."
                    discrepancy_count += 1
        else:
            # internal, gateway, or settlement compared against peer sources
            peers = []
            for peer_src in ("internal", "gateway", "settlement", "bank_credit"):
                if peer_src != src:
                    peers.extend(by_source[peer_src].get(key, []))

            if rec_status in ("pending", "delayed") or (
                src in ("internal", "gateway") and not by_source["settlement"].get(key) and not by_source["bank_credit"].get(key) and by_source["gateway"].get(key) and by_source["internal"].get(key)
            ):
                # Check if internal+gateway exist without settlement/bank_credit -> settlement_delay
                category = "settlement_delay"
                matched_ref = key
                discrepancy = 0
                explanation = f"Transaction '{key}' present in {src} without completed settlement/bank credit."
                pending_settlement_count += 1
            elif not peers:
                category = "missing_transaction"
                matched_ref = None
                discrepancy = amt
                explanation = f"No corresponding peer record found for {src} key '{key}'."
                unmatched_count += 1
            else:
                # Check time delay if settled_at timestamps exist
                peer = peers[0]
                diff = abs(amt - int(peer["amount_paise"]))
                t1 = _parse_iso(r.get("settled_at"))
                t2 = _parse_iso(peer.get("settled_at"))
                delayed = bool(t1 and t2 and abs((t1 - t2).total_seconds()) > settlement_delay_hours * 3600)

                if diff > amount_tolerance_paise:
                    category = "amount_mismatch"
                    matched_ref = peer["external_ref"]
                    discrepancy = amt - int(peer["amount_paise"])
                    explanation = f"Amount mismatch vs {peer['source_type']} '{matched_ref}': delta {discrepancy} paise."
                    discrepancy_count += 1
                elif delayed:
                    category = "settlement_delay"
                    matched_ref = peer["external_ref"]
                    discrepancy = 0
                    explanation = f"Settlement timestamp gap exceeds {settlement_delay_hours}h threshold."
                    pending_settlement_count += 1
                elif diff > 0:
                    category = "partial_match"
                    matched_ref = peer["external_ref"]
                    discrepancy = diff
                    explanation = f"Matched {peer['source_type']} '{matched_ref}' within {amount_tolerance_paise}p tolerance."
                    matched_count += 1
                else:
                    category = "exact_match"
                    matched_ref = peer["external_ref"]
                    discrepancy = 0
                    explanation = f"Exact match with {peer['source_type']} '{matched_ref}'."
                    matched_count += 1

        stored_records.append(
            ReconciliationRecord(
                batch_id=batch_id,
                source_type=src,
                external_ref=r["external_ref"],
                payment_id=r.get("payment_id"),
                order_id=r.get("order_id"),
                amount_paise=amt,
                currency=r.get("currency", "INR"),
                record_status=rec_status,
                match_category=category,
                matched_ref=matched_ref,
                discrepancy_paise=discrepancy,
                explanation=explanation,
                raw_json=json.dumps(r, default=str),
            )
        )

    batch = ReconciliationBatch(
        batch_id=batch_id,
        name=name,
        status="completed",
        total_records=len(stored_records),
        matched_count=matched_count,
        unmatched_count=unmatched_count,
        duplicate_count=duplicate_count,
        discrepancy_count=discrepancy_count,
        pending_settlement_count=pending_settlement_count,
        rules_json=json.dumps(rules),
    )
    db.add(batch)
    db.flush()
    db.add_all(stored_records)

    append_audit_entry(
        db,
        case_id=batch_id,
        actor="reconciliation_engine",
        action="reconciliation_completed",
        rule_fired="deterministic_ledger_reconciliation",
        reason=(
            f"Batch '{name}': total={len(stored_records)}, matched={matched_count}, "
            f"unmatched={unmatched_count}, duplicates={duplicate_count}, "
            f"discrepancies={discrepancy_count}, pending={pending_settlement_count}."
        ),
        details=rules,
    )
    db.commit()
    db.refresh(batch)
    return batch


def get_reconciliation_batch(db: Session, batch_id: str) -> ReconciliationBatch:
    batch = db.execute(
        select(ReconciliationBatch).where(ReconciliationBatch.batch_id == batch_id)
    ).scalar_one_or_none()
    if batch is None:
        raise ResourceNotFoundError("ReconciliationBatch", batch_id)
    return batch


def list_reconciliation_batches(db: Session, limit: int = 50) -> List[ReconciliationBatch]:
    return list(
        db.execute(
            select(ReconciliationBatch).order_by(ReconciliationBatch.created_at.desc()).limit(limit)
        ).scalars().all()
    )

