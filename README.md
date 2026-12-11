<!--   -->
The project combines deterministic Occupational Knowledge Base matching with bounded LLM assistance. It is designed for transparent, evidence-based recommendations rather than automated recruitment decisions.

## Features

- CV extraction from PDF, DOCX, and TXT
- PII redaction before profile processing
- Profile and skill normalization
- Career ranking across 10 frozen IT career categories
- Deterministic career-fit and skill-gap calculation
- Learning-roadmap generation
- Multi-agent workflow with verification and bounded revision
- Ablation configurations: `B0`, `B2`, `B3`, and `F`
- React-based analysis dashboard
- Evaluation metrics including Hit@1, Hit@3, MRR, and nDCG@3
- Diagnostic CV testing and experiment artifacts

## Stack

- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic
- **AI orchestration:** LangGraph
- **LLM:** Google Gemini through `google-genai`
- **Database:** PostgreSQL
- **PDF/DOCX processing:** PyMuPDF and python-docx
- **Frontend:** React 18, TypeScript, Vite
- **Testing:** pytest and Vitest

## Project Structure

```text
career-intelligence/
├── backend/
│   ├── app/
│   │   ├── agents/          # Profile, recommendation, skill-gap, roadmap, verification
│   │   ├── api/             # FastAPI routes and response/error handling
│   │   ├── core/            # Database and application configuration
│   │   ├── evaluation/      # Metrics, schemas, adapters, and experiment logic
│   │   ├── repositories/    # Database access for users and profiles
│   │   ├── services/        # Career fit, extraction, retrieval, PII, and analysis
│   │   ├── workflows/       # LangGraph multi-agent career workflow
│   │   └── main.py          # FastAPI application entry point
│   ├── scripts/            # Import, validation, diagnostics, and experiment runners
│   ├── tests/              # Backend unit, integration, and regression tests
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── App.tsx         # Application routing and workflow
│       ├── pages.tsx       # Main application views
│       ├── components.tsx  # Shared UI components
│       ├── services/api.ts # Backend API client
│       └── styles.css
├── data/
│   ├── cv_test/            # Diagnostic CV inputs
│   ├── ground_truth/       # Evaluation annotations
│   └── occupational_knowledge_base_verified_v1_0.xlsx
├── docs/
│   ├── MASTER_SPEC.md
│   ├── PROJECT_STATE.md
│   ├── evaluation/
│   ├── experiments/
│   └── audits/
├── artifacts/              # Import manifests and validation records
└── CAREER_INTELLIGENCE_SYSTEM_REFERENCE.md
```

## Requirements

- Python 3.13+
- Node.js and npm
- PostgreSQL
- Google Gemini API credentials for live LLM analysis
- A compatible Occupational Knowledge Base dataset

## Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

```bash
# Linux/macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

Copy the example environment file:

```bash
cp .env.example .env
```

Configure the database and LLM settings in `.env`. At minimum, the application requires an approved database configuration before database-backed analysis. Never print or commit credentials.

## Run the API

```bash
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the service:

```bash
curl http://127.0.0.1:8000/health
```

FastAPI documentation will be available at:

```text
http://127.0.0.1:8000/docs
```

## Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The Vite development server is available at:

```text
http://localhost:5173
```

The frontend proxies `/api` requests to:

```text
http://127.0.0.1:8000
```

## Run Tests

Backend tests:

```bash
cd backend
python -m pytest -q
```

Frontend type checking:

```bash
cd frontend
npm run typecheck
```

Frontend tests:

```bash
cd frontend
npm test
```

Production frontend build:

```bash
cd frontend
npm run build
```

## Research and Safety Notes

This repository is an academic research prototype, not a production recruitment or hiring system.

The following frozen constraints are important:

- Exactly 10 canonical career categories are used.
- Analysis covers hard skills only.
- Career and skill-gap decisions must remain deterministic.
- Occupation data comes from the frozen Knowledge Base.
- External CV links are not crawled.
- Ground-truth labels must not be used during inference.
- Live LLM calls require explicit approval.
- Production and main databases must not be mutated by experiment runs.

See `CAREER_INTELLIGENCE_SYSTEM_REFERENCE.md` and `docs/PROJECT_STATE.md` for the detailed research constraints, implementation state, and safety rules.

## License

No license has been declared for this repository.