import asyncio
import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from unstructured.partition.pdf import partition_pdf
from unstructured.chunking.title import chunk_by_title


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
VECTOR_STORES_DIR = BASE_DIR / "vector_stores"
DOCUMENTS_REGISTRY = BASE_DIR / "documents_registry.json"

TOP_K = int(os.getenv("RAG_TOP_K", "3"))
MODEL_CANDIDATES = [
    model.strip()
    for model in os.getenv(
        "GROQ_MODEL_CANDIDATES",
        "llama-3.3-70b-versatile",
    ).split(",")
    if model.strip()
]

embedding_model: HuggingFaceEmbeddings | None = None
document_registry: dict[str, Any] = {}


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question")
    include_sources: bool = Field(
        default=False,
        description="Include retrieved source snippets in response",
    )


class QueryResponse(BaseModel):
    query: str
    answer: str
    model_used: str
    source_count: int
    sources: list[dict[str, Any]] | None = None


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    status: str
    chunks_created: int
    message: str


class DocumentInfo(BaseModel):
    document_id: str
    filename: str
    uploaded_at: str
    chunk_count: int


def _load_registry() -> None:
    global document_registry
    if DOCUMENTS_REGISTRY.exists():
        with open(DOCUMENTS_REGISTRY, "r") as f:
            document_registry = json.load(f)
    else:
        document_registry = {}


def _save_registry() -> None:
    with open(DOCUMENTS_REGISTRY, "w") as f:
        json.dump(document_registry, f, indent=2)


def _extract_original_content(chunk: Any) -> dict[str, Any]:
    if not hasattr(chunk, "metadata"):
        return {}

    raw = chunk.metadata.get("original_content")
    if not raw:
        return {}

    if isinstance(raw, dict):
        return raw

    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    return {}


def _build_multimodal_message(chunks: list[Any], query: str) -> HumanMessage:
    prompt_text = (
        f"Based on the following documents, please answer this question: {query}\n\n"
        "CONTENT TO ANALYZE:\n"
    )

    for index, chunk in enumerate(chunks, start=1):
        prompt_text += f"--- Document {index} ---\n"
        original_data = _extract_original_content(chunk)

        raw_text = original_data.get("raw_text", "")
        if raw_text:
            prompt_text += f"TEXT:\n{raw_text}\n\n"

        tables_html = original_data.get("tables_html", [])
        if tables_html:
            prompt_text += "TABLES:\n"
            for table_index, table in enumerate(tables_html, start=1):
                prompt_text += f"Table {table_index}:\n{table}\n\n"

        prompt_text += "\n"

    prompt_text += (
        "Please provide a clear, comprehensive answer using the text, tables, and images above. "
        "If the documents do not contain sufficient information to answer the question, say "
        '"I do not have enough information to answer that question based on the provided documents."\n\n'
        "ANSWER:"
    )

    return HumanMessage(content=prompt_text)


def generate_final_answer(chunks: list[Any], query: str) -> tuple[str, str]:
    message = _build_multimodal_message(chunks, query)
    last_error: Exception | None = None

    for model_name in MODEL_CANDIDATES:
        try:
            llm = ChatGroq(model=model_name, temperature=0)
            response = llm.invoke([message])
            return response.content, model_name
        except Exception as exc:
            last_error = exc
            continue

    raise RuntimeError(f"All configured Groq models failed. Last error: {last_error}")


def _process_pdf_to_vector_store(
    pdf_path: Path, doc_id: str
) -> tuple[int, str]:
    try:
        elements = partition_pdf(
            filename=str(pdf_path),
            strategy="hi_res",
            infer_table_structure=True,
            extract_image_block_types=["Image"],
            extract_image_block_to_payload=True,
        )

        chunks = chunk_by_title(
            elements,
            max_characters=3000,
            new_after_n_chars=2400,
            combine_text_under_n_chars=500,
        )

        langchain_docs = []
        for chunk in chunks:
            content_data = {
                "text": chunk.text,
                "tables": [],
                "images": [],
                "types": ["text"],
            }

            if hasattr(chunk, "metadata") and hasattr(chunk.metadata, "orig_elements"):
                for element in chunk.metadata.orig_elements:
                    element_type = type(element).__name__
                    if element_type == "Table":
                        content_data["types"].append("table")
                        table_html = getattr(
                            element.metadata, "text_as_html", element.text
                        )
                        content_data["tables"].append(table_html)
                    elif element_type == "Image":
                        if (
                            hasattr(element, "metadata")
                            and hasattr(element.metadata, "image_base64")
                        ):
                            content_data["types"].append("image")
                            content_data["images"].append(element.metadata.image_base64)

            doc = Document(
                page_content=chunk.text,
                metadata={
                    "original_content": json.dumps(
                        {
                            "raw_text": content_data["text"],
                            "tables_html": content_data["tables"],
                            "images_base64": content_data["images"],
                        }
                    )
                },
            )
            langchain_docs.append(doc)

        vector_store_path = VECTOR_STORES_DIR / doc_id / "chroma_db"
        vector_store_path.parent.mkdir(parents=True, exist_ok=True)

        Chroma.from_documents(
            documents=langchain_docs,
            embedding=embedding_model,
            persist_directory=str(vector_store_path),
            collection_metadata={"hnsw:space": "cosine"},
        )

        return len(langchain_docs), "Successfully processed PDF and created vector store"
    except Exception as exc:
        raise RuntimeError(f"PDF processing failed: {exc}") from exc


app = FastAPI(title="Multi-Modal Document RAG API", version="2.0.0")

# Add CORS middleware to allow frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    global embedding_model

    UPLOADS_DIR.mkdir(exist_ok=True)
    VECTOR_STORES_DIR.mkdir(exist_ok=True)

    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY is missing. Set it in .env or environment variables.")

    embedding_model = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    _load_registry()


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "uploaded_documents": len(document_registry),
        "top_k": TOP_K,
        "model_candidates": MODEL_CANDIDATES,
    }


@app.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    doc_id = str(uuid.uuid4())
    file_path = UPLOADS_DIR / f"{doc_id}_{file.filename}"

    try:
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)

        chunk_count, message = await asyncio.to_thread(
            _process_pdf_to_vector_store, file_path, doc_id
        )

        document_registry[doc_id] = {
            "filename": file.filename,
            "uploaded_at": datetime.utcnow().isoformat(),
            "chunk_count": chunk_count,
            "file_path": str(file_path),
        }
        _save_registry()

        return UploadResponse(
            document_id=doc_id,
            filename=file.filename,
            status="success",
            chunks_created=chunk_count,
            message=message,
        )
    except Exception as exc:
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Upload failed: {exc}") from exc


@app.get("/documents")
def list_documents() -> list[DocumentInfo]:
    return [
        DocumentInfo(
            document_id=doc_id,
            filename=info["filename"],
            uploaded_at=info["uploaded_at"],
            chunk_count=info["chunk_count"],
        )
        for doc_id, info in document_registry.items()
    ]


@app.get("/documents/{document_id}")
def get_document_info(document_id: str) -> DocumentInfo:
    if document_id not in document_registry:
        raise HTTPException(status_code=404, detail="Document not found")

    info = document_registry[document_id]
    return DocumentInfo(
        document_id=document_id,
        filename=info["filename"],
        uploaded_at=info["uploaded_at"],
        chunk_count=info["chunk_count"],
    )


@app.post("/documents/{document_id}/query", response_model=QueryResponse)
def query_document(document_id: str, request: QueryRequest) -> QueryResponse:
    if document_id not in document_registry:
        raise HTTPException(status_code=404, detail="Document not found")

    vector_store_path = VECTOR_STORES_DIR / document_id / "chroma_db"
    if not vector_store_path.exists():
        raise HTTPException(status_code=500, detail="Vector store not found for document")

    try:
        vector_db = Chroma(
            persist_directory=str(vector_store_path),
            embedding_function=embedding_model,
        )
        retriever = vector_db.as_retriever(search_kwargs={"k": TOP_K})
        chunks = retriever.invoke(request.query)
        answer, model_used = generate_final_answer(chunks, request.query)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Query failed: {exc}") from exc

    sources: list[dict[str, Any]] | None = None
    if request.include_sources:
        sources = []
        for index, chunk in enumerate(chunks, start=1):
            sources.append(
                {
                    "chunk_index": index,
                    "preview": chunk.page_content[:400],
                    "has_original_content": "original_content" in chunk.metadata,
                }
            )

    return QueryResponse(
        query=request.query,
        answer=answer,
        model_used=model_used,
        source_count=len(chunks),
        sources=sources,
    )


@app.delete("/documents/{document_id}")
def delete_document(document_id: str) -> dict[str, str]:
    if document_id not in document_registry:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = Path(document_registry[document_id]["file_path"])
    if file_path.exists():
        file_path.unlink()

    vector_store_path = VECTOR_STORES_DIR / document_id
    if vector_store_path.exists():
        shutil.rmtree(vector_store_path)

    del document_registry[document_id]
    _save_registry()

    return {"status": "deleted", "document_id": document_id}
