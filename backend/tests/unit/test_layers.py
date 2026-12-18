import importlib

import pytest


@pytest.mark.parametrize(
    "layer",
    ["domain", "application", "adapters", "api", "worker"],
)
def test_layer_is_importable(layer: str) -> None:
    importlib.import_module(f"running.{layer}")