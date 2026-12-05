# Invoice Fraud Detection Methodology & Implementation Guide
## Synthesis of Elvis Opoku's Ledger Matrix, Dhanyaa's Supervised Classifier, & Malawi FiscalGuard

### 1. Executive Summary
Malawi FiscalGuard's Fraud Analytics subsystem synthesizes the empirical invoice fraud detection methodologies popularized by **Elvis Opoku** (`Invoice-Fraud-Detection`) and **Dhanyaa** (`Invoice_fraud_detection`) with the statutory mandates of the **Malawi Taxation Act** (16.5% Standard VAT), real-time electronic fiscal device (EFD) validation through **MRA EISAPI v1** (`https://eis-api.mra.mw`), and global transaction benchmarks from the **UCI Online Retail II dataset**.

By combining deterministic statutory boundary checks, unsupervised novelty detection (Isolation Forest), supervised decision trees (Random Forest), and local sovereign generative AI reasoning powered by **Ollama (`llama3.2:1b`)**, the system detects fraudulent billing, phantom invoicing, round-amount fabrication, baseline Z-score spikes, and VAT skimming with zero external cloud data leakage.

---

### 2. Multi-Methodology Architectural Synthesis

| Dimension | Elvis Opoku Architecture | Dhanyaa24 Supervised Model | Malawi FiscalGuard Integrated Stack |
| :--- | :--- | :--- | :--- |
| **Model Type** | Rule Composite Scoring & IQR Outliers | Random Forest Classifier (`n_estimators=100`, balanced) | **Hybrid Multi-Engine**: 11 Deterministic Rules + Unsupervised Isolation Forest + Supervised Random Forest + Ollama AI Copilot |
| **Feature Extraction** | Credit ratios, Weekend orders, Duplicate keys | `amount`, `is_round_amount`, `amount_num_digits`, `vendor_freq`, `amount_zscore` | Normalized 5-dimensional feature vector + 16.5% VAT variance + EFD status |
| **Round Number Checks** | Basic amount thresholds | `amt % 100 == 0` check | `RULE-ROUND-AMOUNT-011`: Suspicious round multiples (MWK 50k / 100k) with zero decimal tambala |
| **Taxpayer Velocity** | Order velocity count | Vendor baseline Z-score: $Z = \frac{\text{Amount} - \mu}{\sigma}$ | `RULE-VENDOR-ZSCORE-012`: Real-time SQL aggregation of vendor historical mean & standard deviation |
| **Currency & Tax** | Generic currency (£/$) | Generic amounts without statutory tax rates | Strictly in **Malawi Kwacha (`MWK`)** with statutory 16.5% Standard VAT reconciliation |
| **Inspection UI** | Power BI Executive Layout | Interactive Streamlit Web Interface | **Integrated Dual-Tab Suite**: Executive Regional Heatmap + Single Invoice Forensic Inspector |
| **Benchmark Dataset** | 1.1M Invoices CSV | Synthetic Sample Invoices (PDF/Excel) | Dual Format Pipeline: Standard Fiscal Guard CSV & **UCI Online Retail II** (`Invoice, Quantity, Price...`) |

---

### 3. Integrated Rule & Model Engine (11 Rules)

1. **`RULE-ARITH-001`**: Arithmetic Inconsistency ($\text{Total} \neq \text{Taxable} + \text{VAT}$)
2. **`RULE-VAT-CALC-001`**: Statutory Malawi 16.5% VAT Mismatch ($|\text{VAT} - 0.165 \times \text{Net}| > 1.0\text{ MWK}$)
3. **`RULE-DUP-INV-002`**: Duplicate Invoicing Reference within 30 days
4. **`RULE-IQR-OUTLIER-003`**: Statistical Amount Outlier via Interquartile Range
5. **`RULE-PAY-MISMATCH-004`**: Invoice Face Value vs Settled Payment Discrepancy
6. **`RULE-NO-PAY-005`**: High-Value Invoice Lacking Payment Reference
7. **`RULE-VELOCITY-006`**: Sudden Filing Frequency Surge / Velocity Burst
8. **`RULE-ZERO-ORD-CREDIT-008`** *(Opoku)*: Zero Invoice Face Value with Active Credit/Payment
9. **`RULE-HIGH-CREDIT-RATIO-009`** *(Opoku)*: Excessive Payment/Credit vs Invoice Ratio ($> 2.0\times$)
10. **`RULE-WEEKEND-ORDER-010`** *(Opoku)*: High-Value Weekend Invoice Creation Outside Clearing Windows
11. **`RULE-ROUND-AMOUNT-011`** *(Dhanyaa)*: Unitemized Round-Amount Billing Manipulation
12. **`RULE-VENDOR-ZSCORE-012`** *(Dhanyaa)*: Taxpayer Historical Baseline Z-Score Spike ($|Z| \ge 3.0\sigma$)

---

### 4. Machine Learning & Inference Capabilities

#### Unsupervised Model: Isolation Forest
- Detects non-linear, multi-attribute anomalies without requiring historical fraud labels.
- Evaluates log-transformed amount, VAT-to-taxable ratio, and payment discrepancy ratio.

#### Supervised Model: Random Forest Classifier ([`random_forest_detector.py`](file:///c:/Users/mak%20jr/Desktop/fiscal/backend/app/detection/random_forest_detector.py))
- Trained with class weighting to output calibrated fraud probabilities ($0.0\% - 100.0\%$).
- Threshold calibration:
  - $\ge 70.0\%$: 🚨 **High Risk** (Likely Fraudulent)
  - $40.0\% - 70.0\%$: ⚠️ **Medium Risk** (Suspicious)
  - $20.0\% - 40.0\%$: 🟡 **Low Risk** (Review Recommended)
  - $< 20.0\%$: ✅ **Genuine** (Standard Clearance)

#### Single-Invoice Forensic Inspector
- Available directly in the frontend UI at `/fraud-analytics` (Tab: **Single Invoice Inspector**).
- Accepts manual input or presets, computes vendor historical statistics on-the-fly, and generates an instant risk gauge, feature extraction card, and statutory recommendation.

---

### 5. Running & Verifying the Application

```bash
# Execute automated test suite (32 unit & integration tests)
cd backend
python -m pytest tests/test_api.py -v

# Start FastAPI server
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Start Vite React frontend
cd ../frontend
npm run dev
```

Navigate to [http://localhost:5173/fraud-analytics](http://localhost:5173/fraud-analytics) to view both the Opoku Regional Heatmap and the Dhanyaa Single Invoice Forensic Inspector.
