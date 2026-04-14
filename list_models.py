import os
from google import genai

client = genai.Client(vertexai=True, project="geminislackmulltiagentshop", location="us-central1")
try:
    models = client.models.list()
    for m in models:
        print(m.name)
except Exception as e:
    print("Error listing models:", e)
