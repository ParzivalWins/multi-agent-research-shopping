import os
os.environ["MOCK_MODE"] = "true"

from researcher_agent.agent import root_agent
import asyncio
import json

async def test_event_serialization():
    print("--- Testing Event Serialization ---")
    try:
        # Check if root_agent was loaded correctly
        print(f"root_agent: {root_agent}")
        print(f"root_agent Name: {root_agent.name}")

        async for event in root_agent.run_async():
            print(f"Event: {event}")
            print(f"Event Content Type: {type(event.content)}")
            
            # This is what adk_web_server.py does:
            message = event.content
            print(f"Message Type: {type(message)}")
            
            try:
                dump = None
                # Check for model_dump (Pydantic v2) or dict() (Pydantic v1)
                if hasattr(message, 'model_dump'):
                    dump = message.model_dump()
                    print(f"model_dump() success: {dump}")
                elif hasattr(message, 'dict'):
                    dump = message.dict()
                    print(f"dict() success: {dump}")
                else:
                    print("ERROR: message has neither model_dump nor dict")
                
                if dump is not None:
                    print(f"Final JSON: {json.dumps(dump)}")
                else:
                    print("ERROR: message could not be dumped")
                    
            except Exception as e:
                print(f"FAILED Serialization: {e}")
            break
    except Exception as e:
        print(f"FAILED Run: {e}")

if __name__ == "__main__":
    asyncio.run(test_event_serialization())
