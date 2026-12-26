# Learnova

**Ask questions about your HackMD class notes through a simple web interface.**

Learnova downloads notes from one or more `hackmd.io` links, finds relevant
sections, and uses a language model to explain them. Answers appear as Markdown,
and previous questions and answers stay visible while you continue studying.

## Features

- Load multiple HackMD notes at once.
- Ask multiple questions without losing earlier answers from the screen.
- Read formatted answers with headings, lists, and code blocks.
- Clear the conversation or switch to a different set of notes.
- Keep each browser session's notes and search database separate.
- Automatically clean up session files when the session ends.

## Requirements

- **Python 3.12 or newer.** The repository's default Python version is 3.12.
- **[uv](https://docs.astral.sh/uv/getting-started/installation/)** to install
  dependencies and run the application.
- An API key and model name for an **OpenAI-compatible chat API**.
- Internet access to download notes, download the embedding model on first use,
  and reach your configured chat API.

Embeddings run locally on the CPU using ONNX (FastEmbed) rather than PyTorch, so
the app uses roughly 450 MB of memory and needs no device configuration on
Windows, Linux, or macOS.

## Quick start

### 1. Get the project and install dependencies

Clone or download this repository, then open a terminal in the project directory
(the folder containing [pyproject.toml](pyproject.toml)).

```bash
uv sync
```

This creates a local virtual environment and installs the project dependencies.

### 2. Configure the model

Copy the example configuration:

```bash
cp .env_sample .env
```

In Windows PowerShell, use `Copy-Item .env_sample .env` instead.

Edit the new `.env` file with your own credentials and model name:

```dotenv
MODEL_BASE_URL=https://api.openai.com/v1
API_KEY=your-api-key
LLM_MODEL=your-model-name
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
```

- Replace `your-api-key` with your provider's API key.
- Replace `your-model-name` with a chat model available to your account.
  The model name in the example file is only an example.
- For another OpenAI-compatible provider, also replace `MODEL_BASE_URL` with
  its API base URL.

**Do not commit API keys or share your `.env` file.** It is ignored by Git.

### 3. Start Learnova

```bash
uv run learnova
```

Open the local URL printed in the terminal, usually
**http://127.0.0.1:7860**. Keep the terminal running while you use the app.
Press **Ctrl+C** in the terminal to stop it.

## How to use it

1. **Enter your notes links.** Paste one or more HackMD URLs into the links box.
   Separate them with newlines, commas, or spaces. Duplicate URLs are removed.
2. **Click Submit.** Learnova downloads the notes and builds a search database.
   The first submission can take longer because the embedding model may need
   to be downloaded.
3. **Ask a question.** Once loading finishes, the Q&A panel appears. Type a
   question and click **Ask**, or submit it with Enter.
4. **Keep asking.** Answers are displayed as Markdown, and earlier exchanges
   remain visible.

For example, you can load this note:

```text
https://hackmd.io/community/@clientsideproving/recursive-spartan-whir
```

Then try questions such as:

- "Explain the main topic in these notes."
- "Walk me through one of the examples."
- "What are the key points I should revise?"

| Button | What it does |
| --- | --- |
| **Submit** | Loads the selected notes and opens the Q&A panel. |
| **Ask** | Answers a question using relevant sections of the loaded notes. |
| **Clear conversation** | Removes visible Q&A history but keeps the loaded notes. |
| **Change notes** | Deletes the current session's notes and database, clears the conversation, and returns to the links screen. |

> Notes must be accessible to the app without logging into HackMD. The app
> does not use your browser's HackMD login or cookies.

## How answers are generated

Learnova uses **retrieval-augmented generation (RAG)**: it searches your notes
before asking the model to answer.

```text
HackMD links
    |
    v
Download Markdown notes
    |
    v
Split notes into smaller sections
    |
    v
Create local embeddings and store them in Chroma
    |
    v
Find relevant sections for each question
    |
    v
Send the question and those sections to the chat model
    |
    v
Display the answer as Markdown
```

The model is instructed to answer from the supplied notes and say when the
answer is missing. However, generated answers can still contain mistakes;
check important details against the original notes.

**History is displayed, not sent as conversation context.** Each question is
currently answered independently. For follow-up questions, name the topic
explicitly rather than relying on phrases such as "explain that again."

## Session storage and privacy

Notes and the Chroma database are stored **on the machine running Python**,
not in browser `sessionStorage` or `localStorage`.

Each browser session gets a separate directory in the operating system's
temporary-files location:

```text
learnova-session-<unique-id>/
    notes/
    chroma_db/
```

- Normal tab closure or refresh triggers session cleanup.
- **Change notes** also cleans up the current workspace.
- Failed initialization removes its temporary workspace.
- Normal application exit cleans up remaining sessions.
- Chroma is closed before its session folder is deleted.

Disconnect detection is not always immediate. Gradio's state-deletion callback
provides delayed cleanup, normally after its 60-minute retention period.
A forced process termination or machine crash cannot guarantee cleanup.
Existing legacy folders under `src/data/` are left untouched.

**The chat API receives your question and retrieved excerpts from your notes.**
Use a provider you trust, review its privacy policy, and consider API costs
before submitting sensitive material. The embedding model runs locally;
its downloaded model cache is separate from the temporary session files and
is not deleted when a session ends.

## Configuration reference

| Variable | Required? | Purpose |
| --- | --- | --- |
| `MODEL_BASE_URL` | Yes | Base URL of your OpenAI-compatible API. |
| `API_KEY` | Yes | Credential for that API. |
| `LLM_MODEL` | Yes | Chat model identifier supported by your provider. |
| `EMBEDDING_MODEL` | No | Local FastEmbed/ONNX model; defaults to `all-MiniLM-L6-v2`. Must be a model supported by FastEmbed. |
| `CHUNK_SIZE` | No | Maximum chunk size in characters; defaults to `1000`. |
| `CHUNK_OVERLAP` | No | Overlap between chunks in characters; defaults to `200`. |

Chunk settings must be integers. `CHUNK_SIZE` must be positive.
`CHUNK_OVERLAP` must be non-negative and no greater than `CHUNK_SIZE`.

The application loads `.env` when notes are submitted. Existing environment
variables take precedence. After changing configuration, restart the app
and submit the notes again.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `uv: command not found` | Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and reopen your terminal. |
| Missing `API_KEY`, `MODEL_BASE_URL`, or `LLM_MODEL` | Create `.env` in the project directory and fill in all required values. |
| Authentication error or model not found | Check the API key, base URL, model identifier, and your account's model access. |
| Notes fail to load | Confirm the URL is a HackMD link and the note is accessible without logging in. Check network access. |
| First submission is slow | The embedding model may be downloading. Check the terminal for progress or download errors. |
| Invalid chunk settings | Use integer values and ensure overlap does not exceed chunk size. |
| Session has ended | Reload the page and submit your notes again. |
| Answer does not address a follow-up | Include the topic in the question; previous chat messages are not sent to the model. |

If a problem persists, inspect the terminal traceback. Remove credentials and
sensitive note content before sharing logs.

## Project structure

| File or folder | Responsibility |
| --- | --- |
| [src/learnova/app.py](src/learnova/app.py) | Gradio interface, session tracking, and workspace cleanup. |
| [src/learnova/__init__.py](src/learnova/__init__.py) | Entry point for the `learnova` command. |
| [src/learnova/data_loader.py](src/learnova/data_loader.py) | Downloads and saves HackMD notes. |
| [src/learnova/embedding_pipeline.py](src/learnova/embedding_pipeline.py) | Splits Markdown and creates embeddings. |
| [src/learnova/vector_store.py](src/learnova/vector_store.py) | Builds, queries, and closes the Chroma database. |
| [src/learnova/search.py](src/learnova/search.py) | Combines retrieved notes with the chat model. |
| [src/learnova/prompt.py](src/learnova/prompt.py) | Instructions for notes-grounded answers. |
| [tests/](tests/) | Regression tests for chunking and session isolation/cleanup. |
| [.env_sample](.env_sample) | Example model and chunk configuration. |
| [pyproject.toml](pyproject.toml) | Dependencies, Python requirements, and command configuration. |

## Run the tests

From the project directory:

```bash
uv run python -m unittest discover -s tests -v
```

The tests cover environment-based chunk settings, isolated session databases,
and cleanup on session changes, unload, initialization failure, and shutdown.
They use mocked note downloads and model components, so they do not require
live HackMD requests or paid model calls.