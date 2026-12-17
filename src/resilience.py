import logging
import threading
import time
from collections import deque
from typing import Callable, TypeVar

import httpx
from ollama import RequestError, ResponseError

T = TypeVar("T")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s | %(message)s",
)
ai_logger = logging.getLogger("ai")

ATTEMPT_TIMEOUT_SEC = 90.0
TOTAL_TIMEOUT_SEC = 240.0       # 4 хв
MAX_RETRIES = 2
CB_SAMPLING_WINDOW_SEC = 180.0  # 3 хв (>= 2 * ATTEMPT_TIMEOUT_SEC)
CB_FAILURE_THRESHOLD = 3
CB_OPEN_DURATION_SEC = 30.0

MAX_OUTPUT_TOKENS = 500
RATE_LIMIT_MAX_REQUESTS = 10
RATE_LIMIT_WINDOW_SEC = 60.0

MSG_UNAVAILABLE = "AI-функція тимчасово недоступна, решта застосунку працює."
MSG_RATE_LIMIT = "Забагато запитів, спробуйте за хвилину."


class AiUnavailableError(Exception):
    pass


class _CircuitBreaker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures: deque[float] = deque()
        self._open_until: float = 0.0

    def check(self) -> None:
        now = time.monotonic()
        with self._lock:
            if now < self._open_until:
                raise AiUnavailableError(MSG_UNAVAILABLE)

    def record_success(self) -> None:
        with self._lock:
            self._failures.clear()
            self._open_until = 0.0

    def record_failure(self) -> None:
        now = time.monotonic()
        with self._lock:
            cutoff = now - CB_SAMPLING_WINDOW_SEC
            while self._failures and self._failures[0] < cutoff:
                self._failures.popleft()
            self._failures.append(now)
            if len(self._failures) >= CB_FAILURE_THRESHOLD:
                self._open_until = now + CB_OPEN_DURATION_SEC
                ai_logger.warning("circuit_breaker=OPEN duration_sec=%s", CB_OPEN_DURATION_SEC)


_breaker = _CircuitBreaker()


def _is_transient(exc: Exception) -> bool:
    if isinstance(
        exc,
        (
            RequestError,
            httpx.ConnectError,
            httpx.TimeoutException,
            httpx.RemoteProtocolError,
            TimeoutError,
            ConnectionError,
        ),
    ):
        return True
    if isinstance(exc, ResponseError):
        return exc.status_code in (429, 500, 502, 503, 504)
    return False


def call_with_resilience(fn: Callable[[], T], feature: str = "ai") -> T:
    _breaker.check()
    started = time.monotonic()
    delay = 1.0

    for attempt in range(MAX_RETRIES + 1):
        try:
            result = fn()
            _breaker.record_success()
            return result
        except Exception as exc:
            transient = _is_transient(exc)
            if transient:
                _breaker.record_failure()

            elapsed = time.monotonic() - started
            remaining = TOTAL_TIMEOUT_SEC - elapsed

            if not transient or attempt >= MAX_RETRIES or remaining <= delay:
                ai_logger.error(
                    "feature=%s status=error attempt=%s error_type=%s",
                    feature,
                    attempt + 1,
                    type(exc).__name__,
                )
                raise AiUnavailableError(MSG_UNAVAILABLE) from exc

            ai_logger.warning(
                "feature=%s status=retry attempt=%s delay_sec=%.1f error_type=%s",
                feature,
                attempt + 1,
                delay,
                type(exc).__name__,
            )
            time.sleep(delay)
            delay *= 2


def extract_tokens(response) -> tuple[int | None, int | None]:
    if isinstance(response, dict):
        in_tok = response.get("prompt_eval_count")
        out_tok = response.get("eval_count")
    else:
        in_tok = getattr(response, "prompt_eval_count", None)
        out_tok = getattr(response, "eval_count", None)
    return in_tok, out_tok


def log_ai_call(
    feature: str,
    duration_ms: int,
    input_tokens: int | None,
    output_tokens: int | None,
    status: str = "ok",
) -> None:
    if input_tokens is None and output_tokens is None:
        ai_logger.info("feature=%s ms=%s status=%s", feature, duration_ms, status)
    else:
        ai_logger.info(
            "feature=%s ms=%s input_tokens=%s output_tokens=%s status=%s",
            feature,
            duration_ms,
            input_tokens,
            output_tokens,
            status,
        )


class FixedWindowRateLimiter:
    def __init__(self, limit: int = RATE_LIMIT_MAX_REQUESTS, window_sec: float = RATE_LIMIT_WINDOW_SEC) -> None:
        self._limit = limit
        self._window_sec = window_sec
        self._lock = threading.Lock()
        self._window_start = time.monotonic()
        self._count = 0

    def allow(self) -> bool:
        now = time.monotonic()
        with self._lock:
            if now - self._window_start >= self._window_sec:
                self._window_start = now
                self._count = 0
            if self._count >= self._limit:
                return False
            self._count += 1
            return True


ai_rate_limiter = FixedWindowRateLimiter()