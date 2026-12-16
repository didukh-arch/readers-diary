import json
from datetime import date

try:
    from .database import get_entries
except ImportError:
    from database import get_entries


class AgentTools:
    def __init__(self) -> None:
        self.actions: list[str] = []

    def get_today(self) -> str:
        today = date.today().isoformat()
        self.actions.append(f"get_today() -> {today}")
        return today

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
            return "Error: dates must be in format yyyy-MM-dd."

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
            return "No diary entries found for this period."

        return json.dumps(filtered, ensure_ascii=False)