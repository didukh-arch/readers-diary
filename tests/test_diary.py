import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from database import sort_entries_by_date, validate_entry


def test_validate_entry_valid_today_returns_true():
    # Arrange
    title = "Запис за сьогодні"
    today_str = date.today().isoformat()

    # Act
    is_valid, error = validate_entry(title, today_str)

    # Assert
    assert is_valid is True
    assert error is None


def test_validate_entry_valid_past_date_returns_true():
    # Arrange
    title = "Вчорашній запис"
    yesterday_str = (date.today() - timedelta(days=1)).isoformat()

    # Act
    is_valid, error = validate_entry(title, yesterday_str)

    # Assert
    assert is_valid is True
    assert error is None


def test_validate_entry_empty_title_returns_false():
    # Arrange
    title = "   "
    today_str = date.today().isoformat()

    # Act
    is_valid, error = validate_entry(title, today_str)

    # Assert
    assert is_valid is False
    assert error is not None


def test_validate_entry_tomorrow_date_returns_false():
    # Arrange
    title = "Запис на завтра"
    tomorrow_str = (date.today() + timedelta(days=1)).isoformat()

    # Act
    is_valid, error = validate_entry(title, tomorrow_str)

    # Assert
    assert is_valid is False
    assert error is not None


def test_sort_entries_newest_first():
    # Arrange
    entries = [
        {"id": 1, "date": "2026-12-01", "title": "Старий", "text": "Текст 1"},
        {"id": 2, "date": "2026-12-11", "title": "Найновіший", "text": "Текст 2"},
        {"id": 3, "date": "2026-12-05", "title": "Середній", "text": "Текст 3"},
    ]

    # Act
    sorted_entries = sort_entries_by_date(entries)

    # Assert
    assert [entry["title"] for entry in sorted_entries] == [
        "Найновіший",
        "Середній",
        "Старий",
    ]