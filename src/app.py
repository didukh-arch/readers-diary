from datetime import date

from flask import Flask, redirect, render_template, request, url_for

try:
    from .database import create_entry, get_entries, init_database
except ImportError:
    from database import create_entry, get_entries, init_database

app = Flask(__name__)
init_database()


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

if __name__ == "__main__":
    app.run(debug=True)