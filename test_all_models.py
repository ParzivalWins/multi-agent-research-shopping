import os
from google import genai

client = genai.Client(vertexai=True, project="geminislackmulltiagentshop", location="us-central1")

models = [
    "gemini-1.5-flash-001",
    "gemini-1.5-flash-002",
    "gemini-1.5-pro-001",
    "gemini-1.5-pro-002",
    "gemini-2.5-flash",
    "gemini-3.0-flash",
    "gemini-3.1-pro",
    "gemini-3-pro",
    "gemini-1.0-pro",
    "gemini-1.5-flash",
]

for m in models:
    try:
        response = client.models.generate_content(
            model=m,
            contents='Hi'
        )
        print(f"✅ {m} SUCCEEDED!")
    except Exception as e:
        print(f"❌ {m} FAILED")
