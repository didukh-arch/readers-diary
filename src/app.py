import os
import sqlite3
from datetime import date

from flask import abort, Flask, jsonify, redirect, render_template, request, url_for

try:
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
except ImportError:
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

app = Flask(__name__)
init_database()
ai_service = AiService()


@app.errorhandler(404)
def page_not_found(_error):
    return "Сторінку або запис не знайдено.", 404


@app.route("/ai/analyze", methods=["POST"])
def ai_analyze():
    payload = request.get_json(silent=True) or {}
    entry_text = payload.get("text", "")
    try:
        result = ai_service.analyze_entry(entry_text)
        return jsonify({"topic": result.topic, "summary": result.summary})
    except AiServiceError as exc:
        return jsonify({"error": str(exc)}), 400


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
                create_entry(entry_date, title, text, summary)
            except ValueError as validation_error:
                error = str(validation_error)
            except sqlite3.Error:
                app.logger.exception("Database error while creating an entry")
                error = "Не вдалося зберегти запис через помилку бази даних. Спробуйте пізніше."
                database_error = True
            else:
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
            update_entry(
                entry_id,
                form["date"],
                form["title"],
                form["text"],
            )
        except ValueError as validation_error:
            error = str(validation_error)
        except sqlite3.Error:
            app.logger.exception("Database error while updating an entry")
            error = "Не вдалося зберегти зміни через помилку бази даних. Спробуйте пізніше."
            database_error = True
        else:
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

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "False").lower() == "true")