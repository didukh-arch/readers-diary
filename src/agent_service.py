import json
import time
from dataclasses import dataclass
from pathlib import Path

from ollama import Client

try:
    from .agent_tools import AgentTools
    from .prompt_data import wrap_tag
    from .resilience import (
        ATTEMPT_TIMEOUT_SEC,
        MAX_OUTPUT_TOKENS,
        MSG_UNAVAILABLE,
        AiUnavailableError,
        call_with_resilience,
        extract_tokens,
        log_ai_call,
    )
except ImportError:
    from agent_tools import AgentTools
    from prompt_data import wrap_tag
    from resilience import (
        ATTEMPT_TIMEOUT_SEC,
        MAX_OUTPUT_TOKENS,
        MSG_UNAVAILABLE,
        AiUnavailableError,
        call_with_resilience,
        extract_tokens,
        log_ai_call,
    )


class AgentServiceError(Exception):
    pass


@dataclass
class AgentResult:
    answer: str
    actions: list[str]


class AgentService:
    MAX_ITERATIONS = 5

    def __init__(self, tools: AgentTools | None = None) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        config_path = base_dir / "config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        ollama_cfg = config.get("Ollama", {})

        self.endpoint = ollama_cfg.get("Endpoint", "http://localhost:11434")
        self.model = ollama_cfg.get("ChatModel", "qwen3:4b-instruct")
        self.client = Client(host=self.endpoint, timeout=ATTEMPT_TIMEOUT_SEC)
        self.tools = tools or AgentTools()

    def _get_tool_definitions(self) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "get_today",
                    "description": "Returns today's date in the format yyyy-MM-dd.",
                    "parameters": {"type": "object", "properties": {}, "required": []},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "list_entries",
                    "description": "Lists diary entries within a date range (inclusive). Dates must be yyyy-MM-dd.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "from": {"type": "string", "description": "Start date in format yyyy-MM-dd"},
                            "to": {"type": "string", "description": "End date in format yyyy-MM-dd"},
                        },
                        "required": ["from", "to"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "create_entry",
                    "description": "Creates a new diary entry (for example, a monthly summary). Date must be yyyy-MM-dd and not in the future, title is required, text must have at least 10 characters.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "date": {"type": "string", "description": "Entry date in format yyyy-MM-dd (today or earlier)"},
                            "title": {"type": "string", "description": "Short title of the diary entry"},
                            "text": {"type": "string", "description": "Full text content of the diary entry (at least 10 characters)"},
                        },
                        "required": ["date", "title", "text"],
                    },
                },
            },
        ]

    def _execute_tool(self, name: str, arguments: dict) -> str:
        if name == "get_today":
            return self.tools.get_today()
        if name == "list_entries":
            start = arguments.get("from") or arguments.get("from_date") or ""
            end = arguments.get("to") or arguments.get("to_date") or ""
            return self.tools.list_entries(start, end)
        if name == "create_entry":
            return self.tools.create_entry(
                arguments.get("date", ""),
                arguments.get("title", ""),
                arguments.get("text", ""),
            )
        return wrap_tag("tool_result", f"Error: unknown tool '{name}'.")

    def run(self, instructions: str, user_text: str) -> AgentResult:
        cleaned_text = (user_text or "").strip()
        if not cleaned_text:
            raise AgentServiceError("Введіть запит для AI-агента.")

        messages = [
            {"role": "system", "content": instructions},
            {"role": "user", "content": wrap_tag("user_request", cleaned_text)},
        ]
        tool_defs = self._get_tool_definitions()

        started = time.perf_counter()
        total_in = 0
        total_out = 0
        saw_tokens = False

        try:
            for _step in range(self.MAX_ITERATIONS):
                response = call_with_resilience(
                    lambda: self.client.chat(
                        model=self.model,
                        messages=messages,
                        tools=tool_defs,
                        options={"temperature": 0.1, "num_predict": MAX_OUTPUT_TOKENS},
                    ),
                    feature="ai-3",
                )
                in_tok, out_tok = extract_tokens(response)
                if in_tok is not None or out_tok is not None:
                    saw_tokens = True
                    total_in += in_tok or 0
                    total_out += out_tok or 0

                msg = response.message
                messages.append(msg)

                if not msg.tool_calls:
                    duration_ms = int((time.perf_counter() - started) * 1000)
                    log_ai_call(
                        "ai-3",
                        duration_ms,
                        total_in if saw_tokens else None,
                        total_out if saw_tokens else None,
                        "ok",
                    )
                    return AgentResult(
                        answer=(msg.content or "").strip(),
                        actions=self.tools.actions,
                    )

                for tool_call in msg.tool_calls:
                    fn_name = tool_call.function.name
                    fn_args = tool_call.function.arguments or {}
                    if isinstance(fn_args, str):
                        try:
                            fn_args = json.loads(fn_args)
                        except json.JSONDecodeError:
                            fn_args = {}

                    tool_output = self._execute_tool(fn_name, fn_args)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_name": fn_name,
                            "content": str(tool_output),
                        }
                    )

            duration_ms = int((time.perf_counter() - started) * 1000)
            log_ai_call(
                "ai-3",
                duration_ms,
                total_in if saw_tokens else None,
                total_out if saw_tokens else None,
                "max_iterations",
            )
            return AgentResult(
                answer="Агент досяг ліміту кроків (5) і зупинив виконання.",
                actions=self.tools.actions,
            )
        except AiUnavailableError as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            log_ai_call(
                "ai-3",
                duration_ms,
                total_in if saw_tokens else None,
                total_out if saw_tokens else None,
                "error",
            )
            raise AgentServiceError(MSG_UNAVAILABLE) from exc