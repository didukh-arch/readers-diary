import json
from pathlib import Path
from ollama import Client
from pydantic import BaseModel, Field


class EntryAnalysisResult(BaseModel):
    topic: str = Field(
        default="",
        description="Short main topic of the diary entry in Ukrainian (2-5 words)",
    )
    summary: str = Field(
        default="",
        description="Concise summary of the diary entry in Ukrainian, maximum 2 sentences",
    )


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

    def analyze_entry(self, entry_text: str) -> EntryAnalysisResult:
        response = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": self.ai1_prompt},
                {"role": "user", "content": entry_text},
            ],
            format=EntryAnalysisResult.model_json_schema(),
            options={"temperature": 0.2},
        )
        return EntryAnalysisResult.model_validate_json(response.message.content)