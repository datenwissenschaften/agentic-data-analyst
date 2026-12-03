import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import duckdb
import pytest
from anthropic.types.beta import BetaMessageParam
from pytest_bdd import given, parsers, scenarios, then, when
from scripted import TOKENS_PER_CALL, ScriptedModels, message, text, tool_call

from agentic_data_analyst.agent import Answer
from agentic_data_analyst.config import Domain, Mode
from agentic_data_analyst.database import connect
from agentic_data_analyst.docs import Page, Passage, passages, read_pages, search_docs
from agentic_data_analyst.guarded import GuardedAnalyst, Reply
from agentic_data_analyst.guards import AnswerCache, DailyBudget, RateLimit
from agentic_data_analyst.seed import DOCS_URL, DOMAIN

scenarios("features/docs.feature")

UNLIMITED_USD = 100.0
ANSWER_BUDGET_USD = 0.5
EVENING = datetime(2026, 12, 3, 23, 30, tzinfo=UTC)
WEBSITE = Domain(about="RetroSpeedLab's website, a game studio run by AI agents", mode="docs", sql_rules=None, review_rules=None)
RULES = "- Lower seconds are better."


@pytest.fixture
def domain() -> Domain:
    return DOMAIN


@pytest.fixture
def steps() -> list[tuple[str, bool]]:
    return []


def _tool_results(models: ScriptedModels) -> list[dict[str, Any]]:
    messages = models.analyst_requests[-1]["messages"]
    blocks = [block for message in messages if isinstance(message["content"], list) for block in message["content"]]
    return [block for block in blocks if block.get("type") == "tool_result"]


def _pages(docs_folder: Path) -> list[Page]:
    return read_pages(docs_folder, lambda page: DOCS_URL + page.as_posix())


@when("the demo's pages are split into passages", target_fixture="split")
def split_pages(docs_folder: Path) -> list[Passage]:
    return [passage for page in _pages(docs_folder) for passage in passages(page)]


@then(parsers.parse('the page "{title}" has the passages "{headings}"'))
def page_has_passages(split: list[Passage], title: str, headings: str) -> None:
    assert [passage.heading for passage in split if passage.title == title] == headings.split(", ")


@then(parsers.parse('every passage of "{title}" links to "{page}"'))
def passages_link(split: list[Passage], title: str, page: str) -> None:
    assert {passage.url for passage in split if passage.title == title} == {DOCS_URL + page}


@when('a page without a "# Title" heading is split into passages', target_fixture="error")
def split_untitled() -> str:
    with pytest.raises(ValueError) as error:
        passages(Page("https://www.retrospeedlab.com/notes", "## Notes\n\nPip Express has eight levels."))
    return str(error.value)


@then(parsers.parse('it is rejected with "{reason}"'))
def rejected_with(error: str, reason: str) -> None:
    assert reason in error


@when(parsers.parse('the docs are searched for "{query}"'), target_fixture="found")
def search(con: duckdb.DuckDBPyConnection, query: str) -> list[Passage]:
    return search_docs(con, query)


@then(parsers.parse('the first passage is "{heading}" of "{title}"'))
def first_passage(found: list[Passage], heading: str, title: str) -> None:
    assert (found[0].heading, found[0].title) == (heading, title)


@given(parsers.parse('the assistant searches the docs for "{query}" and answers "{reply}"'), target_fixture="models")
def assistant_searches(query: str, reply: str) -> ScriptedModels:
    return ScriptedModels([tool_call("search_docs", {"query": query}), text(reply)])


@given(parsers.parse('the assistant runs "{sql}" and answers "{reply}"'), target_fixture="models")
def assistant_runs(sql: str, reply: str) -> ScriptedModels:
    return ScriptedModels([tool_call("run_sql", {"sql": sql}), text(reply)])


@given(
    parsers.parse('the assistant searches the docs for "{query}" and runs "{sql}" and answers "{reply}"'),
    target_fixture="models",
)
def assistant_searches_and_runs(query: str, sql: str, reply: str) -> ScriptedModels:
    both = [
        {"type": "tool_use", "id": "toolu_docs", "name": "search_docs", "input": {"query": query}},
        {"type": "tool_use", "id": "toolu_sql", "name": "run_sql", "input": {"sql": sql}},
    ]
    return ScriptedModels([message(both, "tool_use"), text(reply)])


@given(parsers.parse('the assistant calls "{tool}" with \'{arguments}\' and answers "{reply}"'), target_fixture="models")
def assistant_calls(tool: str, arguments: str, reply: str) -> ScriptedModels:
    return ScriptedModels([tool_call(tool, json.loads(arguments)), text(reply)])


@given(parsers.parse('the assistant keeps searching the docs for "{query}"'), target_fixture="models")
def assistant_keeps_searching(query: str) -> ScriptedModels:
    return ScriptedModels([tool_call("search_docs", {"query": query})], repeat_last=True)


@given(parsers.parse('the assistant answers "{reply}" to every question'), target_fixture="models")
def assistant_answers(reply: str) -> ScriptedModels:
    return ScriptedModels([text(reply)], repeat_last=True)


@given("the reviewer approves")
def reviewer_approves(models: ScriptedModels) -> None:
    models.verdicts.append({"approved": True, "issues": ""})


@given("a docs-only assistant for RetroSpeedLab's website", target_fixture="domain")
def docs_only() -> Domain:
    return WEBSITE


@pytest.fixture
def database_for(domain: Domain, con: duckdb.DuckDBPyConnection, docs_con: duckdb.DuckDBPyConnection) -> duckdb.DuckDBPyConnection:
    """The website has docs and no data tables; RetroSpeedLab's database has both."""
    return docs_con if domain.mode == "docs" else con


@when(parsers.parse('the user asks "{question}"'), target_fixture="answer")
def user_asks(
    models: ScriptedModels, database_for: duckdb.DuckDBPyConnection, domain: Domain, steps: list[tuple[str, bool]], question: str
) -> Answer:
    history: list[BetaMessageParam] = [{"role": "user", "content": question}]

    async def show(name: str, arguments: dict[str, Any], output: str, failed: bool) -> None:
        steps.append((name, failed))

    return asyncio.run(models.analyst_for(database_for, UNLIMITED_USD, domain).converse(history, show))


@then(parsers.parse('the assistant received the passage "{heading}" with the URL of "{page}"'))
def received_passage(models: ScriptedModels, heading: str, page: str) -> None:
    found = json.loads(_tool_results(models)[0]["content"])
    assert {"heading": heading, "url": DOCS_URL + page} in [{"heading": hit["heading"], "url": hit["url"]} for hit in found]


@then(parsers.parse('the answer cites "{page}"'))
def answer_cites(answer: Answer, page: str) -> None:
    assert DOCS_URL + page in {passage.url for passage in answer.passages}


@then("the answer cites no page")
def answer_cites_nothing(answer: Answer) -> None:
    assert answer.passages == ()


@then(parsers.parse('the answer keeps {count:d} query and cites "{page}"'))
def keeps_query_and_cites(answer: Answer, count: int, page: str) -> None:
    assert len(answer.queries) == count
    assert {passage.url for passage in answer.passages} == {DOCS_URL + page}


@then(parsers.parse("the answer keeps {count:d} query and cites no page"))
def keeps_query_only(answer: Answer, count: int) -> None:
    assert len(answer.queries) == count
    assert answer.passages == ()


@then("no query was reviewed")
def none_reviewed(models: ScriptedModels) -> None:
    assert models.reviewer_requests == []


@then(parsers.parse("{count:d} queries were reviewed"))
def queries_reviewed(models: ScriptedModels, count: int) -> None:
    assert len(models.reviewer_requests) == count


@then(parsers.parse('the user sees the steps "{names}"'))
def steps_shown(steps: list[tuple[str, bool]], names: str) -> None:
    assert steps == [(name, False) for name in names.split(", ")]


@then(parsers.parse("the token use of {calls:d} API calls is added up"))
def token_use(models: ScriptedModels, answer: Answer, calls: int) -> None:
    assert models.calls == calls
    assert answer.usage.input_tokens == calls * TOKENS_PER_CALL


@then(parsers.parse('it offers only the tool "{name}"'))
def offers_only(domain: Domain, docs_con: duckdb.DuckDBPyConnection, name: str) -> None:
    assert [tool["name"] for tool in ScriptedModels([]).analyst_for(docs_con, UNLIMITED_USD, domain).tools] == [name]


@then(parsers.parse('its instructions say "{phrase}"'))
def instructions_say(domain: Domain, database_for: duckdb.DuckDBPyConnection, phrase: str) -> None:
    assert phrase in ScriptedModels([]).analyst_for(database_for, UNLIMITED_USD, domain).system[0]["text"]


@then(parsers.parse('the assistant received an error mentioning "{phrase}"'))
def received_error(models: ScriptedModels, phrase: str) -> None:
    result = _tool_results(models)[-1]
    assert result["is_error"] is True
    assert phrase in result["content"]


@then(parsers.parse('the assistant was told "{phrase}"'))
def told(models: ScriptedModels, phrase: str) -> None:
    result = _tool_results(models)[-1]
    assert not result.get("is_error")
    assert phrase in result["content"]


@then(parsers.parse('the reply is "{reply}"'))
def reply_is(answer: Answer, reply: str) -> None:
    assert answer.text == reply


@then("the reply asks for a narrower question")
def narrower(answer: Answer) -> None:
    assert "narrower question" in answer.text
    assert not answer.complete


@given(
    parsers.parse("the guards allow {count:d} question per hour per visitor and ${limit:f} a day of which ${spent:f} is spent"),
    target_fixture="guarded",
)
def guards(
    models: ScriptedModels, database_for: duckdb.DuckDBPyConnection, domain: Domain, tmp_path: Path, count: int, limit: float, spent: float
) -> tuple[GuardedAnalyst, RateLimit]:
    budget_file = tmp_path / "budget.json"
    budget_file.write_text(json.dumps({"day": EVENING.date().isoformat(), "spent_usd": spent}), encoding="utf-8")
    budget = DailyBudget(budget_file, limit, ANSWER_BUDGET_USD, lambda: EVENING)
    assistant = models.analyst_for(database_for, ANSWER_BUDGET_USD, domain)
    unlimited = RateLimit("100/minute")
    return GuardedAnalyst(assistant, budget, AnswerCache(100, 3600.0), unlimited, unlimited), RateLimit(f"{count}/hour")


@pytest.fixture
def replies() -> list[Reply]:
    return []


@when(parsers.parse('a visitor asks "{question}"'))
def visitor_asks(guarded: tuple[GuardedAnalyst, RateLimit], replies: list[Reply], question: str) -> None:
    assistant, rate = guarded
    replies.append(asyncio.run(assistant.ask(question, rate, "visitor-1", None)))


@when(parsers.parse('another visitor asks "{question}"'))
def another_visitor_asks(guarded: tuple[GuardedAnalyst, RateLimit], replies: list[Reply], question: str) -> None:
    assistant, rate = guarded
    replies.append(asyncio.run(assistant.ask(question, rate, "visitor-2", None)))


@then(parsers.parse('the replies were "{outcomes}"'))
def replies_were(replies: list[Reply], outcomes: str) -> None:
    assert [reply.outcome for reply in replies] == outcomes.split(", ")


@then("the model was called once")
def called_once(models: ScriptedModels) -> None:
    assert models.calls == 1


@when(parsers.parse('a domain in mode "{mode}" is made {rules} SQL rules'), target_fixture="error")
def make_domain(mode: str, rules: str) -> str:
    given_rules = RULES if rules == "with" else None
    with pytest.raises(ValueError) as error:
        Domain(about="RetroSpeedLab", mode=cast(Mode, mode), sql_rules=given_rules, review_rules=given_rules)
    return str(error.value)


@when("an assistant for data and docs is built over a database without docs", target_fixture="error")
def without_docs(tmp_path: Path) -> str:
    path = tmp_path / "data-only.duckdb"
    with duckdb.connect(str(path)) as writer:
        writer.execute("CREATE TABLE games AS SELECT 'Pip Express' AS title")
    with pytest.raises(ValueError) as error:
        ScriptedModels([]).analyst_for(connect(path), UNLIMITED_USD, DOMAIN)
    return str(error.value)
