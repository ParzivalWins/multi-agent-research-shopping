# Multi-Agent Orchestration Blueprint (v1.0)

## System Overview
This project uses the Google ADK (Agent Development Kit) to orchestrate a research and shopping ecosystem. The control plane is Slack (Mobile).

## Agent Definitions
1. **Dispatcher Agent:** - Role: Gateway for Slack Slash Commands.
   - Task: Routes user requests to the appropriate specialized agent.
   - Hosting: Google Cloud Run (FastAPI).

2. **Researcher Agent:**
   - Role: Product discovery and reputation analysis.
   - Tooling: Google Search Grounding (primary), Apify (fallback search enrichment).
   - Entry Point: `researcher_agent/agent.py`
   - LLM: Gemini 2.5 Flash.

3. **Visual Researcher Agent:**
   - Role: Product discovery and visual reputation analysis via screenshots.
   - Tooling: Google Search Grounding (site discovery), Apify screenshot capture.
   - Entry Point: `visual_researcher_agent/agent.py`
   - LLM: Gemini 2.5 Flash (Multi-modal visual analysis).

4. **Shopper Agent:**
   - Role: Price monitoring and deal detection.
   - Task: Maintains state of target prices and polls vendor sites.
   - Tooling: Google Search Grounding (primary), Apify fallback, GCS state storage.
   - Entry Point: `shopper_agent/agent.py`

5. **Judge Agent:**
   - Role: Backend quality control for research and shopping responses before Slack delivery.
   - Task: Improves clarity and flags weak outputs when enabled by the dispatcher.
   - Entry Point: `judge_agent/agent.py`

## Coding Standards for Jules & Antigravity
- Canonical runtime agents live only in the `*_agent/` packages and are exposed through Google ADK `Agent` + `App` objects.
- Use environment variables for all API keys (Slack, Apify, Google Cloud).
- Every tool call must include error handling for "Site Structure Changes" (Scraping failures).
- Maintain a 90% test coverage for scraping parsers.

## CI/CD & Monitoring Standards
- **GitHub Actions:** All deployments must be managed via `.github/workflows/deploy.yml`. 
- **Atomic Deploys:** Changes should only redeploy the Cloud Run services whose deployment surfaces changed.
- **Health Monitoring:** - Customer-facing health belongs in the dispatcher; backend agent liveness should be verified via smoke tests against ADK app endpoints.
  - Deployment workflows must include a "Smoke Test" step that pings the new Cloud Run URL before finalizing the traffic shift.
- **Observability:** - All ADK agents must be deployed with the `--trace_to_cloud` and `--log-level=info` flags.
  - If a log entry contains the string "SCRAPE_FAILURE," the Dispatcher should alert the operator via a Slack backend alerts channel.
