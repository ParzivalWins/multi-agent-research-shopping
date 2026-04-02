import os
import sys
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Fallback: Ensure the project root is in sys.path if not already provided by ADK
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from src.shopper_logic import shopper_agent as root_agent
    logger.info("Successfully imported root_agent from src.shopper_logic (via shopper_agent package)")
except ImportError as e:
    logger.error(f"Failed to import root_agent for shopper: {e}")
    raise e
