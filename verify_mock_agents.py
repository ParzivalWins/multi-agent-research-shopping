import os
import asyncio

# Set MOCK_MODE to true for testing
os.environ["MOCK_MODE"] = "true"

async def test_agent(agent_module_path, agent_name):
    print(f"\n--- Testing {agent_name} ---")
    try:
        # Import the root_agent from the specified module
        import importlib.util
        spec = importlib.util.spec_from_file_location("agent_mod", agent_module_path)
        agent_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(agent_mod)
        
        agent = agent_mod.root_agent
        print(f"Successfully instantiated {agent.name}")
        
        # Test run_async
        async for event in agent.run_async():
            print(f"Received Event: {event}")
            if hasattr(event, 'content') and event.content:
                print(f"Content: {event.content.parts[0].text[:50]}...")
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
