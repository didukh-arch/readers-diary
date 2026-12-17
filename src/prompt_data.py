import re


def wrap_tag(tag: str, text: str) -> str:
    content = text or ""
    # Видаляємо закривальний тег (без урахування регістру), щоб атака не "вийшла" з тегу
    cleaned = re.sub(rf"</\s*{re.escape(tag)}\s*>", "", content, flags=re.IGNORECASE)
    return f"<{tag}>\n{cleaned}\n</{tag}>"