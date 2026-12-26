import atexit
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from urllib.parse import urlparse

import gradio as gr

from .search import RAGSearch


class _SessionNotes:
    def __init__(self):
        self.folder = TemporaryDirectory(prefix="learnova-session-")
        self.notes_folder = Path(self.folder.name, "notes")
        self.db_dir = Path(self.folder.name, "chroma_db")
        self.notes_folder.mkdir()
        self.db_dir.mkdir()
        self.rag: RAGSearch | None = None
        self.lock = RLock()
        self.closed = False

    def close(self) -> None:
        with self.lock:
            if self.closed:
                return
            if self.rag is not None:
                self.rag.close()
                self.rag = None
            self.folder.cleanup()
            self.closed = True


_sessions: dict[str, _SessionNotes] = {}
_sessions_lock = RLock()


def cleanup_session(session_id: str | None) -> None:
    if session_id is None:
        return
    with _sessions_lock:
        session = _sessions.get(session_id)
    if session is not None:
        session.close()
        with _sessions_lock:
            if _sessions.get(session_id) is session:
                del _sessions[session_id]


def unload_session(request: gr.Request) -> None:
    cleanup_session(request.session_hash)


def _cleanup_all_sessions() -> None:
    with _sessions_lock:
        session_ids = list(_sessions)
    for session_id in session_ids:
        cleanup_session(session_id)


atexit.register(_cleanup_all_sessions)


def _parse_links(raw_links: str) -> tuple[list[str], list[str]]:
    """Split user input into valid hackmd.io links and invalid entries."""
    entries = [e.strip() for e in re.split(r"[\s,]+", raw_links or "") if e.strip()]
    valid, invalid = [], []
    for entry in dict.fromkeys(entries):
        parsed = urlparse(entry)
        host = (parsed.hostname or "").lower()
        if parsed.scheme in ("http", "https") and (host == "hackmd.io" or host.endswith(".hackmd.io")):
            valid.append(entry)
        else:
            invalid.append(entry)
    return valid, invalid


def load_notes(raw_links: str, request: gr.Request, progress=gr.Progress()):
    valid, invalid = _parse_links(raw_links)
    if invalid:
        raise gr.Error(f"These are not valid hackmd.io links: {', '.join(invalid)}")
    if not valid:
        raise gr.Error("Please enter at least one hackmd.io link.")
    session_id = request.session_hash
    if not session_id:
        raise gr.Error("No browser session found. Please refresh the page.")

    progress(0, desc="Fetching notes and building the knowledge base...")
    cleanup_session(session_id)
    session = _SessionNotes()
    with _sessions_lock:
        _sessions[session_id] = session
    try:
        with session.lock:
            if session.closed:
                raise gr.Error("The session has ended. Please refresh the page.")
            session.rag = RAGSearch(
                notes_links=valid,
                notes_folder=str(session.notes_folder),
                db_dir=str(session.db_dir),
            )
    except Exception as e:
        cleanup_session(session_id)
        raise gr.Error(f"Failed to load notes: {e}") from e

    links_md = "\n".join(f"- {link}" for link in valid)
    return (
        session_id,
        [],
        gr.update(visible=False),
        gr.update(visible=True),
        f"**Loaded {len(valid)} note(s):**\n{links_md}",
    )


def ask_question(question: str, history: list, session_id: str | None):
    question = (question or "").strip()
    if not question:
        return "", history
    with _sessions_lock:
        session = _sessions.get(session_id) if session_id else None
    if session is None:
        raise gr.Error("Please load your class notes first.")

    try:
        with session.lock:
            if session.closed or session.rag is None:
                raise gr.Error("The session has ended. Please load your notes again.")
            answer = session.rag.search(query_text=question)
    except Exception as e:
        answer = f"⚠️ Error while answering: {e}"

    history = history + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": str(answer)},
    ]
    return "", history


def change_notes(session_id: str | None):
    cleanup_session(session_id)
    return None, [], gr.update(visible=True), gr.update(visible=False), ""


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Learnova - Class Notes Assistant") as demo:
        gr.Markdown("# 📚 Learnova\nAsk questions about your hackmd.io class notes.")
        rag_state = gr.State(None, delete_callback=cleanup_session)

        with gr.Column(visible=True) as links_section:
            links_input = gr.Textbox(
                label="HackMD class notes links",
                placeholder="https://hackmd.io/@user/note-1\nhttps://hackmd.io/@user/note-2",
                info="Enter one or more hackmd.io links (one per line, or comma separated).",
                lines=4,
            )
            submit_btn = gr.Button("Submit", variant="primary")

        with gr.Column(visible=False) as qa_section:
            loaded_md = gr.Markdown()
            chatbot = gr.Chatbot(label="Q&A", height=550, buttons=["copy", "copy_all"])
            question_input = gr.Textbox(
                label="Your question",
                placeholder="Ask anything from your class notes...",
                lines=2,
            )
            with gr.Row():
                ask_btn = gr.Button("Ask", variant="primary")
                clear_btn = gr.Button("Clear conversation")
                change_btn = gr.Button("Change notes")

        submit_btn.click(
            load_notes,
            inputs=links_input,
            outputs=[rag_state, chatbot, links_section, qa_section, loaded_md],
        )
        for trigger in (ask_btn.click, question_input.submit):
            trigger(
                ask_question,
                inputs=[question_input, chatbot, rag_state],
                outputs=[question_input, chatbot],
            )
        clear_btn.click(lambda: [], outputs=chatbot)
        change_btn.click(
            change_notes,
            inputs=rag_state,
            outputs=[rag_state, chatbot, links_section, qa_section, loaded_md],
        )
        demo.unload(unload_session)

    return demo


def _server_settings() -> tuple[str, int]:
    """Listen on all interfaces when a platform such as Render provides PORT."""
    port = os.environ.get("PORT") or os.environ.get("GRADIO_SERVER_PORT") or "7860"
    default_host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    host = os.environ.get("GRADIO_SERVER_NAME", default_host)
    return host, int(port)


def launch() -> None:
    host, port = _server_settings()
    build_app().launch(server_name=host, server_port=port)
