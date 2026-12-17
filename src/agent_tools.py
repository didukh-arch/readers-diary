import json
from datetime import date

try:
    from .database import create_entry as db_create_entry, get_entries, validate_entry
    from .prompt_data import wrap_tag
except ImportError:
    from database import create_entry as db_create_entry, get_entries, validate_entry
    from prompt_data import wrap_tag


class AgentTools:
    def __init__(self) -> None:
        self.actions: list[str] = []

    def get_today(self) -> str:
        today = date.today().isoformat()
        self.actions.append(f"get_today() -> {today}")
        return wrap_tag("tool_result", today)

    def list_entries(self, from_date: str, to_date: str) -> str:
        start = (from_date or "").strip()
        end = (to_date or "").strip()
        self.actions.append(f"list_entries(from={start}, to={end})")

        try:
            if start:
                date.fromisoformat(start)
            if end:
                date.fromisoformat(end)
        except ValueError:
            return wrap_tag("tool_result", "Error: dates must be in format yyyy-MM-dd.")

        entries = get_entries()
        filtered = []
        for entry in entries:
            entry_date = entry["date"]
            if start and entry_date < start:
                continue
            if end and entry_date > end:
                continue
            filtered.append(
                {
                    "id": entry["id"],
                    "date": entry["date"],
                    "title": entry["title"],
                    "text": entry["text"],
                }
            )

        if not filtered:
            return wrap_tag("tool_result", "No diary entries found for this period.")

        return wrap_tag("tool_result", json.dumps(filtered, ensure_ascii=False))

    def create_entry(self, entry_date: str, title: str, text: str) -> str:
        cleaned_date = (entry_date or "").strip()
        cleaned_title = (title or "").strip()
        cleaned_text = (text or "").strip()
        self.actions.append(f"create_entry(date={cleaned_date}, title={cleaned_title})")

        is_valid, validation_error = validate_entry(cleaned_title, cleaned_date)
        if not is_valid:
            return wrap_tag("tool_result", f"Error: {validation_error}")

        if len(cleaned_text) < 10:
            return wrap_tag("tool_result", "Error: текст запису має містити щонайменше 10 символів.")

        db_create_entry(cleaned_date, cleaned_title, cleaned_text)
        return wrap_tag("tool_result", f"Created diary entry '{cleaned_title}' for date {cleaned_date}.")