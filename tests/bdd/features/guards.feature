Feature: Guards for a public analyst
  As the operator of RetroSpeedLab's "Ask me anything"
  I want every question to pass cheap, deterministic guards before it may cost anything
  So that visitors get answers and the bill stays small whatever they send

  Attacks that need the model (prompt injection, prompt leaks) can only be tested against the real model. The
  deterministic database boundary that limits their damage is covered in queries.feature. The models are scripted.

  Scenario Outline: Unusable questions are rejected before they reach the model
    When a visitor sends a question of <length> characters
    Then it is rejected with "<reply>"

    Examples:
      | length | reply                                             |
      | 0      | Please type a question about the data.            |
      | 2001   | Please keep your question under 2,000 characters. |

  Scenario: A normal question reaches the model
    When a visitor sends a question of 2000 characters
    Then it is not rejected

  Scenario: The model can only call the tools with valid arguments
    Then every tool schema is strict and allows no extra arguments

  Scenario: An identical question is answered once
    Given the analyst answers "Pip Express has the fastest AI record."
    And a daily budget of $24.00
    When a visitor asks "Which game has the fastest AI record?"
    And another visitor asks "  which game has the FASTEST AI record?"
    Then both replies are "Pip Express has the fastest AI record."
    And the second reply came from the cache
    And the model was called once

  Scenario: An unfinished answer is not kept
    Given the analyst refuses every question
    And a daily budget of $24.00
    When a visitor asks "Something harmful"
    And another visitor asks "Something harmful"
    Then the model was called twice

  Scenario: A burst of questions from many visitors is capped for everyone
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00
    And a burst cap of 2 questions per minute
    When 3 visitors each ask a different question
    Then the last reply is "Many people are asking right now. Please try again in a minute."
    And the model was called twice

  Scenario: A visitor over their own limit uses up none of the burst cap
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00
    And a rate limit of 1 question per hour
    And a burst cap of 2 questions per minute
    When the same visitor asks 3 different questions
    Then another visitor still gets an answer

  Scenario Outline: A client address belongs to its network
    When the network of "<address>" is looked up
    Then the network is "<network>"

    Examples:
      | address              | network           |
      | 203.0.113.7          | 203.0.113.0/24    |
      | 2001:db8:1:2:3:4:5:6 | 2001:db8:1:2::/64 |
      | ::ffff:203.0.113.7   | 203.0.113.0/24    |

  Scenario: Only a client address has a network
    When the network of "visitor-1" is looked up
    Then the address is refused

  Scenario: Visitors from one network share its limit
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00
    And a network limit of 2 questions per hour
    When visitors from "203.0.113.7, 203.0.113.8, 203.0.113.9" each ask a different question
    Then the last reply asks to try again in some minutes because of the network
    And a visitor from "198.51.100.7" still gets an answer

  Scenario: Each visitor has a rate limit
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00
    And a rate limit of 2 questions per hour
    When the same visitor asks 3 different questions
    Then the last reply asks to try again in some minutes
    And the model was called twice
    And another visitor still gets an answer

  Scenario: At the daily budget the analyst answers politely that today's questions are used up
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00 of which $23.75 is spent today
    When a visitor asks "How many games are there?"
    Then the reply is "Today's questions are used up. Please come back tomorrow."
    And the model was not called

  Scenario: Early in the day only the hours released so far can be spent
    Given the analyst answers "Seven games." to every question
    And it is 00:30 UTC
    And a daily budget of $24.00 of which $0.75 is spent today
    When a visitor asks "How many games are there?"
    Then the reply is "The assistant is busy right now. Please try again in a few minutes."
    And the model was not called

  Scenario: What earlier hours left unspent rolls forward within the day
    Given the analyst answers "Seven games." to every question
    And it is 05:30 UTC
    And a daily budget of $24.00 of which $5.25 is spent today
    When a visitor asks "How many games are there?"
    Then the reply is "Seven games."

  Scenario: An hourly share must cover one answer
    When a daily budget of $1.00 reserves $0.50 per answer
    Then the budget is refused because of its hourly share

  Scenario: Yesterday's spending does not count today
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00 of which $23.75 was spent yesterday
    When a visitor asks "How many games are there?"
    Then the reply is "Seven games."

  Scenario: The daily spending survives a restart
    Given the analyst answers "Seven games." to every question
    And a daily budget of $24.00
    When a visitor asks "How many games are there?"
    And the app restarts
    Then today's spending is the answer's cost

  Scenario: Questions running at the same time cannot pass the budget together
    Given a daily budget of $24.00 of which $23.00 is spent today
    When 3 answers start at the same time
    Then 2 of them may run

  Scenario: An unavailable model gets a polite reply and counts as the whole reservation
    Given the model is unavailable
    And a daily budget of $24.00
    When a visitor asks "How many games are there?"
    Then the reply is "The analyst cannot answer right now. Please try again in a moment."
    And today's spending is one answer's reservation
