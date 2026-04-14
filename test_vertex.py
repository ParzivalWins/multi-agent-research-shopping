import os
from google import genai

client = genai.Client(vertexai=True, project="geminislackmulltiagentshop", location="us-central1")
try:
    response = client.models.generate_content(
        model='gemini-1.5-flash-001',
        contents='Explain Vertex AI.',
    )
    print("001 SUCCEEDED")
except Exception as e:
    print("001 FAILED:", e)

try:
    response = client.models.generate_content(
        model='gemini-1.5-flash',
        contents='Explain Vertex AI.',
    )
    print("UNVERSIONED SUCCEEDED")
except Exception as e:
    print("UNVERSIONED FAILED:", e)
