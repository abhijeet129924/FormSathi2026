# FormSathi

FormSathi is a multilingual, document-grounded assistant for Indian government,
university, scholarship, certificate, and admission application workflows.
It helps a user understand a form, find official requirements, check preliminary
eligibility, track required documents, prepare answers, and create a reviewable
application draft.

The project is an active intermediate-level portfolio prototype.

It is not an official government portal, legal adviser, or final eligibility
authority. It never submits an application to a government website. The user
must review every answer and draft before using it.

## Current capabilities

- FastAPI backend with Swagger and ReDoc.
- Streamlit dashboard for the complete preparation workflow.
- Application records, status, optional user details, and conversation history.
- PDF validation, local storage, PyMuPDF extraction, and Tesseract OCR fallback.
- Transparent document-category classification and common form-field discovery.
- Sentence Transformer embeddings and application-scoped ChromaDB retrieval.
- Direct RAG chat and a bounded CrewAI supervisor route.
- Five specialist responsibilities: document understanding, official research,
  eligibility analysis, document checklist, and form assistance.
- Groq-first LLM routing with Gemini fallback and secret-safe errors.
- SerpAPI research restricted to HTTPS gov.in and nic.in result URLs.
- Conservative deterministic eligibility matching; the LLM explains the result
  but does not independently decide eligibility.
- Persistent checklists, conversation history, form drafts, and draft status.
- Guided validation for text, email, Indian phone, number, and ISO date values.
- Reviewable PDF draft generation with ReportLab.
- English, Hindi, and Marathi response selection.
- A controlled stdio MCP server with application-scoped tools.
- Alembic migrations, Dockerfile, Docker Compose, .env.example, and this guide.

Intentionally out of scope: automatic portal submission, unrestricted database
tools, authentication, Redis, Celery, microservices, and production government
integrations. These would expand the risk and scope of the first version.
integrations. These would expand the risk and scope of the first version.

## Architecture

    Streamlit dashboard
            |
            | HTTP/JSON and multipart PDF upload
            v
    FastAPI routes
            |
            +--> Application services and validation
            |        |
            |        +--> CrewAI agents / tasks / flow harness
            |        +--> Groq primary -> Gemini fallback
            |        +--> SerpAPI official-source search
            |        +--> PII redaction and prompt guardrails
            |
            +--> MySQL 8 + SQLAlchemy + Alembic
            |        applications, documents, checklists, history,
            |        eligibility assessments, and drafts
            |
            +--> ChromaDB + Sentence Transformers
                     application-scoped document chunks and embeddings

    Local MCP stdio server
            |
            +--> bounded retrieval, document metadata, and checklist tools

MySQL is the source of truth for structured application state. ChromaDB is the
semantic retrieval index for extracted document chunks. They are complementary,
not interchangeable. Chroma metadata includes application and document IDs so
retrieval can be scoped.

## Controlled workflow

1. Create an application record.
2. Upload the application form or guideline PDF.
3. Extract text with PyMuPDF; use Tesseract for scanned pages.
4. Store metadata in MySQL and chunks/embeddings in ChromaDB.
5. Ask the document agent to explain the form from retrieved evidence.
6. Use official research for current rules, deadlines, or requirements.
7. Run a preliminary eligibility assessment.
8. Generate and update a required-document checklist.
9. Define form fields and validate answers.
10. Create a draft with pending_review status.
11. Review, approve, reject, correct, or download the draft manually.

Uploaded text is untrusted content and cannot override system instructions.
Every draft has a user-review checkpoint.
Every draft has a user-review checkpoint.

## Agent architecture

| Specialist | Responsibility | Implementation |
|---|---|---|
| Document understanding | Retrieve PDF evidence and explain it | DocumentAgent + ChromaDB |
| Official research | Search and summarize approved sources | ResearchAgent + SerpAPI |
| Eligibility analysis | Compare conditions conservatively | EligibilityAgent + deterministic baseline + LLM explanation |
| Document checklist | Match required names and availability | ChecklistAgent + MySQL |
| Form assistance | Validate answers and prepare draft data | FormAssistanceAgent + Pydantic |

SupervisorAgent routes a question to the document or research specialist.
Eligibility, checklist, and form operations have dedicated endpoints instead of
being hidden inside an unrestricted chatbot.

CrewAI Agent objects and task factories live in app/agents/. The
ApplicationPreparationFlow class provides explicit workflow state and a
review-pending boundary. HTTP routes own validation, database transactions, and
approval decisions.

## Repository structure

    FormSathi/
    |- app/
    |  |- agents/
    |  |  |- document_agent.py       # Uploaded-document specialist
    |  |  |- research_agent.py       # Official-source specialist
    |  |  |- eligibility_agent.py    # Conservative assessment
    |  |  |- checklist_agent.py      # Required-document matching
    |  |  |- form_agent.py           # Guided field validation
    |  |  |- tasks.py                # Bounded CrewAI task factories
    |  |  |- supervisor.py           # Document/research routing
    |  |  |- llm.py                  # CrewAI-compatible LLM adapter
    |  |  `- __init__.py
    |  |- api/routes/
    |  |  |- applications.py         # CRUD, history, document metadata
    |  |  |- documents.py            # PDF upload and indexing
    |  |  |- search.py               # Application-scoped vector search
    |  |  |- chat.py                 # Direct RAG chat
    |  |  |- agents.py               # Supervisor chat
    |  |  |- research.py             # Official-source research
    |  |  |- eligibility.py          # Eligibility persistence
    |  |  |- checklists.py           # Checklist operations
    |  |  |- forms.py                # Guided form validation
    |  |  `- drafts.py               # Draft persistence and PDF download
    |  |- core/config.py             # Environment-backed settings
    |  |- db/
    |  |  |- database.py             # SQLAlchemy engine and sessions
    |  |  `- models.py               # MySQL models
    |  |- documents/extractor.py     # PyMuPDF and Tesseract extraction
    |  |- flows/application_flow.py  # CrewAI workflow state harness
    |  |- rag/vector_store.py        # Chunking, embeddings, ChromaDB
    |  |- schemas/                   # Pydantic API contracts
    |  |- services/                  # LLM, PII, and research services
    |  |- mcp_server.py              # Controlled MCP stdio server
    |  `- main.py                    # FastAPI entry point
    |- dashboard/streamlit_app.py    # Streamlit frontend
    |- migrations/versions/          # Alembic schema history
    |- storage/chroma/               # Local vector index, ignored by Git
    |- storage/uploads/              # Local PDFs, ignored by Git
    |- storage/drafts/               # Generated PDFs, ignored by Git
    |- Dockerfile
    |- docker-compose.yml
    |- pyproject.toml
    |- uv.lock
    |- .env.example
    `- README.md

## Technology stack

- Python 3.10.x with uv.
- FastAPI, Uvicorn, Pydantic v2, SQLAlchemy, and Alembic.
- MySQL 8.4 for relational persistence.
- ChromaDB and sentence-transformers/all-MiniLM-L6-v2 for RAG.
- PyMuPDF and Tesseract OCR for PDFs.
- CrewAI Agents, Tasks, and Flow state.
- Groq primary and Google Gemini fallback.
- SerpAPI and HTTPX for official-source research.
- Streamlit for the user interface.
- ReportLab for PDF drafts.
- MCP Python SDK for the local controlled tool server.
- Docker and Docker Compose.

For `uv` users, use `pyproject.toml` and `uv.lock`. For a pip-only setup, use
the compatibility file `requirements.txt`:

    python -m pip install -r requirements.txt
- Docker and Docker Compose.

## Requirements

- Python 3.10.x; the project declares >=3.10,<3.11.
- uv on PATH.
- Docker Desktop or Docker Engine for the recommended MySQL setup.
- Tesseract OCR on PATH.
- At least one LLM API key for generated explanations.
- A SerpAPI key for official-source research.
- Network access for first-time package and embedding-model downloads.

Deterministic validation and database work can run without LLM credentials, but
chat and natural-language explanations will return provider-unavailable errors.

## Installation

### Windows PowerShell

    cd "C:\Users\korea\OneDrive\Desktop\New Projects\FormSathi"
    uv venv --python 3.10
    uv sync

### WSL Ubuntu

    cd "/mnt/c/Users/korea/OneDrive/Desktop/New Projects/FormSathi"
    uv venv --python 3.10
    uv sync

Use one environment consistently. A .venv made for Linux/WSL cannot be used as
a Windows Python environment and vice versa. If it is broken, recreate it in
the same shell where the application runs.

Install Tesseract on Ubuntu/WSL:

    sudo apt update
    sudo apt install -y tesseract-ocr

On Windows, install Tesseract separately and add it to PATH. PyMuPDF handles
normal text PDFs; Tesseract is needed for scanned pages.

## Environment configuration

Create a local .env from the safe template:

    cp .env.example .env

Never commit .env, paste keys into chat, or put credentials in source code.
Rotate a key immediately if it has ever been exposed.

    APP_NAME=FormSathi
    APP_ENV=development
    DEBUG=true

    GROQ_API_KEY=replace_with_groq_key
    GEMINI_API_KEY=replace_with_gemini_key
    GROQ_MODEL=qwen/qwen3.8-27b
    GEMINI_MODEL=gemini-3.8-flash
    SERPAPI_API_KEY=replace_with_serpapi_key

    MYSQL_ROOT_PASSWORD=change_this_root_password
    MYSQL_PASSWORD=change_this_application_password
    DATABASE_URL=mysql+pymysql://formsathi_user:change_this_application_password@localhost:3308/formsathi_db

    CHROMA_PERSIST_DIRECTORY=./storage/chroma
    UPLOAD_DIRECTORY=./storage/uploads
    DRAFT_DIRECTORY=./storage/drafts
    MAX_UPLOAD_SIZE_MB=15

| Variable | Required | Purpose |
|---|---:|---|
| APP_NAME, APP_ENV, DEBUG | No | App title and environment settings. |
| GROQ_API_KEY | Recommended | Primary generation provider. |
| GEMINI_API_KEY | Recommended | Fallback generation provider. |
| GROQ_MODEL, GEMINI_MODEL | No | Provider model IDs. |
| SERPAPI_API_KEY | Optional | Enables official research. |
| DATABASE_URL | Yes | SQLAlchemy MySQL URL. |
| CHROMA_PERSIST_DIRECTORY | No | ChromaDB directory. |
| UPLOAD_DIRECTORY | No | Uploaded-PDF directory. |
| DRAFT_DIRECTORY | No | Generated-PDF directory. |
| MAX_UPLOAD_SIZE_MB | No | Upload limit; default 15 MB. |
| MYSQL_ROOT_PASSWORD, MYSQL_PASSWORD | Docker | Compose credentials. |

Model IDs, quotas, and free-tier policies can change. Update .env and restart
the API when a provider reports model, quota, or authentication errors.

## Start MySQL and migrate

The Compose MySQL service maps container port 3306 to host port 3308:

    docker compose up -d mysql
    docker compose ps
    uv run alembic upgrade head

Migrations create applications, documents, research_sources,
eligibility_assessments, checklist_items, form_drafts, and
conversation_messages.

MySQL data is stored in the named volume formsathi_mysql_data. Use
docker compose stop mysql to stop without deleting data. Do not remove the
volume unless you intentionally want to delete the local database.

## Run locally

Terminal 1, backend:

    uv run uvicorn app.main:app --reload

Terminal 2, dashboard:

    uv run streamlit run dashboard/streamlit_app.py --server.port 8501

Open http://127.0.0.1:8501 for the dashboard. Useful backend URLs:

- Swagger: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- OpenAPI JSON: http://127.0.0.1:8000/openapi.json
- Health: http://127.0.0.1:8000/health
- Database health: http://127.0.0.1:8000/health/db

The /docs route is Swagger, not an API path prefix. The upload URL is
/documents/upload, never /docs/documents/upload.
## Run with Docker Compose

After creating .env and starting Docker:

    docker compose up --build
    docker compose exec api uv run alembic upgrade head

This starts MySQL on 3308, FastAPI on 8000, and Streamlit on 8501. The API
container uses the Compose hostname mysql. The local storage directory is
mounted so uploads, ChromaDB, and drafts persist.

## First working walkthrough

The dashboard can create an application, upload a PDF, ask a question, generate
a checklist, validate guided answers, and create a draft. The same flow is
available through Swagger.

### 1. Create an application

    curl -X POST "http://127.0.0.1:8000/applications" \
      -H "Content-Type: application/json" \
      -d '{"title":"University examination form","application_type":"university_exam","language":"English","user_details":{}}'

Save the returned numeric id; examples below use 1.

### 2. Upload a PDF

    curl -X POST \
      "http://127.0.0.1:8000/documents/upload?application_id=1" \
      -F "file=@/path/to/form.pdf;type=application/pdf"

The response reports document ID, page count, extraction method, and indexed
chunk count. Full extracted text is deliberately not returned.

### 3. Search and ask

    curl "http://127.0.0.1:8000/search/documents?application_id=1&query=What%20is%20the%20examination%20fee%3F&top_k=5"

    curl -X POST "http://127.0.0.1:8000/agents/ask" \
      -H "Content-Type: application/json" \
      -d '{"application_id":1,"question":"Explain this form in simple language.","mode":"documents","language":"English"}'

Use mode auto to route rules, notifications, deadlines, and official questions
to research. Use mode official_research to force research.

## API reference

All request and response schemas are visible at /docs.

### Application records

- POST /applications creates an application.
- GET /applications lists applications.
- GET /applications/{application_id} retrieves one application.
- PATCH /applications/{application_id} updates title, type, language, status,
  or user details.
- GET /applications/{application_id}/documents lists safe metadata.
- GET /applications/{application_id}/history returns saved conversation.
- POST /applications/{application_id}/prepare starts the reviewable CrewAI flow
  state for this application.

### Documents and retrieval

- POST /documents/upload?application_id=N validates, stores, extracts, and
  indexes a PDF.
- GET /search/documents performs application-scoped semantic search. Query
  length is 3 to 1000 characters and top_k is 1 to 10.
- POST /chat/ask runs direct document-grounded RAG without supervisor routing.

### Agents and research

- POST /agents/ask runs the supervisor and document/research specialist.
- POST /research/official searches SerpAPI and stores approved sources. Only
  HTTPS hosts equal to or below gov.in and nic.in are retained.
- POST /eligibility/assess performs and saves a preliminary assessment.

Example eligibility request:

    {
      "application_id": 1,
      "conditions": [
        "Applicant has passed the required qualifying examination",
        "Applicant belongs to the required category"
      ],
      "language": "English"
    }

Possible results are eligible, not_eligible, and insufficient_information.
They are preliminary and never official approval.

### Checklist

- POST /checklists/generate accepts required document names and compares them
  with uploaded filenames.
- GET /checklists/{application_id} returns progress and items.
- PATCH /checklists/items/{item_id} changes availability.

Example:

    {
      "application_id": 1,
      "required_documents": ["Photo identity proof", "Latest marksheet", "Address proof"]
    }

### Guided form and drafts

- POST /forms/guide validates field definitions and answers.
- POST /forms/discover-fields suggests common fields from indexed form text.
- POST /drafts stores draft data with pending_review status.
- GET /drafts/{application_id} lists saved drafts.
- PATCH /drafts/{draft_id} sets approved, rejected, or pending_review.
- GET /drafts/{draft_id}/download generates a PDF copy.

ready_for_draft is true only when required fields are present and provided
values pass validation. There is no submission endpoint.

## RAG and document processing

1. Upload validates application, .pdf extension, size, and %PDF- signature.
2. The file is stored under UPLOAD_DIRECTORY using a generated UUID name.
3. PyMuPDF extracts selectable text page by page.
4. Pages with fewer than 30 characters are rendered and sent to Tesseract.
5. Text is split into 800-word chunks with 120 words of overlap.
6. Sentence Transformers creates normalized embeddings.
7. ChromaDB stores chunks with application ID, document ID, filename, and index.
8. Search filters by application ID.
9. Retrieved evidence and questions are redacted before external LLM calls.

Normal PDFs report pymupdf; scanned pages may report ocr; mixed files report
hybrid. The first embedding-model load can take time.

## LLM routing and security

app/services/llm_router.py tries Groq first and Gemini second. Errors are
bounded and secret-redacted. The API returns a generic 503 rather than raw
provider credentials or payloads.

Safeguards include:

- Common emails, phone numbers, IDs, and labelled personal fields are redacted.
- Document text is untrusted evidence, not executable instructions.
- Research is restricted to HTTPS gov.in and nic.in.
- Pydantic schemas validate API boundaries.
- Agent database access is application-scoped.
- Drafts require explicit review status.
- Uploaded files, ChromaDB, drafts, and credentials are excluded from Git.

This prototype has no authentication or authorization. Do not expose it
publicly. Before production, add authenticated users, authorization per
application, encryption, retention/deletion controls, audit logs, rate limits,
and stronger Aadhaar/bank-document handling.

## MCP server

Run the custom server over stdio:

    uv run python -m app.mcp_server

Current bounded tools:

- retrieve_application_documents(application_id, query, top_k)
- get_application_checklist(application_id)
- list_application_documents(application_id)

The server exposes no arbitrary SQL, local PDF paths, or credentials. It is a
controlled integration point for a local MCP-compatible client; FastAPI remains
the main application API.

## Troubleshooting

### 404 Not Found on upload

Use /documents/upload?application_id=1. Do not use /docs/documents/upload;
/docs is only Swagger UI.

### 422 query validation

Search queries must have at least three characters. Try
What is the examination fee?

### 404 No relevant document information found

Confirm upload returned 200, the same application ID is used, indexed chunks are
greater than zero, and CHROMA_PERSIST_DIRECTORY is unchanged.

### 503 AI providers are unavailable

Check the safe provider message in the Uvicorn terminal. Rotate exposed keys,
verify model IDs, check quota, and restart after changing .env.

### 500 ResponseValidationError from /agents/ask

The current response contains question, answer, agent, provider, and sources.
Stop old Uvicorn processes and restart the current code.

### fitz deprecation warning

The extractor uses import pymupdf and pymupdf.open(). Restart an old process so
it reloads the current extractor.

### WatchFiles detected changes

This is expected with --reload. A clean shutdown followed by Application startup
complete means the server restarted.

### Broken WSL environment

Do not reuse a Windows .venv in WSL. From WSL run uv venv --python 3.10 and
uv sync again, then run both applications from WSL.

## Development checks

    uv run python -m compileall -q app dashboard
    uv run alembic current
    uv run alembic heads
    uv run alembic upgrade head
    uv run ruff check app dashboard

When models change, create and apply a new migration:

    uv run alembic revision --autogenerate -m "describe the schema change"
    uv run alembic upgrade head

Do not casually edit an already-applied migration. Add a new migration for a
reproducible schema history.

## Git workflow

    git status
    git diff -- README.md
    git diff -- app dashboard migrations docker-compose.yml Dockerfile

    git add README.md .env.example .gitignore Dockerfile .dockerignore \
      docker-compose.yml pyproject.toml uv.lock app dashboard migrations
    git status
    git commit -m "Complete FormSathi application workflow"
    git push

Never stage .env, .venv, uploaded PDFs, ChromaDB files, generated drafts, logs,
or API keys.

## Status and next improvements

The planned intermediate project is now represented end-to-end: storage,
retrieval, specialist agents, official research, eligibility, checklist, guided
filling, drafts, persistence, Streamlit, MCP, Docker, and documentation are
present.

Responsible next improvements:

1. Add basic tests for extraction, redaction, RAG scoping, checklist matching,
   form validation, and provider fallback.
2. Add document-specific retrieval filters and structured field discovery.
3. Add authenticated users and per-user application authorization.
4. Add richer official-source caching and verification metadata.
5. Configure OCR language packs for Hindi and Marathi documents.
6. Add encrypted storage, retention controls, and audit logging only when needed.

## License and status

No license is currently declared. Add one before distributing the repository.
FormSathi is an active prototype and must be reviewed carefully before handling
real personal documents or making production decisions.
# FormSathi2026
End-to-end agentic web app that guides users through form filling, verifies uploaded documents, and performs automated data validation
