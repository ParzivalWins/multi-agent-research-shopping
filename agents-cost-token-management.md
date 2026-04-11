# Agents Cost & Token Management

This document outlines the architectural guidelines and best practices for managing token usage and GCP costs in the Gemini Slack Multi-Agent Shop. Adhering to these guidelines helps keep the infrastructure lean and within budget.

## 1. Context Caching
- **When to Use:** Use `ContextCacheConfig` to cache static agent instructions or massive system prompts to avoid paying for the same tokens on every request.
- **Threshold:** Only enable caching if the prompt is large enough to justify the cache storage costs. Set `min_tokens` appropriately (e.g., `2048`). For small prompts, caching is not cost-effective and should be disabled to prevent unnecessary evaluation overhead.

## 2. Model Selection
- **Default for High-Volume:** Prioritize speed and cost-efficiency. Use `gemini-2.5-flash` for standard, high-volume tasks like product research and summarization.
- **Deep Analysis:** Reserve more expensive models (e.g., `gemini-1.5-pro`) only for high-stakes logic or complex reasoning that requires deeper analysis.

## 3. Cloud Run Resources
- **Max Instances Guardrail:** Every Cloud Run service **must** have a `max-instances` cap (e.g., `--max-instances=5`) to prevent "infinite loop" billing surprises, especially in multi-agent workflows where agents might recursively trigger each other.
- **Memory Tuning:** Avoid over-provisioning memory. Small Python agents that do not load large models into memory should have explicitly constrained memory limits (e.g., `--memory=256Mi`).

## 4. Storage & State Management
- **Ephemeral Storage:** Whenever possible, use ephemeral storage (e.g., `/tmp`) for transient data like generated screenshots. Clean up files immediately after use to avoid persistent storage costs.
- **Persistent Storage:** Only use persistent storage (like GCS) when state needs to be maintained across sessions (e.g., tracked product prices).
