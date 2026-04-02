# Optic Architectural Journal

- **Date:** $(date +%Y-%m-%d)
- **Learnings:**
  - When decoupling ADK agents into microservices, they must be deployed with `adk deploy cloud_run`.
  - The Dispatcher gateway should communicate with these ADK services via HTTP POST requests to the `/run` endpoint.
  - The Shopper Agent leverages Google Cloud Storage for state persistence.
  - Google Cloud Scheduler is configured to hit a webhook on the Dispatcher, which then proxies a `Check prices` request to the Shopper Agent's `/run` endpoint.
  - Removed outdated Celery worker dependencies from Procfile in favor of native ADK handling.
  - Verified `SLACK_BOT_TOKEN` usage in the GitHub action workflow matches expected repo secrets.
