"""Tests pour NEXUS bus_engineering."""

from src.bus_engineering import BusEngineering, build_bus_engineering


def test_build_bus_engineering() -> None:
    instance = build_bus_engineering()
    assert isinstance(instance, BusEngineering)


def test_health_bus_engineering() -> None:
    instance = build_bus_engineering()
    assert instance.health() == {"status": "ok", "endpoint": "http://localhost:8795"}
