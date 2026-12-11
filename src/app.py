import os
from datetime import date

from flask import abort, Flask, redirect, render_template, request, url_for

try:
    from .database import (
        create_entry,
        delete_entry,
        get_entries,
        get_entry,
        init_database,
        update_entry,
    )
except ImportError:
    from database import (
        create_entry,
        delete_entry,
        get_entries,
        get_entry,
        init_database,
        update_entry,
    )

app = Flask(__name__)
init_database()


@app.errorhandler(404)
def page_not_found(error):
    return "Сторінку або запис не знайдено.", 404


@app.route("/", methods=["GET", "POST"])
def home():
    error = None

    if request.method == "POST":
        entry_date = request.form.get("date", "").strip()
        title = request.form.get("title", "").strip()
        text = request.form.get("text", "").strip()

        if not title:
            error = "Заголовок обов'язковий."
        else:
            try:
                parsed_date = date.fromisoformat(entry_date)
            except ValueError:
                error = "Введіть коректну дату."
            else:
                if parsed_date > date.today():
                    error = "Дата запису не може бути в майбутньому."
                else:
                    try:
                        create_entry(entry_date, title, text)
                    except ValueError as validation_error:
                        error = str(validation_error)
                    else:
                        return redirect(url_for("home"))

    return render_template(
        "entries.html",
        entries=get_entries(),
        error=error,
        form={
            "date": request.form.get("date", "") if request.method == "POST" else "",
            "title": request.form.get("title", "") if request.method == "POST" else "",
            "text": request.form.get("text", "") if request.method == "POST" else "",
        },
        today=date.today().isoformat(),
    )


@app.route("/entries/<int:entry_id>/edit", methods=["GET", "POST"])
def edit_entry(entry_id):
    entry = get_entry(entry_id)
    if entry is None:
        abort(404)

    error = None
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
        else:
            return redirect(url_for("home"))

    return render_template(
        "edit_entry.html",
        entry_id=entry_id,
        form=form,
        error=error,
        today=date.today().isoformat(),
    )


@app.route("/entries/<int:entry_id>/delete", methods=["POST"])
def delete_entry_route(entry_id):
    entry = get_entry(entry_id)
    if entry is None:
        abort(404)

    delete_entry(entry_id)
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "False").lower() == "true")