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
   - Logic: `src/researcher.py`
   - Entry Point: `researcher/agent.py`
   - LLM: Gemini 1.5 Flash (Primary) / Gemini 1.5 Pro (Deep Analysis).

3. **Visual Researcher Agent:**
   - Role: Product discovery and visual reputation analysis via screenshots.
   - Tooling: Gemini Search Grounding (Site discovery), Playwright (Web Screenshots).
   - Logic: `src/visual_researcher.py`
   - LLM: Gemini 2.5 Flash (Multi-modal visual analysis).

4. **Shopper Agent:**
   - Role: Price monitoring and deal detection.
   - Task: Maintains state of target prices and polls vendor sites.
   - Logic: `src/shopper.py`
   - Entry Point: `shopper/agent.py`

## Coding Standards for Jules & Antigravity
- All agents must inherit from the `adk.BaseAgent` class.
- Use environment variables for all API keys (Slack, Apify, Google Cloud).
- Every tool call must include error handling for "Site Structure Changes" (Scraping failures).
- Maintain a 90% test coverage for scraping parsers.

## CI/CD & Monitoring Standards
- **GitHub Actions:** All deployments must be managed via `.github/workflows/deploy.yml`. 
- **Atomic Deploys:** Jules should ensure that changes to `src/researcher.py` only trigger the Researcher service update.
- **Health Monitoring:** - Every agent must implement a `/health` endpoint.
  - Deployment workflows must include a "Smoke Test" step that pings the new Cloud Run URL before finalizing the traffic shift.
- **Observability:** - All ADK agents must be deployed with the `--trace_to_cloud` and `--log-level=info` flags.
  - If a log entry contains the string "SCRAPE_FAILURE," the Dispatcher should alert the User via the Slack `#alerts` channel.