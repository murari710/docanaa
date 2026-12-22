# AI-Powered Document Intelligence Assistant (Docana AI)

A full-stack, production-oriented **Retrieval-Augmented Generation (RAG)** application that allows users to upload multi-format documents (`PDF`, `DOCX`, `TXT`), ask natural-language questions grounded strictly in uploaded files, inspect page-level citations and source excerpts, generate structured single- or multi-document summaries, maintain persistent conversation history across restarts, and export formatted answers as `TXT` or `PDF`.

---

## 1. Problem Statement

General-purpose chatbots frequently hallucinate facts and cannot reliably reference private local files with verifiable citations. **Docana AI** solves this by indexing user-uploaded documents locally in **ChromaDB**, enforcing hybrid semantic + keyword relevance filtering, isolating document text as untrusted data against prompt injection, and answering strictly from retrieved passages via **Google Gemini**.

---

## 2. Key Features

- **Multi-Format & Multi-File Ingestion:** Simultaneous upload of `PDF`, `DOCX`, and `TXT` files with extension/size validation, path-traversal sanitization, SHA-256 duplicate detection, and corruption/password-protection guards.
- **Page-Aware Chunking:** Unicode/whitespace normalization and `RecursiveCharacterTextSplitter` segmentation preserving `document_id`, `filename`, `page_number`, and `location` without mixing unrelated pages or files.
- **Google Gemini Embeddings & Generation:** Centralized `GeminiClient` with configurable models, timeouts, exponential-backoff retries, rate-limit handling, and deduplication caching.
- **Persistent Vector Storage (ChromaDB):** Local persistent vector index supporting multi-document search, metadata integrity validation, embedding model compatibility checks, and full document deletion.
- **Hybrid Semantic Retrieval & Grounded RAG:** Combines cosine similarity with keyword-overlap verification, adaptive answer styles (`concise`, `explanatory`, `detailed`), and automatic refusal when documents lack relevant information.
- **Live 5-Stage SSE Neural Processing:** FastAPI Server-Sent Events stream real backend stages (`Query received` → `Searching knowledge` → `Retrieving passages` → `Gemini generating` → `Answer ready`).
- **Persistent Conversation Memory (SQLite):** Create, list, rename, delete, reopen, and continue isolated conversations across restarts alongside stored source citations.
- **Hierarchical Map-Reduce Summarization:** Structured summaries (`Overview`, `Key Points`, `Important Findings`, `Important Dates & Facts`) scaling smoothly to large or multi-document sets.
- **Answer Export:** Download answers or summaries as cleanly formatted `TXT` or `PDF` documents (`fpdf2`).
- **Animated 3D Futuristic UI:** React + Vite + Tailwind CSS + Framer Motion + GSAP + Three.js (`@react-three/fiber`) with dark glassmorphism, 3D Neural Constellation hero, 3D AI Core orb, drag-and-drop upload studio, expandable source cards, and `prefers-reduced-motion` support.

---

## 3. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3.12, FastAPI, Uvicorn, Pydantic |
| **Document Processing** | `pypdf`, `python-docx`, Python file I/O, `langchain-text-splitters` |
| **AI & Embeddings** | Google Gemini API (`google-genai`) |
| **Vector Store** | ChromaDB (`PersistentClient`) |
| **Relational Storage** | SQLite (`sqlite3`) |
| **Export** | `fpdf2` (PDF), UTF-8 text |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, GSAP, Three.js / React Three Fiber, Lucide React |
| **Testing** | `pytest`, FastAPI `TestClient`, TypeScript (`tsc -b`), Vite build |

---

## 4. Architecture & RAG Workflow

```mermaid
flowchart LR
    UI["React + Vite + Three.js UI"] -- "REST + SSE" --> API["FastAPI Server (api/server.py)"]
    API --> SVC["DocumentAssistantService"]
    SVC --> ING["DocumentManager + Chunker"]
    ING --> EMB["GeminiEmbeddingGenerator"]
    EMB --> VDB["ChromaDB (Persistent)"]
    SVC --> RET["SemanticRetriever"]
    RET --> VDB
    RET --> RAG["RAGPipeline + Prompt Guardrails"]
    RAG --> LLM["GeminiClient (Google Gemini API)"]
    SVC --> MEM["ConversationManager -> SQLite"]
    SVC --> SUM["DocumentSummarizer (Map-Reduce)"]
    SVC --> EXP["TXT / PDF Exporter"]
```

### Question-Answering Pipeline
1. **Query Received:** User message is validated and persisted in SQLite (`conversations` / `messages`).
2. **Searching Knowledge:** Query is embedded with `RETRIEVAL_QUERY` task type and matched against ChromaDB cosine vectors.
3. **Retrieving Passages:** Hybrid relevance filter evaluates similarity score + keyword overlap and prepares source excerpts.
4. **Gemini Generating:** If relevant chunks exist, context is wrapped inside untrusted `<document_context>` delimiters and sent to Gemini with adaptive style instructions. If none match, the assistant refuses to guess.
5. **Answer Ready:** Response and structured citations are persisted in SQLite and returned with copy/regenerate/TXT/PDF actions.

---

## 5. Project Directory Structure

```text
docana/
├── api/                         # FastAPI REST + SSE server
│   ├── __init__.py
│   └── server.py
├── config/                      # Centralized settings & Gemini client
│   ├── __init__.py
│   ├── gemini_client.py
│   └── settings.py
├── database/                    # SQLite schema & CRUD manager
│   ├── __init__.py
│   └── db_manager.py
├── document_processing/         # PDF/DOCX/TXT extraction, validation, cleaning, chunking
│   ├── __init__.py
│   ├── chunker.py
│   ├── document_manager.py
│   ├── docx_processor.py
│   ├── exceptions.py
│   ├── models.py
│   ├── pdf_processor.py
│   ├── text_cleaner.py
│   └── txt_processor.py
├── embeddings/                  # Gemini embedding generator with batching & retries
│   ├── __init__.py
│   └── embedding_generator.py
├── memory/                      # Isolated multi-turn conversation memory
│   ├── __init__.py
│   └── conversation_manager.py
├── rag/                         # Retriever, prompts, RAG pipeline, service facade, exporter
│   ├── __init__.py
│   ├── assistant_service.py
│   ├── exporter.py
│   ├── prompt_templates.py
│   ├── rag_pipeline.py
│   └── retriever.py
├── summarization/               # Single-pass & map-reduce summarizer
│   ├── __init__.py
│   └── summarizer.py
├── vector_store/                # Persistent ChromaDB collection manager
│   ├── __init__.py
│   └── chroma_manager.py
├── ui/                          # React + Vite + Tailwind + Three.js + GSAP + Motion frontend
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── src/
├── tests/                       # Automated pytest unit, API, E2E & security tests
├── data/                        # Local runtime uploads, ChromaDB & SQLite storage (git-ignored)
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 6. Installation & Configuration

### Prerequisites
- Python **3.12+**
- Node.js **20+** and `npm`
- A Google Gemini API key

### 1. Backend Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Environment Configuration
Copy `.env.example` to `.env` and set your `GEMINI_API_KEY`:
```powershell
Copy-Item .env.example .env
```

Key environment variables:
- `GEMINI_API_KEY`: Required for live Gemini embeddings & generation (never commit `.env`).
- `GEMINI_LLM_MODEL`: Default `gemini-2.5-flash`.
- `GEMINI_EMBEDDING_MODEL`: Default `gemini-embedding-001`.
- `CHUNK_SIZE` / `CHUNK_OVERLAP`: Default `1000` / `200`.
- `MAX_FILE_SIZE_MB`: Default `20`.
- `RETRIEVAL_TOP_K` / `RELEVANCE_SCORE_THRESHOLD`: Default `5` / `0.35`.

### 3. Frontend Setup
```powershell
cd ui
npm install
cd ..
```

---

## 7. Running the Application

Run the FastAPI backend and React Vite dev server in two terminals:

**Terminal 1 — Python FastAPI Backend (`http://127.0.0.1:8000`):**
```powershell
.\.venv\Scripts\python.exe main.py --api
```

**Terminal 2 — React + Vite Frontend (`http://localhost:5173`):**
```powershell
cd ui
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## 8. Testing & Verification

### Automated Backend Tests (Mocked Gemini SDK)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
> Automated tests mock external Gemini SDK calls so the entire test suite runs deterministically without consuming paid API quota. Live Gemini API responses should be verified manually after adding your `GEMINI_API_KEY` to `.env`.

### Frontend Typecheck & Production Build
```powershell
cd ui
npm run build
```

---

## 9. Screenshots

*(Add screenshots of the Landing Page 3D Neural Constellation, Document Upload Studio, Live 5-Stage RAG Chat, and Summarization Studio here for your portfolio.)*

---

## 10. Limitations & Future Improvements

### Current Limitations
- Scanned image-only PDFs without embedded text require OCR before extraction.
- Single-node local SQLite + local ChromaDB storage is designed for desktop/demo deployments rather than distributed multi-tenant hosting.

### Future Improvements
- Optional OCR fallback (`pytesseract` / Gemini Vision) for scanned PDFs.
- Token-by-token Gemini LLM streaming inside SSE responses.
- User authentication and cloud object storage for multi-user deployments.

---

## 11. Troubleshooting

- **`GEMINI_API_KEY is not configured`**: Ensure `.env` exists at the repository root and contains a valid `GEMINI_API_KEY=...` entry, then restart the FastAPI server.
- **Incompatible embedding model error**: If you change `GEMINI_EMBEDDING_MODEL` after indexing files, either use a new `CHROMA_COLLECTION_NAME` or delete/re-upload documents so vector dimensions match.
- **Frontend cannot reach `/api`**: Confirm `main.py --api` is running on port `8000` before starting `npm run dev` on port `5173`.
#   d o c a n a  
 #   d o c a n a a  
 