import os
import logging
from google import genai
from google.genai import types

# Configure logging
logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)

def test_connection():
    print("\n--- Starting Multi-Region Vertex AI Connection Test ---")
    
    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "geminislackmulltiagentshop")
    regions = ["us-central1", "us-east4", "us-west1"]
    models = ["gemini-1.5-flash", "gemini-1.5-flash-001", "gemini-2.0-flash-001"]
    
    for region in regions:
        print(f"\n--- Testing Region: {region} ---")
        client = genai.Client(vertexai=True, project=project_id, location=region)
        
        for model_id in models:
            try:
                print(f"  Testing Model: {model_id}...", end=" ", flush=True)
                response = client.models.generate_content(
                    model=model_id,
                    contents="Hi"
                )
                print("PASSED!")
                print(f"  Confirming valid ID for code: '{model_id}' in '{region}'")
                return # Stop at first success
            except Exception as e:
                if "404" in str(e):
                    print("NOT_FOUND (404)")
                elif "403" in str(e):
                    print("PERMISSION_DENIED (403)")
                else:
                    print(f"ERROR: {type(e).__name__}")
    
    print("\n--- All Tests Failed! ---")
    print("CRITICAL: Your project appears to have NO access to foundation models in the standard regions.")
    print("SUGGESTION: Please check GCP Billing status and Vertex AI Model Garden permissions.")

if __name__ == "__main__":
    test_connection()
