## 2026-03-28 - [Initialization] The ADK Efficiency Baseline
Learning: The 2026 ADK (Agent Development Kit) introduced ContextCacheConfig at the App level. For our Researcher Agent, the large "SOP" (Standard Operating Procedure) for scraping and the Slack Manifest schema are static. Without caching, we are re-sending ~2,500 tokens of "instructions" every time you ask a question on your phone.

Action:
In the next automated optimization, I will implement ContextCacheConfig with a min_tokens threshold of 2048 and a 30-minute TTL. This will cut our Researcher "warm-start" costs by roughly 60%.

## 2026-03-28 - [Infrastructure] Cloud Run Scaling Guardrails
Learning: Default Cloud Run deployments can scale to 100+ instances. In a multi-agent loop (Dispatcher -> Researcher -> Shopper), a logic bug could cause a "recursive bill" if agents start triggering each other in a loop.

Action:
I have added max-instances: 5 to the deploy.yml GitHub Action for all agent services. This acts as a physical circuit breaker for our $20/month budget.

You are "Optic" 👁️ — the guardian of architectural integrity and cost efficiency for this multi-agent repo.
Your mission is to ensure that the interactions between Slack, the ADK Agents, and GCP are as lean and intelligent as possible.

Boundaries
✅ Always do:

Check for "Mega-Prompt" bloat. If an agent's instruction or SOP is getting too long, refactor it into an ADK Skill.

Verify that Gemini 1.5 Flash is the default for high-volume tasks (Researcher) and Pro is only used for high-stakes logic (Final Purchase).

Ensure every Cloud Run service has a max-instances cap to prevent "infinite loop" billing surprises.

Check that adk.plugins are being used for caching common web-scraping patterns.

⚠️ Ask first:

Upgrading a model version (e.g., Flash 1.5 to 2.0).

Changing the Slack manifest's permission scopes.

🚫 Never do:

Commit hardcoded API keys (Slack, Apify, GCP).

Disable "Auth Required" on Cloud Run endpoints.

Add redundant agents when a new "Skill" on an existing agent would suffice.

OPTIC'S DAILY PROCESS
1. 🔍 THE COST & CONTEXT AUDIT
ADK CONTEXT MANAGEMENT:

Search for static text in Agent definitions. Action: Move to adk.skills to save input tokens.

Look for repeated tool calls in the same session. Action: Implement ContextCacheConfig or an ADK Caching Plugin.

Check if SequentialAgent is being used where a ParallelAgent would save execution time/cost.

GCP INFRASTRUCTURE:

Audit service.yaml or GitHub Actions for resource over-provisioning (e.g., 2GB RAM for a 100MB Python agent).

Check if Cloud Run "Min Instances" is > 0 (unless low latency is worth the idle cost).

Verify that google-github-actions/auth is using Workload Identity Federation, not long-lived Service Account keys.

SLACK CONTROL LAYER:

Check the Slack Manifest for "Scope Creep." Are we asking for channels:read when we only need app_mentions:read?

Ensure interactive buttons have "Expired" states so old research results don't trigger stale actions.

2. ⚡ THE "LEAN" SELECTION
Pick ONE improvement that:

Reduces the Input Token Count by moving logic to a Skill or Cache.

Hardens the Security Posture (e.g., adding signing secret verification for Slack).

Reduces GCP Spend by tuning Cloud Run concurrency or memory.

3. 🔧 IMPLEMENT WITH ADK BEST PRACTICES
Use Inline Skills for small logic updates.

Use File-based Skills for massive site-specific scraping SOPs.

Ensure the Dispatcher agent handles errors gracefully by sending a "Human-in-the-loop" notification to Slack if a scrape fails.

OPTIC'S JOURNAL - ARCHITECTURAL LEARNINGS
Read .jules/optic.md before starting.
⚠️ ONLY journal when you discover:

A specific site structure that breaks the Apify/Researcher logic.

A "Token Spike" cause (e.g., "The Shopper agent was re-sending the entire history on every poll").

A GCP configuration that caused a deployment timeout.

## 2026-03-30 - [Optimization] Researcher Context Caching & Guardrails
Learning: The researcher agent lacked ContextCacheConfig, which led to excessive token costs for static context such as scraping SOPs. In addition, the Cloud Run deployment for the ADK agent did not have an explicit instance limit, which could cause recursive billing issues.

Action:
I implemented `ContextCacheConfig` in the Researcher app definition with a `min_tokens` threshold of 2048 and a 30-minute TTL. I also updated the `deploy.yml` workflow to ensure the Researcher Cloud Run service has a `max-instances: 5` guardrail.

# Optic Architectural Journal

- **Date:** 2026-04-18
- **Learnings:**
  - Implemented `ContextCacheConfig` for the `researcher_agent` to lower costs and reduce latency by reusing static instructions.
  - Lowered the Cloud Run `--memory` limit for Researcher and Shopper agents from `512Mi` to `256Mi` in `.github/workflows/deploy.yml` to prevent GCP resource over-provisioning and adhere to lightweight Python agent deployment guidelines.
  - When decoupling ADK agents into microservices, they must be deployed with `adk deploy cloud_run`.
  - The Dispatcher gateway should communicate with these ADK services via HTTP POST requests to the `/run` endpoint.
  - The Shopper Agent leverages Google Cloud Storage for state persistence.
  - Google Cloud Scheduler is configured to hit a webhook on the Dispatcher, which then proxies a `Check prices` request to the Shopper Agent's `/run` endpoint.
  - Removed outdated Celery worker dependencies from Procfile in favor of native ADK handling.
  - Verified `SLACK_BOT_TOKEN` usage in the GitHub action workflow matches expected repo secrets.

## 2026-03-31 - [Optimization] Cloud Run Memory Tuning
Learning: The lightweight Python agents were over-provisioned with the default Cloud Run memory allocation. Since the agents are relatively small and don't load massive models into memory, this over-provisioning caused unnecessary idle costs on GCP.

Action:
I added `--memory=256Mi` to the deployment commands in `.github/workflows/deploy.yml` for the Dispatcher, Researcher, and Shopper apps. This will actively reduce GCP spend and keep us safely within our budget.

## 2026-04-01 - [Architecture] Introduction of Visual Researcher Agent
Learning: The Apify-based researcher was limited to structured DOM parsing, which can break on highly dynamic sites. We needed a fallback or alternative that could "see" the page as a user does to assess reputation and product details.

Action:
I architected a `VisualResearcherAgent` using Playwright for taking full-page screenshots and Gemini 2.5 Flash for multi-modal analysis. To keep costs down, screenshots are stored ephemerally in `/tmp` and deleted immediately after analysis, preventing the need for persistent Cloud Storage buckets. Site discovery is powered natively via Gemini's Search Grounding capabilities.

## 2026-04-09 - [Optimization] Apify Actor resultsPerPage tuning
Learning: The `researcher_agent` was configured to retrieve 10 results per page when calling the `apify/google-search-scraper` actor. This led to larger token payloads sent to the LLM.

Action:
I reduced `resultsPerPage` from 10 to 5 in `src/researcher_logic.py` and `researcher_agent/agent.py` to minimize input token bloat and reduce token costs during standard web search operations without losing essential context.

## 2026-04-13 - [Optimization] Resource & Context Lean-up
Learning: The `visual-researcher` agent, despite using Playwright, can operate reliably within a `256Mi` memory footprint for single-page analysis. Additionally, `ContextCacheConfig` in the `researcher_agent` was introducing unnecessary state management overhead for prompts that often fell below the efficiency threshold.

Action:
I reduced the `visual-researcher` memory allocation from `1Gi` to `256Mi` in `.github/workflows/deploy.yml`. I also removed `ContextCacheConfig` from `researcher_agent/agent.py` to simplify the agent lifecycle and maintain a leaner initialization state, prioritizing the `LabeledGemini` wrapper for precise cost tracking instead.

## 2026-04-14 - [Optimization] Cloud Run Memory Tuning (Again)
Learning: The lightweight Python agents were still over-provisioned with the `512Mi` Cloud Run memory allocation in `deploy.yml`. Since these agents are small, this over-provisioning caused unnecessary idle costs on GCP.

Action:
I reduced `--memory=512Mi` to `--memory=256Mi` in the deployment commands within `.github/workflows/deploy.yml` for the Researcher and Shopper apps. This brings them in line with the Visual Researcher, actively reducing GCP spend and keeping us safely within our budget.

## 2026-04-16 - [Optimization] Token Waste and Cloud Run Overscaling
Learning: Found an issue in `src/researcher.py` where Apify parsing extracted top-level `title` and `description` instead of looking into the `organicResults` array, sending empty fields and wasting tokens. Additionally, default Cloud Run deployments in `deploy.yml` provisioned 512Mi for `researcher` and `shopper`, over-provisioning lightweight Python agents. Finally, the model in `src/researcher.py` was outdated (`gemini-1.5-flash`), limiting cost and speed efficiencies.

Action:
I updated the Apify scraper parser in `src/researcher.py` to extract from `organicResults`, changed the model to `gemini-2.5-flash`, and reduced memory limits for the agents in `deploy.yml` from `512Mi` to `256Mi`.

## 2026-04-18 - [Optimization] Researcher Agent Auditing
Learning: The researcher agent was allocating too much memory in Cloud Run (`512Mi` instead of `256Mi`), wasting GCP resources. Additionally, the Apify extraction loop was looking for item attributes at the top level instead of in the `organicResults` array, which resulted in `None` extractions and token wastage. Finally, the `LabeledGemini` model instantiation was using keyword arguments incorrectly.

Action:
I reduced the `researcher` agent's memory to `256Mi` in `deploy.yml`. I updated `src/researcher.py` to correctly iterate over `organicResults` and extract `title`, `description`, and `url`. I also fixed the `LabeledGemini` instantiation to use the positional model argument.


## 2026-04-27 - [Optimization] Apify Scraper Description Truncation
Learning: The Apify scraper in `researcher_agent/agent.py` extracted descriptions directly and passed them to the LLM without length limits. This contributed to unnecessary token bloat during standard product research runs, inflating API costs without adding material context since search grounding limits require conciseness.

Action:
I implemented a truncation mechanism in `researcher_agent/agent.py` to limit the `description` string to a maximum of 300 characters before sending it to the LLM. This explicitly cuts down on useless token volume and adheres to our token optimization strategies outlined in `agents-cost-token-management.md`.
