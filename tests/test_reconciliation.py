"""Tests for deterministic transaction reconciliation engine and CSV ingestion/export."""

from fastapi.testclient import TestClient


def test_reconciliation_detects_all_exception_categories(client: TestClient) -> None:
    records = [
        # 1. Exact match (internal + gateway + settlement)
        {"source_type": "internal", "external_ref": "int_1", "payment_id": "pay_1", "amount_paise": 10000, "settled_at": "2026-12-01T10:00:00+00:00"},
        {"source_type": "gateway", "external_ref": "gw_1", "payment_id": "pay_1", "amount_paise": 10000, "settled_at": "2026-12-01T10:05:00+00:00"},
        {"source_type": "settlement", "external_ref": "stl_1", "payment_id": "pay_1", "amount_paise": 10000, "settled_at": "2026-12-01T12:00:00+00:00"},
        # 2. Partial match within 100p tolerance
        {"source_type": "internal", "external_ref": "int_2", "payment_id": "pay_2", "amount_paise": 20000},
        {"source_type": "settlement", "external_ref": "stl_2", "payment_id": "pay_2", "amount_paise": 19950},
        # 3. Amount mismatch beyond tolerance
        {"source_type": "internal", "external_ref": "int_3", "payment_id": "pay_3", "amount_paise": 30000},
        {"source_type": "settlement", "external_ref": "stl_3", "payment_id": "pay_3", "amount_paise": 25000},
        # 4. Duplicate internal transaction
        {"source_type": "internal", "external_ref": "int_4a", "payment_id": "pay_dup", "amount_paise": 5000},
        {"source_type": "internal", "external_ref": "int_4b", "payment_id": "pay_dup", "amount_paise": 5000},
        # 5. Missing peer record
        {"source_type": "internal", "external_ref": "int_5", "payment_id": "pay_missing", "amount_paise": 8000},
        # 6. Settlement delay (internal + gateway present, no settlement)
        {"source_type": "internal", "external_ref": "int_6", "payment_id": "pay_delay", "amount_paise": 9000},
        {"source_type": "gateway", "external_ref": "gw_6", "payment_id": "pay_delay", "amount_paise": 9000},
        # 7. Unmatched bank credit
        {"source_type": "bank_credit", "external_ref": "utr_999", "payment_id": "pay_orphan", "amount_paise": 12000},
    ]

    res = client.post(
        "/api/v1/reconciliation/batches",
        json={
            "name": "December Daily Recon",
            "records": records,
            "amount_tolerance_paise": 100,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_records"] == len(records)
    assert body["matched_count"] >= 4
    assert body["duplicate_count"] == 2
    assert body["discrepancy_count"] == 2
    assert body["pending_settlement_count"] == 2
    assert body["unmatched_count"] == 2

    categories = {r["match_category"] for r in body["records"]}
    assert {
        "exact_match",
        "partial_match",
        "amount_mismatch",
        "duplicate_transaction",
        "missing_transaction",
        "settlement_delay",
        "unmatched_bank_credit",
    }.issubset(categories)

    export = client.get(f"/api/v1/reconciliation/batches/{body['batch_id']}/export")
    assert export.status_code == 200
    assert "text/csv" in export.headers["content-type"]
    assert "unmatched_bank_credit" in export.text


def test_reconciliation_csv_upload_and_validation(client: TestClient) -> None:
    csv_ok = (
        "source_type,external_ref,payment_id,order_id,amount_paise,record_status\n"
        "internal,int_10,pay_10,ord_10,45000,settled\n"
        "bank_credit,utr_10,pay_10,ord_10,45000,settled\n"
    )
    res = client.post(
        "/api/v1/reconciliation/batches",
        json={"name": "CSV Upload Batch", "csv_content": csv_ok},
    )
    assert res.status_code == 200
    assert res.json()["matched_count"] == 2

    bad = client.post(
        "/api/v1/reconciliation/batches",
        json={"name": "Bad CSV", "csv_content": "source_type,external_ref\ninternal,1\n"},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "INVALID_RECONCILIATION_CSV"

