"""Offline tests for local model sizing and preference preservation."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from updatepilot.ollama_client import OllamaError
from updatepilot.settings import get_settings, save_settings
from updatepilot.startup_models import GIB, choose_model, startup_model

MODELS = [
    {"name": "qwen2.5:7b", "size": 4_700_000_000},
    {"name": "qwen2.5:1.5b", "size": 986_000_000},
]


class StartupModelTests(unittest.TestCase):
    def test_cpu_selects_small_model(self):
        assert choose_model(MODELS, 8 * GIB, 5 * GIB, 0) == "qwen2.5:1.5b"

    def test_gpu_selects_larger_if_it_fits(self):
        assert choose_model(MODELS, 32 * GIB, 5 * GIB, 8 * GIB) == "qwen2.5:7b"

    def test_insufficient_ram_or_unknown_hardware(self):
        assert choose_model(MODELS, 4 * GIB, 3 * GIB, 0) is None
        assert choose_model(MODELS, 0, 0, 8 * GIB) is None

    def test_remote_and_inappropriate_models_are_not_selected(self):
        entries = [
            dict(MODELS[0], remote_host="remote.example"),
            dict(MODELS[1], remote_model="remote"),
            {"name": "qwen2.5:7b-cloud", "size": 123},
            {"name": "nomic-embed-text:latest", "size": 123},
        ]
        assert choose_model(entries, 32 * GIB, 24 * GIB, 8 * GIB) is None

    def test_offline_and_empty_catalog_do_not_trigger_download(self):
        with patch("updatepilot.startup_models.request", side_effect=OllamaError):
            assert startup_model() == (None, "ollama_unavailable")
        with patch("updatepilot.startup_models.request", return_value={"models": []}):
            assert startup_model() == (None, "no_local_model")

    def test_explicit_setting_and_disabled_ai_keep_precedence(self):
        with TemporaryDirectory() as temp:
            db = Path(temp) / "synthetic.db"
            automatic = {"adaptive": True, "startup_model": "qwen2.5:7b"}
            assert get_settings(db, **automatic)["model"] == "qwen2.5:7b"
            assert get_settings(db, adaptive=True)["ai_enabled"] is False
            manual = {"model": "qwen2.5:1.5b", "ai_enabled": False}
            save_settings(db, manual["model"], False, [manual["model"]])
            assert get_settings(db, **automatic) == manual
