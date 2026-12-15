import json
import ollama


class EmbeddingService:
    def __init__(self, config_path: str = "config.json"):
        with open(config_path, encoding="utf-8") as f:
            cfg = json.load(f)
        ollama_cfg = cfg.get("Ollama", cfg)
        self.endpoint = ollama_cfg.get("Endpoint", "http://localhost:11434")
        self.model = ollama_cfg.get("EmbeddingModel", "embeddinggemma")
        self.client = ollama.Client(host=self.endpoint)

    def create(self, text: str) -> list[float]:
        response = self.client.embed(model=self.model, input=text)
        return response["embeddings"][0]