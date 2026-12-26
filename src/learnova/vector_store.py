from chromadb.api.client import Client
from chromadb.config import Settings

from .embedding_pipeline import EmbeddingPipeline
from langchain_core.documents import Document

class VectorStore:
    def __init__(self, notes_folder: str, db_dir: str):
        self.notes_folder = notes_folder
        self.db_dir = db_dir
        self.vectors = []
        self.db = None
        self.client: Client | None = None

    def build_from_document(self):
        print(f"[INFO] Building vector store from document...")
        embedding_pipeline = EmbeddingPipeline(self.notes_folder, self.db_dir)
        chunks = embedding_pipeline.chunk_documents()
        self.client = Client(
            settings=Settings(is_persistent=True, persist_directory=self.db_dir)
        )
        self.db = embedding_pipeline.embed_chunks_to_chroma(chunks, self.client)
        print(f"[INFO] Vector store built and persisted at: {embedding_pipeline.db_dir}")

    def query(self, query_text, top_k=5) -> list[Document]:
        print(f"[INFO] Querying vector store with: {query_text}")
        if self.db is None:
            raise ValueError("Vector store is not built yet.")
        return self.db.similarity_search(query_text, k=top_k)

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
        self.db = None
