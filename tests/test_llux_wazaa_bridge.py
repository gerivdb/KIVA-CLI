"""Tests for LluxWazaaBridge."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from llux_wazaa_bridge import LluxWazaaBridge


class TestLluxWazaaBridge(unittest.TestCase):
    def test_emit_inference(self):
        bridge = LluxWazaaBridge()
        count = bridge.emit_inference({"tokens": 42, "state": "COMPLETED"})
        self.assertEqual(count, 0)

    def test_get_status(self):
        bridge = LluxWazaaBridge()
        status = bridge.get_status()
        self.assertEqual(status["component"], "LLUX")
        self.assertIn("llux_inference", status["topics"])


if __name__ == "__main__":
    unittest.main()
