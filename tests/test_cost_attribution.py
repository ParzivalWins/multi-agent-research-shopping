from __future__ import annotations
import pytest
from unittest.mock import MagicMock, patch
from src.cost_management import LabeledGemini

@pytest.mark.asyncio
async def test_labeled_gemini_logging():
    # Setup
    labels = {"agent": "test-agent", "env": "dev"}
    model = LabeledGemini(model="gemini-1.5-flash", labels=labels)
    
    # Mock usage metadata
    mock_usage = MagicMock()
    mock_usage.to_dict.return_value = {
        "prompt_token_count": 100,
        "candidates_token_count": 50,
        "total_token_count": 150
    }
    
    # Mock base class generate_content_async to yield an event with usage_metadata
    mock_event = MagicMock()
    mock_event.usage_metadata = mock_usage
    
    with patch("google.adk.models.google_llm.Gemini.generate_content_async") as mock_gen:
        async def async_gen(*args, **kwargs):
            yield mock_event
        mock_gen.side_effect = async_gen
        
        # We need to catch the logger output
        with patch("src.cost_management.logger.info") as mock_logger:
            async for _ in model.generate_content_async("Hello"):
                pass
            
            # Verify COST_TRACKING was logged
            # One call for "Starting request", another for "COST_TRACKING"
            tracking_calls = [c for c in mock_logger.call_args_list if "COST_TRACKING" in c[0][0]]
            assert len(tracking_calls) == 1
            log_msg = tracking_calls[0][0][0]
            assert "agent_labels={'agent': 'test-agent', 'env': 'dev'}" in log_msg
            assert "prompt_tokens=100" in log_msg
            assert "total_tokens=150" in log_msg
