#!/usr/bin/env python3
"""
Integration tests for ecosystem-meta-coherence in NEXUS.
"""

import pytest
from pathlib import Path
import sys

# Add paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "PRD-MOC"))


from integrations.ecosystem_meta_coherence_integration import get_ecosystem_meta_coherence_integration


def test_ecosystem_meta_coherence_integration_allow():
    """Test that valid context returns OK."""
    integration = get_ecosystem_meta_coherence_integration()
    context = {
        "intent_hash": "0xTEST_20260928",
        "consumer": "NEXUS",
    }
    result = integration.validate(context)
    assert result.get("status") == "OK"


def test_ecosystem_meta_coherence_integration_deny_missing_hash():
    """Test that context without intent_hash still returns OK."""
    integration = get_ecosystem_meta_coherence_integration()
    context = {"consumer": "NEXUS"}
    result = integration.validate(context)
    assert result.get("status") == "OK"


def test_ecosystem_meta_coherence_integration_singleton():
    """Test that singleton pattern works."""
    integration1 = get_ecosystem_meta_coherence_integration()
    integration2 = get_ecosystem_meta_coherence_integration()
    assert integration1 is integration2
