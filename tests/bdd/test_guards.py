import asyncio
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from scripted import ScriptedModels, message, text

from agentic_data_analyst.agent import tools
from agentic_data_analyst.guarded import GuardedAnalyst, Reply
from agentic_data_analyst.guards import AnswerCache, DailyBudget, RateLimit, check_question, network_key
from agentic_data_analyst.seed import DOMAIN

scenarios("features/guards.feature")

# Late in the day, when the whole daily budget is released.
EVENING = datetime(2026, 12, 3, 23, 30, tzinfo=UTC)
TODAY = EVENING.date()
ANSWER_BUDGET_USD = 0.5
FULL_DAY_USD = 24.0
VISITORS = {"visitor-1": "203.0.113.7", "visitor-2": "198.51.100.7"}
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


@pytest.fixture
def clock() -> datetime:
    return EVENING


@given(parsers.parse("it is {hour:d}:{minute:d} UTC"), target_fixture="clock")
def it_is(hour: int, minute: int) -> datetime:
    return EVENING.replace(hour=hour, minute=minute)


def _budget(path: Path, limit_usd: float, clock: datetime) -> DailyBudget:
    return DailyBudget(path, limit_usd, ANSWER_BUDGET_USD, lambda: clock)


def _spent(path: Path, day: date, spent_usd: float) -> None:
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"day": day.isoformat(), "spent_usd": spent_usd}), encoding="utf-8")


@given(parsers.parse("a daily budget of ${limit:f}"), target_fixture="budget")
def daily_budget(budget_file: Path, clock: datetime, limit: float) -> DailyBudget:
    return _budget(budget_file, limit, clock)


@given(parsers.parse("a daily budget of ${limit:f} of which ${spent:f} is spent today"), target_fixture="budget")
def spent_today(budget_file: Path, clock: datetime, limit: float, spent: float) -> DailyBudget:
    _spent(budget_file, TODAY, spent)
    return _budget(budget_file, limit, clock)


@given(parsers.parse("a daily budget of ${limit:f} of which ${spent:f} was spent yesterday"), target_fixture="budget")
def spent_yesterday(budget_file: Path, clock: datetime, limit: float, spent: float) -> DailyBudget:
    _spent(budget_file, TODAY - timedelta(days=1), spent)
    return _budget(budget_file, limit, clock)


@when(parsers.parse("a daily budget of ${limit:f} reserves ${reserve:f} per answer"), target_fixture="refusal")
def budget_too_small(budget_file: Path, limit: float, reserve: float) -> str:
    with pytest.raises(ValueError) as error:
        DailyBudget(budget_file, limit, reserve, lambda: EVENING)
    return str(error.value)


@then("the budget is refused because of its hourly share")
def refused_hourly_share(refusal: str) -> None:
    assert "hourly share" in refusal


@pytest.fixture
def rate() -> RateLimit:
    return RateLimit("100/hour")


@given(parsers.parse("a rate limit of {count:d} questions per hour"), target_fixture="rate")
@given(parsers.parse("a rate limit of {count:d} question per hour"), target_fixture="rate")
def rate_limit(count: int) -> RateLimit:
    return RateLimit(f"{count}/hour")


@pytest.fixture
def burst() -> RateLimit:
    return RateLimit("100/minute")


@given(parsers.parse("a burst cap of {count:d} questions per minute"), target_fixture="burst")
def burst_cap(count: int) -> RateLimit:
    return RateLimit(f"{count}/minute")


@pytest.fixture
def networks() -> RateLimit:
    return RateLimit("100/hour")


@given(parsers.parse("a network limit of {count:d} questions per hour"), target_fixture="networks")
def network_limit(count: int) -> RateLimit:
    return RateLimit(f"{count}/hour")


@pytest.fixture
def guarded(
    models: ScriptedModels, con: duckdb.DuckDBPyConnection, budget: DailyBudget, burst: RateLimit, networks: RateLimit
) -> GuardedAnalyst:
    analyst = models.analyst_for(con, ANSWER_BUDGET_USD, DOMAIN)
    return GuardedAnalyst(analyst, budget, AnswerCache(CACHE_SIZE, CACHE_SECONDS), burst, networks)


@pytest.fixture
def replies() -> list[Reply]:
    return []


def _ask(guarded: GuardedAnalyst, rate: RateLimit, address: str, question: str) -> Reply:
    return asyncio.run(guarded.ask(question, rate, address, network_key(address)))


@when(parsers.parse('a visitor asks "{question}"'))
def visitor_asks(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], question: str) -> None:
    replies.append(_ask(guarded, rate, VISITORS["visitor-1"], question))


@when(parsers.parse('another visitor asks "{question}"'))
def another_visitor_asks(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], question: str) -> None:
    replies.append(_ask(guarded, rate, VISITORS["visitor-2"], question))


@when(parsers.parse("the same visitor asks {count:d} different questions"))
def same_visitor_asks(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], count: int) -> None:
    replies.extend(_ask(guarded, rate, VISITORS["visitor-1"], f"How many runs are there in month {number}?") for number in range(count))


@when(parsers.parse("{count:d} visitors each ask a different question"))
def visitors_ask(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], count: int) -> None:
    replies.extend(_ask(guarded, rate, f"192.0.2.{number}", f"How many runs are there in month {number}?") for number in range(count))


@when(parsers.parse('visitors from "{addresses}" each ask a different question'))
def visitors_from_ask(guarded: GuardedAnalyst, rate: RateLimit, replies: list[Reply], addresses: str) -> None:
    for number, address in enumerate(addresses.split(", ")):
        replies.append(_ask(guarded, rate, address, f"How many runs are there in month {number}?"))


@when(parsers.parse('the network of "{address}" is looked up'), target_fixture="network")
def look_up_network(address: str) -> str | ValueError:
    try:
        return network_key(address)
    except ValueError as error:
        return error


@then(parsers.parse('the network is "{expected}"'))
def network_is(network: str | ValueError, expected: str) -> None:
    assert network == expected


@then("the address is refused")
def address_refused(network: str | ValueError) -> None:
    assert isinstance(network, ValueError)


@when("the app restarts", target_fixture="budget")
def app_restarts(budget_file: Path) -> DailyBudget:
    return _budget(budget_file, FULL_DAY_USD, EVENING)


@when(parsers.parse("{count:d} answers start at the same time"), target_fixture="reservations")
def answers_start(budget: DailyBudget, count: int) -> list[bool]:
    return [budget.reserve() == "reserved" for _ in range(count)]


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
    assert _ask(guarded, rate, VISITORS["visitor-2"], "How many games are there?").outcome == "answered"


@then(parsers.parse('a visitor from "{address}" still gets an answer'))
def visitor_from_answered(guarded: GuardedAnalyst, rate: RateLimit, address: str) -> None:
    assert _ask(guarded, rate, address, "How many games are there?").outcome == "answered"


@then("the last reply asks to try again in some minutes because of the network")
def network_limited(replies: list[Reply]) -> None:
    assert replies[-1].outcome == "network_limited"
    assert "from your network" in replies[-1].text


@then(parsers.parse('the last reply is "{reply}"'))
def last_reply(replies: list[Reply], reply: str) -> None:
    assert replies[-1].text == reply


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
