Feature: Clean-up removes the logs a run wrote, and nothing else
  The recipe creates nothing in AWS: scripts/clean_up.py deletes the JSON-lines logs under evidence/.
  README, "Requirements": R40 to R42. Every scenario works on a copy of evidence/ in a temporary folder.

  Background:
    Given a copy of the recipe's evidence folder with the logs a run writes

  @R40
  Scenario: Clean-up after a run
    When scripts/clean_up.py runs
    Then the exit code is 0
    And the printed output holds "deleted evidence/misroutes.jsonl"
    And the printed output holds "deleted evidence/eval-misroutes.jsonl"
    And the printed output holds "deleted evidence/routes.jsonl"
    And the copy has no ".jsonl" file
    And the captured runs in the copy are as they were

  @R41
  Scenario: A dry run prints the names and deletes nothing
    When scripts/clean_up.py runs with "--dry-run"
    Then the exit code is 0
    And 3 printed lines start with "would delete evidence/"
    And the copy still has the logs

  @R42
  Scenario: A second clean-up finds nothing left
    When scripts/clean_up.py runs
    And scripts/clean_up.py runs
    Then the exit code is 0
    And 3 printed lines start with "deleted evidence/"
