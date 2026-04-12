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

## 5. Price Backend Strategy (Shopper Agent v1.1)

The Shopper Agent uses a **multi-backend waterfall strategy** for product price extraction. The active backend is controlled by the `PRICE_BACKEND` environment variable.

### Available Backends

| Backend | Env Value | Cost | Reliability | Status |
|---------|-----------|------|-------------|--------|
| **Gemini Search Grounding** | `grounding` | Free (1,500 prompts/day) | ⭐⭐⭐⭐ | ✅ **Default (v1.1)** |
| **Apify pay-per-use** | `apify` | $5/mo free credits | ⭐⭐⭐ | ✅ Fallback |
| **Amazon Creators API** | `amazon_api` | Free (10 sales/30d threshold) | ⭐⭐⭐⭐⭐ | ⬜ Future (scaffolded) |
| **Paid Apify actors** | — | $$/mo rental | ⭐⭐⭐ | ⬜ Documented only |

### Waterfall Behavior

When `PRICE_BACKEND=grounding` (default):
```
1. Gemini Search Grounding → uses Google Shopping Graph, zero scraping
2. Apify primary actor (apify/amazon-product-scraper) → pay-per-use
3. Apify primary with canonical /dp/ASIN URL → retry if URL had SEO slugs
4. Apify fallback actor (epctex/amazon-scraper) → community pay-per-use
```

When `PRICE_BACKEND=apify`:
```
1. Apify primary actor → skip grounding, go straight to scraping
2. Apify primary with canonical URL
3. Apify fallback actor
```

### Grounding Cost Details

| Model | Free Tier | Overage |
|-------|-----------|---------|
| Gemini 2.5 Flash | 1,500 grounded prompts/day | $35/1,000 prompts |
| Gemini 3 Flash | 5,000 search queries/month | $14/1,000 queries |

**Our projected usage:** ~10–50 prompts/day → well within free tier → **$0/month**.

### Re-enabling Paid Apify Actors

If you have active Apify rental subscriptions for `scraply/amazon-product-scraper` or `junglee/amazon-crawler`, you can re-enable them by modifying the actor IDs in:
- `shopper_agent/agent.py` → `_run_apify_primary()` and `_run_apify_fallback()`
- `tools/amazon_scraper.py` → same functions

### Amazon Creators API (Future)

The Amazon Creators API (successor to PA-API 5.0, retiring May 15, 2026) provides official, TOS-compliant product pricing via OAuth 2.0. Requirements:
- Active Amazon Associates account
- 10 qualified sales in the past 30 days
- OAuth 2.0 credentials from Associates Central → Tools → Creators API

When ready, implement in `tools/amazon_price_api.py` and set `PRICE_BACKEND=amazon_api`.
