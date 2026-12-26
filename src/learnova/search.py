import os

from pydantic import SecretStr

from .data_loader import DataLoader
from .vector_store import VectorStore
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from .prompt import SYS_PROMPT, HUMAN_PROMPT

class RAGSearch:
    def __init__(self, notes_links: list[str], notes_folder: str, db_dir: str):
        load_dotenv()
        self.vector_store = VectorStore(notes_folder, db_dir)
        self.data_loader = DataLoader(notes_folder)
        try:
            self._initialize(notes_links)
        except Exception:
            self.close()
            raise

    def _initialize(self, notes_links: list[str]) -> None:
        self._load_rag(notes_links=notes_links)

        self.model = ChatOpenAI(
            base_url=os.environ["MODEL_BASE_URL"],
            api_key=SecretStr(os.environ["API_KEY"]),
            model=os.environ["LLM_MODEL"]
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYS_PROMPT),
                ("human", HUMAN_PROMPT),
            ]
        )

    def _load_rag(self, notes_links: list[str]):
        for notes_link in notes_links:
            if self.data_loader.save_notes(notes_link=notes_link) is None:
                raise ValueError(f"Failed to load class notes: {notes_link}")
        self.vector_store.build_from_document()

    def _format(self, chunks: list) -> str:
        return "\n\n---\n\n".join(f"Source: {d.metadata['source']} > {d.metadata.get('section','')}\n{d.page_content}" for d in chunks)

    def search(self, query_text, top_k=5):
        chunks = self.vector_store.query(query_text, top_k=top_k)
        context = self._format(chunks)
        chain = self.prompt | self.model
        return chain.invoke({"context": context, "question": query_text}).content

    def close(self) -> None:
        self.vector_store.close()
