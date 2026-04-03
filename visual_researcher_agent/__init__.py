import os
import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from src.visual_researcher_logic import visual_researcher_agent as root_agent
    logger.info("Successfully imported root_agent from src.visual_researcher_logic")
except ImportError as e:
    logger.error(f"Failed to import root_agent for visual_researcher: {e}")
    raise e
