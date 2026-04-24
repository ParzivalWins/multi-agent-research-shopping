Since you've got the repo and GCP project (**geminislackmulltiagentshop**) ready to go, we are officially in the "wiring" phase. 

Below is your consolidated **PRD v2.0**, the updated **Strategic Checklist**, and the **Slack Manifest YAML** designed for the 2026 "Agentic OS" features.

---

## **Product Requirements Document (PRD) v2.0**
**Project:** Gemini Slack Multi-Agent Shop  
**Infrastructure:** GCP (Cloud Run) + Google ADK  
**Control Plane:** Slack (Free Tier)  
**Development:** Antigravity IDE + Google Jules (DevOps Agent)

### **1. Vision**
A low-cost ($20/mo target), mobile-orchestrated agent swarm that handles product research and price monitoring via Slack.

### **2. Updated Architecture (The "Optic" Model)**
The architecture now includes **Jules** for continuous code improvement and **GitHub Actions** for automated deployment and Slack-based status monitoring.

### **3. Key Components**
* **Dispatcher (Cloud Run):** The "Front Door." Receives Slack events and routes them.
* **Researcher (Cloud Run + ADK):** The "Hunter." Uses Apify to scrape and Gemini 1.5 Flash to summarize.
* **Shopper (Cloud Run + ADK):** The "Watcher." Polls for price drops and alerts Slack.
* **Slack App Home:** Your mobile dashboard for viewing agent status and active research tasks.

---

## **The Master Implementation Checklist**

### **Phase 1: Slack Control Plane Setup**
* [ ] **Create App:** Go to [api.slack.com/apps](https://api.slack.com/apps) and select "From a manifest."
* [ ] **Paste Manifest:** Use the YAML provided below.
* [ ] **Install App:** Install to your workspace to generate the `xoxb-` Bot Token.
* [ ] **Secrets:** Save your **Signing Secret** and **Bot Token** to your GitHub Secrets and GCP Secret Manager.

### **Phase 2: Repository & Jules Initialization**
* [ ] **Filesystem:** Create `/src`, `/tools`, and `.github/workflows`.
* [ ] **AGENTS.md:** Ensure your blueprint includes the **Optic 👁️** resource management rules.
* [ ] **Jules Activation:** Invite Jules to the repo and run: *"@jules, initialize the project structure based on AGENTS.md."*

### **Phase 3: The Researcher MVP (Antigravity)**
* [ ] **FastAPI Wrapper:** Write the `dispatcher.py` to handle Slack's challenge/response and Slash commands.
* [ ] **ADK Agent:** Define the canonical research service in `researcher_agent/agent.py`.
* [ ] **Tooling:** Implement search and shopping helpers in shared `tools/` modules, with Grounding first and Apify as selective fallback.
* [x] **Context Caching:** Add `ContextCacheConfig` to the Researcher to minimize Flash token costs.

### **Phase 4: CI/CD & Operations**
* [ ] **GitHub Action:** Configure `deploy.yml` to deploy to Cloud Run on every push to `main`.
* [ ] **Slack Notifications:** Add a step in the Action to notify Slack: *"✅ Deployment Successful: Researcher v1.0 is live."*
* [ ] **GCP Logs:** Verify traces are appearing in Google Cloud Logging with the `--trace_to_cloud` flag.

---
