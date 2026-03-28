# Multi-Agent Orchestration Blueprint (v1.0)

## System Overview
This project uses the Google ADK (Agent Development Kit) to orchestrate a research and shopping ecosystem. The control plane is Slack (Mobile).

## Agent Definitions
1. **Dispatcher Agent:** - Role: Gateway for Slack Slash Commands.
   - Task: Routes user requests to the appropriate specialized agent.
   - Hosting: Google Cloud Run (FastAPI).

2. **Researcher Agent:**
   - Role: Product discovery and reputation analysis.
   - Tooling: Apify (Web Scraper).
   - LLM: Gemini 1.5 Flash (Primary) / Gemini 1.5 Pro (Deep Analysis).

3. **Shopper Agent:**
   - Role: Price monitoring and deal detection.
   - Task: Maintains state of target prices and polls vendor sites.

## Coding Standards for Jules & Antigravity
- All agents must inherit from the `adk.BaseAgent` class.
- Use environment variables for all API keys (Slack, Apify, Google Cloud).
- Every tool call must include error handling for "Site Structure Changes" (Scraping failures).
- Maintain a 90% test coverage for scraping parsers.