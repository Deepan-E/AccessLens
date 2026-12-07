# AccessLens — IAM Change Impact and Verification Engine

Analyses the security and operational consequences of access-permission changes
*before* they are applied, recommends safe task handovers, and verifies the real
authorization outcomes afterwards. All data is fictional. Rule-based, no AI/ML.

## Status
- [x] Step 1: Repo, MySQL schemas, seed data
- [ ] Step 2: Simulated enterprise (FastAPI + RBAC-protected APIs)
- [ ] Step 3+: Engines, dashboard, tests (see project plan)

## Setup (Windows / PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then edit .env and set MYSQL_PASSWORD
python -m scripts.init_db
```
`init_db` DROPS and recreates `enterprise_db` and `accesslens_db`.

Demo logins (fictional): `anita.rao@example.test` / `Admin@123`;
all others `Password@123`.
