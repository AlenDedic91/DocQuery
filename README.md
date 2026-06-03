# DocQuery

A production-grade RAG application that ingests PDFs into a vector database and answers questions about them using LLM-powered retrieval.

## Tech Stack

FastAPI | LlamaIndex | OpenAI | Qdrant | Inngest | Streamlit

## Prerequisites

- [Python 3.13+](https://www.python.org/)
- [uv](https://docs.astral.sh/uv/)
- [Docker](https://www.docker.com/)
- [Node.js](https://nodejs.org/)
- An [OpenAI API key](https://platform.openai.com/api-keys)

## Setup

```bash
uv sync
cp .env.example .env  # add your OpenAI API key
```

## Running

Start each in a separate terminal:

```bash
# Terminal 1 — Vector database
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant

# Terminal 2 — API server
uv run uvicorn main:app --reload

# Terminal 3 — Workflow engine
npx inngest-cli@latest dev -u http://127.0.0.1:8000/api/inngest --no-discovery

# Terminal 4 — UI
uv run streamlit run streamlit_app.py
```

Then open http://localhost:8501, upload a PDF, and ask questions.
