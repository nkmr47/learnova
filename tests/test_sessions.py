import os
import unittest
from pathlib import Path
from unittest.mock import patch

import gradio as gr
from langchain_core.embeddings import Embeddings

from learnova import app
from learnova.vector_store import VectorStore


class LocalEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(text)), 1.0] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text)), 1.0]


class SessionTests(unittest.TestCase):
    def setUp(self):
        for patcher in (
            patch("learnova.search.load_dotenv"),
            patch("learnova.search.ChatOpenAI"),
            patch(
                "learnova.embedding_pipeline.HuggingFaceEmbeddings",
                return_value=LocalEmbeddings(),
            ),
            patch.dict(
                os.environ,
                {
                    "MODEL_BASE_URL": "http://localhost",
                    "API_KEY": "test",
                    "LLM_MODEL": "test",
                    "CHUNK_SIZE": "1000",
                    "CHUNK_OVERLAP": "200",
                },
            ),
            patch(
                "learnova.data_loader.DataLoader._get_notes_markdown",
                side_effect=lambda link: f"# Notes\n\nContent unique to {link}",
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(app._cleanup_all_sessions)

    def load(self, session_id: str, note: str):
        return app.load_notes(
            f"https://hackmd.io/{note}",
            gr.Request(session_hash=session_id),
            progress=lambda *args, **kwargs: None,
        )

    def test_sessions_are_isolated_and_unload_only_deletes_its_own_files(self):
        self.load("first", "first-note")
        self.load("second", "second-note")
        first = app._sessions["first"]
        second = app._sessions["second"]
        first_root = Path(first.folder.name)
        second_root = Path(second.folder.name)
        self.assertNotEqual(first_root, second_root)
        for session in (first, second):
            self.assertEqual(len(list(session.notes_folder.glob("*.md"))), 1)
            self.assertTrue((session.db_dir / "chroma.sqlite3").exists())
        assert first.rag is not None
        assert second.rag is not None
        first_client = first.rag.vector_store.client
        assert first_client is not None
        self.assertTrue(
            all("first-note" in doc.page_content for doc in first.rag.vector_store.query("notes"))
        )

        app.unload_session(gr.Request(session_hash="first"))

        self.assertFalse(first_root.exists())
        self.assertTrue(first.closed)
        self.assertTrue(first_client._closed)
        self.assertTrue(second_root.exists())
        self.assertTrue(
            all("second-note" in doc.page_content for doc in second.rag.vector_store.query("notes"))
        )
        app.cleanup_session("first")
        app.cleanup_session("second")
        self.assertFalse(second_root.exists())

    def test_changing_and_reloading_notes_remove_old_workspace(self):
        self.load("replace", "old-note")
        old_root = Path(app._sessions["replace"].folder.name)
        self.load("replace", "new-note")
        self.assertFalse(old_root.exists())
        session = app._sessions["replace"]
        assert session.rag is not None
        self.assertTrue(
            all("new-note" in doc.page_content for doc in session.rag.vector_store.query("notes"))
        )
        new_root = Path(session.folder.name)

        result = app.change_notes("replace")

        self.assertIsNone(result[0])
        self.assertFalse(new_root.exists())
        self.assertNotIn("replace", app._sessions)

    def test_failed_initialization_closes_client_and_removes_workspace(self):
        session = app._SessionNotes()
        root = Path(session.folder.name)
        with (
            patch("learnova.app._SessionNotes", return_value=session),
            patch("learnova.search.ChatOpenAI", side_effect=RuntimeError("Model unavailable")),
            patch(
                "learnova.vector_store.VectorStore.close",
                autospec=True,
                side_effect=VectorStore.close,
            ) as close,
        ):
            with self.assertRaisesRegex(gr.Error, "Model unavailable"):
                self.load("failed", "note")

            close.assert_called_once()
        self.assertFalse(root.exists())
        self.assertNotIn("failed", app._sessions)

    def test_state_deletion_callback_and_shutdown_cleanup(self):
        self.load("state", "note")
        self.load("shutdown", "note")
        roots = [Path(session.folder.name) for session in app._sessions.values()]
        demo = app.build_app()
        state = next(component for component in demo.blocks.values() if isinstance(component, gr.State))

        state.delete_callback("state")
        self.assertNotIn("state", app._sessions)
        app._cleanup_all_sessions()

        self.assertTrue(all(not root.exists() for root in roots))
