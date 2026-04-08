```mermaid
graph TD
    User((Slack User)) -- "/research or /visual-research" --> Dispatcher[Cloud Run: Dispatcher]
    
    subgraph "Research Tier (Discovery)"
        Dispatcher -- "1. Research Query" --> Researcher[ADK: Researcher]
        Dispatcher -- "1. Visual Query" --> VResearcher[ADK: Visual Researcher]
        Researcher -- "Save Results" --> GCS[(GCS: Research Log)]
        VResearcher -- "Save Results" --> GCS
    end

    subgraph "Shopper Tier (Price Alerting)"
        Dispatcher -- "2. Initialize Tracking\n(with research context)" --> Shopper[ADK: Shopper]
        Shopper -- "Read Context" --> GCS
        Shopper -- "Check Price" --> Amazon((Amazon))
        Shopper -- "Persist State" --> GCS
    end

    subgraph "Audit Tier (Review)"
        Dispatcher -- "3. Review Tracking" --> Judge[ADK: Judge]
        Judge -- "Evaluate Findings" --> GCS
    end
    
    subgraph "Automated Monitoring"
        Scheduler([Cloud Scheduler]) -- "Daily Trigger @ 9AM" --> Dispatcher
        Dispatcher -- "check_prices()" --> Shopper
    end
    
    Shopper -- "Price Alert" --> Dispatcher
    Judge -- "Quality Report" --> Dispatcher
    Dispatcher -- "Slack Notification" --> User
```
