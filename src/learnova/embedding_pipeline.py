import os
from functools import lru_cache
from pathlib import Path

from chromadb.api import ClientAPI
from fastembed import TextEmbedding
from langchain_community.vectorstores import Chroma
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from langchain_core.documents import Document

class FastEmbedEmbeddings(Embeddings):
    """ONNX-based embeddings; avoids loading PyTorch to keep memory low."""

    def __init__(self, model_name: str):
        if "/" not in model_name:
            model_name = f"sentence-transformers/{model_name}"
        self.model = TextEmbedding(model_name=model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts, batch_size=4)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def get_embedding_model(model_name: str) -> FastEmbedEmbeddings:
    # Shared by all sessions so the model is only held in memory once.
    return FastEmbedEmbeddings(model_name)


class EmbeddingPipeline:
    def __init__(self, notes_folder: str, db_dir: str):
        self.notes_folder = notes_folder
        self.db_dir = db_dir
        os.makedirs(self.db_dir, exist_ok=True)
        embedding_model = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        self.embedding_model = get_embedding_model(embedding_model)
        self.chunk_size = int(os.environ.get("CHUNK_SIZE", "1000"))
        self.chunk_overlap = int(os.environ.get("CHUNK_OVERLAP", "200"))
        print(f"[INFO] Loaded embedding model: {embedding_model}")

    def chunk_documents(self) -> list[Document]:
        """
        Chunk the markdown documents in the notes folder into smaller sections based on headers and character limits.
        Returns a list of Document objects containing the chunks.

        Each chunk will have metadata indicating its source file and section heading path.
        """
        chunks: list[Document] = []
        HEADERS = [("#", "h1"), ("##", "h2"), ("###", "h3")]
        header_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=HEADERS, strip_headers=False)
        chunk_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap
        )

        for path in Path(self.notes_folder).rglob("*.md"):
            print(f"[INFO] Processing file: {path}")
            markdown_text = path.read_text(encoding="utf-8")
            header_documents = header_splitter.split_text(markdown_text)
            for section in header_documents:
                section.metadata["source"] = path.name
                # Build the heading path, e.g. "OOP > Polymorphism > Method Overriding"
                path_str = " > ".join(
                    section.metadata[k] for k in ("h1", "h2", "h3") if k in section.metadata
                )
                section.metadata["section"] = path_str
                section.page_content = f"[{path_str}]\n\n{section.page_content}" if path_str else section.page_content
                chunks.extend(chunk_splitter.split_documents([section]))

        print(f"[INFO] Total chunks created: {len(chunks)}")
        return chunks

    def embed_chunks_to_chroma(self, chunks: list[Document], client: ClientAPI) -> Chroma:
        print(f"[INFO] Embedding {len(chunks)} chunks to Chroma...")
        return Chroma.from_documents(
            chunks,
            self.embedding_model,
            persist_directory=self.db_dir,
            client=client,
            collection_name="class_notes"
        )
