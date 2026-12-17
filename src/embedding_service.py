import json

import ollama

try:
    from .resilience import ATTEMPT_TIMEOUT_SEC, call_with_resilience
except ImportError:
    from resilience import ATTEMPT_TIMEOUT_SEC, call_with_resilience


class EmbeddingService:
    def __init__(self, config_path: str = "config.json"):
        with open(config_path, encoding="utf-8") as f:
            cfg = json.load(f)
        ollama_cfg = cfg.get("Ollama", cfg)
        self.endpoint = ollama_cfg.get("Endpoint", "http://localhost:11434")
        self.model = ollama_cfg.get("EmbeddingModel", "embeddinggemma")
        self.client = ollama.Client(host=self.endpoint, timeout=ATTEMPT_TIMEOUT_SEC)

    def create(self, text: str) -> list[float]:
        response = call_with_resilience(
            lambda: self.client.embed(model=self.model, input=text),
            feature="embedding",
        )
        return response["embeddings"][0]