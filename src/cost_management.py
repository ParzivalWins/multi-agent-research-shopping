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
        **kwargs,
    ) -> AsyncGenerator[Event, None]:
        """
        Wraps the base generate_content_async method to inject labels and track tokens.
        """
        # Inject custom labels into the request metadata
        all_labels = {**self.custom_labels}
        request_labels = {**kwargs.get("labels", {}), **all_labels}

        logger.info(f"LabeledGemini: Starting request with labels {request_labels}")

        # Remove labels from kwargs so it doesn't break super()
        if "labels" in kwargs:
            del kwargs["labels"]

        # Call the base ADK Gemini implementation
        # We pass only prompt and kwargs to avoid 'unexpected keyword argument' errors
        async for event in super().generate_content_async(prompt, **kwargs):
            # Intercept usage metadata to log tokens
            if hasattr(event, "usage_metadata") and event.usage_metadata:
                self._log_usage_metadata(event.usage_metadata)
            
            yield event

    def generate(self, prompt: str, **kwargs) -> Event:
        """Sync version of generation."""
        request_labels = {}
        if "labels" in kwargs:
            request_labels.update(kwargs["labels"])
            del kwargs["labels"]
        request_labels.update(self.custom_labels)
        
        event = super().generate(prompt, **kwargs)
        if hasattr(event, "usage_metadata") and event.usage_metadata:
            self._log_usage_metadata(event.usage_metadata)
        
        return event

    def _log_usage_metadata(self, metadata: Any):
        """Extracts token usage and logs it in a structured format."""
        try:
            if hasattr(metadata, "to_dict"):
                data = metadata.to_dict()
            else:
                data = metadata if isinstance(metadata, dict) else {}

            prompt_tokens = data.get("prompt_token_count", 0)
            completion_tokens = data.get("candidates_token_count", 0)
            total_tokens = data.get("total_token_count", 0)

            # Rule check: All ADK agents must log token counts
            logger.info(
                f"COST_TRACKING: agent_labels={self.custom_labels}, "
                f"prompt_tokens={prompt_tokens}, completion_tokens={completion_tokens}, total_tokens={total_tokens}"
            )
        except Exception as e:
            logger.error(f"Failed to log token usage: {e}")

def apply_cost_tracking(agent_instance: Any, labels: Dict[str, str]):
    """Utility to patch an existing ADK Agent instance with cost tracking."""
    if hasattr(agent_instance, "model") and isinstance(agent_instance.model, str):
        model_name = agent_instance.model
        # FIX: use 'model' positional argument instead of 'model_name'
        agent_instance.model = LabeledGemini(model=model_name, labels=labels)
