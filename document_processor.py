from openai import OpenAI
from llama_index.readers.file import PDFReader
from llama_index.core.node_parser import SentenceSplitter
from dotenv import load_dotenv

load_dotenv()

openai_client = OpenAI()

embed_model = "text-embedding-3-large"
embed_dimension = 3072

splitter = SentenceSplitter(chunk_size=1000, chunk_overlap=200)

def parse_pdf(path: str):
    docs = PDFReader().load_data(file=path)
    texts = [d.text for d in docs if getattr(d, "text", None)]
    chunks = []
    for t in texts:
        chunks.extend(splitter.split_text(t))
    return chunks

def get_embeddings(texts: list[str]) -> list[list[float]]:
    response = openai_client.embeddings.create(
        model=embed_model,
        input=texts
    )

    return [item.embedding for item in response.data]
