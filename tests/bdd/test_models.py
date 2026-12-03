from typing import Any

from pytest_bdd import parsers, scenarios, then, when

from agentic_data_analyst.config import Models, request_options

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
