from src.cost_management import LabeledGemini
import os

try:
    # This should now succeed with model="..."
    model = LabeledGemini(
        model="gemini-2.5-flash",
        labels={"agent": "researcher", "env": "prod"}
    )
    print("Success!")
except TypeError as e:
    print(f"FAILED with TypeError: {e}")
except Exception as e:
    print(f"FAILED with error: {e}")
