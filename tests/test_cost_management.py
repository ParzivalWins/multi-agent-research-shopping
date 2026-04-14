import pytest
import logging
from unittest.mock import MagicMock, AsyncMock, patch
from src.cost_management import LabeledGemini
from google.adk.events.event import Event

@pytest.mark.asyncio
async def test_labeled_gemini_injects_labels():
    """
    Verifies that LabeledGemini correctly injects labels into the generate_content_async call.
    """
    # Mock the base Gemini.generate_content_async method
    with patch("google.adk.models.google_llm.Gemini.generate_content_async") as mock_gen:
        # Create an async generator mock
        async def mock_generator(*args, **kwargs):
            yield Event(author="model", content={"role": "model", "parts": [{"text": "Hello"}]})

        mock_gen.side_effect = mock_generator
        
        labels = {"agent": "test-agent", "env": "test"}
        model = LabeledGemini(model="gemini-2.5-flash", labels=labels)
        
        # Trigger generation
        async for _ in model.generate_content_async("How much is it?"):
            pass
        
        # Verify labels were passed to super().generate_content_async
        args, kwargs = mock_gen.call_args
        assert "labels" in kwargs
        assert kwargs["labels"]["agent"] == "test-agent"
        assert kwargs["labels"]["env"] == "test"

@pytest.mark.asyncio
async def test_labeled_gemini_logs_usage_metadata():
    """
    Verifies that LabeledGemini logs token usage when usage_metadata is present.
    """
    with patch("google.adk.models.google_llm.Gemini.generate_content_async") as mock_gen:
        # Mock event with usage_metadata
        mock_metadata = MagicMock()
        mock_metadata.to_dict.return_value = {
            "prompt_token_count": 10,
            "candidates_token_count": 5,
            "total_token_count": 15
        }
        
        event = Event(author="model", content={"role": "model", "parts": [{"text": "Hello"}]})
        event.usage_metadata = mock_metadata
        
        async def mock_generator(*args, **kwargs):
            yield event

        mock_gen.side_effect = mock_generator
        
        model = LabeledGemini(model="gemini-2.5-flash", labels={"agent": "tester"})
        
        with patch("src.cost_management.logger.info") as mock_log:
            async for _ in model.generate_content_async("Test prompt"):
                pass
            
            # Check if COST_TRACKING log was emitted
            log_calls = [str(call.args[0]) for call in mock_log.call_args_list]
            tracking_logs = [log for log in log_calls if "COST_TRACKING:" in log]
            assert len(tracking_logs) > 0
            assert "total_tokens=15" in tracking_logs[0]
