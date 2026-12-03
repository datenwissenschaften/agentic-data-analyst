import asyncio
import json
from dataclasses import dataclass
from typing import Any

import duckdb
from anthropic.types.beta import BetaMessageParam
from pytest_bdd import given, parsers, scenarios, then, when
from scripted import TOKENS_PER_CALL, ScriptedModels, message, text, tool_call

from agentic_data_analyst.agent import Answer
from agentic_data_analyst.seed import DOMAIN

scenarios("features/agent.feature")

UNLIMITED_USD = 100.0


@dataclass(frozen=True)
class Outcome:
    answer: Answer
    history: list[BetaMessageParam]
    # (step name, failed) as reported to the UI, in order.
    steps: list[tuple[str, bool]]


def _tool_results(models: ScriptedModels) -> list[dict[str, Any]]:
    """Every tool result the analyst received, in order, from the conversation of its last request."""
    messages = models.analyst_requests[-1]["messages"]
    blocks = [block for message in messages if isinstance(message["content"], list) for block in message["content"]]
    return [block for block in blocks if block.get("type") == "tool_result"]


@given(
    parsers.parse('the analyst lists tables, describes "{table}", runs "{sql}", shows a table and a chart and answers "{reply}"'),
    target_fixture="models",
)
def analyst_full_flow(table: str, sql: str, reply: str) -> ScriptedModels:
    chart = {"kind": "bar", "x": "handle", "y": "method", "color": None, "title": "AI agents"}
    return ScriptedModels(
        [
            tool_call("list_tables", {}, "toolu_tables"),
            tool_call("describe_table", {"table": table}, "toolu_table"),
            tool_call("run_sql", {"sql": sql}, "toolu_sql"),
            tool_call("show_table", {}, "toolu_table_view"),
            tool_call("show_chart", chart, "toolu_chart"),
            text(reply),
        ]
    )


@given(parsers.parse('the analyst runs "{sql}" and answers "{reply}"'), target_fixture="models")
def analyst_runs(sql: str, reply: str) -> ScriptedModels:
    return ScriptedModels([tool_call("run_sql", {"sql": sql}), text(reply)])


@given(parsers.parse('the analyst calls "{tool}" with \'{arguments}\' and answers "{reply}"'), target_fixture="models")
def analyst_calls(tool: str, arguments: str, reply: str) -> ScriptedModels:
    return ScriptedModels([tool_call(tool, json.loads(arguments)), text(reply)])


@given("the reviewer approves")
def reviewer_approves(models: ScriptedModels) -> None:
    models.verdicts.append({"approved": True, "issues": ""})


@given("the reviewer approves every query")
def reviewer_approves_all(models: ScriptedModels) -> None:
    models.verdicts.extend({"approved": True, "issues": ""} for _ in range(len(models.analyst) * 10))


@given(parsers.parse('the reviewer rejects with "{issues}"'))
def reviewer_rejects(models: ScriptedModels, issues: str) -> None:
    models.verdicts.append({"approved": False, "issues": issues})


@given("the analyst refuses", target_fixture="models")
def analyst_refuses() -> ScriptedModels:
    return ScriptedModels([message([], "refusal")])


@given(parsers.parse('the analyst keeps calling "{tool}"'), target_fixture="models")
def analyst_loops(tool: str) -> ScriptedModels:
    return ScriptedModels([tool_call(tool, {})], repeat_last=True)


@given(parsers.parse('the analyst keeps running "{sql}"'), target_fixture="models")
def analyst_queries_forever(sql: str) -> ScriptedModels:
    return ScriptedModels([tool_call("run_sql", {"sql": sql})], repeat_last=True)


def _ask(models: ScriptedModels, con: duckdb.DuckDBPyConnection, question: str, budget_usd: float) -> Outcome:
    history: list[BetaMessageParam] = [{"role": "user", "content": question}]
    steps: list[tuple[str, bool]] = []

    async def show(name: str, arguments: dict[str, Any], output: str, failed: bool) -> None:
        steps.append((name, failed))

    answer = asyncio.run(models.analyst_for(con, budget_usd, DOMAIN).converse(history, show))
    return Outcome(answer, history, steps)


@when(parsers.parse('the user asks "{question}"'), target_fixture="outcome")
def user_asks(models: ScriptedModels, con: duckdb.DuckDBPyConnection, question: str) -> Outcome:
    return _ask(models, con, question, UNLIMITED_USD)


@when(parsers.parse('the user asks "{question}" with a budget of ${budget:f}'), target_fixture="outcome")
def user_asks_with_budget(models: ScriptedModels, con: duckdb.DuckDBPyConnection, question: str, budget: float) -> Outcome:
    return _ask(models, con, question, budget)


@then(parsers.parse('the reply is "{reply}"'))
def reply_is(outcome: Outcome, reply: str) -> None:
    assert outcome.answer.text == reply


@then(parsers.parse('the reply mentions "{reply}"'))
def reply_mentions(outcome: Outcome, reply: str) -> None:
    assert reply in outcome.answer.text


@then("the reply asks for a narrower question")
def reply_asks_for_narrower_question(outcome: Outcome) -> None:
    assert "narrower question" in outcome.answer.text


@then("the answer is not complete")
def not_complete(outcome: Outcome) -> None:
    assert not outcome.answer.complete


@then("the answer keeps the query and its rows")
def keeps_query(outcome: Outcome) -> None:
    assert outcome.answer.complete
    [query] = outcome.answer.queries
    assert query.sql.startswith("SELECT handle")
    assert query.result.rows[0][0] == "Frame Oracle"


@then(parsers.parse('the analyst received rows whose first value is "{value}"'))
def received_rows(models: ScriptedModels, value: str) -> None:
    result = next(result for result in _tool_results(models) if result["tool_use_id"] == "toolu_sql")
    assert not result.get("is_error"), result
    assert json.loads(result["content"])["rows"][0][0] == value


@then(parsers.parse('the analyst received an error mentioning "{reply}"'))
def received_error(models: ScriptedModels, reply: str) -> None:
    result = _tool_results(models)[-1]
    assert result["is_error"] is True
    assert reply in result["content"]


@then(parsers.parse("{count:d} queries were reviewed"))
def queries_reviewed(models: ScriptedModels, count: int) -> None:
    assert len(models.reviewer_requests) == count


@then(parsers.parse("the token use of {calls:d} API calls is added up"))
def token_use_added_up(models: ScriptedModels, outcome: Outcome, calls: int) -> None:
    assert models.calls == calls
    assert outcome.answer.usage.input_tokens == calls * TOKENS_PER_CALL


@then(parsers.parse('the user sees the steps "{names}"'))
def steps_shown(outcome: Outcome, names: str) -> None:
    assert outcome.steps == [(name, False) for name in names.split(", ")]


@then(parsers.parse('the user sees the failed steps "{names}"'))
def failed_steps_shown(outcome: Outcome, names: str) -> None:
    assert outcome.steps == [(name, True) for name in names.split(", ")]
