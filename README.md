# Multi-Agent Research & Shopping Ecosystem

This repository contains an autonomous multi-agent system designed for product discovery, price monitoring, and deal detection, integrated with Slack as the primary interaction interface.

## System Architecture

The project consists of three specialized agents:

1.  **Dispatcher Agent**: A FastAPI gateway built with [Google Cloud Run](https://cloud.google.com/run). It receives webhooks from Slack, verifies requests, and orchestrates tasks for the researcher and shopper agents.
2.  **Researcher Agent**: Built using the **Google ADK (Agent Development Kit)**. It utilizes Apify for web scraping and Gemini 1.5 Flash for deep product analysis and reputation tracking.
3.  **Shopper Agent**: (In progress) Monitors prices across vendors and alerts users to deals.

## Model Strategy

We use a tiered model approach to balance performance and cost:

*   **Researcher Agent (`gemini-1.5-flash-001`)**: Optimized for high-throughput summarizing of broad web search results. Highly cost-efficient for initial product discovery.
*   **Shopper Agent (`gemini-1.5-pro-001`)**: Leverages superior reasoning and extraction capabilities to ensure high reliability in price monitoring and GCS state management.
*   **Visual Researcher (`gemini-1.5-pro-001`)**: Provides stable multi-modal support for product identification and visual reputation analysis.

This hybrid approach ensures that the "Deep Research" steps remain affordable while the "Action" steps (Shopping/Alerts) are as reliable as possible.

## Deployment & Infrastructure

The system is deployed on Google Cloud Platform (GCP) using an automated pipeline configured via GitHub Actions.

### CI/CD Pipeline
- **Workflow**: Defined in `.github/workflows/deploy.yml`.
- **Trigger**: Automatic deployment occurs upon merging code into the `main` branch.
- **Security**: The deployment uses **Workload Identity Federation (WIF)** for secure, keyless authentication between GitHub Actions and GCP.
- **Flags**: All `gcloud run deploy` commands use `--clear-base-image` to ensure clean builds from custom Dockerfiles.

## Troubleshooting & Fail-safes

### ULTIMATE MOCK_MODE
To resolve 404/500 errors caused by temporary Vertex AI model access issues in the GCP project, we have implemented an **Ultimate Mock** strategy:
- **Environment Variable**: `MOCK_MODE=true`
- **Behavior**: When enabled, agents bypass the Google ADK base constructor and LLM initialization entirely. They return a static success message to the Dispatcher to verify connectivity and Slack-to-Cloud-Run reachability.
- **Switching Back**: Set `MOCK_MODE=false` in `.github/workflows/deploy.yml` or the Cloud Run console once Vertex AI access is confirmed for the project.

### Security & Authentication Setup
We have migrated from static Service Account keys to Workload Identity Federation (WIF) to avoid the maintenance of long-lived secrets and to support secure deployments from forked repositories.

#### WIF Configuration Details:
- **Project ID**: `geminislackmulltiagentshop`
- **Workload Identity Pool**: `github-pool`
- **Identity Provider**: `github-provider`
- **Service Account**: `github-actions-deployer@geminislackmulltiagentshop.iam.gserviceaccount.com`

#### Granting Access (IAM Roles):
The deployment Service Account is configured with the following roles for least privilege:
- `roles/run.admin` (Cloud Run Management)
- `roles/iam.serviceAccountUser` (Identity Impersonation)
- `roles/cloudbuild.builds.editor` (Image Compilation)
- `roles/artifactregistry.admin` (Image Storage)
- `roles/storage.admin` (Deployment Assets)

## Setup & Configuration

### Prerequisites
1.  Python 3.10+
2.  Google Cloud SDK (`gcloud`)
3.  Slack App credentials (App ID, Client ID/Secret, Signing Secret)

### Environment Variables
Create a local `.env` file based on the following template (do not commit this file):
```bash
slack_app_id=YOUR_SLACK_APP_ID
slack_client_id=YOUR_SLACK_CLIENT_ID
slack_client_secret=YOUR_SLACK_CLIENT_SECRET
slack_signing_secret=YOUR_SLACK_SIGNING_SECRET
Google_Project_ID=geminislackmulltiagentshop
```

### Local Development
1.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
2.  Run the Dispatcher locally (requires a tool like `ngrok` for Slack webhook visibility):
    ```bash
    python src/dispatcher.py
    ```

## Project Documentation
- **[PRD](prd.md)**: Product Requirements Document.
- **[Agents Guide](AGENTS.md)**: Detailed agent specifications and orchestration blueprint.
