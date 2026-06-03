# DocQuery

A production-grade RAG application that ingests PDFs into a vector database and answers questions about them using LLM-powered retrieval.

## Tech Stack

FastAPI | LlamaIndex | OpenAI | Qdrant | Inngest | Streamlit

## Setup

```bash
uv sync
cp .env.example .env  # add your OpenAI API key
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant
uv run uvicorn main:app --reload
npx inngest-cli@latest dev -u http://127.0.0.1:8000/api/inngest --no-discovery
uv run streamlit run streamlit_app.py
```
