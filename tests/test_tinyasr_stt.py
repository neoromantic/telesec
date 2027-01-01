"""TinyASR as an optional Hermes STT provider: registration, the command it runs, and its failures."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
import test_history


@pytest.fixture
def plugin(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    return test_history._load_plugin_module(monkeypatch, tmp_path)


@pytest.fixture
def hermes(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """The two Hermes modules the provider imports; ``stt`` is the config section it reads."""
    host = SimpleNamespace(stt={"provider": "elevenlabs", "language": "en"})
    provider_module = ModuleType("agent.transcription_provider")
    provider_module.TranscriptionProvider = type("TranscriptionProvider", (), {})
    config_module = ModuleType("hermes_cli.config")
    config_module.load_config_readonly = lambda: {"stt": host.stt}
    for name, module in (
        ("agent", ModuleType("agent")), ("agent.transcription_provider", provider_module),
        ("hermes_cli", ModuleType("hermes_cli")), ("hermes_cli.config", config_module),
    ):
        monkeypatch.setitem(sys.modules, name, module)
    return host


@pytest.fixture
def provider(plugin, hermes):
    return plugin._tinyasr_stt.build_provider()


@pytest.fixture
def install(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Put a fake ``tinyasr`` shell script on PATH."""

    def _install(script: str) -> None:
        command = tmp_path / "tinyasr"
        command.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        command.chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")

    return _install


def _ctx(**extra):
    return SimpleNamespace(llm=None, get_config={}.get, register_telegram_handler=Mock(), register_hook=Mock(),
                           register_cli_command=Mock(), register_skill=Mock(), **extra)


def test_register_offers_the_provider_and_leaves_the_stt_settings_alone(plugin, hermes):
    register_provider = Mock()
    plugin.register(_ctx(register_transcription_provider=register_provider))

    (offered,), _ = register_provider.call_args
    assert offered.name == "tinyasr"
    assert hermes.stt == {"provider": "elevenlabs", "language": "en"}


def test_a_host_that_rejects_the_provider_still_loads_the_plugin(plugin, hermes):
    plugin.register(_ctx(register_transcription_provider=Mock(side_effect=TypeError("made-up"))))
    plugin.register(_ctx())


@pytest.mark.parametrize(("settings", "model", "expected"), [
    ({}, None, "transcribe /made-up/voice.ogg --model en-ru-uk"),
    ({"language": "ru"}, "en-es-it-pt", "transcribe /made-up/voice.ogg --model en-es-it-pt --language ru"),
])
def test_only_the_tinyasr_language_reaches_the_command(provider, hermes, install, settings, model, expected):
    hermes.stt["tinyasr"] = settings
    install('echo "$@"')

    # Hermes passes its default ``stt.language``, which would lose Russian speech.
    result = provider.transcribe("/made-up/voice.ogg", model=model, language="en", prompt="made-up")

    assert result == {"success": True, "transcript": expected, "provider": "tinyasr"}


def test_secrets_do_not_reach_the_command(provider, install, monkeypatch):
    monkeypatch.setenv("MADE_UP_API_KEY", "synthetic")
    monkeypatch.setenv("MADE_UP_SETTING", "kept")
    install('echo "${MADE_UP_API_KEY:-none} $MADE_UP_SETTING"')

    assert provider.transcribe("/made-up/voice.ogg")["transcript"] == "none kept"


def test_silence_is_an_empty_transcript(provider, install):
    install("exit 0")
    assert provider.transcribe("/made-up/voice.ogg") == {"success": True, "transcript": "", "provider": "tinyasr"}


def test_failures_return_an_error(plugin, provider, install, monkeypatch):
    install("echo 'Traceback' >&2; echo 'unknown model' >&2; exit 1")
    result = provider.transcribe("/made-up/voice.ogg")
    assert (result["success"], result["error"]) == (False, "tinyasr failed with code 1: unknown model")

    monkeypatch.setattr(plugin._tinyasr_stt, "TIMEOUT_SECONDS", 0.05)
    install("exec sleep 5")
    assert "did not finish" in provider.transcribe("/made-up/voice.ogg")["error"]


def test_the_command_is_found_in_local_bin_or_reported_missing(provider, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "/nonexistent")
    assert not provider.is_available()
    assert provider.transcribe("/made-up/voice.ogg")["error"] == "the tinyasr command is not installed"

    command = tmp_path / ".local" / "bin" / "tinyasr"
    command.parent.mkdir(parents=True)
    command.write_text("#!/bin/sh\necho made-up\n", encoding="utf-8")
    command.chmod(0o755)
    assert provider.is_available()
    assert provider.transcribe("/made-up/voice.ogg")["transcript"] == "made-up"
