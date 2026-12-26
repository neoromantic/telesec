"""``business_owner_id``: one bot, two Business connections, real PTB updates and a fake Telegram transport."""

import json
import logging
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import dossier_helpers
import pytest
import test_deletion_alerts
import test_group_media
import test_history
from dossier_helpers import FakeLlm, cycle, quote_first, seed
from telegram import Update
from telegram.ext import TypeHandler
from test_deletion_alerts import BASE
from test_group_media import SPOKEN, Boundary, GroupRequest, deliver, group_update
from test_history import make_business_text_update, make_deleted_update, set_switch

isolate_plugin_environment = test_group_media.isolate_plugin_environment
hermes_gateway = test_group_media.hermes_gateway
group_app = test_group_media.group_app
plugin = test_history.plugin
enabled_history = test_history.enabled_history
alerts = test_deletion_alerts.alerts

OWNER, STRANGER = 1000, 660502
CONNECTIONS = {"business-own": OWNER, "business-foreign": STRANGER}
CHATS = {"business-own": 991, "business-foreign": 660703}
VOICE = {"voice": {"file_id": "v", "file_unique_id": "v", "duration": 3, "file_size": 2048}}
CLEAN = "Tell me a joke about cats, please"


@pytest.fixture
def two_owners(plugin, group_app, monkeypatch):
    """The wired plugin with history on; ``setting(value)`` sets ``business_owner_id``, ``failing`` lookups fail."""
    app, request = group_app
    failing, answer = set(), GroupRequest.do_request

    async def do_request(self, url, method, request_data=None, **kwargs):
        if url.endswith("/getBusinessConnection"):
            connection = request_data.json_parameters["business_connection_id"]
            self.responses["getBusinessConnection"] = (500, {"ok": False, "description": "Server error"}) \
                if connection in failing else (200, {"ok": True, "result": {
                    "id": connection, "user": person(CONNECTIONS[connection]), "user_chat_id": 1, "date": 1,
                    "is_enabled": True}})
        for endpoint in ("editMessageCaption", "editMessageText", "deleteBusinessMessages", "answerCallbackQuery"):
            self.responses[endpoint] = (200, {"ok": True, "result": True})
        return await answer(self, url, method, request_data=request_data, **kwargs)

    monkeypatch.setattr(GroupRequest, "do_request", do_request)
    monkeypatch.setattr(plugin._history_support, "start_startup_maintenance", lambda: None)  # writes on a thread
    set_switch(plugin, "history", True)
    boundary = Boundary(monkeypatch, plugin)
    model = []

    async def cleanup(transcript, *_args, **_kwargs):
        model.append(transcript)
        return CLEAN

    monkeypatch.setattr(plugin, "_cleanup_transcript", cleanup)
    config = {"group_chats": [test_group_media.GROUP]}

    def setting(value):
        config["business_owner_id"] = value
        ctx = SimpleNamespace(llm=None, register_telegram_handler=Mock(), register_hook=Mock(), get_config=config.get,
                              register_cli_command=Mock(), register_skill=Mock())
        plugin.register(ctx)
        factory, = ctx.register_telegram_handler.call_args.args
        factory(app, test_group_media.HermesAdapter(app.bot))
        core = AsyncMock()
        app.add_handler(TypeHandler(Update, core))
        return core

    return SimpleNamespace(app=app, request=request, failing=failing, boundary=boundary, model=model, setting=setting)


def person(user_id):
    return {"id": user_id, "is_bot": False, "first_name": "Someone"}


def business(app, connection, message_id, *, sender=None, kind="business_message", **content):
    chat = CHATS[connection]
    payload = {"message_id": message_id, "date": 1_800_000_000, "business_connection_id": connection,
               "chat": {"id": chat, "type": "private", "first_name": "Contact"}, "from": person(sender or chat), **content}
    if kind == "deleted_business_messages":
        payload = {key: payload[key] for key in ("business_connection_id", "chat")} | {"message_ids": [message_id]}
    return Update.de_json({"update_id": message_id, kind: payload}, app.bot)


def command(text):
    return {"text": text, "entities": [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]}


def direct(app, connection, update_id, *, button=None, text="/telesec"):
    """The owner's private chat with the bot: a command, or a tap on a panel button."""
    owner = person(CONNECTIONS[connection])
    message = {"message_id": 5, "date": 1, "chat": {"id": owner["id"], "type": "private"}, "from": owner, **command(text)}
    if button:
        return Update.de_json({"update_id": update_id, "callback_query": {
            "id": "q", "from": owner, "chat_instance": "1", "data": button, "message": message}}, app.bot)
    return Update.de_json({"update_id": update_id, "message": message}, app.bot)


def everything(app, connection):
    owner, chat = CONNECTIONS[connection], CHATS[connection]
    connected = Update.de_json({"update_id": 1, "business_connection": {
        "id": connection, "user": person(owner), "user_chat_id": owner, "date": 1, "is_enabled": True}}, app.bot)
    return [
        connected, business(app, connection, 11, **VOICE), business(app, connection, 12, sender=owner, **VOICE),
        business(app, connection, 13, text="A made-up plan"),
        business(app, connection, 13, kind="edited_business_message", text="A new made-up plan", edit_date=1_800_000_001),
        business(app, connection, 13, kind="deleted_business_messages"),
        business(app, connection, 14, sender=owner, **command("/stats")),
        business(app, connection, 15, sender=owner, **command("/dossier")),
        direct(app, connection, 16), direct(app, connection, 17, text=f"/start bizChat{chat}"),
        direct(app, connection, 18, button=f"tb:t:{chat}"),
    ]


def saved(plugin):
    root = plugin.get_hermes_home()
    return {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [OWNER, str(OWNER)])
async def test_a_foreign_connection_gets_nothing_and_leaves_nothing(plugin, two_owners, caplog, value):
    core = two_owners.setting(value)
    before = saved(plugin)
    caplog.clear()

    with caplog.at_level(logging.INFO):
        await deliver(plugin, two_owners.app, *everything(two_owners.app, "business-foreign"))

    assert {method for method, _params in two_owners.request.calls} == {"getMe", "getBusinessConnection"}
    assert (two_owners.boundary.downloads, two_owners.boundary.stt, two_owners.model) == ([], [], [])
    assert saved(plugin) == before
    core.assert_not_awaited()
    assert "business_owner_id names another account" in caplog.text
    assert not [mark for mark in (OWNER, STRANGER, CHATS["business-foreign"], "business-foreign", "made-up")
                if str(mark) in caplog.text]


@pytest.mark.asyncio
@pytest.mark.parametrize(("value", "connections"), [
    (OWNER, ["business-own"]), (None, list(CONNECTIONS)), ("", list(CONNECTIONS)),
])
async def test_the_owner_is_served_and_without_the_setting_everyone_is(plugin, two_owners, value, connections):
    two_owners.setting(value)

    for connection in connections:
        await deliver(plugin, two_owners.app, *everything(two_owners.app, connection))

    assert len(two_owners.boundary.stt) == len(two_owners.model) == 2 * len(connections)
    stored = b"".join(saved(plugin).values()).decode()
    for connection in connections:
        assert connection in stored
        texts = [params["text"] for params in two_owners.request.sends()
                 if str(params["chat_id"]) == str(CONNECTIONS[connection])]
        assert len(texts) >= 2  # Settings and the chat's panel


@pytest.mark.asyncio
@pytest.mark.parametrize("value", ["@owner", "0", "-1000", "1000 2000", True, [OWNER]])
async def test_a_value_that_is_not_a_user_id_serves_nobody_and_says_so(plugin, two_owners, caplog, value):
    core = two_owners.setting(value)
    assert "business_owner_id is not a Telegram user ID" in caplog.text  # logged at start too
    before = saved(plugin)
    caplog.clear()

    for connection in CONNECTIONS:
        await deliver(plugin, two_owners.app, *everything(two_owners.app, connection))

    assert "business_owner_id is not a Telegram user ID" in caplog.text
    assert {method for method, _params in two_owners.request.calls} == {"getMe", "getBusinessConnection"}
    assert two_owners.boundary.stt == [] and saved(plugin) == before
    core.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_failed_owner_lookup_skips_the_message_and_not_the_next_one(plugin, two_owners, caplog):
    core = two_owners.setting(OWNER)
    two_owners.failing.add("business-own")

    # The sender is the owner, but only Telegram's answer about the connection counts.
    await deliver(plugin, two_owners.app, business(two_owners.app, "business-own", 11, sender=OWNER, **VOICE))
    assert two_owners.boundary.stt == []
    core.assert_not_awaited()
    assert "its owner is unknown (lookup_failed:" in caplog.text and "business-own" not in caplog.text

    two_owners.failing.clear()
    await deliver(plugin, two_owners.app, business(two_owners.app, "business-own", 12, sender=OWNER, **VOICE))
    assert len(two_owners.boundary.stt) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [OWNER, "@owner"])
async def test_listed_groups_do_not_depend_on_the_setting(plugin, two_owners, value):
    two_owners.setting(value)

    await deliver(plugin, two_owners.app, group_update(two_owners.app, sender=person(STRANGER)))

    assert len(two_owners.boundary.stt) == 1
    assert [params["text"] for params in two_owners.request.sends()] == [f"🎙️ {SPOKEN}"]


@pytest.mark.asyncio
async def test_a_stranger_cannot_close_settings_for_the_owner(plugin, two_owners):
    two_owners.setting(OWNER)
    await deliver(plugin, two_owners.app, business(two_owners.app, "business-own", 11, text="A made-up plan"),
                  business(two_owners.app, "business-foreign", 12, text="A made-up plan"))

    assert plugin._dossier_panel.manages_global(OWNER, "business-own") is True
    assert plugin._dossier_panel.manages_global(STRANGER, "business-foreign") is False


@pytest.mark.asyncio
async def test_after_a_restart_the_dossier_worker_still_knows_the_served_owner(plugin, two_owners):
    two_owners.setting(OWNER)
    await deliver(plugin, two_owners.app, business(two_owners.app, "business-own", 11, text="A made-up plan"))

    plugin._history_support._OWNER_CACHE.clear()  # the worker has no bot to ask

    assert plugin._chat_settings.pause_reason("business-own", CHATS["business-own"], "dossier") is None


@pytest.mark.asyncio
async def test_a_foreign_chat_in_history_gets_no_alert_and_no_new_record(alerts, monkeypatch):
    history, bot = alerts._history_support, test_deletion_alerts.AlertBot()
    alerts._deletion_alerts.bind(bot)

    async def observe(update, seconds):
        return await history.observe_ptb_update(update, bot=bot, now=BASE + timedelta(seconds=seconds))

    assert await observe(make_business_text_update(text="A made-up plan", message_id=77, update_id=1, date=BASE), 0)
    assert await observe(make_deleted_update(message_ids=(77,), update_id=2), 2)
    monkeypatch.setattr(history, "get_config", {"business_owner_id": STRANGER}.get)

    history.maintain_history(now=BASE + timedelta(seconds=30))
    await test_deletion_alerts._settle()

    assert bot.sent == []
    assert not await observe(make_business_text_update(text="More", message_id=78, update_id=3, date=BASE), 40)


def test_import_refuses_a_chat_of_another_owner(enabled_history, monkeypatch, tmp_path):
    module = enabled_history
    module._transcription_modes.default_store().bind_connection("business-foreign", str(STRANGER))
    monkeypatch.setattr(module._history_support, "get_config", {"business_owner_id": OWNER}.get)
    export = tmp_path / "result.json"
    export.write_text(json.dumps({"type": "personal_chat", "id": 660703, "name": "Contact", "messages": []}))

    code, out, _err = dossier_helpers.cli(module, "history", "import", export, "--chat", 660703,
                                          "--connection", "business-foreign")

    assert code == 1 and "business_owner_id is set" in out


@pytest.mark.asyncio
async def test_the_dossier_worker_reads_only_the_served_owners_chats(dossier_plugin, dossiers, monkeypatch):
    ds, rows = dossiers, [(1, "in", "A made-up plan", 60), (2, "out", "Agreed", 50)]
    await seed(dossier_plugin, 991, "casey", rows, business_id="business-own")
    await seed(dossier_plugin, 992, "robin", rows, business_id="business-foreign")
    dossier_plugin._history_support._OWNER_CACHE.clear()  # a restart: only stored bindings name owners
    store = dossier_plugin._transcription_modes.default_store()
    store.bind_connection("business-own", str(OWNER))
    store.bind_connection("business-foreign", str(STRANGER))
    monkeypatch.setattr(dossier_plugin._history_support, "get_config", {"business_owner_id": OWNER}.get)

    cycle(ds, FakeLlm(quote_first, quote_first))

    assert dossier_helpers.read_dossier(ds, 991, business_id="business-own")
    assert dossier_helpers.read_dossier(ds, 992, business_id="business-foreign") is None
