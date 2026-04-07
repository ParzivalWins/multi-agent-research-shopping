import os
import asyncio

# Set MOCK_MODE to true for testing
os.environ["MOCK_MODE"] = "true"

class MockContext:
    def __init__(self, text):
        class MockMessage:
            def __init__(self, txt):
                self.text = txt
        self.message = MockMessage(text)

async def test_agent(agent_module_path, agent_name):
    print(f"\n--- Testing {agent_name} ---")
    try:
        # Import the root_agent from the specified module
        import importlib.util
        import sys
        
        # Ensure 'src' is importable for the agent files
        if "/Users/agentbond/Desktop/multi-agent-research-shopping" not in sys.path:
            sys.path.append("/Users/agentbond/Desktop/multi-agent-research-shopping")

        spec = importlib.util.spec_from_file_location(f"agent_mod_{agent_name}", agent_module_path)
        agent_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(agent_mod)
        
        agent = agent_mod.root_agent
        print(f"Successfully instantiated {agent.name}")
        
        # Test run_async with a mock context
        ctx = MockContext("TEST")
        async for event in agent.run_async(ctx):
            print(f"Received Event: {event}")
            if hasattr(event, 'content') and event.content:
                # ADK Event usually has content with parts
                content = event.content
                if isinstance(content, dict):
                    parts = content.get("parts", [])
                    text = parts[0].get("text", "") if parts else ""
                else:
                    text = content.parts[0].text
                print(f"Content: {text[:50]}...")
            break
        print(f"PASSED: {agent_name}")
    except Exception as e:
        print(f"FAILED: {agent_name} with error: {e}")
        import traceback
        traceback.print_exc()

async def main():
    base_path = "/Users/agentbond/Desktop/multi-agent-research-shopping"
    agents = [
        (os.path.join(base_path, "researcher_agent/agent.py"), "Researcher"),
        (os.path.join(base_path, "shopper_agent/agent.py"), "Shopper"),
        (os.path.join(base_path, "visual_researcher_agent/agent.py"), "Visual Researcher"),
    ]
    
    for path, name in agents:
        await test_agent(path, name)

if __name__ == "__main__":
    asyncio.run(main())
