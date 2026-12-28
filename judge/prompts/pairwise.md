<instructions_to_agent>
$instructions
</instructions_to_agent>

<task>
$task
</task>

<tools>
$tools
</tools>

<run_A>
$run_a
</run_A>

<run_B>
$run_b
</run_B>

Exactly one of these two runs passed. Which one?

Reply with: {"reason": "<one or two sentences>", "winner": "A" or "B", "confidence": <0-100, how sure you are of this choice>}
