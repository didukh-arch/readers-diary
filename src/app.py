import json
import os
import re
import sqlite3
import time
from datetime import date
from pathlib import Path

import ollama
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for

try:
    from .agent_service import AgentService, AgentServiceError
    from .ai_service import AiService, AiServiceError
    from .database import (
        create_entry,
        delete_entry,
        get_entries,
        get_entry,
        init_database,
        update_entry,
        validate_entry,
    )
    from .embedding_service import EmbeddingService
    from .prompt_data import wrap_tag
    from .resilience import (
        ATTEMPT_TIMEOUT_SEC,
        MAX_OUTPUT_TOKENS,
        MSG_RATE_LIMIT,
        MSG_UNAVAILABLE,
        AiUnavailableError,
        ai_rate_limiter,
        call_with_resilience,
        extract_tokens,
        log_ai_call,
    )
    from .vector_store import VectorStore, build_chunk_text
except ImportError:
    from agent_service import AgentService, AgentServiceError
    from ai_service import AiService, AiServiceError
    from database import (
        create_entry,
        delete_entry,
        get_entries,
        get_entry,
        init_database,
        update_entry,
        validate_entry,
    )
    from embedding_service import EmbeddingService
    from prompt_data import wrap_tag
    from resilience import (
        ATTEMPT_TIMEOUT_SEC,
        MAX_OUTPUT_TOKENS,
        MSG_RATE_LIMIT,
        MSG_UNAVAILABLE,
        AiUnavailableError,
        ai_rate_limiter,
        call_with_resilience,
        extract_tokens,
        log_ai_call,
    )
    from vector_store import VectorStore, build_chunk_text

BASE_DIR = Path(__file__).resolve().parent.parent

MAX_LONG_INPUT_CHARS = 4000
MAX_SHORT_INPUT_CHARS = 1000

app = Flask(__name__)
init_database()
ai_service = AiService()
embedding_service = EmbeddingService(str(BASE_DIR / "config.json"))
vector_store = VectorStore()


def _check_rate_limit():
    if not ai_rate_limiter.allow():
        return jsonify({"error": MSG_RATE_LIMIT}), 429
    return None


def _is_valid_variant9_eval(topic: str, summary: str) -> bool:
    clean_topic = (topic or "").strip()
    clean_summary = (summary or "").strip()
    if not clean_topic or not clean_summary:
        return False
    normalized = re.sub(r"\.{3,}", "…", clean_summary)
    sentences = [s.strip() for s in re.split(r"[.!?…]+", normalized) if s.strip()]
    return 1 <= len(sentences) <= 2


@app.errorhandler(404)
def page_not_found(_error):
    return "Сторінку або запис не знайдено.", 404


@app.route("/ai/analyze", methods=["POST"])
def ai_analyze():
    limited = _check_rate_limit()
    if limited:
        return limited

    payload = request.get_json(silent=True) or {}
    entry_text = payload.get("text", "")
    if len(entry_text) > MAX_LONG_INPUT_CHARS:
        return jsonify({"error": f"Текст занадто довгий (максимум {MAX_LONG_INPUT_CHARS} символів)."}), 400

    started = time.perf_counter()
    try:
        result = ai_service.analyze_entry(entry_text)
        return jsonify({"topic": result.topic, "summary": result.summary})
    except AiUnavailableError:
        log_ai_call("ai-1", int((time.perf_counter() - started) * 1000), None, None, "error")
        return jsonify({"error": MSG_UNAVAILABLE}), 503
    except AiServiceError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("AI-1 failed")
        log_ai_call("ai-1", int((time.perf_counter() - started) * 1000), None, None, "error")
        return jsonify({"error": MSG_UNAVAILABLE}), 503


@app.route("/ai/reindex", methods=["POST", "GET"])
def ai_reindex():
    try:
        entries = get_entries()
        for entry in entries:
            chunk = build_chunk_text(entry["date"], entry["title"], entry["text"])
            vec = call_with_resilience(lambda c=chunk: embedding_service.create(c), feature="embedding")
            vector_store.save(entry["id"], chunk, vec)
        return jsonify({"status": "ok", "indexed": len(entries)})
    except Exception:
        app.logger.exception("Error while reindexing entries")
        return jsonify({"error": MSG_UNAVAILABLE}), 503


@app.route("/ai/ask", methods=["POST"])
def ai_ask():
    limited = _check_rate_limit()
    if limited:
        return limited

    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Введіть запитання."}), 400
    if len(question) > MAX_SHORT_INPUT_CHARS:
        return jsonify({"error": f"Запитання занадто довге (максимум {MAX_SHORT_INPUT_CHARS} символів)."}), 400

    started = time.perf_counter()
    try:
        prompt_path = BASE_DIR / "Prompts" / "ai2-system.txt"
        system_prompt = prompt_path.read_text(encoding="utf-8")

        q_vector = call_with_resilience(lambda: embedding_service.create(question), feature="embedding")
        found_records = vector_store.search(q_vector, k=3)

        if not found_records:
            return jsonify(
                {
                    "answer": "У вашому щоденнику ще немає проіндексованих записів.",
                    "sources": [],
                }
            )

        context = "\n".join(f"[{i + 1}] {text}" for i, text in enumerate(found_records))
        user_message = f"{wrap_tag('context', context)}\n{wrap_tag('question', question)}"

        config_path = BASE_DIR / "config.json"
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        ollama_cfg = cfg.get("Ollama", cfg)
        client = ollama.Client(
            host=ollama_cfg.get("Endpoint", "http://localhost:11434"),
            timeout=ATTEMPT_TIMEOUT_SEC,
        )
        chat_model = ollama_cfg.get("ChatModel", "qwen3:4b-instruct")

        response = call_with_resilience(
            lambda: client.chat(
                model=chat_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                options={"num_predict": MAX_OUTPUT_TOKENS},
            ),
            feature="ai-2",
        )
        in_tok, out_tok = extract_tokens(response)
        log_ai_call("ai-2", int((time.perf_counter() - started) * 1000), in_tok, out_tok, "ok")

        answer = response["message"]["content"]
        return jsonify({"answer": answer, "sources": found_records})
    except Exception:
        app.logger.exception("AI-2 failed")
        log_ai_call("ai-2", int((time.perf_counter() - started) * 1000), None, None, "error")
        return jsonify({"error": MSG_UNAVAILABLE}), 503


@app.route("/ai/agent", methods=["POST"])
def ai_agent():
    limited = _check_rate_limit()
    if limited:
        return limited

    payload = request.get_json(silent=True) or {}
    user_text = (payload.get("text") or "").strip()
    if not user_text:
        return jsonify({"error": "Введіть запит для AI-агента."}), 400
    if len(user_text) > MAX_SHORT_INPUT_CHARS:
        return jsonify({"error": f"Запит занадто довгий (максимум {MAX_SHORT_INPUT_CHARS} символів)."}), 400

    prompt_path = BASE_DIR / "Prompts" / "ai3-system.txt"
    if not prompt_path.exists():
        return jsonify({"error": "Не знайдено файл промпту Prompts/ai3-system.txt."}), 500

    instructions = prompt_path.read_text(encoding="utf-8")

    try:
        result = AgentService().run(instructions, user_text)
        return jsonify({"answer": result.answer, "actions": result.actions})
    except AgentServiceError as exc:
        app.logger.exception("AI-3 failed")
        return jsonify({"error": str(exc) or MSG_UNAVAILABLE}), 503


@app.route("/ai/eval", methods=["GET"])
def ai_eval():
    if os.getenv("FLASK_DEBUG", "False").lower() != "true":
        abort(404)

    eval_path = BASE_DIR / "Eval" / "ai1-cases.json"
    if not eval_path.exists():
        return jsonify({"error": "Не знайдено файл Eval/ai1-cases.json."}), 500

    cases = json.loads(eval_path.read_text(encoding="utf-8"))
    report = []
    passed = 0

    for c in cases:
        name = c["name"]
        inp = c["input"]
        try:
            r = ai_service.analyze_entry(inp)
            ok = _is_valid_variant9_eval(r.topic, r.summary)
            detail = {"name": name, "status": "PASS" if ok else "FAIL", "topic": r.topic, "summary": r.summary}
        except Exception as exc:
            ok = False
            detail = {"name": name, "status": "FAIL", "error": str(exc)}
        if ok:
            passed += 1
        report.append(detail)

    return jsonify({"pass_rate": f"{passed}/{len(cases)}", "results": report})


@app.route("/", methods=["GET", "POST"])
def home():
    error = None
    database_error = False

    if request.method == "POST":
        entry_date = request.form.get("date", "").strip()
        title = request.form.get("title", "").strip()
        text = request.form.get("text", "").strip()
        summary = request.form.get("summary", "").strip()

        is_valid, validation_error = validate_entry(title, entry_date)
        if not is_valid:
            error = validation_error
        else:
            try:
                created_id = create_entry(entry_date, title, text, summary)
            except ValueError as validation_error:
                error = str(validation_error)
            except sqlite3.Error:
                app.logger.exception("Database error while creating an entry")
                error = "Не вдалося зберегти запис через помилку бази даних. Спробуйте пізніше."
                database_error = True
            else:
                try:
                    if created_id is None:
                        all_entries = get_entries()
                        if all_entries:
                            created_id = max(e["id"] for e in all_entries)
                    if created_id is not None:
                        chunk = build_chunk_text(entry_date, title, text)
                        vec = embedding_service.create(chunk)
                        vector_store.save(created_id, chunk, vec)
                except Exception:
                    app.logger.exception("Failed to index newly created entry")

                return redirect(url_for("home"))

    try:
        entries = get_entries()
    except sqlite3.Error:
        app.logger.exception("Database error while loading entries")
        return "Не вдалося завантажити записи через помилку бази даних. Спробуйте пізніше.", 503

    return render_template(
        "entries.html",
        entries=entries,
        error=error,
        form={
            "date": request.form.get("date", ""),
            "title": request.form.get("title", ""),
            "text": request.form.get("text", ""),
            "summary": request.form.get("summary", ""),
        },
        today=date.today().isoformat(),
    ), 503 if database_error else 200


@app.route("/entries/<int:entry_id>/edit", methods=["GET", "POST"])
def edit_entry(entry_id):
    try:
        entry = get_entry(entry_id)
    except sqlite3.Error:
        app.logger.exception("Database error while loading an entry for editing")
        return "Не вдалося завантажити запис через помилку бази даних. Спробуйте пізніше.", 503

    if entry is None:
        abort(404)

    error = None
    database_error = False
    form = {
        "date": entry["date"],
        "title": entry["title"],
        "text": entry["text"],
    }

    if request.method == "POST":
        form = {
            "date": request.form.get("date", "").strip(),
            "title": request.form.get("title", "").strip(),
            "text": request.form.get("text", "").strip(),
        }

        try:
            update_entry(entry_id, form["date"], form["title"], form["text"])
        except ValueError as validation_error:
            error = str(validation_error)
        except sqlite3.Error:
            app.logger.exception("Database error while updating an entry")
            error = "Не вдалося зберегти зміни через помилку бази даних. Спробуйте пізніше."
            database_error = True
        else:
            try:
                chunk = build_chunk_text(form["date"], form["title"], form["text"])
                vec = embedding_service.create(chunk)
                vector_store.save(entry_id, chunk, vec)
            except Exception:
                app.logger.exception("Failed to reindex updated entry %s", entry_id)

            return redirect(url_for("home"))

    return render_template(
        "edit_entry.html",
        entry_id=entry_id,
        form=form,
        error=error,
        today=date.today().isoformat(),
    ), 503 if database_error else 200


@app.route("/entries/<int:entry_id>/delete", methods=["POST"])
def delete_entry_route(entry_id):
    try:
        entry = get_entry(entry_id)
        if entry is None:
            abort(404)

        delete_entry(entry_id)
    except sqlite3.Error:
        app.logger.exception("Database error while deleting an entry")
        return "Не вдалося видалити запис через помилку бази даних. Спробуйте пізніше.", 503

    try:
        vector_store.delete(entry_id)
    except Exception:
        app.logger.exception("Failed to delete vector for entry %s", entry_id)

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "False").lower() == "true")