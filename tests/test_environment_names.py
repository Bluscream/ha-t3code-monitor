"""Guard the coordinators' environment names against being shadowed."""

from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "t3code"
PACKAGE = "custom_components.t3code"


class _DataUpdateCoordinator:
    """The parts of Home Assistant's coordinator these tests need."""

    def __class_getitem__(cls, _item: Any) -> type:
        return cls

    def __init__(self, hass: Any, _logger: Any, *, name: str, **_kwargs: Any) -> None:
        self.hass = hass
        self.name = name
        self.data = None


@pytest.fixture
def coordinator(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Build a real coordinator for two environments on a stubbed Home Assistant."""
    stubs: dict[str, dict[str, Any]] = {
        "homeassistant": {},
        "homeassistant.config_entries": {"ConfigEntry": object},
        "homeassistant.core": {"HomeAssistant": object},
        "homeassistant.helpers": {},
        "homeassistant.helpers.update_coordinator": {
            "DataUpdateCoordinator": _DataUpdateCoordinator
        },
    }
    for name, attributes in stubs.items():
        module = ModuleType(name)
        for attribute, value in attributes.items():
            setattr(module, attribute, value)
        monkeypatch.setitem(sys.modules, name, module)
    for name in ("coordinator", "usage_coordinator"):
        monkeypatch.delitem(sys.modules, f"{PACKAGE}.{name}", raising=False)
    module = importlib.import_module(f"{PACKAGE}.coordinator")
    clients = {"env-a": ("Alpha", object()), "env-b": ("Beta", object())}
    return module.T3CodeCoordinator(
        object(), clients, "My T3", SimpleNamespace(entry_id="entry")
    )


def test_environment_name_stays_callable(coordinator: Any) -> None:
    """Regression: the entry's name replaced the method, so state writes failed."""
    for current in (coordinator, coordinator.usage):
        assert current.environment_name("env-b") == "Beta"
        assert current.environment_name("unknown") == "unknown"
        assert current.entry_name == "My T3"


def test_connection_attributes_name_the_environment(coordinator: Any) -> None:
    attributes = coordinator.environment_connection_attributes("env-a")
    assert attributes["environment_name"] == "Alpha"


def test_no_class_assigns_over_its_own_method() -> None:
    """An attribute with the name of a method hides that method."""
    shadowed = []
    for path in sorted(INTEGRATION.glob("*.py")):
        for cls in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(cls, ast.ClassDef):
                continue
            functions = {
                node.name
                for node in cls.body
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            }
            shadowed += [
                f"{path.name}:{node.lineno} {cls.name}.{node.attr}"
                for node in ast.walk(cls)
                if isinstance(node, ast.Attribute)
                and isinstance(node.ctx, ast.Store)
                and isinstance(node.value, ast.Name)
                and node.value.id == "self"
                and node.attr in functions
            ]
    assert not shadowed
