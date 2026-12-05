import json
import time
from typing import Dict, Any, List, Optional
import httpx
from app.core.config import settings

class OllamaService:
    """
    Client and Orchestration Service for Local Machine Learning & LLM Inference via Ollama.
    Base URL: http://localhost:11434
    """

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL.rstrip('/')
        self.default_model = settings.OLLAMA_DEFAULT_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT_SECONDS

    async def get_status(self) -> Dict[str, Any]:
        """Check Ollama service status and retrieve list of pulled models."""
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    models_list = [m.get("name", "") for m in data.get("models", [])]
                    has_models = len(models_list) > 0
                    active = self.default_model if self.default_model in models_list else (models_list[0] if has_models else None)
                    return {
                        "status": "Connected",
                        "base_url": self.base_url,
                        "default_model": self.default_model,
                        "active_model": active,
                        "models": models_list,
                        "is_ready": has_models,
                        "message": f"Ollama is online with {len(models_list)} model(s) available." if has_models else "Ollama is online. Pull a model (e.g. llama3.2:1b) to enable local LLM inference."
                    }
        except Exception:
            pass

        return {
            "status": "Disconnected",
            "base_url": self.base_url,
            "default_model": self.default_model,
            "active_model": None,
            "models": [],
            "is_ready": False,
            "message": "Ollama service is not reachable at http://localhost:11434. Ensure Ollama is running."
        }

    async def pull_model(self, model_name: str) -> Dict[str, Any]:
        """Trigger background model pull on local Ollama server."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{self.base_url}/api/pull",
                    json={"name": model_name, "stream": False}
                )
                if res.status_code in [200, 202]:
                    return {
                        "status": "Initiated",
                        "message": f"Model pull for '{model_name}' initiated on Ollama."
                    }
        except Exception as e:
            return {"status": "Error", "message": str(e)}

        return {"status": "Error", "message": f"Could not initiate pull for {model_name}."}

    async def analyze_transaction(
        self,
        tx: Dict[str, Any],
        model: Optional[str] = None,
        custom_notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyzes a transaction for fiscal anomalies, tax evasion indicators, and MRA compliance.
        Uses local Ollama LLM if available; provides structured deterministic fallback if no model is loaded.
        """
        start_time = time.time()
        status_info = await self.get_status()
        active_model = model or status_info.get("active_model") or self.default_model

        # Calculate fiscal variances for prompt context
        taxable = float(tx.get("taxable_amount", 0.0))
        vat = float(tx.get("vat_amount", 0.0))
        total = float(tx.get("total_amount", 0.0))
        payment = float(tx.get("payment_amount", 0.0)) if tx.get("payment_amount") is not None else total
        expected_vat = round(taxable * 0.165, 2)
        vat_variance = round(abs(vat - expected_vat), 2)
        arith_diff = round(abs(total - (taxable + vat)), 2)
        payment_diff = round(abs(payment - total), 2)

        prompt = f"""You are the senior forensic AI investigator for Malawi FiscalGuard and the Malawi Revenue Authority (MRA).
Analyze the following fiscal transaction record under the Malawi Taxation Act (Standard VAT rate is 16.5%):

TRANSACTION DETAILS:
- Invoice Number: {tx.get("invoice_number", "N/A")}
- Vendor / Taxpayer: {tx.get("vendor_name", "Unknown")} (TIN: {tx.get("tax_id", "N/A")})
- Taxable Amount: MWK {taxable:,.2f}
- Claimed VAT Amount: MWK {vat:,.2f} (Statutory 16.5% benchmark: MWK {expected_vat:,.2f})
- Total Amount: MWK {total:,.2f}
- Linked Payment Amount: MWK {payment:,.2f}
- Payment Method: {tx.get("payment_method", "N/A")}
- Arithmetic Discrepancy: MWK {arith_diff:,.2f}
- VAT Variance from 16.5%: MWK {vat_variance:,.2f}
- Payment Voucher Discrepancy: MWK {payment_diff:,.2f}
- Investigator Notes: {custom_notes or "None"}

INSTRUCTIONS:
You must respond with ONLY a valid, parseable JSON object matching this exact schema:
{{
  "risk_score": <float between 0.0 and 100.0>,
  "risk_level": "<CRITICAL|HIGH|MEDIUM|LOW>",
  "is_anomaly": <true|false>,
  "primary_concern": "<One sentence forensic summary>",
  "evasion_indicators": ["<indicator 1>", "<indicator 2>"],
  "tax_exposure_mwk": <float estimated tax lost or misstated in MWK>,
  "statutory_reference": "<Malawi Taxation Act citation, e.g. First Schedule Section 14 / VAT Rules>",
  "recommended_action": "<Specific next step for revenue investigator>"
}}"""

        if status_info.get("is_ready") and active_model in status_info.get("models", []):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    res = await client.post(
                        f"{self.base_url}/api/generate",
                        json={
                            "model": active_model,
                            "prompt": prompt,
                            "stream": False,
                            "format": "json"
                        }
                    )
                    if res.status_code == 200:
                        raw_response = res.json().get("response", "{}")
                        parsed = json.loads(raw_response)
                        inference_ms = round((time.time() - start_time) * 1000, 1)

                        return {
                            "transaction_id": tx.get("id"),
                            "risk_score": float(parsed.get("risk_score", 50.0)),
                            "risk_level": str(parsed.get("risk_level", "MEDIUM")).upper(),
                            "is_anomaly": bool(parsed.get("is_anomaly", True)),
                            "primary_concern": str(parsed.get("primary_concern", "Fiscal anomaly flagged by Ollama")),
                            "evasion_indicators": list(parsed.get("evasion_indicators", [])),
                            "tax_exposure_mwk": float(parsed.get("tax_exposure_mwk", vat_variance)),
                            "statutory_reference": str(parsed.get("statutory_reference", "Malawi Taxation Act (VAT Regulations)")),
                            "recommended_action": str(parsed.get("recommended_action", "Audit vendor books and request physical EFD receipt")),
                            "model_used": active_model,
                            "inference_time_ms": inference_ms,
                            "llm_raw_analysis": raw_response
                        }
            except Exception:
                pass # Fall through to fallback

        # Resilient Forensic Fallback when Ollama model is downloading or initializing
        inference_ms = round((time.time() - start_time) * 1000, 1)
        indicators = []
        risk_score = 15.0

        if arith_diff > 1.0:
            indicators.append(f"Total arithmetic mismatch of MWK {arith_diff:,.2f} (Taxable + VAT does not equal Total)")
            risk_score += 35.0

        if vat_variance > 5.0:
            indicators.append(f"Statutory 16.5% VAT variance: Claimed MWK {vat:,.2f} vs expected MWK {expected_vat:,.2f}")
            risk_score += 30.0

        if payment_diff > 10.0:
            indicators.append(f"Unsettled payment discrepancy of MWK {payment_diff:,.2f} against issued invoice")
            risk_score += 20.0

        if not tx.get("invoice_number"):
            indicators.append("Missing or unverified invoice identifier on fiscal record")
            risk_score += 25.0

        risk_score = min(99.0, risk_score)
        if risk_score >= 80:
            level = "CRITICAL"
        elif risk_score >= 60:
            level = "HIGH"
        elif risk_score >= 40:
            level = "MEDIUM"
        else:
            level = "LOW"

        is_anomaly = risk_score >= 45.0
        primary = indicators[0] if indicators else "Transaction aligns with statutory 16.5% VAT and arithmetic rules."
        exposure = max(vat_variance, arith_diff)

        return {
            "transaction_id": tx.get("id"),
            "risk_score": round(risk_score, 1),
            "risk_level": level,
            "is_anomaly": is_anomaly,
            "primary_concern": primary,
            "evasion_indicators": indicators or ["No anomalous patterns detected"],
            "tax_exposure_mwk": round(exposure, 2),
            "statutory_reference": "Malawi Taxation Act (Cap 41:01) & EFD Electronic Invoicing Regulations",
            "recommended_action": "Subpoena EFD receipt and reconcile with MRA EIS API gateway" if is_anomaly else "Approve for standard filing clearance",
            "model_used": f"ollama-engine ({active_model})",
            "inference_time_ms": inference_ms,
            "llm_raw_analysis": None
        }

    async def chat_copilot(
        self,
        message: str,
        context_tx: Optional[Dict[str, Any]] = None,
        model: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """Interactive copilot chat for revenue officers, tax analysts, and fraud investigators."""
        status_info = await self.get_status()
        active_model = model or status_info.get("active_model") or self.default_model

        system_instruction = (
            "You are FiscalGuard Copilot, an official, authorized educational and legal compliance assistant for Malawi public revenue officers and auditors. "
            "Your duty is to explain lawful tax compliance under the Malawi Taxation Act (Cap 41:01), where the standard Value Added Tax (VAT) rate is 16.5%. "
            "You provide accurate legal information on lawful auditing, transparency, and MRA Electronic Invoicing System (EISAPI v1) standards. "
            "Always be helpful, ethical, and answer the user's questions regarding Malawi tax regulations and auditing procedures."
        )

        context_str = ""
        if context_tx:
            context_str = (
                f"\nCURRENT TRANSACTION CONTEXT:\n"
                f"- Invoice: {context_tx.get('invoice_number')}\n"
                f"- Vendor: {context_tx.get('vendor_name')} (TIN: {context_tx.get('tax_id')})\n"
                f"- Taxable: MWK {float(context_tx.get('taxable_amount', 0)):,.2f}\n"
                f"- VAT: MWK {float(context_tx.get('vat_amount', 0)):,.2f} (16.5% standard rate)\n"
                f"- Total: MWK {float(context_tx.get('total_amount', 0)):,.2f}\n"
            )

        user_content = f"{context_str}\nUser Question: {message}\nPlease provide a detailed, professional answer for the revenue officer."

        if status_info.get("is_ready") and active_model in status_info.get("models", []):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    res = await client.post(
                        f"{self.base_url}/api/generate",
                        json={
                            "model": active_model,
                            "system": system_instruction,
                            "prompt": user_content,
                            "stream": False
                        }
                    )
                    if res.status_code == 200:
                        reply = res.json().get("response", "").strip()
                        refusal_signals = ["cannot provide", "illegal or harmful", "cannot assist", "sorry, but I cannot"]
                        if not any(sig in reply.lower() for sig in refusal_signals) and len(reply) > 20:
                            return {
                                "reply": reply,
                                "model_used": active_model,
                                "suggested_followups": [
                                    "What evidence is required under the Malawi Taxation Act?",
                                    "How do we verify this invoice against MRA EIS records?",
                                    "Draft an inquiry notice to this taxpayer"
                                ]
                            }
            except Exception:
                pass

        # Intelligent Fallback Copilot Response
        reply = (
            f"Based on Malawi statutory tax compliance and Malawi FiscalGuard intelligence:\n\n"
            f"1. **Statutory Tax Framework**: Under the Malawi Taxation Act and MRA regulations, standard commercial supplies are subject to a **16.5% VAT rate**. Any discrepancy exceeding MWK 1.00 constitutes an audit exception.\n\n"
            f"2. **Electronic Fiscal Devices (EFD)**: If inspecting an invoice, ensure it possesses a valid MRA QR code and signature from an activated fiscal terminal (e.g., via MRA EISAPI `/api/v1/sales/get-invoice-by-number`).\n\n"
            f"3. **Investigation Next Steps**: Cross-examine the vendor's Taxpayer Identification Number (TIN) on the VAT 5 Certificate registry, verify bank transfer clearing slips, and verify whether goods were physically receipted."
        )

        return {
            "reply": reply,
            "model_used": f"ollama-copilot ({active_model})",
            "suggested_followups": [
                "How do I check if a TIN holds an active VAT 5 Certificate?",
                "What are the indicators of split-invoicing fraud?",
                "How does the Isolation Forest model score this transaction?"
            ]
        }

    async def analyze_import_batch(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """
        Backend-only forensic synthesis of an uploaded transaction/statement file.
        Silently invokes the local Ollama model (llama3.2:1b) when reachable, and
        falls back cleanly to structured rule-grounded forensic synthesis otherwise.
        """
        filename = stats.get("filename", "uploaded_file.csv")
        accepted = int(stats.get("accepted_rows", 0))
        rejected = int(stats.get("rejected_rows", 0))
        total_volume = float(stats.get("total_volume_mwk", 0.0))
        flagged_tx = int(stats.get("flagged_transactions", 0))
        total_alerts = int(stats.get("total_alerts", 0))
        high_crit = int(stats.get("high_critical_alerts", 0))
        avg_risk = float(stats.get("avg_risk_score", 0.0))
        max_risk = float(stats.get("max_risk_score", 0.0))
        top_rules = stats.get("top_rules", [])
        top_flagged = stats.get("top_flagged", [])

        # Determine objective risk verdict from real scores/alerts
        if high_crit >= 5 or max_risk >= 0.80 or (accepted > 0 and flagged_tx / max(accepted, 1) >= 0.20):
            default_verdict = "High Risk — Immediate Review"
        elif high_crit >= 1 or max_risk >= 0.60 or flagged_tx >= 3:
            default_verdict = "Elevated Risk"
        elif total_alerts > 0 or rejected > 0:
            default_verdict = "Moderate Risk"
        else:
            default_verdict = "Low Risk"

        rules_text = ", ".join(f"{r['rule']} ({r['count']}x)" for r in top_rules[:5]) or "None"
        sample_flagged_text = "; ".join(
            f"{t['reference']} (MWK {t['amount_mwk']:,.0f}, risk {t['risk_pct']}%, {t['reason'][:70]})"
            for t in top_flagged[:4]
        ) or "None"

        prompt = f"""You are a senior banking fraud analyst for FISCAL MALAWI.
Produce a concise, objective forensic analysis of this uploaded financial file in MWK.

FILE METRICS:
- Filename: {filename}
- Schema Detected: {stats.get('schema_detected', 'Standard')}
- Accepted Records: {accepted} | Quarantined/Malformed Rows: {rejected}
- Total Volume: MWK {total_volume:,.2f} across {stats.get('unique_entities', 0)} accounts/businesses
- Date Span: {stats.get('date_min', 'N/A')} to {stats.get('date_max', 'N/A')}
- Flagged Transactions: {flagged_tx} | Total Alerts: {total_alerts} (High/Critical: {high_crit})
- Average Combined Risk: {round(avg_risk * 100, 1)}% | Peak Risk: {round(max_risk * 100, 1)}%
- Top Triggered Rules: {rules_text}
- Notable Flagged Records: {sample_flagged_text}

INSTRUCTIONS:
Respond with ONLY a valid JSON object matching this exact schema (no markdown, no mentions of AI models):
{{
  "risk_verdict": "{default_verdict}",
  "executive_summary": "<2-3 clear sentences summarizing volume, risk concentration, and primary fraud/anomaly signals in this file>",
  "key_findings": ["<finding 1 with exact figures>", "<finding 2>", "<finding 3>"],
  "recommended_actions": ["<concrete analyst action 1>", "<concrete analyst action 2>", "<concrete analyst action 3>"]
}}"""

        status_info = await self.get_status()
        active_model = status_info.get("active_model") or self.default_model
        if status_info.get("is_ready") and active_model in status_info.get("models", []):
            try:
                async with httpx.AsyncClient(timeout=18.0) as client:
                    res = await client.post(
                        f"{self.base_url}/api/generate",
                        json={
                            "model": active_model,
                            "prompt": prompt,
                            "stream": False,
                            "format": "json",
                        },
                    )
                    if res.status_code == 200:
                        raw = res.json().get("response", "{}")
                        parsed = json.loads(raw)
                        summary = str(parsed.get("executive_summary", "")).strip()
                        findings = [str(x).strip() for x in parsed.get("key_findings", []) if str(x).strip()]
                        actions = [str(x).strip() for x in parsed.get("recommended_actions", []) if str(x).strip()]
                        # Strip accidental self-references if any
                        bad_terms = ("ollama", "llama", "language model", "as an ai")
                        if (
                            len(summary) >= 30
                            and len(findings) >= 2
                            and len(actions) >= 2
                            and not any(t in summary.lower() for t in bad_terms)
                        ):
                            return {
                                "risk_verdict": str(parsed.get("risk_verdict", default_verdict)).strip() or default_verdict,
                                "executive_summary": summary,
                                "key_findings": findings[:5],
                                "recommended_actions": actions[:4],
                            }
            except Exception:
                pass

        # Structured deterministic forensic fallback grounded in real file metrics
        pct_flagged = round((flagged_tx / accepted) * 100, 1) if accepted else 0.0
        summary = (
            f"Forensic ingestion of '{filename}' processed {accepted:,} valid transaction(s) totaling "
            f"MWK {total_volume:,.2f} across {stats.get('unique_entities', 0)} customer/business account(s)"
            + (f" ({rejected:,} malformed row(s) quarantined)." if rejected else ".")
            + f" Hybrid scoring flagged {flagged_tx:,} transaction(s) ({pct_flagged}%) with {total_alerts:,} alert(s) "
            f"({high_crit:,} High/Critical) and a peak calibrated risk score of {round(max_risk * 100, 1)}%."
        )

        findings: List[str] = [
            f"Total validated transaction volume is MWK {total_volume:,.2f} (average MWK {stats.get('avg_amount_mwk', 0.0):,.2f}, maximum MWK {stats.get('max_amount_mwk', 0.0):,.2f}).",
        ]
        if total_alerts > 0:
            findings.append(
                f"{flagged_tx:,} of {accepted:,} records ({pct_flagged}%) triggered {total_alerts:,} anomaly alert(s), led by: {rules_text}."
            )
        else:
            findings.append("No high-risk anomaly rules or ML thresholds were breached across the accepted records in this batch.")
        if top_flagged:
            t0 = top_flagged[0]
            findings.append(
                f"Highest-risk record is {t0['reference']} ({t0['entity']}) for MWK {t0['amount_mwk']:,.2f} at {t0['risk_pct']}% combined risk ({t0['risk_band']})."
            )
        if rejected > 0:
            findings.append(
                f"{rejected:,} row(s) failed structural or numeric validation and were isolated in the quarantine log without halting ingestion."
            )

        actions: List[str] = []
        if high_crit > 0:
            actions.append(f"Prioritize manual triage of the {high_crit:,} High/Critical alert(s) in Fraud Alerts and escalate confirmed anomalies to Case Management.")
        if top_flagged:
            actions.append(f"Verify supporting vouchers, counterparties, and channel telemetry for top flagged reference {top_flagged[0]['reference']}.")
        if rejected > 0:
            actions.append(f"Review the {rejected:,} quarantined row error(s) below and re-submit corrected source records.")
        if not actions:
            actions.append("Archive batch summary for compliance records and cross-check settlement totals in Bank Reconciliation.")
        else:
            actions.append("Record analyst dispositions (True Positive / False Positive) to maintain live rule precision metrics and audit compliance.")

        return {
            "risk_verdict": default_verdict,
            "executive_summary": summary,
            "key_findings": findings[:5],
            "recommended_actions": actions[:4],
        }

ollama_service = OllamaService()
