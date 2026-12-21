## Architecture

```mermaid
flowchart LR
    User["User / Browser"] --> App["Flask Web App (src/app.py)"]
    App --> AI1["AI-1: Topic & Summary (ai_service.py, Pydantic)"]
    App --> AI2["AI-2: Semantic RAG Search (vector_store.py)"]
    App --> AI3["AI-3: Agent (get_today, list_entries, create_entry)"]
    AI1 --> Guard["Safety & Resilience (prompt_data.py, resilience.py)"]
    AI2 --> Guard
    AI3 --> Guard
    Guard --> Chat["Ollama Chat Model (qwen3:4b-instruct)"]
    AI2 --> Embed["Ollama Embedding Model (embeddinggemma)"]
    App --> DB[("PostgreSQL + pgvector (Docker: ragdb)")]
    AI2 --> DB
    AI3 --> DB
```

## AI features

| Feature | What it does | Model | Data sent to the model |
|---------|--------------|-------|------------------------|
| AI-1 | Detects entry topic (`topic`) and generates a concise summary (`summary`, up to 2 sentences) | `qwen3:4b-instruct` | Diary entry text inside `<user_text>` |
| AI-2 | Semantic RAG search over diary entries and grounded Q&A with source citations | `embeddinggemma` + `qwen3:4b-instruct` | Retrieved entry fragments inside `<context>` and user question inside `<question>` |
| AI-3 | Tool-using agent that reads entries for a period (`list_entries`) and creates a monthly summary entry (`create_entry`) on requests like "Підсумуй мій місяць" | `qwen3:4b-instruct` | User request inside `<user_request>` and tool outputs inside `<tool_result>` |

Models run locally in Ollama: user data does not leave the computer.

**Limitations:** Because the app runs small local models (`qwen3:4b-instruct`, `embeddinggemma`), CPU inference can take 10–60 seconds per request. The model may occasionally miss subtle context, produce inaccurate summaries, or misformat outputs if prompts are ambiguous, and RAG search will return outdated results if entries are not reindexed after changes. Always review AI-generated text before saving.

## Installation and run

1. **Prerequisites:** Python 3, Docker Desktop, Git, and Ollama.
2. **Clone the repository:**
   ```bash
   git clone [https://github.com/didukh-arch/readers-diary.git](https://github.com/didukh-arch/readers-diary.git)
   cd readers-diary
   ```
3. **Download local Ollama models:**
   ```bash
   ollama pull qwen3:4b-instruct
   ollama pull embeddinggemma
   ```
   Verify Ollama is running at `http://localhost:11434`.
4. **Start PostgreSQL with `pgvector` in Docker** (replace `<your-password>` with your local password; never commit real passwords):
   ```bash
   docker run -d --name ragdb -e POSTGRES_PASSWORD=<your-password> -p 5433:5432 pgvector/pgvector:pg17
   ```
   If the container already exists, simply run `docker start ragdb`.
5. **Enable `pgvector` and create the embeddings table:**
   ```bash
   docker exec ragdb psql -U postgres -c "CREATE EXTENSION IF NOT EXISTS vector;"
   docker exec ragdb psql -U postgres -c "CREATE TABLE IF NOT EXISTS record_embeddings (record_id int PRIMARY KEY, content text NOT NULL, embedding vector(768) NOT NULL);"
   ```
6. **Configure local database credentials** (do not commit real passwords or secrets to Git — check `.gitignore` and use your local environment variable/config matching `src/vector_store.py`).
7. **Install Python dependencies** (inside your virtual environment, if used — e.g. `flask`, `pydantic`, `pg8000`, and any other packages imported in `src/`).
8. **Run the application:**
   ```bash
   python src/app.py
   ```
   *(On Windows you can also use `py src/app.py`.)*
9. **Verify it works:**
   - Open `http://127.0.0.1:5000` in your browser.
   - Index saved entries for RAG search by visiting `http://127.0.0.1:5000/ai/reindex`.
   - Test AI-1 (generate topic & summary), AI-2 (ask a question over saved entries), and AI-3 (ask to summarize a month and save it).
   - Run automated unit tests in `tests/` (for example, `pytest` or `python -m unittest discover tests`) and check AI-1 evaluation at `http://127.0.0.1:5000/ai/eval` while in development mode.