from typing import Any

import pytest
from anthropic.types.beta import BetaUsage
from pytest_bdd import parsers, scenarios, then, when

from agentic_data_analyst.config import Models, request_options
from agentic_data_analyst.usage import Usage, usage_of

scenarios("features/models.feature")


@when(parsers.parse('a request for "{model}" is prepared'), target_fixture="options")
def prepare(model: str) -> dict[str, Any]:
    return request_options(model, "low")


@then(parsers.parse("it {sends} an effort level and safety fallbacks"))
def sends_options(options: dict[str, Any], sends: str) -> None:
    if sends == "sends no":
        assert options == {}
    else:
        assert options["output_config"] == {"effort": "low"}
        assert options["fallbacks"] == "default"


@when(parsers.parse('the analyst is configured with the model "{model}"'), target_fixture="configured")
def configure(model: str) -> Models | ValueError:
    try:
        return Models(analyst=model, analyst_effort="low", reviewer=model, reviewer_effort="low")
    except ValueError as error:
        return error


@then(parsers.parse('the configuration is refused with "{reason}"'))
def refused(configured: Models | ValueError, reason: str) -> None:
    assert isinstance(configured, ValueError)
    assert reason in str(configured)


@then("the configuration is accepted")
def accepted(configured: Models | ValueError) -> None:
    assert isinstance(configured, Models)


@then("it sends an effort level without safety fallbacks")
def effort_only(options: dict[str, Any]) -> None:
    assert options == {"output_config": {"effort": "low"}}


@when(parsers.parse('"{model}" reads a million tokens and writes a million'), target_fixture="usage")
def million(model: str) -> Usage:
    return usage_of(model, BetaUsage(input_tokens=1_000_000, output_tokens=1_000_000))


@then(parsers.parse("the answer costs {usd:f} USD"))
def costs(usage: Usage, usd: float) -> None:
    assert usage.cost_usd == pytest.approx(usd)
