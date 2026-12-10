from dataclasses import dataclass
from datetime import date


@dataclass
class Entry:
    id: int | None
    date: date
    title: str
    text: str
