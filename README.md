# Multi-Agent Research & Shopping Ecosystem

This repository contains a Google ADK-based multi-agent system for product discovery, price monitoring, and deal detection, with Slack as the control plane and Google Cloud Run as the runtime.

## System Architecture

The project consists of four specialized services:

1.  **Dispatcher**: A FastAPI gateway on [Google Cloud Run](https://cloud.google.com/run). It is the Slack-facing surface, verifies Slack requests, handles Cloud Scheduler triggers, and orchestrates remote ADK agent calls.
2.  **Researcher Agent**: A Google ADK service optimized for product research, retailer discovery, and reputation analysis.
3.  **Shopper Agent**: A Google ADK service for Amazon price tracking, deal detection, and Slack alerts.
4.  **Judge Agent**: A Google ADK backend service for response review and quality control before results are sent back to Slack.

## Model Strategy

We use a tiered model approach to balance performance and cost:

*   **Researcher Agent (`gemini-2.5-flash`)**: Grounding-first product discovery and synthesis.
*   **Shopper Agent (`gemini-2.5-flash`)**: Tool-oriented price tracking with GCS-backed state.
*   **Judge Agent (`gemini-2.5-flash`)**: Optional backend quality pass for Slack-bound responses.
*   **Visual Researcher (`gemini-2.5-flash`)**: Screenshot-assisted research used selectively for higher-cost visual inspection workflows.

This strategy keeps core `/research` and `/amazon-shopping` flows low-cost by preferring Google Search Grounding first and only using Apify where it materially improves price extraction or screenshot capture.

## Deployment & Infrastructure

The system is deployed on Google Cloud Platform (GCP) using an automated pipeline configured via GitHub Actions.

### CI/CD Pipeline
- **Workflow**: Defined in `.github/workflows/deploy.yml`.
- **Trigger**: Automatic deployment occurs upon merging code into the `main` branch.
- **Security**: The deployment uses **Workload Identity Federation (WIF)** for secure, keyless authentication between GitHub Actions and GCP.
- **Selectivity**: Deployments are path-aware so unchanged services do not redeploy unnecessarily.
- **Smoke Tests**: Each service deploy includes a post-deploy reachability check before the workflow proceeds.
- **Flags**: ADK services are launched with Cloud tracing enabled.

## Troubleshooting & Fail-safes

### Scheduler + Alerts
- **Cloud Scheduler**: Triggers the dispatcher daily to run `check_prices()` across tracked products.
- **Slack Alerts**: The dispatcher posts daily summaries and item-level price change notifications back into Slack channels.
- **SCRAPE_FAILURE Escalation**: Failures can be routed to a configured backend Slack alert channel for operator visibility.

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
