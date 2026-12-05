import asyncio
import io
import json
import pytest
from app.core.events import event_broker


def _create_scoped_key(client, admin_headers, scopes):
    res = client.post(
        "/api/v1/api-keys",
        json={"name": f"Test Key {scopes}", "scopes": scopes},
        headers=admin_headers,
    )
    assert res.status_code == 201
    return res.json()["secret_key"]


def test_ingest_idempotency_and_cross_upload_duplicate(client, admin_headers):
    # API key without ingest:invoice scope must be rejected
    bad_key = _create_scoped_key(client, admin_headers, ["copilot:query"])
    denied = client.post(
        "/api/v1/ingest/invoices",
        json={
            "source_system": "sage-pastel",
            "invoices": [{
                "business_reference": "70084112",
                "business_name": "Blantyre Hardware & Steel Ltd",
                "invoice_number": "INV-2210",
                "transaction_date": "2026-09-05",
                "total_amount": 487350.0,
                "payment_reference": "CHQ-FDH-3301",
                "payment_amount": 487350.0,
                "source_event_id": "evt-001",
            }],
        },
        headers={"X-API-Key": bad_key},
    )
    assert denied.status_code == 403

    # Scoped ingest key succeeds
    ingest_key = _create_scoped_key(client, admin_headers, ["ingest:invoice"])
    payload_1 = {
        "source_system": "sage-pastel",
        "invoices": [{
            "business_reference": "70084112",
            "business_name": "Blantyre Hardware & Steel Ltd",
            "invoice_number": "INV-2210",
            "transaction_date": "2026-09-05",
            "total_amount": 487350.0,
            "payment_reference": "CHQ-FDH-3301",
            "payment_amount": 487350.0,
            "source_event_id": "evt-001",
        }],
    }
    r1 = client.post("/api/v1/ingest/invoices", json=payload_1, headers={"X-API-Key": ingest_key})
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["ingested"] == 1
    assert d1["skipped_retries"] == 0

    # Retrying the exact same source_event_id is idempotently skipped
    r_retry = client.post("/api/v1/ingest/invoices", json=payload_1, headers={"X-API-Key": ingest_key})
    assert r_retry.status_code == 201
    assert r_retry.json()["ingested"] == 0
    assert r_retry.json()["skipped_retries"] == 1

    # A NEW event 14 days later with the same invoice number INV-2210 MUST be caught across uploads!
    payload_2 = {
        "source_system": "sage-pastel",
        "invoices": [{
            "business_reference": "70084112",
            "business_name": "Blantyre Hardware & Steel Ltd",
            "invoice_number": "INV-2210",
            "transaction_date": "2026-09-19",
            "total_amount": 487350.0,
            "payment_reference": "CHQ-FDH-3355",
            "payment_amount": 487350.0,
            "source_event_id": "evt-002",
        }],
    }
    r2 = client.post("/api/v1/ingest/invoices", json=payload_2, headers={"X-API-Key": ingest_key})
    assert r2.status_code == 201
    d2 = r2.json()
    assert d2["ingested"] == 1
    assert d2["flagged"] == 1
    alert_types = [a["anomaly_type"] for a in d2["results"][0]["alerts"]]
    assert "Duplicate Invoice Number Detected" in alert_types

    # Connected sources reports sage-pastel
    src_res = client.get("/api/v1/ingest/sources", headers=admin_headers)
    assert src_res.status_code == 200
    names = [s["source_system"] for s in src_res.json()["sources"]]
    assert "sage-pastel" in names


def test_event_broker_pub_sub():
    async def _run():
        q = event_broker.subscribe("user-sse-test")
        try:
            delivered = event_broker.publish("user-sse-test", {"type": "transaction", "invoice_number": "INV-SSE-1"})
            assert delivered == 1
            ev = await asyncio.wait_for(q.get(), timeout=1.0)
            assert ev["invoice_number"] == "INV-SSE-1"
        finally:
            event_broker.unsubscribe("user-sse-test", q)
            assert event_broker.subscriber_count("user-sse-test") == 0

    asyncio.run(_run())


def test_alert_disposition_suppression_and_rule_precision(client, admin_headers):
    # Create an invoice with a payment discrepancy (RULE-PAY-004)
    tx_res = client.post(
        "/api/v1/transactions",
        json={
            "business_reference": "CASTEL-MW-01",
            "business_name": "Castel Malawi Ltd",
            "invoice_number": "INV-CASTEL-101",
            "total_amount": 362450.0,
            "payment_reference": "RTGS-4410",
            "payment_amount": 235300.0,
            "auto_detect": True,
        },
        headers=admin_headers,
    )
    assert tx_res.status_code == 201

    alerts_res = client.get("/api/v1/alerts?search=INV-CASTEL-101", headers=admin_headers)
    assert alerts_res.status_code == 200
    pay_alerts = [a for a in alerts_res.json() if a["anomaly_type"] == "Invoice and Payment Amount Discrepancy"]
    assert len(pay_alerts) == 1
    alert_id = pay_alerts[0]["id"]

    # Closing without a disposition must fail (400)
    bad_close = client.patch(f"/api/v1/alerts/{alert_id}", json={"alert_status": "Dismissed"}, headers=admin_headers)
    assert bad_close.status_code == 400

    # Mark False Positive and suppress this rule for Castel Malawi for 90 days
    good_close = client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={
            "alert_status": "Dismissed",
            "disposition": "False Positive",
            "disposition_reason": "Castel pays in two agreed instalments",
            "suppress_for_vendor": True,
            "suppress_days": 90,
        },
        headers=admin_headers,
    )
    assert good_close.status_code == 200
    assert good_close.json()["disposition"] == "False Positive"

    # Next instalment invoice for Castel should NOT raise Payment Discrepancy
    tx2_res = client.post(
        "/api/v1/transactions",
        json={
            "business_reference": "CASTEL-MW-01",
            "business_name": "Castel Malawi Ltd",
            "invoice_number": "INV-CASTEL-102",
            "total_amount": 380450.0,
            "payment_reference": "RTGS-4499",
            "payment_amount": 200000.0,
            "auto_detect": True,
        },
        headers=admin_headers,
    )
    assert tx2_res.status_code == 201
    alerts_2 = client.get("/api/v1/alerts?search=INV-CASTEL-102", headers=admin_headers).json()
    assert not any(a["anomaly_type"] == "Invoice and Payment Amount Discrepancy" for a in alerts_2)

    # Suppression hit counter must be incremented
    sups = client.get("/api/v1/alerts/suppressions", headers=admin_headers).json()["suppressions"]
    castel_sup = [s for s in sups if s["business_reference"] == "CASTEL-MW-01"][0]
    assert castel_sup["suppressed_hits"] >= 1

    # Rule precision endpoint reports the False Positive
    prec = client.get("/api/v1/model/rule-precision", headers=admin_headers)
    assert prec.status_code == 200
    pay_rule_metric = [r for r in prec.json()["rules"] if r["anomaly_type"] == "Invoice and Payment Amount Discrepancy"][0]
    assert pay_rule_metric["false_positives"] >= 1
    assert pay_rule_metric["precision_pct"] is not None

    # Revoke suppression
    rev = client.delete(f"/api/v1/alerts/suppressions/{castel_sup['id']}", headers=admin_headers)
    assert rev.status_code == 200


def test_tunable_rule_thresholds(client, admin_headers):
    # Disable RULE-ROUND-AMOUNT-011 via settings
    curr = client.get("/api/v1/settings", headers=admin_headers).json()
    curr["disabled_rules"] = ["RULE-ROUND-AMOUNT-011"]
    upd = client.put("/api/v1/settings", json=curr, headers=admin_headers)
    assert upd.status_code == 200
    assert "RULE-ROUND-AMOUNT-011" in upd.json()["disabled_rules"]

    tx_res = client.post(
        "/api/v1/transactions",
        json={
            "business_reference": "ROUND-TEST-01",
            "business_name": "Round Test Supplier",
            "invoice_number": "INV-ROUND-OFF-1",
            "total_amount": 500000.0,
            "payment_reference": "EFT-RND-1",
            "payment_amount": 500000.0,
            "auto_detect": True,
        },
        headers=admin_headers,
    )
    assert tx_res.status_code == 201
    alerts = client.get("/api/v1/alerts?search=INV-ROUND-OFF-1", headers=admin_headers).json()
    assert not any(a["anomaly_type"] == "Unitemized Round-Amount Invoice Manipulation" for a in alerts)

    # Reset settings to defaults so other tests aren't affected
    reset = client.post("/api/v1/settings/reset", headers=admin_headers)
    assert reset.status_code == 200
    assert reset.json()["disabled_rules"] == []


def test_bank_statement_reconciliation_full_flow(client, admin_headers):
    # Seed 4 ledger invoices in September 2026:
    # 1. Exact reference + amount match (Illovo)
    # 2. Reference match but bank amount differs -> RECON-002 (Castel)
    # 3. Reference match but different payee in bank narrative -> RECON-004 (Press Corp)
    # 4. Paid in ledger, NO bank debit at all -> RECON-001 ghost payment (Ghost Logistics)
    # 5. Amount + date + fuzzy vendor match without reference (Pass 2: Airtel)
    invoices = [
        ("ILLOVO-01", "Illovo Sugar Malawi Plc", "INV-B-01", "2026-09-04", 487350.0, "EFT-NBM-8812", 487350.0),
        ("CASTEL-02", "Castel Malawi Ltd", "INV-B-02", "2026-09-08", 362450.0, "RTGS-4410", 362450.0),
        ("PRESS-03", "Press Corporation Plc", "INV-B-03", "2026-09-10", 215800.0, "EFT-NBM-9001", 215800.0),
        ("GHOST-04", "Ghost Logistics Ltd", "INV-B-04", "2026-09-12", 640200.0, "CHQ-FAKE-999", 640200.0),
        ("AIRTEL-05", "Airtel Malawi Plc", "INV-B-05", "2026-09-14", 198750.0, None, 198750.0),
    ]
    for biz_ref, biz_name, inv_no, dt, tot, pay_ref, pay_amt in invoices:
        r = client.post(
            "/api/v1/transactions",
            json={
                "business_reference": biz_ref,
                "business_name": biz_name,
                "invoice_number": inv_no,
                "transaction_date": dt,
                "total_amount": tot,
                "payment_reference": pay_ref,
                "payment_amount": pay_amt,
                "auto_detect": False,
            },
            headers=admin_headers,
        )
        assert r.status_code == 201

    # Upload bank statement CSV with realistic headers + 1 unsupported bank debit (RECON-005)
    csv_body = (
        "Value Date,Particulars,Cheque No,Withdrawal,Deposit\n"
        "2026-09-04,ILLOVO SUGAR MALAWI PLC EFT-NBM-8812,EFT-NBM-8812,\"487,350.00\",\n"
        "2026-09-08,CASTEL MALAWI LTD RTGS-4410,RTGS-4410,\"310,000.00\",\n"
        "2026-09-10,UNKNOWN SHELL TRADING ACCOUNT,EFT-NBM-9001,\"215,800.00\",\n"
        "2026-09-15,AIRTEL MALAWI CORPORATE SETTLEMENT,AUTO-771,\"198,750.00\",\n"
        "2026-09-18,CASH WITHDRAWAL UNSUPPORTED,ATM-9912,\"750,000.00\",\n"
    )
    upload_res = client.post(
        "/api/v1/reconciliation/statements",
        files={"file": ("nbm_sep_2026.csv", io.BytesIO(csv_body.encode("utf-8")), "text/csv")},
        data={"bank_name": "National Bank of Malawi", "account_number": "1002348811", "auto_reconcile": "true"},
        headers=admin_headers,
    )
    assert upload_res.status_code == 201
    body = upload_res.json()
    stmt_id = body["statement"]["id"]
    recon = body["reconciliation"]
    assert recon["total_debit_lines"] == 5
    assert recon["matched_lines"] >= 3  # Illovo (Pass 1), Press (Pass 1), Airtel (Pass 2)
    assert recon["unmatched_bank_lines"] == 1  # ATM-9912 unsupported debit
    assert recon["alerts_raised"] >= 3  # RECON-001 (Ghost), RECON-002 (Castel variance), RECON-004 (Press payee mismatch)

    # Check statement detail includes RECON-005 unsupported bank exception
    detail = client.get(f"/api/v1/reconciliation/statements/{stmt_id}", headers=admin_headers).json()
    assert len(detail["unsupported_bank_exceptions"]) == 1
    assert detail["unsupported_bank_exceptions"][0]["rule_id"] == "RECON-005"

    # Manual match + unmatch flow
    unmatched_line_id = detail["unsupported_bank_exceptions"][0]["bank_line_id"]
    unmatched_tx_id = detail["unmatched_ledger"][0]["id"]
    m_res = client.post(
        "/api/v1/reconciliation/match",
        json={"bank_line_id": unmatched_line_id, "transaction_id": unmatched_tx_id},
        headers=admin_headers,
    )
    assert m_res.status_code == 200
    u_res = client.post(f"/api/v1/reconciliation/unmatch/{unmatched_line_id}", headers=admin_headers)
    assert u_res.status_code == 200
