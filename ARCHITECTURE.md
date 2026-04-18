# Architecture Diagram

## Agent & Cloud Resource Overview

```mermaid
flowchart TD
    %% User entry points
    User(["📱 User (Slack Mobile/Desktop)"])

    %% Slack platform
    subgraph Slack["Slack (Control Plane)"]
        direction TB
        CMD_R["/research"]
        CMD_VR["/visual-research"]
        CMD_AS["/amazon-shopper"]
        BTN["🛑 Stop Tracking Button\n(Block Kit)"]
    end

    %% GitHub Actions CI/CD
    subgraph CICD["GitHub Actions (CI/CD)"]
        direction TB
        GHA["Deploy workflow\n(push to main)"]
        WIF["Workload Identity\nFederation (keyless)"]
        GHA --> WIF
    end

    %% GCP Project
    subgraph GCP["GCP Project: geminislackmulltiagentshop (us-central1)"]

        subgraph CloudRun["Cloud Run Services"]
            DISP["Dispatcher\nFastAPI gateway\n(port 8080)"]
            RES["Researcher Agent\nADK api_server\ngemini-2.5-flash\n(port 8080)"]
            SHOP["Shopper Agent\nADK api_server\ngemini-2.5-flash\n(port 8080)"]
            VR["Visual Researcher Agent\nADK api_server\ngemini-2.5-flash\n(port 8080)"]
            JUDGE["Judge Agent\nADK api_server\ngemini-2.5-flash\n(port 8080)"]
        end

        subgraph Storage["Storage"]
            GCS["GCS Bucket\ngeminislackmulltiagentshop\n-shopper-state\n(shopper_state.json)"]
        end

        subgraph Build["Build & Registry"]
            CB["Cloud Build"]
            AR["Artifact Registry\ncloud-run-source-deploy"]
            CB --> AR
        end

        SCHED["Cloud Scheduler\ndaily-amazon-shopper\n0 9 * * *"]
        VERTEX["Vertex AI\nGemini 2.5 Flash\n+ Search Grounding\n(service account auth)"]
    end

    %% External APIs
    subgraph External["External APIs"]
        APIFY["Apify\napify/amazon-product-scraper\nepctex/amazon-scraper\n(pay-per-use fallback)"]
    end

    %% Flow: user → Slack → Dispatcher
    User -->|research / shopping requests| Slack
    CMD_R -->|POST /slack/events| DISP
    CMD_VR -->|POST /slack/events| DISP
    CMD_AS -->|POST /slack/events| DISP
    BTN -->|POST /slack/events| DISP

    %% Dispatcher → Agents
    DISP -->|"POST /run\n(newMessage)"| RES
    DISP -->|"POST /run\n(newMessage)"| SHOP
    DISP -->|"POST /run\n(newMessage)"| VR
    DISP -->|"POST /run\n(review pass)"| JUDGE
    DISP -.->|"research-assisted\namazon URL lookup"| RES

    %% Agents → External
    RES -->|search queries| APIFY
    VR -->|search + screenshot capture| APIFY
    SHOP -->|"Tier 1: Search Grounding"| VERTEX
    SHOP -->|"Tier 2-3: Apify fallback"| APIFY

    %% Agents → Vertex AI
    RES <-->|LLM inference| VERTEX
    SHOP <-->|LLM inference| VERTEX
    VR <-->|LLM inference| VERTEX
    JUDGE <-->|LLM inference| VERTEX

    %% Shopper → GCS
    SHOP -->|read/write state| GCS

    %% Scheduler → Dispatcher
    SCHED -->|"POST /trigger/daily-shopper"| DISP

    %% CI/CD → GCP
    CICD -->|"gcloud builds submit\ngcloud run deploy"| CB
    WIF -->|deploy| CloudRun

    %% Results back to Slack
    DISP -->|"response_url\nchat.postMessage"| User
    JUDGE -.->|"backend-only review"| DISP

    %% Styling
    classDef cloudrun fill:#4285F4,color:#fff,stroke:none
    classDef external fill:#FF6D00,color:#fff,stroke:none
    classDef storage fill:#0F9D58,color:#fff,stroke:none
    classDef slack fill:#4A154B,color:#fff,stroke:none
    classDef cicd fill:#24292e,color:#fff,stroke:none

    class DISP,RES,SHOP,VR,JUDGE cloudrun
    class APIFY external
    class GCS,AR storage
    class CMD_R,CMD_VR,CMD_AS,BTN slack
    class GHA,WIF cicd
```

## Slash Command → Agent Routing

| Slack Command | Dispatcher Handler | Agent Called | Tool Used |
|---|---|---|---|
| `/research [product]` | `process_research()` | Researcher | `apify/google-search-scraper` |
| `/visual-research [product]` | `process_visual_research()` | Visual Researcher | `apify/google-search-scraper` (×2: broad + Amazon) |
| `/amazon-shopper [url]` or `/amazon-shopping [url]` | `process_shopper_tracking()` path 1 | Shopper | Grounding-first price extraction with Apify fallback + GCS |
| `/amazon-shopper [name]` or `/amazon-shopping [name]` | `process_shopper_tracking()` path 2 | Researcher → Shopper | Researcher finds Amazon URL, Shopper tracks with Grounding-first waterfall |
| Stop Tracking button | block_actions handler | Shopper | GCS state deletion |
| Cloud Scheduler (9 AM) | `POST /trigger/daily-shopper` | Shopper | Price check all tracked products → `chat.postMessage` |
| Optional backend response review | `ENABLE_JUDGE_REVIEW=true` | Judge | Polishes high-value responses before Slack delivery |
```
