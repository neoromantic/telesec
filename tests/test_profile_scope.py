"""One gateway that serves two Hermes profiles: each profile's recordings use that profile's own keys and home.

Hermes connects the launch profile's adapter in no profile scope and the other profile's adapter inside its scope,
and refuses key reads outside a scope. The stubs below keep that state in ContextVars, as Hermes does.
"""

import contextlib
import sys
import types
from contextvars import ContextVar
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
import test_group_media
import test_history
import test_plugin
from telegram import Update

isolate_plugin_environment = test_plugin.isolate_plugin_environment
hermes_gateway = test_group_media.hermes_gateway

KEYS = {"launch": "launch-key", "second": "second-key"}


class UnscopedSecretError(RuntimeError):
    pass


@pytest.fixture
def hermes(monkeypatch, tmp_path, hermes_gateway):
    homes = {name: tmp_path / name for name in KEYS}
    home = ContextVar("home", default=homes["launch"])
    key = ContextVar("key", default=None)

    @contextlib.contextmanager
    def profile_scope(profile_home, *, hydrate_secrets=True):
        home_token, key_token = home.set(profile_home), key.set(KEYS[profile_home.name])
        try:
            yield
        finally:
            key.reset(key_token)
            home.reset(home_token)

    @contextlib.asynccontextmanager
    async def async_profile_scope(profile_home):
        with profile_scope(profile_home):
            yield

    def read_key():
        if key.get() is None:
            raise UnscopedSecretError
        return key.get()

    agent = types.ModuleType("agent")
    agent.__path__ = []
    secret_scope = types.ModuleType("agent.secret_scope")
    secret_scope.is_multiplex_active = lambda: True
    run = types.ModuleType("gateway.run")
    run._profile_runtime_scope = profile_scope
    run._async_profile_runtime_scope = async_profile_scope
    for module in (agent, secret_scope, run):
        monkeypatch.setitem(sys.modules, module.__name__, module)

    def load(name):
        module = test_plugin._load_plugin_module(monkeypatch, homes[name])
        for part in (module, module._history_support):
            monkeypatch.setattr(part, "get_hermes_home", home.get)
        return module

    return SimpleNamespace(homes=homes, scope=profile_scope, read_key=read_key, load=load)


def business_voice(app):
    return Update.de_json({"update_id": 2, "business_message": {
        "message_id": 78, "date": int(datetime.now(UTC).timestamp()), "business_connection_id": "business-123",
        "chat": {"id": 991, "type": "private"}, "from": {"id": 2000, "is_bot": False, "first_name": "Casey"},
        **test_group_media.MEDIA["voice"],
    }}, app.bot)


@pytest.mark.asyncio
async def test_each_profile_transcribes_and_maintains_history_with_its_own_key(hermes, monkeypatch):
    used = {name: [] for name in KEYS}
    maintained = {name: [] for name in KEYS}
    async with test_group_media.started_app() as launch, test_group_media.started_app() as second:
        apps = {"launch": launch[0], "second": second[0]}
        plugins = {name: hermes.load(name) for name in KEYS}
        for name, module in plugins.items():
            test_group_media.Boundary(monkeypatch, module)

            def transcribe(path, name=name):
                used[name].append((hermes.read_key(), path.startswith(str(hermes.homes[name]))))
                return {"success": True, "transcript": test_group_media.SPOKEN}

            def maintain(name=name, module=module, run=module._history_support.run_startup_maintenance):
                maintained[name].append((hermes.read_key(), module.get_hermes_home()))
                return run()

            monkeypatch.setattr(module, "_resolve_transcriber", lambda _fn, transcribe=transcribe: transcribe)
            monkeypatch.setattr(module._history_support, "run_startup_maintenance", maintain)
            with contextlib.nullcontext() if name == "launch" else hermes.scope(hermes.homes[name]):
                thread = test_history.capture_maintenance_thread(
                    lambda module=module, name=name: test_group_media.wire(module, apps[name], monkeypatch))
            thread.join(timeout=10)

        # Every update arrives outside a scope, the way the launch profile's adapter delivers it.
        for name, module in plugins.items():
            app = apps[name]
            await test_group_media.deliver(module, app, test_group_media.group_update(app), business_voice(app))

    assert used == {name: [(KEYS[name], True)] * 2 for name in KEYS}
    assert maintained == {name: [(KEYS[name], hermes.homes[name])] for name in KEYS}
    with pytest.raises(UnscopedSecretError):
        hermes.read_key()
