# Catalog submission

Submitted on 2026-10-19 as [NousResearch/hermes-agent#141648](https://github.com/NousResearch/hermes-agent/pull/141648): version **0.10.1**, pinned to `365ee6665187a3a534ee69b484db95f023a3994d`. The public name is **Telesec**; the manifest name and catalog key are `telesec`, and the repository is `neoromantic/telesec`. The PR has the final body; the notes below are the background for it and for later SHA bumps.

A SHA bump is a new upstream PR that changes `sha` and `version` together. Images in the entry are pinned to the same commit.

References: [catalog policy](https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/README.md), [submission guide](https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/catalog-submission), [plugin API](https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/).

## Catalog YAML

Submitted file `plugin-catalog/telesec.yaml`:

```yaml
name: telesec
title: Telesec
repo: https://github.com/neoromantic/telesec
sha: 365ee6665187a3a534ee69b484db95f023a3994d
description: >-
  Telegram Business secretary: transcribes voice notes, round videos, and speech
  attachments right in the chat, with per-chat controls in Telegram's Manage Bot
  panel, plus opt-in text history, correspondence stats, and contact dossiers.
  Disclosure — audio goes to the STT backend Hermes is configured with (local or
  external); transcript cleanup and opt-in dossiers send chat text through the
  host ctx.llm; runs local ffprobe/ffmpeg (argument lists, no shell) on attached
  audio; opt-in dossiers run a gateway background thread; modes, opt-in history,
  and dossiers are stored 0600 under HERMES_HOME/data/telesec; reads only the
  numeric bot id prefix of TELEGRAM_BOT_TOKEN; no telemetry.
maintainer: neoromantic
tier: community
category: voice
requires_hermes: ">=0.21.6,<1.2.0"
docs_url: https://telesec.sergeybaus.com
version: "0.10.1"
image: https://raw.githubusercontent.com/neoromantic/telesec/365ee6665187a3a534ee69b484db95f023a3994d/docs/images/banner.png
screenshots:
  - https://raw.githubusercontent.com/neoromantic/telesec/365ee6665187a3a534ee69b484db95f023a3994d/docs/images/voice-transcript.png
  - https://raw.githubusercontent.com/neoromantic/telesec/365ee6665187a3a534ee69b484db95f023a3994d/docs/images/owner-panel.png
  - https://raw.githubusercontent.com/neoromantic/telesec/365ee6665187a3a534ee69b484db95f023a3994d/docs/images/stats-panel.png
readme: true
known_issues:
  - Needs in-process plugin mode for native Telegram handlers.
  - Uses the undocumented host STT entrypoint tools.transcription_tools.transcribe_audio.
  - requires_hermes allows Hermes below 1.2.0. The newest Hermes checked is 1.1.2; newer 1.1.x patches are allowed but not checked. NousResearch/hermes-agent#156570 moved that module in 0.23.6, and Hermes keeps the old name importable for pinned catalog plugins.
capabilities:
  provides_tools: []
  provides_hooks:
    - pre_gateway_dispatch
  provides_middleware: []
  requires_env: []
```

## PR body

### Summary

Add **Telesec** as a community voice plugin, version **0.10.1**, pinned to **365ee6665187a3a534ee69b484db95f023a3994d**. I own the plugin repository. This PR adds one catalog YAML file.

The plugin transcribes Telegram Business voice notes, round videos, and speech attachments without a tool-agent turn. Owners control each chat from Telegram's Manage Bot panel. Separate opt-ins enable text history with edits and preserved deletions, deterministic correspondence stats, and evidence-backed contact dossiers plus an owner writing persona.

It uses `ctx.register_telegram_handler`, `pre_gateway_dispatch`, `ctx.register_cli_command`, `ctx.register_skill`, `ctx.register_system_prompt_section` (a short neutral reference, when the host has it), `ctx.on_unload`, and the host-owned `ctx.llm` facade. It registers no agent tools or middleware and does not override Hermes core. All native PTB handlers use group `-100`; owner-panel callbacks match only `tb:`. No catch-all `CallbackQueryHandler` is installed.

**Disclosure:** Telegram Bot API calls download media, resolve Business owners, edit captions, send transcripts and status messages, and answer panel interactions. Audio reaches Hermes's configured STT backend, which may be local or external. Cleanup sends transcript text through `ctx.llm`; opt-in dossiers send retained private-chat text through the same facade. The plugin uses host-owned credentials and has no separate credential store. Local `ffprobe`/`ffmpeg` subprocesses check and normalize attached audio with argument lists and no shell. Transcription runs asynchronously; history schedules classification/maintenance; dossiers use an opt-in gateway background thread. Profile-local storage retains modes and owner mappings, opt-in JSONL text history/contact metadata, and opt-in dossier facts, quotes, revisions, persona, and worker state. Transient media is deleted after processing; stored history and derived data follow the documented retention/removal controls. History defaults to no age pruning and a 1 GiB target for closed partitions. Removing the plugin leaves user data. **No telemetry, analytics, usage reporting, self-updater, or credential-file reads.**

**Undocumented STT dependency:** The only private core import is `tools.transcription_tools.transcribe_audio`. We use it to invoke the user's existing STT configuration, provider selection, credentials, and transcription hooks without implementing a second backend client. `ctx.register_transcription_provider` registers a backend; it does not expose the configured transcription operation to a consumer plugin, and `transcribe_audio` is not a registered tool for `ctx.dispatch_tool`. No documented consumer facade exists in the checked release/API guide. We retain this read-only import, disclose the warning, and would adopt a public host STT facade when available. No Hermes function or registry is replaced or mutated.

**Settings:** The Desktop form exposes history enablement, dossier enablement, cleanup style, timezone, and agent passthrough. The plugin reads them through the documented `ctx.get_config` API under `plugins.entries.telesec.settings`; `TELESEC_*` environment variables override the form. Restart the gateway after changing settings, including dossier enablement, so its background worker starts with the selected state. Advanced scope, retention, and model overrides remain environment variables. There is no telemetry toggle because the plugin has no telemetry.

**Upgrade:** First startup migrates the former runtime ID's data, modes, history/catalog, dossiers, state/cache, and config entry without changing file content or private permissions. A documented script migrates before removing the old name-based installation and installing `telesec`; legacy environment names and `hermes telesec` are deprecated aliases for one release.

**Validator probe limitation:** Hermes v0.22.2's recording context omits the documented `ctx.llm` property. Registration tolerates its absence with `getattr(ctx, "llm", None)`, so the capability probe can finish without model access. Real `PluginContext` supplies the host facade. Missing model access never causes the plugin to create its own client or bypass the host trust gate.

**UI evidence:** real Telegram screenshots of a transcribed voice note, the owner panel, and its Stats view, pinned in the YAML. The voice note is synthetic; contact names and IDs are blurred.

### What it does

- Transcribes Business voice notes, round videos, and speech attachments without an agent turn, with per-chat owner controls.
- Preserves opt-in JSONL text history, including edits and deletions, with contact-first search and export.
- Computes correspondence stats without an LLM or additional stored state.
- Builds opt-in, editable contact dossiers and an owner writing persona with source citations.

Reply drafts and automatic replies are planned, not shipped. PTB takes one matching handler per group; interoperability with other Telegram handler plugins has not been tested.

### Validation

Readiness validation is recorded in [VERIFY.md](VERIFY.md#catalog-readiness-checks-2026-10-19). The 0.10.1 pin passed `hermes plugins validate --install-deps` on an isolated Hermes v0.22.2 with the private STT import warning ([0.10.1 fix](VERIFY.md#0101-fix-2026-10-19)). The catalog CI runs the same check at the pinned commit.

```text
Readiness check, current Hermes main 493208879a3248c6a4b844981d2c31c78ae00929:
hermes plugins validate /path/to/plugin --install-deps --json -> exit 0, ok: true
capability probe: register() ran in isolation
declared tools/hooks/middleware: matches registrations
security scan: safe
no core override: no runtime rebinds of Hermes core
warning: __init__.py:1687 tools.transcription_tools.transcribe_audio is a private core import
isolation: in_process (native Telegram Application required)
plugin_guard / skills_guard: SAFE / ALLOWED; 0 critical, 0 high, 12 medium, 4 low
pytest: 700 passed (28 existing PTB duration deprecation warnings)
Hermes v0.21.6: validation passed; real-context/PTB minimum-version smoke PASS
Hermes v0.22.2: validation passed; security scan safe
```

The plugin security scanner uses `tools.plugin_guard.scan_plugin`, which applies the `tools.skills_guard` engine with plugin-specific treatment of subprocesses, tests, and documentation. A raw skill-directory scan is not the plugin admission check.

The scanner findings are the disclosed local media processes, concurrency-test process, escaped control-character handling/test fixtures, documentation install commands, developer instruction files, and large illustration. No scan exclusions were added. The only admission warning is the STT import disclosed above.

Minimum Hermes version: `0.21.6`, verified with the isolated minimum-version check. Upper bound: below `1.2.0`. Newest version checked: `1.1.2`, run in a local gateway against a fake Telegram Bot API, not live Telegram ([VERIFY](VERIFY.md#tinyasr-speech-to-text-2027-01-01)); newer 1.1.x patches are allowed but not checked. The catalog entry must use the same `requires_hermes`, `version`, and full commit SHA as the release. Python runtime for validation: 3.14.5; PTB: 22.8. No new Python runtime dependencies are declared by the plugin.

## For the next SHA bump

The text above describes the 0.10.1 submission. Since then, unreleased changes need these disclosure updates:

- Bot API: for the owner's `/dossier`, the bot deletes that command (`deleteBusinessMessages`) and posts that contact's stored dossier into the same Business chat (`sendRichMessage`), without the owner note, the persona, refs, or owner-only metadata. When the dossier is behind the chat or the note changed, one ordinary dossier refresh runs first. When it posts nothing, the reason goes to the owner's private chat with the bot.
- Dossier model: the plugin registers its own model task with `ctx.register_auxiliary_task` (`telesec_dossier`, "Telesec dossiers" in `hermes model`) and calls `ctx.llm.complete` with that task only, so dossiers need no `plugins.entries.telesec.llm` trust config. The task defaults to Vercel AI Gateway (`ai-gateway`) with `google/gemini-3.8-flash`, reasoning `low`, an 8,192-token output cap, and zero data retention; Hermes needs `AI_GATEWAY_API_KEY` for it. On a host without the API, or when registration fails, dossiers call that provider and model explicitly, which needs the trust config. The deprecated `TELESEC_DOSSIER_PROVIDER` route does the same.
- Dossier data flow: once dossiers are on, private chat text, the owner note, and the current dossier go to the dossier task; the persona input goes there too. The refresh before a `/dossier` post is an ordinary dossier call. If the dossier model fails, Hermes may retry with the task's fallback chain and then the main model; the plugin cannot turn this off and reports the model that answered.
- Direct model calls: two optional dossier steps, both off by default, call a model directly over `https` with the standard library (`model_client.py`; no redirects, a response size cap): a message check that sends the current dossier and new messages to TypeSafe Jev through Vercel AI Gateway with zero data retention, and fact extraction that sends new messages to Cloudflare Workers AI. They read `AI_GATEWAY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, and `CLOUDFLARE_API_TOKEN` through the Hermes secret scope, never from credential files, and never store or log them. The catalog description and the capabilities need to say so; `requires_env` stays empty because both steps are optional.
- Storage: opt-in dossiers now store one short document per contact with its previous version and the owner note, instead of facts, quotes, and revisions.
- Description: the capability line "Builds opt-in, editable contact dossiers and an owner writing persona with source citations" is out of date. Dossiers are now corrected with an owner note and have no source citations; say "Builds opt-in contact dossiers that the owner corrects with notes, and an owner writing persona".
- Background work: the dossier thread starts on adapter connect even while dossiers are off and then only checks the stored switch every minute; LLM calls happen only after the owner turns dossiers on.
- Settings: transcription, history, and dossiers are switched in Settings in the owner's private chat with the bot (`/telesec` or the panel's Settings button) or with `hermes telesec settings set`, with no restart. The Desktop form keeps only `cleanup_style` and `agent_enable`; `history_enable`, `dossier_enable`, `TELESEC_DISABLE`, `TELESEC_HISTORY_ENABLE`, and `TELESEC_DOSSIER_ENABLE` are gone, and an old value that differs from the default (or a variable that turns off the Desktop history setting) is moved into its stored switch once on first start.
- Commands: the plugin registers a `/telesec` slash command whose handler only answers that Telesec settings are for the Business account owner; the owner's exact `/telesec` in the bot's private chat is claimed by the plugin's handler first.
- Bot API: for the owner's `/stats`, the bot edits that command into a rich-message stats card the contact sees (`editMessageText` with `rich_message` and the `business_connection_id`). When the edit fails, it sends the card with `sendRichMessage`, else a plain-text card or a short notice (`sendMessage`), into the same Business chat, and it deletes the command and the notice (`deleteBusinessMessages`).
- Settings: the Desktop form no longer has `timezone`, and `TELESEC_TIMEZONE` is gone. Stats use the Hermes time zone, else UTC; the CLI still takes `--tz`.
- UI evidence: `stats-panel.png` shows the old plain-text Stats view. Replace it with `stats-panel-en.png` and `stats-card-en.png`, real Telegram screenshots of the new rich views over fictional history.
- Usage stats: the plugin can send usage stats, off by default (opt-in since 0.18.0), over HTTPS to `https://usage.sergeybaus.com`, which passes them to PostHog: `app_installed`, `app_started`, `feature_used` with a name from a fixed list, and `error_occurred` with an error type or code only, at most once a day each, with the plugin version, OS, architecture, Python version, and a random install ID; never message content, names, IDs, paths, or error text. Nothing is sent until the owner turns them on with **Share usage stats** in Settings, the **Enable usage stats** button under the one-time notice in the owner's private chat with the bot, or `hermes telesec telemetry on`; getting or reading the notice, including by an AI agent in a terminal, turns nothing on. The client is the stdlib-only `telemetry.py` (a daemon thread per request, 3-second timeout, one attempt). Off switches: Settings (`/telesec`), `hermes telesec telemetry off`, `TELESEC_TELEMETRY=0`, `DO_NOT_TRACK=1`; it is off in CI and tests. In the description replace "no telemetry" with "opt-in usage stats, off until the owner turns them on". In the Disclosure replace "No telemetry, analytics, usage reporting, self-updater, or credential-file reads." with "Opt-in usage stats with a random install ID, off until the owner turns them on, as described in the README; no self-updater or credential-file reads." In Settings replace the last sentence with "Usage stats are turned on only by the owner, in Settings or with `hermes telesec telemetry on`; `TELESEC_TELEMETRY=0` or `DO_NOT_TRACK` keeps them off; the Desktop form has no setting for them."
- UI evidence: `dossier-panel-en.png` and `dossier-post-en.png` are real Telegram screenshots of the Dossier screen and the `/dossier` post over a fictional contact, if the entry should show dossiers.
- Bot API: transcripts now go out raw first; when cleanup changes the text, the bot edits that same caption or reply in place (`editMessageCaption` or `editMessageText` with the `business_connection_id`) and never posts a second transcript.
- Bot API: deletion alerts. With history on, when a contact deletes a message that no later message explains, the bot sends a short alert to the owner's private chat with the bot, with **Show text** (on the owner's tap, the bot edits the alert to add the deleted text from saved history) and **Chat panel**. They are on by default and switched in Settings, in a chat's panel, or with `hermes telesec settings set alerts` and `hermes telesec chat set <chat> --alerts`. Nothing goes into the Business chat.
- UI evidence: `settings.png`, `owner-panel.png`, and `owner-panel-erase.png` must be the 0.17 compact-switch captures before the entry points at 0.17.0 or later.
- Group transcription (0.19.0): off until the operator lists group chat IDs in `group_chats`. In those groups the bot downloads human members' voice notes, round videos, and audio files, sends transcripts as ordinary bot messages (`sendMessage`, then `editMessageText` after cleanup), and keeps IDs and stages for 24 hours in `HERMES_HOME/data/telesec/group-media.json`. A request is passed to Hermes with `adapter.handle_message(MessageEvent)`, and the trigger settings are read through the Telegram adapter's private getters `_telegram_require_mention`, `_telegram_free_response_chats`, and `_telegram_is_free_response_topic`; both are disclosed as uses of the adapter, which the plugin docs ask plugins to treat as read-only. The description should no longer say Business only, and `known_issues` should name these adapter calls.
- One Business account (0.21.0): the optional `business_owner_id` setting limits the plugin to the Business connections of one Telegram user ID. Without it the plugin serves every Business account that connects the bot; the entry's disclosure should say so.
- TinyASR provider (0.22.0): the plugin registers one speech-to-text provider, `tinyasr`, with `ctx.register_transcription_provider`. Hermes uses it only when the operator sets `stt.provider: tinyasr`; the plugin never writes `stt` settings. When selected, it runs the separately installed `tinyasr` command (GPL-3.0-or-later, none of its code is included) as an argument list with no shell, so audio stays on the host. The command downloads its models on first use. The entry's disclosure should say so.
