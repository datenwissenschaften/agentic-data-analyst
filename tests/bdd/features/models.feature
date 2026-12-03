Feature: Model options
  As an operator
  I want each model to get only the request options it accepts
  So that switching models, down to the cheapest one, does not break the requests

  Scenario Outline: Effort and safety fallbacks are sent only where the model supports them
    When a request for "<model>" is prepared
    Then it <sends> an effort level and safety fallbacks

    Examples:
      | model                     | sends         |
      | claude-haiku-4-5          | sends no      |
      | claude-haiku-4-5-20251001 | sends no      |
      | claude-sonnet-5-5         | sends         |
      | claude-opus-5-5           | sends         |

  Scenario: A model without a price is refused before it can run up an unbounded bill
    When the analyst is configured with the model "claude-unknown-1"
    Then the configuration is refused with "No price"

  Scenario: The cheapest model can run both agents
    When the analyst is configured with the model "claude-haiku-4-5"
    Then the configuration is accepted
