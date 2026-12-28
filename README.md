# DeskReady — Deterministic FSSAI Compliance Navigator

**Team:** Novus (Solo Entry — Sreeja Das)  
**Hackathon:** OpenVerse '26
## Live Demo
 **Frontend (Live App):** https://deskready-frontend.vercel.app
 **Backend API (Docs):** https://deskready-z6ak.onrender.com/docs


DeskReady is a deterministic, fail-closed FSSAI licensing readiness engine built with a **FastAPI** backend and an **HTML/JavaScript** frontend. It evaluates business inputs (including code-mixed text), determines the applicable license pathway (Basic / State / Central), flags missing proofs or conflicts, and generates an auditable document checklist.

## Key Features
- **Deterministic Rule Engine:** Zero hallucinations; auditable rule evaluation under 1 ms latency.
- **Fail-Closed Design:** Blocks readiness when critical proofs (e.g., premises proof, NOC) are missing and escalates conflicting or ambiguous records for human review.
- **Tailored Document Checklist:** Automatically adjusts required documents (e.g., IEC certificate for import/export, e-commerce operator role declarations).
- **Verified with Pytest:** `14/14` automated tests passing.

## How to Run Locally

### 1. Start the FastAPI Backend
Open a terminal inside the `backend` folder, install dependencies, and run `uvicorn`:

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
