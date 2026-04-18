import sys
import os
import unittest
from google.adk import Agent

class TestAgentDiscovery(unittest.TestCase):
    def test_researcher_agent_import(self):
        """Verify that researcher_agent.root_agent exists and is a valid ADK Agent."""
        # Ensure project root is in path
        project_root = os.getcwd()
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        
        try:
            # We now import directly from the package
            from researcher_agent import root_agent
            self.assertIsInstance(root_agent, Agent)
            print(f"Successfully verified researcher_agent.root_agent: {root_agent.name}")
        except Exception as e:
            self.fail(f"Failed to import researcher_agent.root_agent: {e}")

    def test_shopper_agent_import(self):
        """Verify that shopper_agent.root_agent exists and is a valid ADK Agent."""
        project_root = os.getcwd()
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        try:
            from shopper_agent import root_agent
            self.assertIsInstance(root_agent, Agent)
            print(f"Successfully verified shopper_agent.root_agent: {root_agent.name}")
        except Exception as e:
            self.fail(f"Failed to import shopper_agent.root_agent: {e}")

    def test_visual_researcher_agent_import(self):
        """Verify that visual_researcher_agent.root_agent and app are importable."""
        project_root = os.getcwd()
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        try:
            from visual_researcher_agent import app, root_agent
            self.assertIsInstance(root_agent, Agent)
            self.assertEqual(app.name, "visual_researcher_agent")
        except Exception as e:
            self.fail(f"Failed to import visual_researcher_agent artifacts: {e}")

    def test_judge_agent_import(self):
        """Verify that judge_agent.root_agent exists and is a valid ADK Agent."""
        project_root = os.getcwd()
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        try:
            from judge_agent import root_agent
            self.assertIsInstance(root_agent, Agent)
            print(f"Successfully verified judge_agent.root_agent: {root_agent.name}")
        except Exception as e:
            self.fail(f"Failed to import judge_agent.root_agent: {e}")

if __name__ == "__main__":
    unittest.main()
