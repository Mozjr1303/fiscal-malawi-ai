# Malawi FiscalGuard: Deployment & Operations Manual

## 1. Quick Local Execution (Windows PowerShell)

### Prerequisites
- Python 3.11+
- Node.js v20+ and npm

### Step-by-Step Setup
1. **Initialize Database & Seed Data**:
   ```powershell
   python scripts/generate_demo_data.py
   python ml/train.py
   python scripts/seed_database.py
   ```
2. **Start Backend Server**:
   ```powershell
   cd backend
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   API Documentation is live at: `http://127.0.0.1:8000/docs`
3. **Start Frontend Server**:
   ```powershell
   cd frontend
   npm run dev
   ```
   Web Application UI is live at: `http://localhost:5173`

Default credentials:
- Administrator: `admin@fiscalguard.mw` / `FiscalGuard@2026`
- Senior Analyst: `analyst@fiscalguard.mw` / `FiscalGuard@2026`
- Investigator: `investigator@fiscalguard.mw` / `FiscalGuard@2026`
- Oversight Auditor: `auditor@fiscalguard.mw` / `FiscalGuard@2026`

---

## 2. Docker Compose Deployment

To run with PostgreSQL 16:
```bash
docker-compose up --build -d
```
Services:
- **Frontend**: `http://localhost:3000`
- **Backend API**: `http://localhost:8000`
- **PostgreSQL**: `localhost:5432`

---

## 3. Automated Testing

Run the full pytest test suite:
```powershell
cd backend
python -m pytest -v
```
All 15 tests verify health endpoints, authentication, RBAC, CSV validation, quarantine, statutory rules, ML inference, and investigation workflows.
