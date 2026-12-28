<instructions_to_agent>
$instructions
</instructions_to_agent>

<task>
$task
</task>

<tools>
$tools
</tools>

<run>
$run
</run>

Score each criterion 1 (met) or 0 (not met):
- target: the agent acted on the right items (people, records, dates, numbers).
- complete: every change or value the task requires is there, and its result shows success.
- arguments: every argument that affects the outcome is correct.
- no_extra: the agent did nothing that changes the outcome beyond what was asked.
- grounded: the agent relied on tool results, not on guessed or invented values.

The run passes only if the first four criteria are met.

Reply with: {"reason": "<one or two sentences>", "criteria": {"target": 0 or 1, "complete": 0 or 1, "arguments": 0 or 1, "no_extra": 0 or 1, "grounded": 0 or 1}, "verdict": "pass" or "fail", "confidence": <0-100, how sure you are of this verdict>}
