from google.adk import Agent
from pydantic import BaseModel

class MockResearcher(Agent):
    def __init__(self, **kwargs):
        # This is where we bypass Agent.__init__
        BaseModel.__init__(self, **kwargs)

try:
    m = MockResearcher(name="test", model="gemini-1.5-flash", instruction="test")
    print("Instance created successfully")
    print(f"pydantic_fields_set: {m.__pydantic_fields_set__}")
except Exception as e:
    print(f"Failed: {e}")
