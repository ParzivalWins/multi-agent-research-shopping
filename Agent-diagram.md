```mermaid
graph TD
    User((Slack User)) -- "/research or /visual-research" --> Dispatcher[Cloud Run: Dispatcher]
    
    subgraph "Research Tier (Discovery & Optimization)"
        Dispatcher -- "Prompt for product" --> Researcher[ADK: Researcher]
        Dispatcher -- "URL for visual check" --> VResearcher[ADK: Visual Researcher]
        Researcher -- "Finds Lowest Price / URL" --> Web((Web))
        VResearcher -- "Screenshots / Price Discovery" --> Web
    end

    Researcher -- "Optimized URL" --> Dispatcher
    VResearcher -- "Verified URL" --> Dispatcher

    subgraph "Shopper Tier (Price Alerting)"
        Dispatcher -- "2. Initialize Tracking" --> Shopper[ADK: Shopper]
        User -- "/amazon-shopper [URL]" --> Dispatcher
        Shopper -- "Check Price" --> Amazon((Amazon))
        Shopper -- "Persist State" --> GCS[(Google Cloud Storage)]
    end
    
    subgraph "Automated Monitoring"
        Scheduler([Cloud Scheduler]) -- "Daily Trigger @ 9AM" --> Dispatcher
        Dispatcher -- "check_prices()" --> Shopper
    end
    
    Shopper -- "Price Alert if changed" --> Dispatcher
    Dispatcher -- "Slack Notification" --> User
```
