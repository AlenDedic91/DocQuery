import pydantic

class ParsedDocument(pydantic.BaseModel):
    chunks: list[str]
    source_id: str = ""

class IndexResult(pydantic.BaseModel):
    ingested: int

class SearchHits(pydantic.BaseModel):
    contexts: list[str]
    sources: list[str]

class AnswerResponse(pydantic.BaseModel):
    answer: str
    sources: list[str]
    num_contexts: int
