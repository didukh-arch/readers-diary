# Personal Diary ("Особистий щоденник")

A full-stack personal diary web application with local AI integration: automatic topic and summary extraction, semantic RAG search over past entries, and a tool-using AI agent. Built with Python, Flask, PostgreSQL (`pgvector`), Docker, and Ollama (`qwen3:4b-instruct`).

## Screenshots

![Main screen and AI-1 analysis](docs/screenshots/main.png)
![AI-2 semantic RAG search](docs/screenshots/ai-search.png)
![AI-3 diary agent](docs/screenshots/ai-agent.png)

## Features

- **Diary Management:** Create and view personal diary entries with date, title, content, and short summary.
- **AI-1 (Topic & Summary):** Automatically generates a concise Ukrainian topic (2–5 words) and summary (up to 2 sentences) with Pydantic JSON schema validation.
- **AI-2 (Semantic RAG Search):** Indexes diary entries as vector embeddings in PostgreSQL (`pgvector`) and answers natural-language questions grounded in saved entries.
- **AI-3 (AI Agent):** Executes multi-step user requests such as summarizing a month of entries and saving the resulting summary.
- **Reliability & Safety:** Configured timeouts, output token limits, request resilience handling, structured call logging, and XML tag isolation (`<user_text>`, `<context>`, `<question>`, `<user_request>`, `<tool_result>`) to defend against prompt injection.

## Tech Stack

- **Backend:** Python, Flask, Pydantic
- **Database & Vector Search:** PostgreSQL with `pgvector` (Docker), `pg8000`
- **Local LLM:** Ollama (`qwen3:4b-instruct`)
- **Frontend:** HTML, CSS, JavaScript

## Project Structure

```text
readers-diary/
├── Prompts/
│   └── ai1-system.txt       # System prompt with security rules for AI-1
├── docs/
│   ├── screenshots/         # UI and AI feature screenshots
│   └── portfolio-links.md   # Project, profile, portfolio, and resume links
├── src/
│   ├── app.py               # Flask application and routes
│   ├── ai_service.py        # AI-1 analysis logic and schema validation
│   ├── vector_store.py      # PostgreSQL/pgvector connection and storage
│   ├── prompt_data.py       # XML tag wrapper for prompt-injection protection
│   └── resilience.py        # Timeouts, limits, and AI call logging
├── config.json              # Ollama endpoint and model configuration
├── LICENSE                  # MIT License
└── README.md
```

## Getting Started

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/didukh-arch/readers-diary.git](https://github.com/didukh-arch/readers-diary.git)
   cd readers-diary
   ```

2. **Start the PostgreSQL (`pgvector`) container:**
   Ensure Docker Desktop is running, then start the `ragdb` container (port `5433` mapped to `5432`):
   ```bash
   docker start ragdb
   ```

3. **Start Ollama and make sure the model is available:**
   ```bash
   ollama pull qwen3:4b-instruct
   ```

4. **Install Python dependencies** (if using a virtual environment, activate it first) **and run the app:**
   ```bash
   python src/app.py
   ```
   Open `http://127.0.0.1:5000` in your browser. To index entries for RAG search, visit `http://127.0.0.1:5000/ai/reindex`.

## License

This project is licensed under the [MIT License](LICENSE).