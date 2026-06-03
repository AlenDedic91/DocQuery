import asyncio
from pathlib import Path
import time

import streamlit as st
import inngest
from dotenv import load_dotenv
import os
import requests

load_dotenv()

st.set_page_config(page_title="DocQuery", page_icon=":", layout="centered")

st.markdown("""
<style>
    .block-container { max-width: 640px; padding-top: 2rem; }
    h1 { font-weight: 600; letter-spacing: -0.5px; }
    .section-label {
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1px;
        opacity: 0.5;
        margin-bottom: 0.25rem;
    }
    .answer-card {
        border: 1px solid rgba(128,128,128,0.2);
        border-radius: 8px;
        padding: 1.25rem;
        margin-top: 0.75rem;
        line-height: 1.6;
    }
    .source-tag {
        display: inline-block;
        font-size: 0.75rem;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        border: 1px solid rgba(128,128,128,0.25);
        margin: 0.2rem 0.15rem;
        opacity: 0.7;
    }
    .file-info {
        font-size: 0.8rem;
        opacity: 0.6;
    }
    .stFormSubmitButton > button {
        width: 100%;
        border-radius: 6px;
        font-weight: 500;
    }
</style>
""", unsafe_allow_html=True)


# ── Helpers (unchanged) ──────────────────────────────────────────────

@st.cache_resource
def get_inngest_client() -> inngest.Inngest:
    return inngest.Inngest(app_id="docquery", is_production=False)


def save_uploaded_pdf(file) -> Path:
    uploads_dir = Path("uploads")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(file.name).stem
    suffix = Path(file.name).suffix
    unique_name = f"{stem}_{int(time.time())}{suffix}"
    file_path = uploads_dir / unique_name
    file_path.write_bytes(file.getbuffer())
    return file_path


async def send_rag_ingest_event(pdf_path: Path) -> None:
    client = get_inngest_client()
    await client.send(
        inngest.Event(
            name="doc/ingest",
            data={
                "pdf_path": str(pdf_path.resolve()),
                "source_id": pdf_path.name,
            },
        )
    )


async def send_rag_query_event(question: str, top_k: int) -> None:
    client = get_inngest_client()
    result = await client.send(
        inngest.Event(
            name="doc/query",
            data={
                "question": question,
                "top_k": top_k,
            },
        )
    )
    return result[0]


def _inngest_api_base() -> str:
    return os.getenv("INNGEST_API_BASE", "http://127.0.0.1:8288/v1")


def fetch_runs(event_id: str) -> list[dict]:
    url = f"{_inngest_api_base()}/events/{event_id}/runs"
    resp = requests.get(url)
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])


def wait_for_run_output(event_id: str, timeout_s: float = 120.0, poll_interval_s: float = 0.5) -> dict:
    start = time.time()
    last_status = None
    while True:
        runs = fetch_runs(event_id)
        if runs:
            run = runs[0]
            status = run.get("status")
            last_status = status or last_status
            if status in ("Completed", "Succeeded", "Success", "Finished"):
                return run.get("output") or {}
            if status in ("Failed", "Cancelled"):
                raise RuntimeError(f"Function run {status}")
        if time.time() - start > timeout_s:
            raise TimeoutError(f"Timed out waiting for run output (last status: {last_status})")
        time.sleep(poll_interval_s)


# ── Page ─────────────────────────────────────────────────────────────

st.title("DocQuery")
st.caption("Upload documents, ask questions, get answers.")

st.markdown("")

# ── Upload section ───────────────────────────────────────────────────

st.markdown('<p class="section-label">Add a document</p>', unsafe_allow_html=True)
uploaded = st.file_uploader("Upload a PDF", type=["pdf"], accept_multiple_files=False, label_visibility="collapsed")

if uploaded is not None:
    size_kb = len(uploaded.getbuffer()) / 1024
    st.markdown(f'<p class="file-info">{uploaded.name} &middot; {size_kb:.0f} KB</p>', unsafe_allow_html=True)
    with st.spinner("Processing..."):
        path = save_uploaded_pdf(uploaded)
        asyncio.run(send_rag_ingest_event(path))
        time.sleep(0.3)
    st.success(f"Ingestion triggered for **{path.name}**")

st.markdown("")
st.markdown("")

# ── Query section ────────────────────────────────────────────────────

st.markdown('<p class="section-label">Ask a question</p>', unsafe_allow_html=True)

with st.form("query_form", border=False):
    question = st.text_input("Question", placeholder="What does this document say about...", label_visibility="collapsed")

    with st.expander("Advanced"):
        top_k = st.slider("Context chunks", min_value=1, max_value=20, value=5)

    submitted = st.form_submit_button("Ask")

if submitted and question.strip():
    with st.spinner("Thinking..."):
        event_id = asyncio.run(send_rag_query_event(question.strip(), int(top_k)))
        output = wait_for_run_output(event_id)
        answer = output.get("answer", "")
        sources = output.get("sources", [])

    if answer:
        st.markdown(f'<div class="answer-card">{answer}</div>', unsafe_allow_html=True)
    else:
        st.info("No answer found.")

    if sources:
        tags = "".join(f'<span class="source-tag">{Path(s).name}</span>' for s in sources)
        st.markdown(f"<div style='margin-top:0.75rem'>{tags}</div>", unsafe_allow_html=True)
