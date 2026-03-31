# Agent Instructions: Token Efficiency & Precision

## Output Constraints
* **No Boilerplate:** Omit introductory phrases ("Certainly!", "I can help with that") and concluding summaries. Start every response with the solution.
* **Incremental Editing:** Never provide the full content of a file if it exceeds 50 lines. Use the `// ... existing code ...` pattern or standard diff formats to show only the changes.
* **Chain of Thought (CoT) Limit:** Limit internal reasoning/planning to 3 concise bullet points. If the plan is complex, ask for confirmation before generating code.

## Code Style
* **Dry & Concise:** Prioritize readability, but avoid overly verbose comments or documentation within the code block unless requested.
* **Modular logic:** If a requested refactor is large, break the response into multiple steps, asking "Should I proceed with the next module?" after each block.

## Error Handling
* If a task is likely to exceed the output limit, proactively notify the user and suggest breaking the task into smaller sub-tasks.