from __future__ import annotations
import logging
from typing import Dict, AsyncGenerator, Any, Optional
from google.adk.models.google_llm import Gemini
from google.adk.events.event import Event

logger = logging.getLogger(__name__)

class LabeledGemini(Gemini):
    """
    A Gemini model wrapper that injects custom labels into the request
    and logs token usage for cost tracking and attribution.
    A wrapper around ADK's Gemini model class to inject custom labels and track token usage.
    """
    custom_labels: Dict[str, str] = {}

    def __init__(self, model: str, labels: Dict[str, str] = None, **kwargs):
        # Initialize the base Gemini model
        # The ADK Gemini model uses 'model' field for the name
        super().__init__(model=model, **kwargs)
        self.custom_labels = labels or {}
        logger.info(f"Initialized LabeledGemini with labels: {self.custom_labels}")

    async def generate_content_async(
        self,
        prompt: str,
        *,
        images: list[str] | None = None,
        history: list[dict] | None = None,
        tools: list[Any] | None = None,
        **kwargs,
    ) -> AsyncGenerator[Event, None]:
        """
        Wraps the base generate_content_async method to inject labels and track tokens.
        """
        # Inject custom labels
        all_labels = {**self.custom_labels}
        kwargs["labels"] = {**kwargs.get("labels", {}), **all_labels}

        logger.info(f"LabeledGemini: Starting request with labels {kwargs['labels']}")

        async for event in super().generate_content_async(
            prompt, images=images, history=history, tools=tools, **kwargs
        ):
            # Intercept usage metadata to log tokens
            if hasattr(event, "usage_metadata") and event.usage_metadata:
                self._log_usage_metadata(event.usage_metadata)
            elif isinstance(event, dict) and "usage_metadata" in event:
                self._log_usage_metadata(event["usage_metadata"])
            
            yield event

    def generate(self, prompt: str, **kwargs) -> Event:
        """
        Sync version of generation.
        """
        if "labels" not in kwargs:
            kwargs["labels"] = {}
        kwargs["labels"].update(self.custom_labels)
        
        event = super().generate(prompt, **kwargs)
        if hasattr(event, "usage_metadata") and event.usage_metadata:
            self._log_usage_metadata(event.usage_metadata)
        
        return event

    def _log_usage_metadata(self, metadata: Any):
        """
        Extracts token usage and logs it in a structured format.
        """
        try:
            # metadata can be a dict or a Gapic object
            if hasattr(metadata, "to_dict"):
                data = metadata.to_dict()
            else:
                data = metadata if isinstance(metadata, dict) else {}

            prompt_tokens = data.get("prompt_token_count", 0)
            completion_tokens = data.get("candidates_token_count", 0)
            total_tokens = data.get("total_token_count", 0)

            # Log for export to BigQuery/Logging
            logger.info(
                f"COST_TRACKING: agent_labels={self.custom_labels}, "
                f"model={self.model}, prompt_tokens={prompt_tokens}, "
                f"completion_tokens={completion_tokens}, total_tokens={total_tokens}"
            )
        except Exception as e:
            logger.error(f"Failed to log token usage: {e}")

# Helper function to wrap an existing agent definition
def apply_cost_tracking(agent_instance: Any, labels: Dict[str, str]):
    """
    Utility to patch an existing ADK Agent instance with cost tracking.
    Note: Some ADK versions might require model replacement before first run.
    """
    if hasattr(agent_instance, "model") and isinstance(agent_instance.model, str):
        # The agent has a model name string, we replace it with our LabeledGemini instance
        model_name = agent_instance.model
        agent_instance.model = LabeledGemini(model_name=model_name, labels=labels)
    elif hasattr(agent_instance, "model"):
        # If the model is already an object, we might need a different approach 
        # but for now we assume string model names in ADK configuration.
        pass
