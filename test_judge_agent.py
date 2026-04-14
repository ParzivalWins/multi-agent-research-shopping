import os
import asyncio
import json
from judge_agent.agent import root_agent

async def test_judge_logic():
    print("--- ⚖️ JUDGE AGENT TEST START ---")
    
    # Simulate a scenario where research found a deal, but shopper is tracking something else
    test_context = {
        "research_report": (
            "Product: Bose QuietComfort Headphones\n"
            "Best Price Found: $249 at Amazon.com (Special Sale)\n"
            "Alternative: $329 at Best Buy"
        ),
        "shopper_state": (
            "Currently Tracking: Bose QuietComfort Headphones\n"
            "Tracked Price: $329.00 (Source: Best Buy)"
        )
    }
    
    prompt = f"Please review the following case:\n\n[Research Report]:\n{test_context['research_report']}\n\n[Shopper State]:\n{test_context['shopper_state']}"
    
    print(f"Sending Prompt to Judge...\n")
    
    # We simulate a message context for the ADK agent
    class MockContext:
        def __init__(self, text):
            self.message = type('Message', (), {'text': text, 'content': {'parts': [{'text': text}]}})()
            self.session = type('Session', (), {'id': 'test-session', 'state': {}, 'history': []})()
        def model_copy(self, update=None, deep=False):
            return self

    ctx = MockContext(prompt)
    
    try:
        # Collect the generator output
        results = []
        async for event in root_agent.run_async(ctx):
            # ADK events usually contain content/parts
            if hasattr(event, 'content') and 'parts' in event.content:
                for part in event.content['parts']:
                    if 'text' in part:
                        results.append(part['text'])
        
        verdict = "".join(results)
        print("--- 🏁 JUDGE VERDICT ---")
        print(verdict)
        print("------------------------")
        
    except Exception as e:
        print(f"Test Failed: {e}")

if __name__ == "__main__":
    # Ensure environment is set to mock if you don't want to hit Vertex
    # os.environ["MOCK_MODE"] = "True" 
    asyncio.run(test_judge_logic())
