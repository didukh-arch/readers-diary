import json
from pathlib import Path
from ollama import Client, RequestError, ResponseError


class AiService:
    def __init__(self) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        config_path = base_dir / "config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        ollama_cfg = config.get("Ollama", {})

        self.endpoint = ollama_cfg.get("Endpoint", "http://localhost:11434")
        self.model = ollama_cfg.get("ChatModel", "qwen3:4b-instruct")
        # Таймаут 180 секунд (3 хвилини), бо локальна модель може відповідати повільно
        self.client = Client(host=self.endpoint, timeout=180.0)

    def ask(self, instructions: str, user_text: str) -> str:
        response = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_text},
            ],
        )
        return response.message.content.strip()