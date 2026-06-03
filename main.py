import logging
from fastapi import FastAPI
import inngest
import inngest.fast_api
from dotenv import load_dotenv
import uuid
import os
import datetime
from inngest.experimental import ai
from document_processor import parse_pdf, get_embeddings
from store import VectorStore
from models import SearchHits, ParsedDocument, IndexResult, AnswerResponse

load_dotenv()

workflow = inngest.Inngest(
    app_id="docquery",
    logger=logging.getLogger("uvicorn"),
    is_production=False,
    serializer=inngest.PydanticSerializer()
)

@workflow.create_function(
    fn_id="ingest-document",
    trigger=inngest.TriggerEvent(event="doc/ingest")
)

async def ingest_document(ctx: inngest.Context):
    def _parse(ctx: inngest.Context) -> ParsedDocument:
        pdf_path = ctx.event.data["pdf_path"]
        source_id = ctx.event.data.get("source_id", pdf_path)
        chunks = parse_pdf(pdf_path)
        return ParsedDocument(chunks=chunks, source_id=source_id)

    def _index(parsed) -> IndexResult:
        chunks = parsed.chunks
        source_id = parsed.source_id
        vecs = get_embeddings(chunks)
        ids = [str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source_id}:{i}")) for i in range(len(chunks))]
        payloads = [{"source": source_id, "text": chunks[i]} for i in range(len(chunks))]
        VectorStore().upsert(ids, vecs, payloads)
        return IndexResult(ingested=len(chunks))

    parsed = await ctx.step.run("parse-document", lambda: _parse(ctx), output_type=ParsedDocument)
    ingested = await ctx.step.run("index-embeddings", lambda: _index(parsed), output_type=IndexResult)

    return ingested.model_dump()

@workflow.create_function(
    fn_id="query-document",
    trigger=inngest.TriggerEvent(event="doc/query"),
    throttle=inngest.Throttle(limit=2, period=datetime.timedelta(minutes=1)),
    rate_limit=inngest.RateLimit(limit=1, period=datetime.timedelta(minutes=15), key="event.data.source_id")
)

async def query_document(ctx: inngest.Context):
    def _find_context(question: str, top_k: int = 5):
        query_vec = get_embeddings([question])[0]
        store = VectorStore()
        found = store.search(query_vec, top_k)
        return SearchHits(contexts=found["contexts"], sources=found["sources"])

    question = ctx.event.data["question"]
    top_k = int(ctx.event.data.get("top_k", 5))

    found = await ctx.step.run("find-context", lambda: _find_context(question, top_k), output_type=SearchHits)

    context_block = "\n\n".join(f" - {c}" for c in found.contexts)
    user_content = (
        "Use the following context to answer the question. \n\n"
        f"Context:\n{context_block}\n\n"
        f"Question: {question}\n"
        "Answer concisely using the context above"
    )

    adapter = ai.openai.Adapter(
        auth_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-4o-mini"
    )

    response = await ctx.step.ai.infer(
        "llm-answer",
        adapter=adapter,
        body={
            "max_tokens": 1024,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": "You answer questions using only the provided context"},
                {"role": "user", "content": user_content}
            ]
        }
    )

    answer = response["choices"][0]["message"]["content"].strip()
    return {"answer": answer, "sources": found.sources, "num_contexts": len(found.contexts)}

app = FastAPI()

inngest.fast_api.serve(app, workflow, [ingest_document, query_document])
