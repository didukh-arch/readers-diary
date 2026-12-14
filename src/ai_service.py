import json
import re
from pathlib import Path
import httpx
from ollama import Client, RequestError, ResponseError
from pydantic import BaseModel, Field, ValidationError


class AiServiceError(Exception):
    pass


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
        cleaned_text = (entry_text or "").strip()
        if not cleaned_text:
            raise AiServiceError("Введіть текст запису, щоб AI визначив тему та підсумок.")

        try:
            response = self.client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.ai1_prompt},
                    {"role": "user", "content": cleaned_text},
                ],
                format=EntryAnalysisResult.model_json_schema(),
                options={"temperature": 0.2},
            )
            result = EntryAnalysisResult.model_validate_json(response.message.content)
        except (RequestError, ResponseError, httpx.ConnectError, httpx.TimeoutException):
            raise AiServiceError("AI-функція тимчасово недоступна, спробуйте пізніше.")
        except (ValidationError, ValueError, KeyError):
            raise AiServiceError("AI повернув некоректну відповідь, спробуйте ще раз.")

        result.topic = result.topic.strip()
        result.summary = result.summary.strip()

        if not result.topic or not result.summary:
            raise AiServiceError(
                "Недостатньо тексту для визначення теми та підсумку. Допишіть більше деталей."
            )

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", result.summary) if s.strip()]
        if len(sentences) > 2:
            result.summary = " ".join(sentences[:2])

        return result