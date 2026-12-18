import json
import re
import time
from pathlib import Path

from ollama import Client
from pydantic import BaseModel, Field, ValidationError

try:
    from .prompt_data import wrap_tag
    from .resilience import (
        ATTEMPT_TIMEOUT_SEC,
        MAX_OUTPUT_TOKENS,
        AiUnavailableError,
        call_with_resilience,
        extract_tokens,
        log_ai_call,
    )
except ImportError:
    from prompt_data import wrap_tag
    from resilience import (
        ATTEMPT_TIMEOUT_SEC,
        MAX_OUTPUT_TOKENS,
        AiUnavailableError,
        call_with_resilience,
        extract_tokens,
        log_ai_call,
    )


class AiServiceError(Exception):
    pass


class EntryAnalysisResult(BaseModel):
    topic: str = Field(
        description="Short main topic of the diary entry in Ukrainian (2-5 words)",
    )
    summary: str = Field(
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
        self.client = Client(host=self.endpoint, timeout=ATTEMPT_TIMEOUT_SEC)

        prompt_path = base_dir / "Prompts" / "ai1-system.txt"
        self.ai1_prompt = prompt_path.read_text(encoding="utf-8")

    def analyze_entry(self, entry_text: str) -> EntryAnalysisResult:
        cleaned_text = (entry_text or "").strip()
        if not cleaned_text:
            raise AiServiceError("Введіть текст запису, щоб AI визначив тему та підсумок.")

        user_message = wrap_tag("user_text", cleaned_text)
        started = time.perf_counter()

        try:
            response = call_with_resilience(
                lambda: self.client.chat(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.ai1_prompt},
                        {"role": "user", "content": user_message},
                    ],
                    format=EntryAnalysisResult.model_json_schema(),
                    options={
                        "temperature": 0.2,
                        "num_predict": MAX_OUTPUT_TOKENS,
                    },
                ),
                feature="ai-1",
            )
            in_tok, out_tok = extract_tokens(response)
            duration_ms = int((time.perf_counter() - started) * 1000)
            print("AI1 RAW:", repr(response.message.content), "MODEL:", self.model, flush=True)  # тимчасово для перевірки

            try:
                result = EntryAnalysisResult.model_validate_json(response.message.content)
            except (ValidationError, ValueError, KeyError, AttributeError) as exc:
                log_ai_call("ai-1", duration_ms, in_tok, out_tok, "invalid_response")
                raise AiServiceError("AI повернув некоректну відповідь, спробуйте ще раз.") from exc
        except AiUnavailableError:
            # Не перетворюємо на AiServiceError (400), щоб app.py повернув HTTP 503
            raise

        result.topic = result.topic.strip()
        result.summary = result.summary.strip()

        if not result.topic or not result.summary:
            log_ai_call("ai-1", duration_ms, in_tok, out_tok, "empty_result")
            raise AiServiceError(
                "Недостатньо тексту для визначення теми та підсумку. Допишіть більше деталей."
            )

        log_ai_call("ai-1", duration_ms, in_tok, out_tok, "ok")

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", result.summary) if s.strip()]
        if len(sentences) > 2:
            result.summary = " ".join(sentences[:2])

        return result