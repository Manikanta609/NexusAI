# NEXUS AI — Agentic Research and Intelligence Platform

An educational, phase-by-phase build of an Agentic AI research platform using **FastAPI**, **LangGraph**, **Gemini API**, **ChromaDB**, **PostgreSQL**, and **React + TypeScript**.

## Architecture Overview

- **Backend (`backend/`)**: FastAPI + async SQLAlchemy + Alembic migrations (`public` schema), LangGraph (`Planner → Researcher → Reviewer → Final Answer`) with persistent PostgreSQL checkpointing (`langgraph` schema), Gemini API (`gemini-3.5-flash-lite` + `gemini-embedding-001`), ChromaDB RAG, and SSE streaming (`/api/v1/research/stream`).
- **Frontend (`frontend/`)**: React + TypeScript + Vite workspace featuring live SSE step streaming, Markdown report rendering, a ChromaDB Knowledge Base uploader, and PostgreSQL session history.

---

## Local Development

### 1. Environment Setup
```bash
cp .env.example .env
# Edit .env and set DATABASE_URL and GEMINI_API_KEY
```

### 2. Database Migrations & Backend
```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```
API docs: `http://127.0.0.1:8000/docs`

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` (Vite proxies `/api` to `http://127.0.0.1:8000`).

---

## Production Deployment (Render + Vercel)

### Security Rules
- **Never commit `.env`** (already excluded in `.gitignore`).
- **Never expose `GEMINI_API_KEY` or `DATABASE_URL` in `frontend/`** or any `VITE_*` variable—only public values like `VITE_API_BASE_URL` belong in Vercel.

### Step 1: Deploy Backend + PostgreSQL on Render
1. Push this repository to GitHub (verify `.env` and `chroma_data/` are **not** tracked).
2. In Render, create a **Blueprint** from your repo using `render.yaml` (or create a Docker Web Service with **Root Directory** = `backend` + a Managed PostgreSQL database).
   - **Dockerfile command:** automatically runs `alembic upgrade head` before starting `uvicorn`.
   - **Health Check Path:** `/api/v1/health`.
3. Set the required secret/environment variables in Render:
   - `GEMINI_API_KEY`: your Gemini API key
   - `DATABASE_URL`: wired automatically from Render PostgreSQL (both `postgres://` and `postgresql://` URLs are normalized automatically for `asyncpg` and `psycopg`)
   - `CORS_ORIGINS`: your Vercel URL once deployed, e.g. `https://your-app.vercel.app` (supports comma-separated or JSON array)
   - `APP_ENV`: `production`
   - `DEBUG`: `false`
   - `CHROMA_PERSIST_DIR`: `/var/data/chroma_data` (requires a Render Persistent Disk mounted at `/var/data` on a paid Starter+ instance; on an ephemeral free instance, uploaded ChromaDB vectors reset on restart).

### Step 2: Deploy Frontend on Vercel
1. Import the same GitHub repository in Vercel.
2. Set **Root Directory** to `frontend` (Vercel reads `frontend/vercel.json`).
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api/v1`
4. Deploy, copy your final `https://<your-app>.vercel.app` domain, and set it as `CORS_ORIGINS` on Render.
5. Visit your Vercel URL and confirm the top-right status pill reads **`API: ok · Postgres: connected`**.
