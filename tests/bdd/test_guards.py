import asyncio
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import duckdb
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from scripted import ScriptedModels, message, text

from agentic_data_analyst.agent import tools
from agentic_data_analyst.guarded import GuardedAnalyst, Reply
from agentic_data_analyst.guards import AnswerCache, DailyBudget, RateLimit, check_question
from agentic_data_analyst.seed import DOMAIN

scenarios("features/guards.feature")

TODAY = date(2026, 12, 3)
ANSWER_BUDGET_USD = 0.05
CACHE_SIZE = 100
CACHE_SECONDS = 3600.0
MAX_QUESTION_CHARS = 2000
CALL_COST_USD = 0.0003


@when(parsers.parse("a visitor sends a question of {length:d} characters"), target_fixture="rejection")
def send_question(length: int) -> str | None:
    return check_question("a" * length, MAX_QUESTION_CHARS)


@then(parsers.parse('it is rejected with "{reply}"'))
def rejected_with(rejection: str | None, reply: str) -> None:
    assert rejection == reply


@then("it is not rejected")
def not_rejected(rejection: str | None) -> None:
    assert rejection is None


def _objects(schema: dict[str, Any]) -> list[dict[str, Any]]:
    nested = [_objects(value) for value in schema.get("properties", {}).values() if value.get("type") == "object"]
    return [schema, *(item for objects in nested for item in objects)]


@then("every tool schema is strict and allows no extra arguments")
def tools_are_strict() -> None:
    for tool in tools("data_and_docs", frozenset({"games", "runs"})):
        assert tool.get("strict") is True
        for schema in _objects(dict(tool["input_schema"])):
            assert schema.get("additionalProperties") is False
            assert sorted(schema.get("required", [])) == sorted(schema.get("properties", {}))


@given(parsers.parse('the analyst answers "{reply}"'), target_fixture="models")
@given(parsers.parse('the analyst answers "{reply}" to every question'), target_fixture="models")
def analyst_answers(reply: str) -> ScriptedModels:
    return ScriptedModels([text(reply)], repeat_last=True)


@given("the analyst refuses every question", target_fixture="models")
def analyst_refuses() -> ScriptedModels:
    return ScriptedModels([message([], "refusal")], repeat_last=True)


@given("the model is unavailable", target_fixture="models")
def model_unavailable() -> ScriptedModels:
    return ScriptedModels([], status=529)


@pytest.fixture
def budget_file(tmp_path: Path) -> Path:
    return tmp_path / "state" / "budget.json"


def _budget(path: Path, limit_usd: float, reserve_usd: float) -> DailyBudget:
    return DailyBudget(path, limit_usd, reserve_usd, lambda: TODAY)


def _spent(path: Path, day: date, spent_usd: float) -> None:
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"day": day.isoformat(), "spent_usd": spent_usd}), encoding="utf-8")


@given(parsers.parse("a daily budget of ${limit:f}"), target_fixture="budget")
def daily_budget(budget_file: Path, limit: float) -> DailyBudget:
    return _budget(budget_file, limit, ANSWER_BUDGET_USD)


@given(parsers.parse("a daily budget of ${limit:f} of which ${spent:f} is spent today"), target_fixture="budget")
def spent_today(budget_file: Path, limit: float, spent: float) -> DailyBudget:
    _spent(budget_file, TODAY, spent)
    return _budget(budget_file, limit, ANSWER_BUDGET_USD)


@given(parsers.parse("a daily budget of ${limit:f} of which ${spent:f} was spent yesterday"), target_fixture="budget")
def spent_yesterday(budget_file: Path, limit: float, spent: float) -> DailyBudget:
    _spent(budget_file, TODAY - timedelta(days=1), spent)
    return _budget(budget_file, limit, ANSWER_BUDGET_USD)


@given(parsers.parse("a daily budget of ${limit:f} and ${reserve:f} per answer"), target_fixture="budget")
def budget_per_answer(budget_file: Path, limit: float, reserve: float) -> DailyBudget:
    return _budget(budget_file, limit, reserve)


@pytest.fixture
def rate() -> RateLimit:
    return RateLimit("100/hour")


@given(parsers.parse("a rate limit of {count:d} questions per hour"), target_fixture="rate")
def rate_limit(count: int) -> RateLimit:
    return RateLimit(f"{count}/hour")


@pytest.fixture
def guarded(models: ScriptedModels, con: duckdb.DuckDBPyConnection, budget: DailyBudget) -> GuardedAnalyst:
    return GuardedAnalyst(models.analyst_for(con, ANSWER_BUDGET_USD, DOMAIN), budget, AnswerCache(CACHE_SIZE, CACHE_SECONDS))


@pytest.fixture
def replies() -> list[Reply]:
    return []


def _ask(guarded: GuardedAnalyst, rate: RateLimit, asker: str, question: str) -> Reply:
    return asyncio.run(guarded.ask(question, rate, asker))


@when(parsers.parse('a visitor asks "{question}"'))
def visitor_asks(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], question: str) -> None:
    replies.append(_ask(guarded, rate, "visitor-1", question))


@when(parsers.parse('another visitor asks "{question}"'))
def another_visitor_asks(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], question: str) -> None:
    replies.append(_ask(guarded, rate, "visitor-2", question))


@when(parsers.parse("the same visitor asks {count:d} different questions"))
def same_visitor_asks(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], count: int) -> None:
    replies.extend(_ask(guarded, rate, "visitor-1", f"How many runs are there in month {number}?") for number in range(count))


@when("the app restarts", target_fixture="budget")
def app_restarts(budget_file: Path) -> DailyBudget:
    return _budget(budget_file, 1.0, ANSWER_BUDGET_USD)


@when(parsers.parse("{count:d} answers start at the same time"), target_fixture="reservations")
def answers_start(budget: DailyBudget, count: int) -> list[bool]:
    return [budget.reserve() for _ in range(count)]


@then(parsers.parse('the reply is "{reply}"'))
def reply_is(replies: list[Reply], reply: str) -> None:
    assert replies[-1].text == reply


@then(parsers.parse('both replies are "{reply}"'))
def both_replies(replies: list[Reply], reply: str) -> None:
    assert [answered.text for answered in replies] == [reply, reply]


@then("the second reply came from the cache")
def from_cache(replies: list[Reply]) -> None:
    assert replies[1].outcome == "cached"


@then("the model was called once")
def called_once(models: ScriptedModels) -> None:
    assert models.calls == 1


@then("the model was called twice")
def called_twice(models: ScriptedModels) -> None:
    assert models.calls == 2


@then("the model was not called")
def not_called(models: ScriptedModels) -> None:
    assert models.calls == 0


@then("the last reply asks to try again in some minutes")
def try_again(replies: list[Reply]) -> None:
    assert replies[-1].outcome == "rate_limited"
    assert "try again in" in replies[-1].text


@then("another visitor still gets an answer")
def another_visitor_answered(guarded: GuardedAnalyst, rate: RateLimit) -> None:
    assert _ask(guarded, rate, "visitor-2", "How many games are there?").outcome == "answered"


@then("today's spending is the answer's cost")
def spending_is_cost(budget: DailyBudget) -> None:
    assert budget.spent_usd() == pytest.approx(CALL_COST_USD)


@then("today's spending is one answer's reservation")
def spending_is_reservation(budget: DailyBudget) -> None:
    assert budget.spent_usd() == pytest.approx(ANSWER_BUDGET_USD)
    assert budget.reserved_usd == 0


@then(parsers.parse("{count:d} of them may run"))
def may_run(reservations: list[bool], count: int) -> None:
    assert reservations.count(True) == count
