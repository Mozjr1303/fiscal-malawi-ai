# Ollama Machine Learning & Fiscal Intelligence Architecture

## 1. Overview
Malawi FiscalGuard pairs quantitative tabular outlier detection with local, on-premise Large Language Model (LLM) machine learning powered by **Ollama** (`http://localhost:11434`).

This hybrid machine learning architecture delivers:
1. **Zero Cloud Leakage**: No confidential taxpayer identification numbers (TIN), business names, or financial ledgers leave the local deployment or national data boundary, adhering to Malawi 2063 Data Governance standards.
2. **Deep Semantic Reasoning**: Beyond numeric deviations, Ollama evaluates invoice narrative descriptions, payment voucher timings, vendor shell company patterns, and statutory compliance under the Malawi Taxation Act (Standard 16.5% VAT).
3. **Automated Case Dossier Generation**: Translates anomalous patterns into legally structured audit findings ready for prosecution or official MRA review.
4. **Interactive FiscalGuard Copilot**: Real-time conversational agent assisting fraud investigators and revenue officers.

---

## 2. Integrated Ollama API Architecture

```mermaid
flowchart TD
    User["Revenue Investigator / Tax Analyst"] --> UI["FiscalGuard UI (/ai-copilot)"]
    UI --> API["FastAPI Backend (/api/v1/ai)"]
    API --> Engine["Hybrid Machine Learning Pipeline"]
    
    subgraph "Local On-Premise ML Engines"
        Engine --> IF["Scikit-Learn Isolation Forest\n(Tabular Outlier Partitioning)"]
        Engine --> Rules["Deterministic Rules Engine\n(16.5% Statutory VAT, Arithmetic, EFD)"]
        Engine --> Ollama["Ollama Local LLM Service (Port 11434)\n(llama3.2:1b, qwen2.5:0.5b, phi3:mini)"]
    end
    
    Ollama --> Result["Structured Forensic Assessment\n- Risk Score (0-100)\n- Evasion Indicators\n- Tax at Risk (MWK)\n- Statutory Citation\n- Recommended Action"]
    Result --> UI
```

---

## 3. Endpoints Implemented

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/ai/ollama-status` | `GET` | Health check, active model, and list of installed models on local Ollama service. |
| `/api/v1/ai/analyze-transaction` | `POST` | Executes local LLM inference on a transaction record, returning structured JSON assessment. |
| `/api/v1/ai/copilot-chat` | `POST` | Interactive dialogue with FiscalGuard AI Copilot on Malawi tax law and invoice inquiries. |
| `/api/v1/ai/pull-model` | `POST` | Triggers background pull of recommended models (e.g. `llama3.2:1b`, `qwen2.5:0.5b`). |

---

## 4. Supported Models

| Model Name | Parameter Size | Memory Footprint | Recommended Use Case |
|---|---|---|---|
| `llama3.2:1b` | 1 Billion | ~1.3 GB | Default. Ultra-fast CPU inference, superior structured JSON output and fiscal reasoning. |
| `qwen2.5:0.5b` | 0.5 Billion | ~398 MB | Ultra-lightweight for low-resource laptop or edge device deployments. |
| `phi3:mini` | 3.8 Billion | ~2.2 GB | Advanced statutory legal reasoning and complex multi-step evasion investigation. |
| `mistral:7b` | 7 Billion | ~4.1 GB | Full forensic audit dossier generation for large enterprise datasets. |

---

## 5. Resilient Fallback

When Ollama is in the process of downloading models or initializing, FiscalGuard automatically applies heuristic analysis based on the Malawi Taxation Act (Cap 41:01). The system never fails, and displays the active engine metadata transparently on every analysis.
