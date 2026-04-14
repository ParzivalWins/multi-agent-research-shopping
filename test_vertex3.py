import os
from google import genai

client = genai.Client(vertexai=True, project="geminislackmulltiagentshop", location="us-central1")
models_to_test = ["gemini-3.0-flash", "gemini-3.1-pro", "gemini-3.0-pro", "gemini-flash", "gemini-pro"]

for model in models_to_test:
    try:
        response = client.models.generate_content(
            model=model,
            contents='Explain Vertex AI.',
        )
        print(f"[{model}] SUCCEEDED")
        break
    except Exception as e:
        print(f"[{model}] FAILED:", e)
