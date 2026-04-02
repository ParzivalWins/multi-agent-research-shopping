import os
import sys
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ensure the project root is in sys.path
# In ADK Cloud Run deployment, the current folder is usually /app
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
    logger.info(f"Added {root_dir} to sys.path")

try:
    from src.researcher_logic import researcher_agent as root_agent
    logger.info("Successfully imported root_agent from src.researcher_logic")
except ImportError as e:
    logger.error(f"Failed to import root_agent from src.researcher_logic: {e}")
    logger.error(f"sys.path: {sys.path}")
    logger.error(f"Directory listing of {root_dir}: {os.listdir(root_dir)}")
    raise e
