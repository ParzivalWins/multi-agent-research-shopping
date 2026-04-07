import os
import logging
from apify_client import ApifyClient
from dotenv import load_dotenv

# load environment variables
load_dotenv()

# Setup simple logging
logging.basicConfig(level=logging.INFO)

# Use the token exactly as it might be present with a newline to test.
# First, let's see what is in .env compared to what we saw.
token_from_env = os.environ.get("apify_PAT")
# The deployment actually seemed to have something like this:
token_with_newline = "apify_api_tL4KsfH3jOZ2s25Bg6OCalq12tSn9h4\n810d5"

print(f"Token from .env: {token_from_env}")
print("-" * 40)

def test_apify(token_to_use, desc=""):
    print(f"\n--- Testing token ({desc}) ---")
    try:
        if not token_to_use:
            print("Token is empty!")
            return
            
        client = ApifyClient(token_to_use)
        
        run_input = {
            "queries": "Bose Headphones reviews specific product",
            "resultsPerPage": 2,
            "maxPagesPerQuery": 1
        }
        
        print("Calling apify/google-search-scraper...")
        # Start the request to see what happens
        run = client.actor("apify/google-search-scraper").call(run_input=run_input)
        print("Call succeeded! Default Dataset ID:", run.get("defaultDatasetId"))
        
        results = []
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            results.append(f"Title: {item.get('title')}\nURL: {item.get('url')}")
            
        print("Results:")
        print("\n".join(results))
        
    except Exception as e:
        print(f"Exception caught during Apify execution: {type(e).__name__} - {e}")

# Test 1: use token exactly as in .env file (without newline)
test_apify(token_from_env, "clean from .env")

# Test 2: use token with what looks like a newline embedded
test_apify(token_with_newline, "with newline")
