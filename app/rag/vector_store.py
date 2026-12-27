
import uuid
import chromadb

from sentence_transformers import SentenceTransformer
from app.core.config import settings


# Load the embedding model only once
_model = None
_client = None
_collection = None


def get_model():
    global _model

    if _model is None:
        _model = SentenceTransformer(
            "sentence-transformers/all-MiniLM-L6-v2"
        )

    return _model


def get_collection():
    global _client, _collection

    if _collection is None:
        _client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIRECTORY
        )

        _collection = _client.get_or_create_collection(
            name="formsathi_documents",
            metadata={"hnsw:space": "cosine"},
        )

    return _collection


def split_text(text: str, chunk_size: int = 800, overlap: int = 120):
    """Split extracted text into overlapping chunks."""

    words = text.split()
    chunks = []

    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])

        if chunk.strip():
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


def index_document(
    text: str,
    application_id: int,
    document_id: int,
    filename: str,
):
    """Convert document text into embeddings and store in ChromaDB."""

    chunks = split_text(text)

    if not chunks:
        return 0

    model = get_model()
    collection = get_collection()

    embeddings = model.encode(
        chunks,
        normalize_embeddings=True,
    ).tolist()

    collection.add(
        ids=[
            str(uuid.uuid4()) for _ in chunks
        ],
        documents=chunks,
        embeddings=embeddings,
        metadatas=[
            {
                "application_id": application_id,
                "document_id": document_id,
                "filename": filename,
                "chunk_index": index,
            }
            for index in range(len(chunks))
        ],
    )

    return len(chunks)


def search_documents(
    query: str,
    application_id: int,
    top_k: int = 5,
):
    """Find relevant document chunks for a user's question."""

    model = get_model()
    collection = get_collection()

    query_embedding = model.encode(
        [query],
        normalize_embeddings=True,
    ).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=top_k,
        where={"application_id": application_id},
    )

    return results
