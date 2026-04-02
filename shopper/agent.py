import os
import sys
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ensure the project root is in sys.path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
    logger.info(f"Added {root_dir} to sys.path")

try:
    from src.shopper_logic import shopper_agent as root_agent
    logger.info("Successfully imported root_agent from src.shopper_logic")
except ImportError as e:
    logger.error(f"Failed to import root_agent from src.shopper_logic: {e}")
    raise e
