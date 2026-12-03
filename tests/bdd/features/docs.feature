Feature: One assistant for the data and the docs
  As a RetroSpeedLab visitor
  I want one assistant that answers from the documentation and from the data
  So that I learn how things work and what the numbers are in one place, each with its source

  The docs are the demo's Markdown pages, split at their headings into passages with a BM25 full-text index in the
  same DuckDB file as the data. The mode is set in the domain: data, docs, or data and docs. Models are scripted.

  Scenario: Pages are split at their headings and keep their URL
    When the demo's pages are split into passages
    Then the page "Pip Express" has the passages "Pip Express, Levels, Categories, Timing"
    And every passage of "Pip Express" links to "pip-express.md"

  Scenario: A page needs a title
    When a page without a "# Title" heading is split into passages
    Then it is rejected with "has no '# Title' heading"

  Scenario: The search ranks the passage that answers first
    When the docs are searched for "warpless category"
    Then the first passage is "Categories" of "Pip Express"

  Scenario: A docs question cites its page
    Given the assistant searches the docs for "warpless category" and answers "Warpless skips no warp pipe, see [Pip Express](https://github.com/datenwissenschaften/agentic-data-analyst/blob/main/data/docs/pip-express.md)."
    When the user asks "What is the Warpless category in Pip Express?"
    Then the assistant received the passage "Categories" with the URL of "pip-express.md"
    And the answer cites "pip-express.md"
    And no query was reviewed
    And the user sees the steps "search_docs"

  Scenario: A data question still uses SQL
    Given the assistant runs "SELECT COUNT(*) AS agents FROM runners WHERE kind = 'ai'" and answers "Six AI agents race."
    And the reviewer approves
    When the user asks "How many AI agents race?"
    Then the answer keeps 1 query and cites no page
    And 1 queries were reviewed
    And the user sees the steps "review_sql, run_sql"

  Scenario: A mixed question uses the docs and the data in one answer
    Given the assistant searches the docs for "tool-assisted search" and runs "SELECT MIN(time_seconds) AS best FROM runs JOIN runners USING (runner_id) WHERE method = 'tas_search'" and answers "It retries every frame; its best time is 400 seconds."
    And the reviewer approves
    When the user asks "How does tool-assisted search work, and what is its best time?"
    Then the answer keeps 1 query and cites "speedrun-search.md"
    And 1 queries were reviewed
    And the token use of 3 API calls is added up

  Scenario: A docs-only assistant offers only the docs search
    Given a docs-only assistant for RetroSpeedLab's website
    Then it offers only the tool "search_docs"
    And its instructions say "you can only answer from the documentation"

  Scenario Outline: A docs-only assistant refuses data questions politely
    Given a docs-only assistant for RetroSpeedLab's website
    And the assistant calls "<tool>" with '<arguments>' and answers "I can only answer from RetroSpeedLab's pages, and they list no record times."
    When the user asks "What is the fastest Pip Express time?"
    Then the assistant received an error mentioning "documentation only"
    And no query was reviewed
    And the reply is "I can only answer from RetroSpeedLab's pages, and they list no record times."

    Examples:
      | tool        | arguments                                |
      | run_sql     | {"sql": "SELECT MIN(frames) FROM runs"}  |
      | list_tables | {}                                       |

  Scenario: When neither the docs nor the data hold the answer, the assistant says so
    Given the assistant searches the docs for "llama farming" and answers "I don't know: the pages and the data say nothing about llama farming."
    When the user asks "How do I farm llamas?"
    Then the assistant was told "say that you do not know"
    And the answer cites no page
    And its instructions say "say plainly that you do not know"

  Scenario: Docs searches count against the round limit
    Given the assistant keeps searching the docs for "speedrun"
    When the user asks "Tell me everything"
    Then the reply asks for a narrower question
    And the token use of 8 API calls is added up
    And no query was reviewed

  Scenario: A docs-only assistant keeps the guards
    Given a docs-only assistant for RetroSpeedLab's website
    And the assistant answers "Warpless plays every level." to every question
    And the guards allow 1 question per hour per visitor and $24.00 a day of which $23.50 is spent
    When a visitor asks " "
    And a visitor asks "What is Warpless?"
    And a visitor asks "  what is WARPLESS?"
    And a visitor asks "What is Any%?"
    And another visitor asks "What is Any%?"
    Then the replies were "invalid, answered, cached, rate_limited, budget"
    And the model was called once

  Scenario Outline: The mode is explicit and fits the rules
    When a domain in mode "<mode>" is made <with> SQL rules
    Then it is rejected with "<reason>"

    Examples:
      | mode          | with    | reason                         |
      | docs          | with    | runs no SQL                    |
      | data_and_docs | without | needs sql_rules                |
      | both          | with    | The mode must be one of        |

  Scenario: An assistant that answers from docs needs the docs index
    When an assistant for data and docs is built over a database without docs
    Then it is rejected with "build them with index_docs"
