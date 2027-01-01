"""Optional local speech-to-text for Hermes through the separately installed ``tinyasr`` command.

Registering the provider changes nothing by itself: Hermes uses it only when ``stt.provider`` is ``tinyasr``.
TinyASR is a separate program with its own license; Telesec only runs its command.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

NAME = "tinyasr"
DEFAULT_MODEL = "en-ru-uk"
# The first run also downloads the model (about 40 MB).
TIMEOUT_SECONDS = 300
_SECRET_ENV_RE = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.IGNORECASE)


def _command() -> str | None:
    """The ``tinyasr`` command; a gateway run as a service often has no ``~/.local/bin`` on its PATH."""
    return shutil.which(NAME) or shutil.which(NAME, path=str(Path.home() / ".local" / "bin"))


def _configured_language() -> str:
    """``stt.tinyasr.language``, or "" to let TinyASR detect the language.

    The ``language`` argument from Hermes is not used: without a setting it is Hermes's default ``en``, and
    TinyASR returns nothing for Russian speech when told that it is English.
    """
    try:
        from hermes_cli.config import load_config_readonly  # type: ignore[import-not-found]

        value = load_config_readonly()["stt"][NAME]["language"]
    except Exception:  # noqa: BLE001 - no such setting
        return ""
    return value.strip() if isinstance(value, str) else ""


def transcribe(file_path: str, model: str | None = None) -> dict[str, Any]:
    """Run ``tinyasr`` on one file and return the Hermes transcription envelope; never raises."""

    def failed(error: str) -> dict[str, Any]:
        return {"success": False, "transcript": "", "provider": NAME, "error": error}

    command = _command()
    if command is None:
        return failed("the tinyasr command is not installed")
    args = [command, "transcribe", file_path, "--model", model or DEFAULT_MODEL]
    if language := _configured_language():
        args += ["--language", language]
    env = {name: value for name, value in os.environ.items() if not _SECRET_ENV_RE.search(name)}
    try:
        done = subprocess.run(
            args, capture_output=True, encoding="utf-8", errors="replace", env=env, stdin=subprocess.DEVNULL,
            timeout=TIMEOUT_SECONDS, check=False,
        )
    except subprocess.TimeoutExpired:
        return failed(f"tinyasr did not finish in {TIMEOUT_SECONDS} seconds")
    except OSError as exc:
        return failed(f"tinyasr did not start ({type(exc).__name__})")
    if done.returncode:
        reason = (done.stderr.strip().splitlines() or ["no error message"])[-1]
        return failed(f"tinyasr failed with code {done.returncode}: {reason[:300]}")
    return {"success": True, "transcript": done.stdout.strip(), "provider": NAME}


def build_provider() -> Any:
    """The provider object for ``ctx.register_transcription_provider``; needs a running Hermes."""
    from agent.transcription_provider import TranscriptionProvider  # type: ignore[import-not-found]

    class TinyASRProvider(TranscriptionProvider):
        name = NAME
        display_name = "TinyASR (local)"

        def is_available(self) -> bool:
            return _command() is not None

        def list_models(self) -> list[dict[str, Any]]:
            return [{"id": DEFAULT_MODEL, "display": "English, Russian, Ukrainian"}]

        def get_setup_schema(self) -> dict[str, Any]:
            return {"name": self.display_name, "badge": "local", "tag": "Needs the tinyasr command", "env_vars": []}

        def transcribe(
            self, file_path: str, *, model: str | None = None, language: str | None = None, **extra: Any,
        ) -> dict[str, Any]:
            return transcribe(file_path, model)

    return TinyASRProvider()
