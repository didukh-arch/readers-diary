import json
from pathlib import Path
from ollama import Client


class AiService:
    def __init__(self) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        config_path = base_dir / "config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        ollama_cfg = config.get("Ollama", {})

        self.endpoint = ollama_cfg.get("Endpoint", "http://localhost:11434")
        self.model = ollama_cfg.get("ChatModel", "qwen3:4b-instruct")
        self.client = Client(host=self.endpoint, timeout=180.0)

        prompt_path = base_dir / "Prompts" / "ai1-system.txt"
        self.ai1_prompt = prompt_path.read_text(encoding="utf-8")

    def ask(self, instructions: str, user_text: str) -> str:
        response = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_text},
            ],
        )
        return response.message.content.strip()