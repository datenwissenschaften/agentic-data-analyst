"""Scripted Claude models: a real SDK client whose HTTP transport replays prepared responses, so no test costs money."""

import json
from dataclasses import dataclass, field
from typing import Any

import anthropic
import duckdb
import httpx2

from agentic_data_analyst.agent import Analyst
from agentic_data_analyst.config import Limits, Models
from agentic_data_analyst.seed import DOMAIN

TOKENS_PER_CALL = 100
MODELS = Models(analyst="claude-sonnet-5-5", analyst_effort="low", reviewer="claude-sonnet-5-5", reviewer_effort="low")


def limits(answer_budget_usd: float) -> Limits:
    return Limits(max_question_chars=2000, max_model_rounds=8, max_queries=3, answer_budget_usd=answer_budget_usd)


@dataclass
class ScriptedModels:
    """Replays the analyst's responses in order and the reviewer's verdicts in order."""

    analyst: list[dict[str, Any]]
    verdicts: list[dict[str, Any]] = field(default_factory=list)
    repeat_last: bool = False
    # Answered with this HTTP status instead, to play an unavailable API.
    status: int = 200
    analyst_requests: list[dict[str, Any]] = field(default_factory=list)
    reviewer_requests: list[dict[str, Any]] = field(default_factory=list)

    def client(self) -> anthropic.AsyncAnthropic:
        transport = httpx2.MockTransport(self._handle)
        return anthropic.AsyncAnthropic(api_key="test", max_retries=0, http_client=httpx2.AsyncClient(transport=transport))

    def analyst_for(self, con: duckdb.DuckDBPyConnection, answer_budget_usd: float) -> Analyst:
        return Analyst(self.client(), con, MODELS, limits(answer_budget_usd), DOMAIN)

    @property
    def calls(self) -> int:
        return len(self.analyst_requests) + len(self.reviewer_requests)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        if self.status != 200:
            return httpx2.Response(self.status, json={"type": "error", "error": {"type": "overloaded_error", "message": "busy"}})
        body = json.loads(request.content)
        # The reviewer asks for structured output; the analyst uses tools.
        if "format" in body.get("output_config", {}):
            self.reviewer_requests.append(body)
            verdict = self.verdicts[len(self.reviewer_requests) - 1]
            return httpx2.Response(200, json=message([{"type": "text", "text": json.dumps(verdict)}], "end_turn"))
        self.analyst_requests.append(body)
        count = len(self.analyst_requests)
        index = min(count, len(self.analyst)) - 1 if self.repeat_last else count - 1
        return httpx2.Response(200, json=self.analyst[index])


def message(content: list[dict[str, Any]], stop_reason: str) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": TOKENS_PER_CALL, "output_tokens": 10},
    }


def tool_call(name: str, arguments: dict[str, Any], call_id: str = "toolu_test") -> dict[str, Any]:
    return message([{"type": "tool_use", "id": call_id, "name": name, "input": arguments}], "tool_use")


def text(reply: str) -> dict[str, Any]:
    return message([{"type": "text", "text": reply}], "end_turn")
