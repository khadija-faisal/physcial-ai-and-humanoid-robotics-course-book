# Physical AI & Humanoid Robotics: Course Book with a Grounded RAG Chatbot

A course book on Physical AI and humanoid robotics, published as a Docusaurus site, with a chatbot that is instructed to answer questions **only from retrieved passages of the book** and to say "I don't know" when the book does not contain the answer.

**Live demo:** https://physcial-ai-and-humanoid-robotics-c.vercel.app

## What it does

- Course content is published as a Docusaurus site with a chat widget.
- The chatbot backend (FastAPI) receives a question at `POST /api/chat`.
- An OpenAI Agents SDK agent calls a `retrieve` tool, which embeds the question and fetches the 5 most similar chunks of the book from Qdrant.
- The agent is instructed to answer **only** from those chunks, and to reply "I don't know" if the answer is not in them.

## Architecture

```
Docusaurus site + chat widget (Vercel)
        |
        v
FastAPI backend  (POST /api/chat, Railway)
        |
        v
OpenAI Agents SDK agent  --calls-->  retrieve tool
                                         |
                                         +--> Cohere embeddings (embed-english-v3.0, 1024 dims)
                                         +--> Qdrant Cloud (cosine similarity, top 5)
```

### Ingestion pipeline (`backend/main.py`)

1. Read the book's `sitemap.xml` and collect page URLs (blog, tutorial, tags and markdown pages are skipped).
2. Download each page and extract the main text with `trafilatura`.
3. Split the text into chunks of up to about 1,000 characters, breaking at sentence ends where possible, with a 150-character overlap.
4. Embed each chunk with Cohere (`search_document` input type; questions use `search_query`) and store it in Qdrant with its text, source URL and chunk ID.

## API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Health check |
| GET | `/api/health` | Health check |
| POST | `/api/chat` | Body: `{"message": "...", "user_id": "guest"}`. Returns `{"response": "...", "citations": null}` |

## Repository layout

| Path | Contents |
|------|----------|
| `physcial-ai-and-humanoid-robotics-course-book/` | Docusaurus site |
| `physcial-ai-and-humanoid-robotics-course-book/src/components/ChatWidget/` | Chat widget |
| `backend/api.py` | FastAPI app and CORS configuration |
| `backend/router.py` | `/api/chat` and `/api/health` routes |
| `backend/rag_agent.py` | The agent and its `retrieve` tool |
| `backend/embeding_helpers.py` | Sitemap reading, text extraction, chunking, embedding, Qdrant storage |
| `backend/main.py` | One-off ingestion script |
| `backend/models.py` | Pydantic request and response models |
| `specs/1-rag-platform/` | Specification, plan and tasks written with Spec-Kit Plus |
| `history/prompts/` | Prompt history from spec-driven development |
| `.specify/`, `.claude/`, `CLAUDE.md` | Spec-Kit Plus and Claude Code configuration |

## Tech stack

Docusaurus, React, TypeScript, FastAPI, OpenAI Agents SDK, Cohere Embeddings, Qdrant Cloud, `trafilatura`, `uv`.

## Run locally

Requires Python 3.12 or newer, Node.js and `uv`.

### Backend

```bash
cd backend
uv sync

# Create backend/.env (see below), then index the book once:
uv run python main.py

# Start the API
uv run python -m uvicorn api:app --reload --port 8000
```

Check that it is running: http://127.0.0.1:8000/api/health

### Frontend

In a second terminal:

```bash
cd physcial-ai-and-humanoid-robotics-course-book
npm install
npm start
```

Open http://localhost:3000. On localhost the chat widget calls `http://127.0.0.1:8000`; otherwise it calls the deployed Railway backend.

### Environment variables

Create `backend/.env` (never commit it):

```
OPENAI_API_KEY=
COHERE_API_KEY=
QDRANT_URL=
QDRANT_API_KEY=
COLLECTION_NAME=
SITEMAP_URL=
```

If you move to a new Qdrant cluster, update `QDRANT_URL` and `QDRANT_API_KEY` (locally and on the deployed backend) and run the ingestion script again.

## How it was built

Built with spec-driven development using Spec-Kit Plus and Claude Code. The specification, plan and tasks are in `specs/1-rag-platform/`, and the prompts used along the way are in `history/prompts/`.

## Status and roadmap

The working core is retrieval-grounded question answering over the whole book. The specification also describes features that are **not implemented yet**:

- Selected-text-only answering, where the reader highlights a passage and the answer is restricted to it
- Source citations returned in the API response (the source URL is already stored with each chunk, but `citations` is currently `null`)
- User accounts, personalization and a database

Known improvements:

- Return generic error messages from the API instead of raw exception text

## Author

Khadija Mughal: backend and agent logic. https://github.com/khadija-faisal
