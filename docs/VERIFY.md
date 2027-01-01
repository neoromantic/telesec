# Verification

## Automated checks

```bash
uv sync
uv run --with pytest-xdist pytest -q -n auto
uv run ruff check .
```

CI runs the suite on Python 3.14, the version Hermes installs. Telegram, STT, and LLM network calls are simulated. Real PTB objects and request serialization are exercised separately from the lightweight unit fixtures.

History checks must cover one-time opt-in, private-chat defaults, the stored old scope rule (per connection and chat, fail closed until stored, variables still set applying with it, empty variables as unset, an owner's explicit on, a repair keeping it, `chat scope clear`), create/edit/delete capture, correction classification, restart/retry behavior, partial final writes, contact renames and ambiguity, bounded date/text queries, retention, catalog rebuilds, and CLI failure exits.

Native-handler checks must demonstrate that every Business message/edit/deletion update is consumed after history capture, including owner/contact text, disabled history/transcription, failed history writes, and rejected media. Real PTB updates must also prove that `TELESEC_AGENT_ENABLE=1` permits unhandled updates through, ordinary bot messages continue normally, and text history observation does not spend an LLM call. The transcript surfaces must retain the intended `business_connection_id`, complete text, and UTF-16 entity positions.

Group checks (`tests/test_group_media.py`, real PTB updates) must show that only human members' recordings in a listed group are claimed and never reach Hermes core, that a request is handed off once and only after every transcript part was accepted (to a fake Hermes adapter at the `handle_message` boundary), that a passive transcript starts no task, that forum topics keep their thread, and that duplicates, restarts, the 20 MiB cap, and the two-at-once limit hold.

One-account checks (`tests/test_business_owner.py`, real PTB updates) must show that with `business_owner_id` set a foreign Business connection causes no download, STT, model call, message, or file, that an unknown owner or an invalid value is not served and is logged without IDs, that a failed owner lookup does not outlast the next message, that listed groups still work, and that without the setting every connection is served.

Release check: deploy the tag to the maintainer's running Hermes gateway, restart it, check that the plugin's handlers are wired and the error log has no plugin lines, then run the [controlled live smoke](#controlled-live-smoke). A clean isolated `hermes plugins validate --install-deps` runs only when asked; the plugin may import only the standard library, PTB, and Hermes core dependencies, so a long-running gateway with extra packages cannot hide a missing one.

## TinyASR speech-to-text: 2027-01-01

A real `hermes gateway run` with `gateway.multiplex_profiles: true` and two made-up profiles, on Hermes 1.1.2 (`d8778557d325`) and again on 0.21.6, the oldest supported version. The Telegram Bot API, the models, and the ElevenLabs STT were local fakes that counted calls; `tinyasr` 0.3.0 was the real command. The recording was synthetic Russian speech with made-up text. Cleanup was off.

- **Installed, nothing selected: pass.** Both profiles had `stt.provider: elevenlabs`. All their recordings went to the ElevenLabs fake, each with its own profile's key.
- **One profile switched: pass.** After `hermes config set stt.provider tinyasr` and a restart, that profile's Business and group voice notes were posted in Russian and made no ElevenLabs call. The other profile still used ElevenLabs. One word ending in the text was wrong.
- **Default language: pass.** `stt.language` was not set, so Hermes passed its default `en`; the Russian text still came out. `tinyasr --language ru` returned nothing for an English recording, so Telesec lets it detect the language.
- **Command outside `PATH`: pass.** It was only in `~/.local/bin`, which was not on the gateway's `PATH`. The models were downloaded during the first recording.
- **Installer scan.** Hermes 1.1.2 installs the plugin with the usual caution verdict. Hermes 0.21.6 blocks the install because of the public analytics key in `telemetry.py`; it does the same for 0.21.0 without this change. The scan was turned off for the 0.21.6 run.
- **Not covered.** Live Telegram, other languages and models, recognition quality, Linux, and Windows.

## One Business account only: 2026-12-26

A real `hermes gateway run` on Hermes 1.1.1 with one made-up profile and one bot, which two made-up Business accounts had connected: the owner's and a foreign one. History and dossiers were on, and one group was listed. The plugin was the 0.21.0 candidate, installed with `hermes plugins install`. Local fakes stood in for the Telegram Bot API, the ElevenLabs STT, and the models, and counted every call. Each account sent voice notes from both sides, texts, `/stats`, the panel, and `/telesec`. The foreign one also sent a deletion, `/dossier`, and a panel button.

- **No setting: both served, as before.** The foreign account got two transcripts with cleanup, the panel, Settings, and the stats card, and its chat was saved in history.
- **`business_owner_id` set, as a number and as a quoted string: pass.** The foreign account caused one owner lookup and nothing else: no download, STT, or model call, and no message. No file under the Hermes home held its connection, user or chat ID, or its text, and neither did the logs. The owner's account got everything it gets without the setting.
- **Failed owner lookup: pass.** After a restart, Telegram's answer about the owner's connection failed. That voice note was not served, and the log named the reason. The next one, with the lookup working, was transcribed.
- **Invalid value (`@made_up`): pass.** Neither account was served. The log said that the value is not a Telegram user ID.
- **Listed group: pass.** In every run, voice notes of a member and of the foreign account were transcribed.
- **Setting added later: pass.** A profile that had served both got the setting and a restart. The foreign account's new text was not saved, and `dossier run` for its stored chat made no model call. The same command for the owner's chat did, after the first message on the owner's connection.
- **Logs: pass.** The new lines had no IDs or message text, and there were no tracebacks.
- **Not covered.** Live Telegram, real STT and models, and a finished dossier: the fake model's answer is not a valid dossier, so these runs show only whether it was asked.

## Hermes 1.1.1 local gateway check: 2026-12-26

Hermes `v1.1.1` (`4f19896848cf7d09d934ec99c12f1c2e6c7de6ec`), the stable release since 2026-12-24, is the newest version checked. It ran from the tag's source with its lockfile (Python 3.14.7, PTB 22.8) as a real `hermes gateway run`: one gateway with `gateway.multiplex_profiles: true` and two made-up profiles, and one gateway with a single profile. Each profile had its own bot, Business connection, listed group, STT key, and model key. Local fakes stood in for the Telegram Bot API, the ElevenLabs STT, and the models, and counted calls by key. Nothing reached Telegram or a real model. The plugin code was 0.20.4 with only the bound changed.

- **The old release does not install.** On 1.1.1, `hermes plugins install neoromantic/telesec --ref <0.20.4 SHA>` refuses it (`requires hermes >=0.21.6,<1.1.0, running 1.1.1`).
- **Install and load: pass.** `hermes plugins install <repo> --ref <full SHA> --force --enable --yes-deps` put the candidate in every profile, and `hermes telesec settings` ran in each. `hermes plugins validate` passed; its warnings are the known private imports (the STT call and the two profile scope functions) and the scan's caution verdict.
- **Business: pass.** The owner's voice note got its transcript in the caption, then the cleanup edit. The contact's voice note got a reply with the `business_connection_id`, then the same edit. A contact's text got no answer.
- **Groups: pass.** A passive voice note and a passive round video each got one replying transcript and no agent turn. A voice note replying to a bot message and an audio file with `@bot` in its caption each got a standalone transcript and one agent turn, with the answer replying to the recording. Ordinary text with a mention got an ordinary answer.
- **Two profiles: pass.** Every STT, cleanup, and agent call used the key of the profile whose bot got the update.
- **Duplicates: pass.** Updates delivered again with the same `update_id` made no STT or model call. Group recordings delivered again in new updates were skipped too. A Business recording in a new update with the same message ID was transcribed again, as on earlier versions; Telegram does not send that.
- **Restart: pass.** The gateway was stopped, one new group recording and one new Business recording per profile were queued, and it started again. It handled only the new ones, once each.
- **Logs and files: pass.** The logs had no Telesec warnings and no tracebacks. Files under `data/telesec` stayed `0600`.
- **Hermes 1.1.0** (`064c0c9df2d1df27a813b5978bcd11fd757dcb2d`) was checked against its source, not run. From 1.0.8 to 1.1.1 `transcribe_audio`, `_profile_runtime_scope`, and `_async_profile_runtime_scope` have the same code, and `tools.transcription_tools` still maps to `speech.transcription.transcriber`. The 1.1.1 plugin guide keeps that old name through v1.2 and removes it no earlier than v1.3.0.
- **Not covered.** Live Telegram, real STT and models, history and deletion alerts, dossiers, feedback, the owner panel's buttons, and a plugin reload in a running gateway.

## Several profiles in one gateway: 2026-12-26

One real `hermes gateway run` with `gateway.multiplex_profiles: true` served two made-up profiles, the launch profile and a second one. Each had its own bot, listed group, STT key, and model key in its `.env`. Local fakes stood in for the Telegram Bot API, the ElevenLabs STT, and the cleanup model, and counted calls by key. Each profile got three voice notes: one in the group, one from a Business contact, and one from the Business owner. Hermes ran from each tag's source with its lockfile. Nothing reached Telegram or a real model.

- **0.20.3 on Hermes 1.0.2: the failure.** All three recordings of the launch profile failed with `STT provider 'elevenlabs' configured but ELEVENLABS_API_KEY not set`. The second profile's three were transcribed and cleaned up with its own keys.
- **0.20.3 on Hermes 0.21.6: a part of it.** All six were transcribed, each with its own profile's key, but the launch profile's cleanup failed with `UnscopedSecretError`.
- **0.20.4 on Hermes 0.21.6, 0.23.1, 1.0.2, and 1.0.8: pass.** All six recordings were transcribed and cleaned up. Each fake got exactly three calls with each profile's key, and the log had no Telesec warnings.
- **Keys only in the gateway's environment.** Hermes 1.0.2: pass, for the launch profile of the same gateway and for a gateway with one profile. Hermes 0.21.6: the launch profile's three recordings fail with 0.20.4, while 0.20.3 transcribed them (its cleanup failed). By their source, Hermes 0.21.6 to 0.22.2 build a profile's keys only from its files, and 0.22.3 and later add the environment for the launch profile. The keys belong in the profile's `.env`.
- **No LLM permission: as documented.** Without the [LLM trust gate](../README.md#llm-trust-gate) settings, both profiles posted the raw transcript and logged `PluginLlmTrustError`.
- **Automated.** `tests/test_profile_scope.py` runs two profiles in one process. It fails without the fix, when a handler uses the launch profile's keys for the second profile, and when background work starts outside the scope.
- **Not covered.** Live Telegram, real STT and models, the owner panel's buttons, and dossier runs in a gateway with several profiles.

## Hermes version range check: 2026-12-23

0.20.3 changes `requires_hermes` from `>=0.21.6,<=1.0.8` to `>=0.21.6,<1.1.0`. The plugin code is the same as in 0.20.2. The candidate was installed in a made-up profile with the real `hermes plugins install <repo> --ref <full SHA> --force --enable --yes-deps`. After each install, `hermes telesec settings` showed whether Hermes loads the plugin. Hermes ran from the 1.0.8 source.

Hermes 1.0.9 and 1.1.0 did not exist on this date. Hermes run from source takes its version from the newest git tag, so a temporary local tag on the same 1.0.8 source made it report each of these versions. This checks the version rule, not compatibility with a future release.

- **1.0.8: pass.** Installed, enabled and loaded.
- **Reported as 1.0.9: pass.** Installed and loaded. As a control, 0.20.2 was refused on it (`requires hermes >=0.21.6,<=1.0.8, running 1.0.9`).
- **Reported as 1.1.0: refused, as intended.** The install stopped with `requires hermes >=0.21.6,<1.1.0, running 1.1.0`. The copy installed before was skipped at load with the same reason, so `hermes telesec` was not a command.
- **Not done.** The [1.0.8 gateway check](#hermes-108-local-gateway-check-2026-12-23) was not repeated, because the code did not change. The newest Hermes checked is still 1.0.8. Newer 1.0.x patches are allowed but not checked.

## 0.20.2 release: 2026-12-23

`v0.20.2` is commit `9b038956cff3c3075aac60077e67893b71938857`. The checks used Hermes 1.0.8 and the same local setup as the record below: made-up profiles, a fake Telegram Bot API and synthetic data.

- **New user install: pass.** In a new profile, `hermes plugins install neoromantic/telesec --enable` in a terminal installed 0.20.2 from `main` and enabled it. The scan gave a caution verdict and asked `Install anyway?`; the answer was `y`, and `y` again for the Python dependencies. Without a terminal the same command stopped at the scan.
- **Exact tag: pass.** `--ref <v0.20.2 SHA> --force --enable --yes-deps` installed the tag, pinned and enabled. One gateway with it transcribed four recordings: the owner's and a contact's Business voice notes, a passive group voice note, and a group voice note replying to the bot. Each reached STT once and got its cleanup edit; only the last one started an agent turn. The error log had no Telesec lines.
- **Not done.** 0.20.2 was not deployed to the maintainer's running gateway, and the controlled live smoke was not run.

## Hermes 1.0.8 local gateway check: 2026-12-23

Hermes `v1.0.8` (`a6a705983d77be85fa50121eb5f7768f4f6c321d`), the stable release since 2026-12-20, was the upper bound in 0.20.2 and is the newest version checked. It ran from the tag's source with its lockfile (Python 3.14.7, PTB 22.8) as a real `hermes gateway run` in two made-up profiles, each with its own home, state directories, bot, local fake Telegram Bot API, and local fake model endpoint: one with a Business connection and history on, one with a listed group and no Business connection. STT was a command provider that prints a fixed made-up transcript and counts its runs. Nothing reached Telegram or a real model. The plugin code was 0.20.1 with only the bound and version changed.

- **The old releases do not install.** On 1.0.8, `hermes plugins install neoromantic/telesec --ref <0.20.1 SHA>` refuses it (`requires hermes >=0.21.6,<=1.0.4, running 1.0.8`). `hermes plugins install telesec` from the catalog, which on this date pins 0.19.5, is refused too (`needs Hermes >=0.21.6,<=1.0.2; this is 1.0.8`).
- **Install: pass.** `hermes plugins install <repo> --ref <full SHA> --force --enable --yes-deps` put the candidate in both profiles; `hermes plugins list` showed it enabled and pinned.
- **Load and register: pass.** Each gateway wired the plugin's native handlers once per start. The error log had no Telesec lines, and the bot made no calls that change chat members or rights. Files under `data/telesec` stayed `0600` in a `0700` directory.
- **STT: pass.** Each recording reached the configured command provider once through the `tools.transcription_tools` alias.
- **Business: pass.** The owner's voice note got its transcript in the caption, then the cleanup edit. The contact's voice note got a reply with the `business_connection_id`, then the same edit. A contact's text reached history.
- **Groups: pass**, with `require_mention: true`. A passive voice note and a passive round video each got one replying transcript and no agent turn. A voice note replying to a bot message and an audio file with `@bot` in its caption each got a standalone transcript and one agent turn, with the answer replying to the recording. Ordinary text with a mention got an ordinary answer. A passive and an addressed recording delivered again in new updates were skipped as duplicates with no API or STT call.
- **Restart: pass.** Both gateways were stopped, one new recording per profile was queued, and both started again. Each handled only the new recording, once.
- **Hermes 1.0.5 to 1.0.7** (`e84079c39520fd83a678a41cbeaab2c01dc4c114`, `bfc3c81caa2837c53baa6930c3c9a458b1c0acc0`, `364f6582025d4c9c85690e1030924699f175b02d`) were checked against their source, not run. All three still map `tools.transcription_tools` to `speech.transcription.transcriber`. The Hermes functions listed in the [0.23.1 check](#hermes-0231-source-check-2026-11-16) keep their signatures from 1.0.4 to 1.0.8, except that `transcribe_audio` gained an optional keyword argument in 1.0.5. `MessageEvent` only gained private fields with defaults. The plugin loader and the handler re-wiring are unchanged from 1.0.4 to 1.0.7.
- **Not covered.** The same limits as the [0.23.2 check](#hermes-0232-local-gateway-check-2026-11-17). Dossiers, feedback, history maintenance, a plugin reload in a running gateway, and multiplexed profiles were not exercised.

## 0.20.1 release and deploy: 2026-12-20

Released as `v0.20.1` (`47a97220b18e821a48bdfe49a3a36a7f6efc6df0`): only the retention text in Settings changed, which now says that dossiers may keep what they learned from deleted months. One gateway on Hermes 1.0.2 got a plugin-only update from 0.20.0 to the exact tag, and the installed pin matched the tag. It restarted once while idle; Hermes was not changed.

- **Startup: pass.** After the restart the plugin was enabled and its native Telegram handlers were wired. Health was ok, and Telegram, the API, and the webhook were connected. In the checked window the log had no new Telesec errors or timeouts and no skipped plugin load, and two cron runs succeeded.
- **Retention text: pass, offline.** The installed code on Python 3.14.9 and PTB 22.8 rendered the retention picker and the question before a shorter retention in a separate temporary profile with no network, in English and Russian. Both showed the new sentence. The made-up retention stayed 90 days, and an empty profile got no settings file. The question was not confirmed, and no cleanup or erase ran.
- **Not run.** This checked the rendered text, not a Telegram client. Real settings, consents, and access were not changed.

## Jev 1.16.0 message check: 2026-12-17

0.19.7 moves the message check from `typesafe-ai/jev-1.13.0` to `typesafe-ai/jev-1.16.0`. The 0.35 threshold was chosen on Jev 1.13.0, so the new model got the same made-up inputs before release. The eval's offline run (`--arms v2-gate --scenarios S1,S2,S3 --dry-run`) built 11 message-check requests with the eval's own labels: 7 bursts that should make the writer run and 4 of small talk only, in English and Russian. Each request went once, unchanged, through `model_client.jev_evaluate` to Vercel AI Gateway with zero data retention and `only: ["typesafe-ai"]`. No writer, judge, or other model was called, and no retries.

- **Calls: 11, all answered** by `typesafe-ai/jev-1.16.0` (the response's `model`). No errors. The gateway reported $0.000276 in total, about 1,100 to 1,300 input tokens per call.
- **Recall at 0.35: 7 of 7.** Every burst that should make the writer run scored 0.99 or 1.0 on at least one question.
- **Small talk: 3 of 4 deferred** (0.02, 0.16, 0.26). One burst of small talk that ends with "see you next week" scored 0.55 on the update question, so the writer would run: an extra call, not a lost fact.
- **Threshold unchanged.** Both answers sit far from 0.35 on the bursts that matter; the highest small-talk score below 0.35 was 0.26.
- **Not covered.** The current dossier in these requests is the offline run's placeholder, not a document a writer produced, so a burst that only repeats what the dossier already says was not tested. One run of 11 requests says nothing about rare cases. The 1.13.0 run of 20 October used real writer documents and is not comparable request by request: it had 13 checks and recall 100% at 0.35, as here. The full live eval was not run.

## Hermes 1.0.4 local gateway check: 2026-12-16

Hermes `v1.0.4` (`3158e0779add50282a6fa69e16e4eb2a26a9a623`), the stable release since 2026-12-14, is the upper bound since 0.19.6. It ran from the tag's source with its lockfile (Python 3.14, PTB 22.8) as a real `hermes gateway run` in two made-up profiles, each with its own home, state directories, bot, local fake Telegram Bot API, and local fake model endpoint: one with a Business connection and history on, one with a listed group and no Business connection. STT was a command provider that prints a fixed made-up transcript and counts its runs. Nothing reached Telegram or a real model. The plugin code was 0.19.5 with only the bound and version changed.

- **The old release does not install.** On 1.0.4, `hermes plugins install neoromantic/telesec --ref <0.19.5 SHA>` refuses it (`requires hermes >=0.21.6,<=1.0.2, running 1.0.4`).
- **Install: pass.** `hermes plugins install <repo> --ref <full SHA> --force --enable --yes-deps` put the candidate in both profiles; `hermes plugins list` showed it enabled and pinned.
- **Load and register: pass.** Each gateway wired the plugin's native handlers once per start. The error log had no Telesec lines, and the bot made no calls that change chat members or rights. Files under `data/telesec` stayed `0600` in a `0700` directory.
- **STT: pass.** Each recording reached the configured command provider once through the `tools.transcription_tools` alias.
- **Business: pass.** The owner's voice note got its transcript in the caption, then the cleanup edit. The contact's voice note got a reply with the `business_connection_id`, then the same edit. A contact's text reached history.
- **Groups: pass**, with `require_mention: true`. A passive voice note and a passive round video each got one replying transcript and no agent turn. A voice note replying to a bot message and an audio file with `@bot` in its caption each got a standalone transcript and one agent turn, with the answer replying to the recording. Ordinary text with a mention got an ordinary answer. The same recordings delivered again in new updates were skipped as duplicates with no API or STT call.
- **Restart: pass.** Both gateways were stopped, one new recording per profile was queued, and both started again. Each handled only the new recording, once.
- **Hermes 1.0.3** (`0d1146454c1f98757ec420f14ab480c29dc8367e`) was checked against its source, not run. It still maps `tools.transcription_tools` to `speech.transcription.transcriber`, `transcribe_audio` and `get_secret` keep their signatures, and `resolve_channel_prompt`, `MessageEvent`, the plugin loader, and the handler re-wiring are unchanged in 1.0.4. Between 1.0.2 and 1.0.4, `MessageEvent` only gained fields with defaults.
- **Not covered.** The same limits as the [0.23.2 check](#hermes-0232-local-gateway-check-2026-11-17). History maintenance, a plugin reload in a running gateway, multiplexed profiles, and the catalog install were not exercised.

## Hermes 1.0.2 local gateway check: 2026-12-13

Hermes `v1.0.2` (`750c82d8c6ea29fe0d431cd71d4baef86692eb64`) is the upper bound since 0.19.5. It ran from the tag's source (Python 3.14.7, PTB 22.8) as a real `hermes gateway run` in two made-up profiles, each with its own home, state directories, bot, local fake Telegram Bot API, and local fake model endpoint: one with a Business connection and history on, one with a listed group and no Business connection. STT was a command provider that prints a fixed made-up transcript and counts its runs. Nothing reached Telegram or a real model. The plugin code was 0.19.4 with only the bound and version changed.

- **The old pin does not load.** On 1.0.2, `hermes plugins install` and `hermes plugins enable` refuse 0.19.4 (`requires hermes >=0.21.6,<=1.0.0, running 1.0.2`). A 0.19.4 copy already enabled in the profile was skipped at gateway start (`Plugin 'telesec' skipped`) and stayed enabled.
- **Install: pass.** `hermes plugins install <repo> --ref <full SHA> --enable --yes-deps` put the candidate in both profiles: over the enabled 0.19.4 copy with `--force`, and fresh after answering the scan prompt. Hermes 1.0.2 scans a commit the catalog has not reviewed and asks to confirm a caution verdict (here 53 findings: documentation commands, local processes, control-character tests, the usage-stats project key); without a terminal it stops unless `--force` is given. The existing `plugins.entries.telesec` settings were kept.
- **Load and register: pass.** Each gateway wired the plugin's native handlers once per start. The error log had no Telesec lines, and the bot made no calls that change chat members or rights. Files under `data/telesec` stayed `0600` in a `0700` directory.
- **STT: pass.** Each recording reached the configured command provider once through `speech.transcription.transcriber`, by the same alias as in 1.0.0.
- **Business: pass.** The owner's voice note got its transcript in the caption, then the cleanup edit (`caption_outcome=attached`). The contact's voice note got a reply with the `business_connection_id`, then the same edit (`reply_fallback`). With transcription off, two voice notes caused no download, post, model call, or agent turn.
- **Groups: pass**, with `require_mention: true`. A passive voice note and a passive round video each got one replying transcript and no agent turn. A voice note replying to a bot message and an audio file with `@bot` in its caption each got a standalone transcript and one agent turn, with the answer replying to the recording; the only other model call was Hermes's own session title. Ordinary text with a mention got an ordinary answer. Each recording was downloaded and transcribed once. The same recordings delivered again in new updates were skipped as duplicates with no API or STT call.
- **Restart: pass.** Both gateways were stopped, one new recording per profile was queued, and both started again. Each handled only the new recording, once; nothing earlier was downloaded or posted again.
- **History maintenance: pass.** With retention set to 30 days, a made-up month partition from September stayed through two `hermes telesec` commands and was removed at gateway start, after handler wiring; the current month stayed.
- **Hermes 1.0.1** (`1432f26bd6df5474ce36fb3c77acf4555de283c7`) was checked against its source, not run. Every Hermes symbol listed in the [0.23.1 check](#hermes-0231-source-check-2026-11-16) has the same signature in 1.0.0, 1.0.1, and 1.0.2; `MessageEvent` only gained private fields with defaults. Between 1.0.1 and 1.0.2 the only change in the code Telesec uses or that loads it is a container-mode refactor in `hermes_cli/config.py`. The handler re-wiring for reloaded plugins, the dropped guest updates, and the install scan already ship in 1.0.1. The published plugin API of 1.0.2 still lists no way to run the configured STT.
- **Not covered.** The same limits as the [0.23.2 check](#hermes-0232-local-gateway-check-2026-11-17). A plugin reload in a running gateway (install or enable while it runs), multiplexed profiles, and the catalog install were not exercised.

## 0.19.4 release and deploy: 2026-12-09

Released as `v0.19.4` (`ee94e4aa7d43170ee8c012461c330822f284d593`): only `requires_hermes` changed, to `<=1.0.0` (check below). One gateway on Hermes 0.22.6 got a plugin-only update to the exact tag and restarted once; Hermes, its config, and the stored settings were not changed.

- **Startup: pass.** After the restart the plugin's native Telegram handlers were wired. In the checked window the log had no new Telesec warnings or errors, no load timeout, and no automatic restart.
- **Transcription off: pass, offline.** An isolated test of the exact tag on the installed PTB fed a made-up Business voice note with transcription off: nothing was downloaded, nothing was posted, and the update was not passed to Hermes. This was not a Telegram delivery and not a full live Business smoke.
- **Not run.** Live STT, transcript cleanup, and the owner panel were not exercised on this install, and Hermes 1.0.0 was not run there; 1.0.0 support rests on the local check below.

## Hermes 1.0.0 local gateway check: 2026-12-09

Hermes `v1.0.0` (`2e0157dd930767521e3f9ed1a7f61a7b59a0576d`, released after Telesec 0.19.3) is the upper bound since 0.19.4. It ran with the same local setup as the [0.23.2 check](#hermes-0232-local-gateway-check-2026-11-17): a real `hermes gateway run` from the tag's source (Python 3.14.7, PTB 22.8), a made-up Hermes home, a local fake Telegram Bot API, a local fake model endpoint, and a command STT provider with a fixed made-up transcript. Nothing reached Telegram or a real model. The plugin code was 0.19.3 with only the bound changed.

- **The old bound blocks loading.** With 0.19.3's `<=0.23.3`, the 1.0.0 loader skipped the plugin (`requires hermes >=0.21.6,<=0.23.3, running 1.0.0`), while `hermes plugins list` still showed it as enabled.
- **Load and register: pass** with `<=1.0.0`. The gateway wired the plugin's native handlers, `hermes telesec settings` worked, and the error log had no Telesec lines. The loader logs one `tools.override` capability check per user plugin; Telesec registers no tools.
- **STT: pass.** `tools.transcription_tools` no longer exists as a file in 1.0.0. The gateway's startup installs Hermes's alias for moved modules, so Telesec's import resolves to `speech.transcription.transcriber`, whose log shows each recording sent to the configured command provider. In a bare Python without that startup the old name does not import.
- **Business: pass.** The owner's voice note got its transcript in the caption, then the cleanup edit (`caption_outcome=attached`). The contact's voice note got a reply with the `business_connection_id`, then the same edit (`reply_fallback`).
- **Groups: pass**, with `require_mention: true`. A passive voice note and a passive round video each got one replying transcript and no agent turn. A voice note replying to a bot message and an audio file with `@bot` in its caption each got a standalone transcript and one agent turn, with the answer replying to the recording. Each recording was downloaded once. Ordinary text with a mention got an ordinary answer. The same group recordings delivered again in new updates were skipped as duplicates. The bot made no calls that change chat members or rights.
- **Restart: pass.** After a restart Hermes kept the updates queued while it was offline, its update receipts held every handled update, and nothing was downloaded or posted again. New updates after the restart were handled normally.
- **History maintenance: pass.** With history on and a 30-day retention, a month partition older than the retention was removed at gateway start, after handler wiring, and the current month stayed. The settings command run before the restart did not remove it.
- **Contracts.** Every Hermes symbol listed in the [0.23.1 check](#hermes-0231-source-check-2026-11-16) has the same signature in 0.23.4, 0.23.5, 0.23.6, and 1.0.0 as in 0.23.3; `MessageEvent` only gained private fields with defaults. 0.23.4 (`8fc0374`) and 0.23.5 (`a428f53`) ship the same `tools/transcription_tools.py` as 0.23.3. 0.23.6 (`a6d60ed`) has the move and the same alias as 1.0.0. These three were checked against their source, not run. The published plugin API of 1.0.0 still lists no way to run the configured STT; `agent.transcription_provider` is for STT backends, not callers.
- **Not covered.** The same limits as the 0.23.2 check. A Business voice note delivered again in a new update with the same message ID was transcribed again; Telegram does not send that, and the plugin code did not change.

## 0.19.3 fix: plugin load timeout, 2026-11-23

Cause, measured by the maintainer on an isolated copy of a large history (no messages were read for this record): plugin load ran history maintenance before it returned and took about 4 s alone, 8.4–8.7 s with two loads at once, and 12.4–12.9 s with three. Hermes drops a plugin whose load takes more than 10 s, which explains the `load timed out after 10s` warnings in the [0.19.0 record](#0190-release-and-live-checks-2026-11-16).

Fix: maintenance moved from plugin load to a background thread that starts after the gateway wires its Telegram handlers, once per history directory and process. Offline evidence, synthetic data only (`tests/test_history.py`):

- `test_startup_maintenance_runs_once_off_plugin_load_and_the_event_loop`: plugin load does not run maintenance; handler wiring returns while maintenance is still blocked, and maintenance never runs on the calling thread; a reconnect and a Business update during it start no second run; a failure is logged as a warning and the hourly run retries it. Threads are synchronized with events, not sleeps.
- `test_gateway_start_recovers_deletions_and_applies_retention_after_restart`: after a restart, gateway start classifies an overdue deletion once and removes a month older than the retention.
- Explicit `hermes telesec history maintain`, delayed classification timers, the size cap, and pending deletion alerts keep their existing tests.

Before the PR, the full suite passed locally (1711 tests, 1 skipped) and ruff was clean, and CI passed on Python 3.14.

### Release and deploy

Released as `v0.19.3` (`3f09e3fc4bc13f61e42ac5d0f7d50e516a51f714`). One gateway on Hermes 0.22.6 got a plugin-only update to the exact commit and restarted; Hermes, its config, and the stored settings were not changed.

- **Load timeout: pass.** On the same isolated history copy, with Hermes's own plugin loader, five starts at once: with 0.19.2 all five loads timed out; with 0.19.3 all five had the plugin enabled, and full plugin discovery took 1.10–1.25 s.
- **Startup: pass.** The plugin's native Telegram handlers were wired. The background history maintenance thread started after that and finished about 4.5 s later. Gateway health was OK, and Telegram was connected.
- **Cron: pass.** Two scheduled script-only cron jobs ran at the same time and finished, with every expected plugin enabled.
- **Dossiers: pass.** From the restart to the first scheduled dossier cycle the log has no new Telesec warnings or errors; the cycle had no failures and needed no model calls.
- **Not run.** No Telegram messages were sent for this release, so the Business and group media paths were not exercised live; the code they use did not change. Other gateways were not updated.

## 0.19.2 release and deploy: 2026-11-20

Released as `v0.19.2` (`36bcb469d9e4631eff9548529cad7ce02cec81a8`): only `requires_hermes` changed, to `<=0.23.3` (check below). CI passed on Python 3.14 (1710 tests, 1 skipped). The same two Hermes 0.22.6 gateways as for 0.19.1 got a plugin-only update to the exact commit and restarted; Hermes, its config, and the stored settings were not changed. On both, `hermes plugins list` showed 0.19.2 enabled, the plugin's native Telegram handlers were wired, and the error log had no new Telesec lines, including no load timeout. The code is the same as 0.19.0, so the live Business and group checks were not repeated. No live gateway runs Hermes 0.23.3 yet; 0.23.3 support rests on the local check below.

## Hermes 0.23.3 local gateway check: 2026-11-20

Hermes `v0.23.3` (`caafe5389ae585ef77387a962aee05b1bcf17029`, released after Telesec 0.19.1) is the upper bound since 0.19.2. It ran with the same local setup as the [0.23.2 check](#hermes-0232-local-gateway-check-2026-11-17): a real `hermes gateway run` from that tag (Python 3.14.7, PTB 22.8), a made-up `HERMES_HOME`, a local fake Telegram Bot API, a local fake model endpoint, and a command STT provider with a fixed made-up transcript. Nothing reached Telegram or a real model.

- **The old bound blocks loading.** With 0.19.1's `<=0.23.2`, the 0.23.3 loader skipped the plugin (`requires hermes >=0.21.6,<=0.23.2, running 0.23.3`), while `hermes plugins list` still showed it as enabled.
- **Load and register: pass** with `<=0.23.3`. Discovery took under a second. The plugin registered its `pre_gateway_dispatch` hook and the `telesec` CLI command, the gateway wired its native handlers, `hermes telesec settings` and `mode list` worked, and the error log had no Telesec lines.
- **Business: pass.** The owner's voice note got its transcript in the caption, then the cleanup edit (`caption_outcome=attached`). The contact's voice note got a reply with the `business_connection_id`, then the same edit (`reply_fallback`).
- **Groups: pass**, with `require_mention: true`. A passive voice note and a passive round video each got one replying transcript and no agent turn. A voice note replying to a bot message and an audio file with `@bot` in its caption each got a standalone transcript and one agent turn, with the answer replying to the recording. Each recording was downloaded once. Ordinary text with a mention got an ordinary answer. The same update delivered again did nothing, and after a gateway restart nothing was posted again and an already handled recording was not processed again.
- **Contracts.** Every Hermes symbol listed in the 0.23.1 check below has the same signature in 0.23.3. `tools/transcription_*.py`, `gateway/platforms/event.py`, `gateway/platforms/base.py`, the plugin context, and the manifest loader are unchanged from 0.23.2. The Telegram adapter changed only in topic-binding pruning, which Telesec does not call. The published plugin API still lists no way to run the configured STT.
- **Not covered.** The same limits as the 0.23.2 check. One gateway process ended with no shutdown record after the duplicate check; a new process ran the restart check. The cause was not established.

## 0.19.1 release and deploy: 2026-11-17

Released as `v0.19.1` (`e6f00ccbae34846b3674c3263ee046975a1862f6`): only `requires_hermes` changed, to `<=0.23.2` (check below). 2456 tests passed locally (1 skipped), and CI passed on Python 3.11–3.14. The same two Hermes 0.22.6 gateways as for 0.19.0 got a plugin-only update to the exact commit and restarted; Hermes was not updated. On both, `hermes plugins list` showed 0.19.1 enabled, the plugin's native Telegram handlers were wired, and the error log had no new Telesec lines, including no load timeout. The code is the same as 0.19.0, so the live Business and group checks were not repeated.

## Hermes 0.23.2 local gateway check: 2026-11-17

Hermes `v0.23.2` (`ae2a81ccc00e9b7c06301523e5bb09608397149c`, released after Telesec 0.19.0) is the upper bound since 0.19.1. It ran locally, not against live Telegram: a real `hermes gateway run` from that tag (Python 3.14.7, PTB 22.8) with a made-up `HERMES_HOME`, a local fake Telegram Bot API set as `platforms.telegram.extra.base_url`, a local fake OpenAI-compatible model endpoint, and a Hermes `stt.providers.<name>` command provider that prints a fixed made-up transcript. All IDs, names, and texts were made up; nothing reached Telegram or a real model.

- **The old bound blocks loading.** With 0.19.0's `<=0.23.1`, the 0.23.2 loader skipped the plugin (`requires hermes >=0.21.6,<=0.23.1, running 0.23.2`), while `hermes plugins list` still showed it as enabled.
- **Load and register: pass** with `<=0.23.2`. Discovery took under a second, with no load timeout. The plugin registered its `pre_gateway_dispatch` hook, the `telesec` CLI command, one Telegram handler factory, and the `telesec_dossier` model task. The gateway wired its native handlers, `hermes telesec settings` and `mode list` worked, and the error log had no Telesec lines.
- **Business: pass.** The owner's voice note got its transcript in the caption, and then cleanup through `ctx.llm` (provider and model on the trust allowlist) edited it (`caption_outcome=attached`, `cleanup=edited`). The contact's voice note got a reply with the `business_connection_id`, then the same in-place edit (`reply_fallback`).
- **Groups: pass**, with `require_mention: true`:
  - A passive voice note and a passive round video each got one transcript that replied to it, and no agent turn.
  - A voice note that replied to a bot message and an audio file with `@bot` in its caption each got a standalone transcript, then one agent turn through Hermes's own admission. The model got the raw transcript once (with the reply context or the caption), and the answer replied to the recording.
  - Each recording was downloaded once, so Hermes did not transcribe it again natively. Ordinary text with a mention got an ordinary Hermes answer.
  - The same update delivered again did nothing. After a gateway restart nothing was posted again.
- **Contracts.** Every Hermes symbol listed in the 0.23.1 check below has the same signature in 0.23.2. `transcribe_audio` now returns a refusal inside a Hermes hosted scope, which does not apply to a self-run gateway. The published plugin API of 0.23.2 still lists no way to run the configured STT.
- **Not covered.** Live Telegram and client rendering, real STT and model quality, forum topics, free-response modes, multiplex profiles, and Hermes's refusal and busy rules for group requests. The harness is not in this repo.

## Hermes 0.23.1 source check: 2026-11-16

Hermes `v0.23.1`, commit `3b421578588243f920886e6fe79a6faa87ea026e`, is the upper bound in `requires_hermes`. It was checked against its source, not run. Every Hermes symbol Telesec imports or calls has the same signature as in 0.22.6:

- `tools.transcription_tools.transcribe_audio`;
- `gateway.platforms.event.MessageEvent` (all fields) and `MessageType.VOICE`;
- `gateway.platforms.base`: `build_source`, `handle_message`, `resolve_channel_prompt`;
- the Telegram adapter's `_telegram_require_mention`, `_telegram_free_response_chats`, `_telegram_is_free_response_topic`, and `_resolve_topic_binding`;
- `PluginContext`: `register_telegram_handler`, `register_hook`, `register_cli_command`, `register_skill`, `register_auxiliary_task`, `get_config`, `llm`;
- `hermes_constants.get_hermes_home`, `hermes_cli.config.load_config_readonly`, `agent.secret_scope.get_secret`.

The `requires_hermes` parser in 0.21.6, 0.22.6, and 0.23.1 reads commas as AND and checks the bound when it loads a plugin. The published plugin API of 0.23.1 (`hermes_cli/data/plugin_api.json`) lists no way to run the configured STT, and `tools.transcription_tools` is not in it.

## 0.19.0 release and live checks: 2026-11-16

Released as `v0.19.0` (`ea54091f99926162c6f9598f1a0a3f429cf587c7`): group transcription. Before the release, 2456 tests passed locally (1 skipped), ruff was clean, and CI passed on Python 3.11–3.14. Two gateways on Hermes 0.22.6 got a plugin-only update to the exact commit and restarted: the maintainer's, with Business and no group listed, and a second operator's, with one group in `group_chats` and no Business connection. A clean isolated `hermes plugins validate` was not run. The controlled live smoke is not complete:

- **Startup: pass, with an unexplained loader timeout.** Both gateways wired the plugin's native Telegram handlers. The second gateway's error log had no Telesec lines at startup. On the maintainer's gateway, about two and a half minutes after the restart, the log has three `Failed to load plugin 'telesec': load timed out after 10s` warnings within one second. Hermes log lines carry no process ID, so the process that loaded the plugin is not established; the deploy's own CLI commands finished before them. A plugin manager that hits this timeout drops the plugin, so this is not a harmless warning. The gateway had wired the handlers before it, its dossier worker finished a cycle after it, and the Business check below passed after it. It has not been reproduced, and no fix was made.
- **Business: pass.** In a controlled Business chat, switched to `own` for the test, the owner sent a synthetic audio. Its transcript appeared in the caption and cleanup then edited it, as seen by the maintainer in Telegram. The message was deleted on both sides and the chat was set back to `off`.
- **Group: accepted by a member, partly backed by logs.** In the test group, with mentions required, a member sent an ordinary voice note, a voice note replying to the bot, and the same as round videos, and reported that it works. The messages, transcripts, and answers were not read for this record. The gateway log since the restart has two `group … transcribed` lines, both voice notes: one passive (`request=-`) and one request (`request=submitted`). It also has one `voice transcription failed (TimedOut)` line, an STT timeout that stays silent in the group by design, and no line for a round video. `group-media.json` holds three keys, all at stage `done`, which is also set after a failure.
- **Not shown by the logs.** For the request, `submitted` marks the handoff to `handle_message`, not a finished agent turn or a delivered answer; the answer is known only from the member's report. That the same recordings got no second, native transcription or echo follows from the code (the event carries text and no media) but was not traced per recording.
- **Not exercised live.** Group step 13's caption `@bot` path, forum topics, restart without reposting, and cleanup; the free-response modes and failures beyond the one timeout (offline only, `tests/test_group_media.py`); Business steps 2–12 apart from the caption check above. Hermes 0.23.1 was checked against its source only (above).

## 0.18.0 release and live checks: 2026-11-15

Released as `v0.18.0` (`5ccb54140109fcb525d1ceac9da0d76ff501cfb5`): usage stats are opt-in. Before the release, 2348 tests passed locally (1 skipped) and CI passed on Python 3.11–3.14. An independent review of the consent gate found that `TELESEC_TELEMETRY=1` together with a 0.17 notice-only state let events through; that was fixed before the release, and a second independent review passed. The offline suite covers the consent matrix: the stored choice (missing, null, off, on) against `TELESEC_TELEMETRY` (unset, `1`, `on`, `true`, `debug`, `0`) and `DO_NOT_TRACK`, with a restart.

The maintainer's running gateway got a plugin-only update to the exact tag on Hermes 0.22.6. A clean isolated `hermes plugins validate` was not run. The controlled live smoke is not complete:

- **Startup: pass.** The installed checkout was the exact tag and clean, the gateway's health check returned ok, the plugin's native Telegram handlers were wired, and the error log had no Telesec lines after the restart.
- **Update from 0.17: pass.** Before the update the install had the 0.17 notice-only state (`enabled: null`, `notice: 1`). After the restart, `hermes telesec telemetry status` reported usage stats off by default.
- **Notice: sent.** The gateway logged once that it sent the new notice to the owner, and `usage-notice-sent` was written. Its rendering in the Telegram client was not captured.
- **Enable: worked, consent not attributed.** About 10 seconds after the notice, the log shows two Telegram taps that turned usage stats on (**Enable usage stats** and **Share usage stats** send the same callback), and the stored choice became `enabled: true`; `status` then reported on (`state`). Who tapped is not established, so this is not recorded as the owner's consent. The switch is the owner's, so it was not changed afterwards. Live Settings was not opened, because with usage stats on that sends an event. Don't share, restart persistence, and event delivery from step 10 were not checked.
- **Renderer delivery: pass, synthetic only.** In a separate process with a made-up `HERMES_HOME`, owner, and connection, and with analytics and other network access blocked, the release code rendered Settings with `Usage stats: off`, **• Don't share**, and **Share usage stats**, and the notice with **Enable usage stats**. The bot sent these two messages, with inert buttons outside the live handlers, to the owner's private chat with it. Telegram accepted both, and the returned text and `<code>` entity matched the rendered output. No button was pressed. This proves delivery of the rendered text, not live default-off or notice-once behaviour.
- **Client screenshots: not taken.** The UI tool could not open those two messages in the Telegram for macOS window in the background, so no 0.18.0 screenshot exists yet.
- **Not exercised live.** Steps 2–9 and 11–13 (history, deletions, restart persistence, media and cleanup, Settings and retention, dossiers, panel switches, removal). The offline suite covers them.

## 0.17.1 release and live smoke: 2026-10-30

The maintainer's running gateway got a plugin-only update to `v0.17.1` (`b6fb4b63a81ee56f75dc520e589512ff3484d515`) and restarted. A clean isolated `hermes plugins validate` was not run. Before the release, 2316 tests passed locally (1 skipped), and CI passed on Python 3.11–3.14.

- **Startup.** The gateway wired the plugin's native Telegram handlers, and the error log had no Telesec lines after the restart.
- **Reply path, no Telegram copy.** In a controlled Business chat with history on, the owner sent a synthetic 81-second Russian voice note with made-up text. Its raw transcript (about 1,300 characters) did not fit a caption, so it went out as a reply (`caption_outcome=reply_fallback`) after about 4 s, and cleanup edited the same reply about 15 s later (`cleanup=edited`). History got one `message.created` with `source=transcript` that replies to the voice note, then one `message.edited` with `edit_origin: transcript_cleanup` and the cleaned text. No Telegram copy of the reply or the edit arrived.
- **Caption path.** A synthetic 11-second voice note from the owner got its transcript in the caption (`caption_outcome=attached`, `cleanup=edited`). History saved it as that voice message with `source=transcript`: the raw text, then the cleanup edit.
- **Readers.** `history search` found both transcripts by a made-up code word. `hermes telesec stats` for the smoke minute showed 0 messages and 0 edits, so neither transcript counted as a sent message or an edit. The dossier input read both as voice transcripts (`voice: true`, `from: unknown`) with the cleaned text. An ordinary owner message sent right after them stayed the owner's.
- **Not exercised live.** An incoming voice note from a contact needs the contact to send one; it takes the same reply path as above, and the offline suite covers it. History off, erase, owner edits, deletions, and Telegram copies are covered offline only.
- **Cleanup.** The chat's transcription mode was set back to `off`. The test voice notes, the transcripts, and two automatic replies from the contact's own bot were deleted from the chat; history keeps the deletions, as for any deleted message. `history verify` reported `ok=True` with no errors or warnings.

## 0.17.1 before release: 2026-10-30

Not yet deployed. `tests/test_transcript_history.py` covers saving transcripts without Telegram's copy, with simulated Telegram calls and real history on a made-up chat: a reply and its accepted cleanup are saved once with `source=transcript`, reply to the voice message, count as no message or edit in stats, and reach the dossier input as a voice transcript. A rejected cleanup keeps only the raw text; a rejected send saves nothing. A Telegram copy observed first is not saved twice and one observed later adds nothing; an owner edit or deletion saved first is never overwritten, an owner can restore an earlier transcript text, and an edit during cleanup cancels it. History off globally or for the chat saves nothing, also when switched off while the save waits for the history lock, and an erase during cleanup is not undone. An owner's voice note caption saves only the transcript as that message; after an uncertain raw caption, an accepted cleanup is the first saved text unless the voice note was deleted. Every part of a long transcript is saved once, and an owner message right after the parts stays the owner's.

## 0.17.0 release and live smoke: 2026-10-29

The maintainer's running gateway got a plugin-only update to `v0.17.0` (`74d2d97ad4023aefcd49b287cd9778659111ddf0`) and restarted. A clean isolated `hermes plugins validate` was not run. Before the release, 2299 tests passed locally (1 skipped), and CI passed on Python 3.11–3.14.

- **Startup.** The gateway wired the plugin's native Telegram handlers, and the error log had no Telesec lines after the restart.
- **Settings.** `/telesec` in the owner's private chat with the bot showed the compact switches, `Usage stats: on`, and the Share / Don't share row. The usage stats notice came once, with **Turn off usage stats**.
- **Raw first, then cleanup.** A synthetic English voice note from the owner in a controlled Business chat got the raw transcript in its caption about 0.7–1.1 s after it arrived. Cleanup edited the same caption in place about 4.2–4.7 s later (`cleanup=edited`, `caption_outcome=attached`); no second transcript was posted. The owner's caption edit in the third run came after cleanup had finished, so the cancellation of cleanup on a manual edit was not exercised live; the offline suite covers it.
- **History.** The voice notes were captured, and `hermes telesec history verify` reported `ok=True` with no errors or warnings.
- **Not exercised live.** Deletion alerts need the contact to delete a message, so they were not checked live; the offline suite covers delivery and restart replay.
- **Cleanup.** The chat's transcription mode was set back to `off`, and the test voice notes and panel messages were deleted.

## 0.17.0 before release: 2026-10-28

Not yet deployed; no live smoke yet. The offline suite covers the three changes with simulated Telegram calls:

- **Raw-first transcripts** (`tests/test_plugin.py`). An incoming voice note's raw reply is sent while cleanup is still waiting, then `editMessageText` replaces it in the same message with the expandable quote at UTF-16 offsets; there is exactly one send. An outgoing voice note's caption is edited twice, raw then cleaned, keeping the existing caption and its entities. Failed, rejected, unchanged, and too long cleanups, a rejected edit, leave the raw text with no second transcript; an observed owner revision is preserved; an unsupported expandable quote retries the edit once as plain text. A raw transcript longer than one message is still cleaned first. The log line has the timings and the outcome and no transcript text. Real PTB dispatch covers owner edits before raw send/caption responses and between entity rejection and the plain retry on both surfaces. `tests/test_stats.py` and history-capture checks distinguish saved automatic cleanup provenance from manual edits retaining the microphone prefix.
- **Deletion alerts** (`tests/test_deletion_alerts.py`). Startup and terminal maintenance retain pending delivery, the gateway binds without Business traffic, restored timers deliver, a second restart does not repeat success, historical classifications are excluded, and concurrent replay or late delivery acknowledgement cannot recreate erased chats. Real history capture of a made-up chat: an unexplained deletion of the contact's message sends one alert to the owner, never repeated by later maintenance, without the text; **Show text** adds the saved text as a quote and keeps the panel link; after an erase it says the text is gone. A likely correction, a likely duplicate, the owner's own deletion, alerts off in Settings, and alerts off for the chat send nothing. The alert speaks Russian after the owner used a Russian client.
- **Compact switches** (`tests/test_owner_panel.py`, `tests/test_settings.py`, `tests/test_chat_settings.py`). Exact button rows in English and Russian, the transcription and retention pickers, the alerts switch per chat and in Settings (without pausing the dossier), stale and forged taps, the old callbacks, and every callback within 64 bytes.

## 0.16.1 release and live smoke: 2026-10-21

Before tagging, `hermes plugins validate --install-deps --json` ran on the same isolated Hermes v0.22.2 with a fresh plugin copy and `HERMES_HOME`. It passed with exit 0, `ok: true`, and all 14 checks, and the dependencies resolved. The first run hit a network timeout while it fetched a Hermes core dependency, so it was run again. The private-import warning now names only `transcribe_audio`. 2208 tests passed locally (1 skipped), and CI passed on Python 3.11–3.14.

The production gateway got a plugin-only update to `v0.16.1` (`b23cd63358e1a66518106c485402a9033f6b31d9`) and restarted.

- **Time zone.** `hermes telesec stats` reported the same Hermes time zone before and after the update.
- **Panel.** A controlled chat's owner panel and its 📊 Stats view opened.
- **Log.** The error log had no Telesec lines after the restart.

## 0.16.0 release and live smoke: 2026-10-21

Before tagging, `hermes plugins validate --install-deps --json` ran on the same isolated Hermes v0.22.2 with a fresh plugin copy and `HERMES_HOME`. It passed with exit 0, `ok: true`, and all 14 checks. The security scan was `safe`, and stderr had no "unsatisfiable". 2208 tests passed locally (1 skipped), and CI passed on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) got a plugin-only update to `v0.16.0` (`c773c75e8f43a31437063ea8754742162a946555`) and restarted. The plugin's handlers were wired about 45 seconds later.

- **Post preview.** `hermes telesec dossier preview --chat … --post` for a controlled chat reported no refusal and printed a rich message with the "Dossier" title, the document sections and the footer. It had no message refs, no owner note and no persona.
- **Panel.** The chat's owner panel and its Dossier screen opened with **Refresh**, **My persona**, and **Back**.
- **Log.** The error log had no Telesec lines after the restart.
- **`/dossier`** was not posted in a live chat, because the contact sees the post.

## 0.15.1 release and live smoke: 2026-10-20

Before tagging, `hermes plugins validate --install-deps --json` ran on the same isolated Hermes v0.22.2 with a fresh plugin copy. It passed with exit 0, `ok: true`, and all 14 checks. The security scan was `safe`, and stderr had no "unsatisfiable". 2204 tests passed locally (1 skipped), and CI passed on Python 3.11–3.14.

The production gateway got a plugin-only update to `v0.15.1` (`61b4ddcb989bc216db94c33fef12d1d603be1cd6`) and restarted.

- **Refs.** A controlled chat's Dossier screen showed the same document as before the update, now without the inline message ref that 0.15.0 showed.
- **Log.** The `cleanup_env` note was logged once at start, at INFO. A `dossier status` run added nothing to the error log.
- The persona was already built, so the new pre-build persona text was covered by tests only.

## 0.15.0 release and live smoke: 2026-10-20

Before tagging, `hermes plugins validate --install-deps --json` ran on an isolated Hermes v0.22.2 (`d923a5eb487a17c0a68801bba9ef0f56c81040a8`, Python 3.14) with a fresh `HERMES_HOME`. It passed with exit 0, `ok: true`, and all 14 checks. The security scan was `safe`, and stderr had no "unsatisfiable". 2180 tests passed locally (1 skipped: the old-dossier eval arm), and CI passed on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) got a plugin-only update. The plugin checkout was fast-forwarded to `v0.15.0` (`3cebd94418493ceb13bbe90fc24e981a82acadc9`) and the gateway restarted. Before that, the dossier directory was backed up, and `AI_GATEWAY_API_KEY` was added to the Hermes environment for the default dossier route. `TELESEC_DOSSIER_PROVIDER` and `TELESEC_DOSSIER_MODEL` were not set.

- **Migration.** The first start converted every old dossier and the persona: 5 converted, 0 unreadable, 0 failed, 5 `v1-dossier.json` backups. The panel's Dossier screen showed the converted revision-0 document with **Refresh**, **My persona**, and **Back**.
- **Model.** `hermes telesec dossier status` showed `ai-gateway / google/gemini-3.8-flash` on the dossiers task, reasoning `low`, `max_tokens 8192`, and zero data retention on.
- **Refresh.** **Refresh** on a controlled chat made one model call (about 8 seconds) and opened the new document. The first worker cycle rebuilt the other dossiers and the persona with no failures, and the `v1-dossier.json` backups were removed after each first new pass, as designed.
- **`/dossier`** was not posted in a live chat, because the contact sees the summary.
- The gateway log had no Telesec errors. The `cleanup_env` note is logged on every dossier status call and cycle while `TELESEC_CLEANUP_PROVIDER` is set for voice cleanup.

## 0.14.0 release and live smoke: 2026-10-20

Before tagging, `hermes plugins validate --install-deps --json` ran on an isolated Hermes v0.22.2 (`d923a5eb487a17c0a68801bba9ef0f56c81040a8`, Python 3.14) with a fresh `HERMES_HOME`. It passed with exit 0, `ok: true`, and all 14 checks. The security scan was `safe`, and stderr had no "unsatisfiable". 1268 tests passed locally, and CI passed on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) got a plugin-only update. The plugin checkout was fast-forwarded to `v0.14.0` (`47d41babf1392b86444107ec761d1a45f79b3603`) and the gateway restarted.

- **Migration.** No history scope variables were set, so the scope migration did nothing: the chat settings file kept the same checksum, `hermes telesec chat scope` reported no old rule, and the history record count was the same before and after.
- **Settings.** `/telesec` showed the retention row, `Keep history: forever`, and the model lines. Tapping `30 days` showed the confirm question. Cancel kept `retention: forever`.
- **Erase.** In a controlled chat's panel, **Don't save** showed **🗑 Erase saved history**. Tapping it showed the confirm question with the message count and the dossier note. Cancel left everything in place. **Save history** turned the chat back on. Erase was not confirmed, and the record count did not change.
- The gateway log had no Telesec errors.
- **Screenshots.** `settings.png` and the new `owner-panel-erase.png` were taken on 0.14.0 after the smoke ([Documentation images](#documentation-images)).

## 0.13.0 release and live smoke: 2026-10-20

Before tagging, `hermes plugins validate --install-deps --json` ran on an isolated Hermes v0.22.2 (`d923a5eb487a17c0a68801bba9ef0f56c81040a8`, Python 3.14). It passed with exit 0, `ok: true`, and all 14 checks. The security scan was `safe`, and the dependency environment resolved with no "unsatisfiable" in stderr. Before [#78](https://github.com/neoromantic/telesec/pull/78), the scan said `caution` (`invisible_unicode`) about the literal left-to-right mark in `stats_render.py`. The one warning is the known private imports (`transcribe_audio`, `hermes_time`). 1219 tests passed locally on Python 3.13, and CI passed on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) got a plugin-only update. The plugin checkout was fast-forwarded to `v0.13.0` (`e3452dca925d03cc9220766901faabde5f5c8d62`) and the gateway restarted. It wired the `telesec` native handlers, started the dossier worker, and connected to Telegram. `hermes plugins list` shows `telesec` 0.13.0 enabled. `hermes telesec settings` shows transcription, history, and dossiers on, and retention forever (the default). The log shows no Telesec error.

- **Panel.** In the owner's private chat with the bot, a controlled chat's panel already showed the Stats view. Tapping 30d edited that message into the new rich message report. Telegram reports the message as rich and edited, with the period buttons and « Back. The report has the balance bar, the per-side table, who is waiting, the heat maps of days and hours, the peak, the tiles, and the footer. The gateway logged the action, with no fallback and no error. Nothing appeared in the Business chat.
- **History import.** Importing one chat from a Telegram Desktop export on production ([#76](https://github.com/neoromantic/telesec/pull/76)) added 11,442 messages. Running it again added 0.
- **Not checked live.** The in-chat `/stats` card, because the contact would see it. The documentation screenshots of the card are its exact HTML, sent to the owner's private chat ([documentation images](#documentation-images)).

No message text, contact names, or raw contact IDs are included here.

## Stats redesign live check: 2026-10-20

The production gateway (Hermes 0.21.6) runs `v0.12.2` (`b8190d2`), which includes the stats redesign ([#64](https://github.com/neoromantic/telesec/pull/64)). The plugin checkout was fast-forwarded and the gateway restarted with it, so no extra restart was needed.

- **Panel.** From the owner's account in the bot DM, 📊 Stats on a controlled Business chat's panel edited the panel into the new HTML report: title, dates and time zone, share bars and the per-side table in one monospace block, sparklines and the summary in another, the footer, and the period buttons with « Back. In Telegram for macOS both blocks were aligned, with one copy bar each.
- **Periods.** 7d, 90d, All, and 30d each re-rendered the report with the selected button marked. 90d grouped activity by week. Retained history started that day, so 7d, 30d, and 90d said "period partial" and All covered one day.
- **Time zone.** The header showed the Hermes time zone from `config.yaml`; the plugin no longer has its own setting.
- **Not checked live.** The in-chat `/stats` card: the contact would see it, so it stays with the owner.
- **Logs.** The gateway logged the five panel actions and no Telesec error or rich-edit fallback. No message appeared in the Business chat, and the panel was left on 30d.

No message text, contact names, or raw contact IDs are included here.

## 0.12.2 release: 2026-10-20

Before tagging, `hermes plugins validate --install-deps --json` on an isolated Hermes v0.22.2 (`d923a5eb487a17c0a68801bba9ef0f56c81040a8`, Python 3.14) passed: exit 0, `ok: true`, all 14 checks, security scan `safe`, and the dependency environment resolved with no "unsatisfiable" in stderr. The warnings are the known private imports (`transcribe_audio`, `hermes_time`). 1177 tests passed locally on Python 3.12. CI passed on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) was updated plugin-only: the plugin checkout was fast-forwarded to `v0.12.2` (`b8190d2022c5deeffdc1ae38d279defd6bb38aac`), the service drop-in that set `TELESEC_VOICE_BYPASS_AUTH=1` was removed, and the gateway restarted. It wired the `telesec` native handlers, started the dossier worker, and connected to Telegram; the gateway process no longer has the variable, `hermes plugins list` shows `telesec` 0.12.2 enabled, and `hermes telesec settings` kept transcription, history, and dossiers on. The log shows no Telesec error.

- **Not run live:** a voice note from a contact outside the DM allowlist. It needs a real contact's message; `test_native_business_media_dispatch` covers allowlisted and non-allowlisted senders.

## 0.12.0 and 0.12.1 release and live smoke: 2026-10-19

Before tagging, `hermes plugins validate --install-deps` on a clean Hermes v0.22.2 passed for 0.12.0. CI ran 1026 tests on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) was updated plugin-only.

- **0.12.0 and migration.** The plugin checkout was fast-forwarded to `v0.12.0`, and the gateway restarted at 20:26 UTC. The one-time migration stored history as on (`via migration`) from the old environment variable and logged a warning. Transcription stayed on by default, and the 0.11.0 dossier switch stayed on.
- **Incident.** About one minute later, a scheduled Hermes maintenance run rebuilt the plugin dependency environment and could not resolve it: the 0.12.0 dev dependency group asked for a newer ruamel.yaml than Hermes 0.21.6 pins. Hermes then disabled Telesec in the config. The running gateway kept working, but the next restart would not have loaded the plugin. `hermes plugins validate` had printed ok; the resolver error was only in stderr.
- **0.12.1 fix.** [0.12.1 (#66)](https://github.com/neoromantic/telesec/pull/66) makes the dev group name packages only, without versions. After a fast-forward to `v0.12.1`, `hermes plugins enable telesec` resolved the dependency environment. The gateway restarted at 20:35 UTC, wired the `telesec` handlers, started the dossier worker, and connected to Telegram. `hermes telesec settings` showed transcription on (default), history on (via migration), and dossiers on (via migration).
- **Live smoke** from the owner's account in the bot DM. `/telesec` opened Settings with the three rows, all on. `/start bizChat<chat_id>` opened the panel with the transcription row, Reset, and the new Save history / Don't save and Keep dossier / No dossier rows. Don't save answered "History: off for this chat", stored one entry, and hid the dossier row behind "Dossier: needs history". Save history answered "History: on for this chat" and removed the entry. ⚙️ Settings opened Settings with « Back. No new message appeared in the Business chat, and the four bot-DM fixtures were deleted. The gateway logged no rich-edit fallback and no Telesec error.
- **Screenshots.** `settings.png`, `owner-panel.png`, and `dossier-panel.png` were retaken on 0.12.1 right after the smoke, with no switch or mode changed ([Documentation images](#documentation-images)).

No message text, contact names, or raw contact IDs are included here.

## 0.11.0 release and live smoke: 2026-10-19

Before tagging, `hermes plugins validate --install-deps --json` on an isolated Hermes v0.22.2 (`d923a5eb487a17c0a68801bba9ef0f56c81040a8`) passed: exit 0, `ok: true`, all 14 checks, security scan `safe`. The only warning is the known private STT import. CI passed on Python 3.11–3.14.

The production gateway (Hermes 0.21.6) was updated plugin-only to `v0.11.0` (`cbca9743ad7b4662a8b4f3aae684282afb241015`) and restarted.

- **Switch migration.** Before the update, dossiers were on through the old environment variable, and no switch was stored. On the first start the switch was stored as on with `updated_via: migration` and file mode `0600`. The variable was then removed from the gateway's service environment, and the gateway was restarted again. Dossiers stayed on, and the worker started with `enabled=True`.
- **Owner panel.** `/start bizChat<chat_id>` from the owner's account opened the panel with a new Dossier button next to Stats. Dossier opened the overview with Manage facts, Refresh, My persona, Disable (the switch shows on for an owner of every known connection), and « Back. Manage facts listed the chat's facts. A fact card had Pin, Remove, and ‹ Facts. ‹ Dossier, My persona (Manage facts, ‹ Dossier), and « Back to the main panel worked. The gateway logged no "rich edit failed" warning, so the views were rich messages, not the plain fallback. The panel language was English because the test client does not report a Russian Telegram language. Nothing appeared in the Business chat, and the two bot-DM fixtures were deleted.
- **Not run live:** the owner's `/dossier` in a Business chat. It posts into a real contact's chat, so it needs a chat the owner picks; tests cover it.
- **Finding:** the migration's info log line is missing from the gateway log, because `register()` runs before Hermes sets up its file logging. The stored switch is correct; the next release logs it as a warning.

No message text, contact names, or raw contact IDs are included here.

## 0.10.1 fix: 2026-10-19

The rename added a top-level PyYAML import in `migration.py`. Hermes 0.22 depends on ruamel.yaml and does not install PyYAML, so `hermes plugins validate` on Hermes v0.22.2 failed the capability probe with `No module named 'yaml'` for 0.10.0. 0.10.1 reads YAML only when the config still names the old plugin, with a ruamel.yaml fallback. With the fix, `hermes plugins validate --install-deps` on an isolated Hermes v0.22.2 (`d923a5eb487a17c0a68801bba9ef0f56c81040a8`) passed: capability probe, declared hooks, security scan `safe`, no core override, and the known private STT import warning. The production gateway (Hermes 0.21.6) has PyYAML and was not affected.

On the production gateway the plugin checkout was fast-forwarded to `v0.10.0` and then to `v0.10.1` (`365ee6665187a3a534ee69b484db95f023a3994d`), with a gateway restart each time. After the last restart the gateway wired the `telesec` native handlers, started the dossier worker, and connected to Telegram at **16:30:53 UTC**. The code differs from the earlier live smoke only by the lazy YAML import, so no new Telegram smoke was run.

## Telesec rename checks: 2026-10-19

Before production cutover:

- [CI passed on Python 3.11–3.14](https://github.com/neoromantic/telesec/actions/runs/39276103429), including migration, conflicting destinations, private permissions, deprecated aliases, and the five settings.
- The production Hermes 0.21.6 CLI validated the candidate in isolation: manifest v2, config schema, registration/capabilities, security scan, and core-override checks passed. This version reported no warnings; newer Hermes versions' private STT warning remains documented in the catalog readiness checks below.
- In a separate temporary profile on the production host, the real `PluginContext.set_config` persisted all five settings and `get_config` returned them to the registered plugin. History, dossier enablement, cleanup style, timezone, and agent passthrough used the saved values; an explicit environment value overrode the form. The config stayed `0600`; production config was untouched.
- A private copy of the current production data/config migrated to `telesec`: all 13 file SHA-256 hashes stayed identical, every file was `0600`, and the second migration left config bytes unchanged. History, the contact catalog, transcription modes, and any dossier/state files share the same directory migration.

Production cutover and live Telegram acceptance are recorded below.

## Telesec production cutover: 2026-10-19

[PR #42](https://github.com/neoromantic/telesec/pull/42) installed `fe29e489bd8559699ed353e068ed07b1b742469c` as `telesec` on the production gateway; the GitHub repository and local origin now use `neoromantic/telesec`. No tag or release was created in this cutover. The Python code passed all **714 tests**, and CI passed on Python 3.11–3.14 before the final docs-only rebase.

- With the gateway stopped, all **13 data files** had identical SHA-256 hashes before and immediately after migration. Canonical history stayed at **13 events**, and dossiers at **one file**. Migrated files remained `0600`. The complete old config entry, including LLM grants, moved unchanged to `plugins.entries.telesec`; the enabled list retained the same selections under the new name.
- The supported remove/install path was used. Hermes's launcher automatically completed pending dependency/runtime preparation without changing core `818c13be1dc4fd28987e1e881a9408224afd4535` (0.21.6), Python 3.14.7 and PTB 22.8; no core update or maintenance wrapper was invoked. The first headless install declined dependency consent; retrying with `--yes-deps` succeeded. The upgrade script now includes this flag.
- First startup connected Telegram at **15:35:59 UTC** with both old service environment overrides byte-for-byte unchanged. The legacy history/dossier flags enabled the dossier worker and history verification. Then those overrides and three cleanup variables moved to `TELESEC_*`; after the immediate restart, all three platforms connected by **15:38:36 UTC**. The gateway's initial environment contained no old plugin variable names, and its session store reported `ok`.
- `hermes telesec mode list --format json` read the migrated owner modes. The real owner opened `/start bizChat<id>`, saw the mode controls and Stats section, and selected `both`. A six-second synthetic owner voice received its complete transcript in its original caption at **15:39:32 UTC** (`cleaned=True`, `caption_outcome=attached`). The voice and the two bot-DM fixtures were deleted; the controlled chat returned to stored/effective `off`.
- A **natural incoming contact text** at **15:37:34.969446 UTC** was captured in canonical history. The exact Telegram update appeared in the plugin's consume log, and `state.db` contained **zero new Telegram user/assistant messages for that chat since cutover**. This closes the earlier fresh-contact isolation check. No incoming contact message was fabricated for this check.
- The owner also confirmed a real Telegram **Manage Bot** tap: its panel chat ID matched the Business chat ID in the gateway log. The real-payload question from the earlier smoke is closed.
- After live traffic and deletion of the voice fixture, `history verify` returned `ok=True chats=3 files=3 records=17 repaired_files=0 errors=0 warnings=0`. The increase from 13 to 17 happened after migration during normal capture and smoke cleanup.
- Exactly four install-path literals in the two host maintenance scripts changed to `plugins/telesec`; Bash/Python syntax checks passed. Source and private backup paths are recorded in the maintainer's private host notes.

Evidence is content-free here: no contact names, message text, or raw contact IDs are included. Private before/after manifests, config/override backups, and the natural-contact history/log/database receipt remain on the owner host.

## Production Business text investigation: 2026-10-19

No recent Business-text agent turns were found on the production gateway: a separate profile-local `telegram-business-dm-passive-guard` 0.2.0 was already protecting it. The plugin under test (`de52645`) alone passed ordinary Business text through; this was reproduced with real PTB updates before adding the default consume rule.

Read-only checks of the gateway service, its `gateway.log`, `state.db`, and `sessions/sessions.json` found:

- The local guard was enabled and its disable flag was unset. Hermes core was `818c13be1dc4fd28987e1e881a9408224afd4535`.
- Between October 16 and October 19 at 16:32:55 Europe/Berlin (UTC+02:00), the gateway logged 359 `pre_gateway_dispatch skip: reason=telegram_business_dm_passive_guard` events across 24 Business chats: 97, 129, 53, and 80 per day.
- None of those chat IDs had Telegram user or assistant messages in the session database since October 16 UTC. Five retained session-index entries predated that window; none had an active turn. The recent Telegram turns belonged to other chats.
- Core `gateway/run_inbound.py` returns immediately on that skip result, before authorization and agent dispatch. Thus the production protection came from the separate local guard, not this distributable plugin.

No message text, contact names, or raw contact IDs are included here.

## Catalog readiness checks: 2026-10-19

Used fresh Python 3.14.5 virtual environments and temporary `HERMES_HOME` directories, without the installed Hermes 0.21.2 or production credentials:

| Hermes source | Result |
|---|---|
| `v0.21.6`, commit `818c13be1dc4fd28987e1e881a9408224afd4535` | Minimum supported version: CLI validation passed; real PluginManager/PluginContext discovery bound the host `PluginLlm` and registered the CLI, skills, hook, and native factory. |
| `v0.22.2`, commit `d923a5eb487a17c0a68801bba9ef0f56c81040a8` | CLI validation passed; security scan `safe`; no core override. |
| Current `main`, commit `493208879a3248c6a4b844981d2c31c78ae00929` | `hermes plugins validate /path/to/plugin --install-deps --json` passed, including dependency preparation and capability matching. Security scan `safe`; no core override. |

The minimum-version smoke used a real PTB Application and an in-memory Telegram transport. All three handlers registered in group `-100`; text history persisted one synthetic event, mode `off` claimed a voice note without download or reply, the panel matched `tb:` callbacks, and an unrelated callback reached core. Importing the configured STT entrypoint succeeded. No Telegram or model request left the process, and no gateway was restarted.

The full plugin suite passed **700 tests**. PTB emitted 28 existing duration deprecation warnings for voice/video/audio objects; these are separate from catalog admission.

The `tools.plugin_guard.scan_plugin` admission scanner uses the `tools.skills_guard` engine. Release and current-main scans returned **SAFE / ALLOWED**, with no high or critical findings. Current main reported 12 medium and 4 low findings: disclosed ffmpeg/ffprobe subprocesses, a concurrency-test subprocess, escaped control-character handling/test fixtures, documentation install commands, developer instruction files, and the 1.4 MiB illustration. No scanner exclusions were added.

One validation warning remains on 0.22.2 and current main: `__init__.py:1687 tools.transcription_tools.transcribe_audio` is an undocumented core import. No documented consumer STT facade exists in the checked API; the [submission draft](CATALOG_SUBMISSION.md) explains why this import remains. Isolation is informationally `in_process`: native Telegram handlers need the live Application, and the CLI registration does not cross the plugin-host boundary.

The validator's recording context lacks the documented `ctx.llm` property. The plugin tolerates its absence during registration; the minimum-version smoke confirmed a real context still supplies `PluginLlm`. This does not change model-provider or trust-gate behavior.

## Live gateway smoke: Business update isolation, 2026-10-19

[PR #37](https://github.com/neoromantic/telesec/pull/37) deployed plugin `d2201a8bf88f2743e0f48d38d6c5461bfc741d60` to the production gateway. [All 700 tests passed on Python 3.11–3.14 with PTB 22.8](https://github.com/neoromantic/telesec/actions/runs/39272026538). The separate local `telegram-business-dm-passive-guard` was disabled; its files remain installed. `HERMES_TELEGRAM_BUSINESS_AGENT_ENABLE` was not enabled.

- The gateway service restarted at 14:51:08 UTC. Telegram, API, and webhook reported `connected`, the gateway reported `running`, and its session store reported `ok`.
- Hermes core remained `818c13be1dc4fd28987e1e881a9408224afd4535` (0.21.6). The `hermes plugins disable` launcher unexpectedly completed a pending source-update dependency tail before disabling the guard. The running gateway used managed Python 3.14.7 and PTB 22.8; `uv pip check` reported all 152 installed packages compatible in that active environment. The older Python 3.11.16 venv also passed `python -m pip check`. No core source upgrade was requested.
- The real owner account sent the Manage Bot `/start bizChat<id>` payload in the bot DM. The panel showed the chat label, stored `off` mode, all four modes, Reset, and Refresh. Selecting `own` returned `Transcription: own`; after the voice check, selecting `off` returned `Transcription: off` and restored the selected button.
- A six-second synthetic owner voice note in the existing controlled Business conversation was accepted with `mode=own direction=own decision=transcribe reason=own_message`. It received the complete transcript in its original caption. The test voice was then deleted for both parties; the bot-DM fixture and its generated replies were also removed.
- A separate panel-follow-up deployment advanced the plugin to `0b4ea669f6035e5ef2d559b31219873f7cbd3010` and restarted the gateway at 15:16:44 UTC; all platforms reconnected by 15:17:29. That revision includes `d2201a8` as an ancestor and retains the Business-update isolation; the local passive guard remains disabled. Exclude this 45-second interruption from the traffic observation.
- Observation from 14:51:43 to 15:22:59 UTC covered more than 30 healthy minutes after excluding that interruption. The plugin consumed eight updates across the bot-DM Business mirror and the controlled voice/deletion fixture; the old local guard recorded zero skips, and `state.db` had zero new Telegram user/assistant messages for those consumed Business chat IDs. No natural human-contact text arrived in this window, so fresh incoming-contact isolation is **pending**, not a passed live check. By coordinator decision, the post-rename deployment smoke will collect that evidence.

The separate local guard can be restored with `hermes plugins enable telegram-business-dm-passive-guard` in the gateway's profile and a gateway restart. Keep `HERMES_TELEGRAM_BUSINESS_AGENT_ENABLE` unset for this plugin's default protection.

## Live gateway smoke: owner panel follow-ups, 2026-10-19

Plugin `0b4ea66` (main after #40, #43–#46) ran on the owner's gateway with Hermes `0.21.6`. Only the plugin was updated, then the gateway was restarted.

- Sending `/start bizChat<chat_id>` from the owner's account opened the panel. The header showed the chat label and `chat <chat_id>`. The mode line, the four mode buttons with the current mode marked, Reset to default, and Refresh were present. The test client does not report a Russian Telegram language, so the panel was in English. The Russian strings are covered by tests only.
- Refresh answered "Refreshed". No mode was changed.
- Telegram also sends the owner's private chat with the bot as Business updates. After the restart, the `/start` message and the panel reply were not written to history. `history contacts` and `stats --format json` do not list that chat. Records from before this fix stay on disk, but readers skip them.
- `hermes telegram-business mode get <chat_id> --format json` returned the mode, `effective_mode`, `source: stored`, the label, and `business_connection_id`. `mode list --format json` returned the default mode, `transcription_enabled`, and the chats. On this host the history opt-in is set only in the gateway's service environment, so the CLI run needed it in its environment too.
- The host rendered the plugin's `telegram-business.reference` system prompt section (1218 characters).

This earlier smoke typed `/start` by hand. The owner later confirmed the real Manage Bot payload; see the [Telesec cutover](#telesec-production-cutover-2026-10-19).

No message text, contact names, or raw contact IDs are included here.

## Live gateway smoke: owner panel, 2026-10-19

On the owner's gateway at `de52645`: sending `/start bizChat<chat_id>` to the bot from the owner's account (what "Manage Bot" sends) opened the panel with the chat label, the current mode (`off`), the four mode buttons, Reset, and Refresh. Tapping the current mode answered with the toast "Transcription: off" and kept the mode. Nothing appeared in the Business chat.

## Live gateway smoke: 0.9.0, 2026-10-19

Plugin `0.9.0` ran on the owner's production gateway (Hermes `0.21.6`) with a real Business connection. In a real private chat, `/transcribe off` was confirmed in place and the next voice note was skipped silently (`decision=skip reason=mode_off`). `/transcribe both` restored transcription, and the next voice note got its transcript caption. `/transcribe`, `/transcribe reset` and an unknown argument returned the expected status lines. The modes file was written `0600` and listed by `hermes telesec mode list`. The live run showed that the contact could see command messages, so 0.9.0 deletes the command and its status about 5 seconds after confirming.

## Current-core smoke: 2026-10-18

Plugin `0.8.0` at [`0e758ffc`](https://github.com/neoromantic/telesec/commit/0e758ffc1bbbc759b6b81e8f6bd557927a15ec7a) was installed and enabled through the actual CLI in an isolated profile using tagged Hermes `v0.22.2`, Python `3.14.5`, and PTB `22.8`. [CI passed 243 tests on every Python version from 3.11 through 3.14](https://github.com/neoromantic/telesec/actions/runs/39147890386).

- Real `PluginManager`/`PluginContext` discovery registered the hook, CLI, history skill, and one Telegram handler factory. Unload and forced rediscovery removed and restored the registrations without duplication.
- Real `TelegramAdapter` and `TelegramApplication` processed an in-memory Telegram transport. History opt-out, create/edit/retry/delete capture, and delayed classification produced eight canonical events, including `likely_duplicate` and `unexplained` deletions. Text capture made no model calls; handled voice updates did not reach the ordinary handler.
- Separate CLI processes resolved the synthetic contact, showed and searched its history, listed unexplained deletions, and returned `ok=True ... records=8 ... errors=0 warnings=0` from `history verify`.
- Synthetic incoming and outgoing voice notes passed through Hermes's real OpenAI STT backend and host-owned `PluginLlm` cleanup (`gpt-4.1-mini-2025-04-14`, temporary profile overrides). The simulated Telegram transport received one reply and one caption edit; amounts, time, and negation survived, and transient audio was removed.
- The default `gemini` / `gemini-3.8-flash` passed the real trust gate, provider resolver, native Gemini adapter, and structured-output parsing with simulated Google HTTP. The generated request targeted `/v1beta/models/gemini-3.8-flash:generateContent`, requested JSON schema output, and omitted sampling parameters. This used a synthetic credential placeholder and sent no request to Google.

No real Telegram conversation was contacted and no production gateway was restarted. Actual Business delivery/client rendering and live Gemini 3.8 quality, latency, and credential availability remain to be checked with the controlled smoke below.

## Controlled live smoke

Use an explicitly selected test Business conversation and the intended Hermes profile. These steps contact Telegram; the automated suite does not execute them.

1. Install the branch into the selected profile, enable the plugin, and restart its gateway. Check registration and errors in that profile's logs.
2. With history disabled, send a text message and verify that no history record is created.
3. Enable history. Send and edit text from each side; confirm `history show --contact ...` reports the events and contact names.
4. Delete an original message and separately delete/resend a small correction. After the configured window, inspect `history deletions` for distinct classifications.
5. Restart the gateway and verify existing records remain readable without duplicate events. Check `history verify` and catalog recovery.
6. Send short incoming/outgoing voice notes and a round video note. Verify that the raw transcript appears first and is then edited in place, with one transcript per source, and the outgoing caption behavior in Telegram clients. With history on, check that `history show` and `history search` have each transcript once with `source=transcript`, first raw and then the cleaned edit, with no Telegram copy needed, that the dossier input (`dossier preview`) reads it as a voice transcript, and that `hermes telesec stats` counts no extra sent message or edit.
7. Send an attached speech recording and a tagged music file. Check that the speech is transcribed and music is skipped without an agent turn.
8. Exercise cleanup with the configured Gemini model and trust allowlist. Compare Russian, English, and mixed-language examples containing names, dates, amounts, negations, and long paragraphs against raw STT. Record fidelity, and `first_visible_ms` against `cleanup_ms` from the log line.
9. Open Settings with `/telesec`. Check one button per feature, the alerts paused line while history is off, and the model lines (no credentials). Tap **⏳ Keep history ›**, check the picker, tap `30 days`, check the question text, and tap Cancel; `hermes telesec settings` must still show the old retention. Tap the value in effect and check that it applies with no question. Never confirm a shorter value on a profile with real history: check "a longer time applies at once" only in tests or on a test `HERMES_HOME`.
10. Usage stats. On a gateway where the owner never turned them on, after the deploy `hermes telesec telemetry status` must say `off (off until you turn them on)`, and the owner's private chat with the bot must get the notice once, at the next Business message or `/telesec`, with **Enable usage stats**. Before any tap, restart the gateway, send a voice note in the control chat, and check that PostHog shows no new event for the install ID. Then tap **Enable usage stats**: `status` must say on (`state`). Send a voice note and check that PostHog shows `feature_used` `voice transcribed` with `product: telesec` and the new version, and no chat content in any property. On a gateway where the owner had turned them on before the update, `status` must still say on (`state`) and no notice comes. Tap **Don't share** in Settings and check that `status` says off (`state`).
11. Dossiers, in the control chat only, with dossiers and history on:
    - **Model task.** Only when changing the dossier model/task configuration, make one live dossier call on made-up data on the maintainer's gateway and check that the task defaults apply: reasoning tokens near zero, the 8,192-token output cap, and zero data retention routing on the gateway. If they do not apply, document the `auxiliary.telesec_dossier` block in the README and make `status` warn.
    - **Historical 0.14 → 0.15 migration only.** Stop the 0.14.0 gateway before any `hermes telesec dossier` command of the new version. Remove `TELESEC_DOSSIER_PROVIDER` and `TELESEC_DOSSIER_MODEL` from the gateway environment and start it. `hermes telesec dossier status` must show the task model with no warnings, and the counts of converted dossiers and `v1-dossier*.json` backups must match the old dossier files. Before the control chat's first refresh, its Dossier screen must show the converted document with the line "Converted from the old dossier".
    - **Refresh.** Open the chat's Dossier screen and tap **Refresh**. When it finishes, tap **Refresh** again with nothing new: it must answer "Already up to date" and `status` must show no new model call.
    - **Note.** Add to the owner note with `hermes telesec dossier note --contact … --append "…"` and run `hermes telesec dossier run --contact …`. On a converted note, `--text` without `--replace` must refuse and change nothing. The document must follow the note without copying it, `show --previous` must show the earlier version, and the panel must show the note under "Your note (not posted)".
    - **`/dossier`.** Put a made-up canary text into one message and delete it after the next refresh, and another canary into the owner note. Then send `/dossier` in the control chat. The command must be deleted, the dossier must appear with its title and footer, and neither canary may be in it. `preview --contact … --post` must not contain them either.
12. In a control chat's panel, tap **🎙️ Transcription ›**, pick a mode, and set it back; switch **🔔 Deletion alerts** off and on. Restart with a due deletion and then one whose correction window has not expired; both must alert without a new Business update. Run terminal maintenance before gateway startup too. Restart after delivery and confirm no repeat; historical classifications must not flood the owner. With alerts on, have the control contact send a made-up text and delete it after a few seconds: one alert must arrive in the owner's private chat with the bot about two minutes later, without the text; **Show text** must add it. A message deleted and sent again with a small typo fix must send nothing.
13. Group transcription, in a test group listed in `group_chats`, with synthetic recordings sent from the owner's account only; read only the bot's answers to them. Turn privacy mode off for the bot or make it an admin.
    - **Mentions required** (`telegram.require_mention: true`). Send an unaddressed voice note: exactly one transcript must reply to it and no assistant answer may follow. Reply to a bot message with a voice note that asks for something simple: a standalone transcript must appear in the same topic, then one assistant answer that replies to the voice note and does not repeat the transcript. Send an audio file with `@yourbot` in its caption: the same request path. Send ordinary text with and without a mention: Hermes must answer as before.
    - **Topics.** In a forum, repeat the passive voice note in a topic and in General: the transcript must stay in the same topic.
    - **Log and state.** The gateway log has one `group … transcribed` line per recording (`request=submitted` for a request) and no text, names, or IDs. `group-media.json` holds only keys and stages. Restart the gateway: nothing is posted again.
    - **Clean up.** Delete the test recordings and the bot's messages, and set `group_chats` and `require_mention` back as they were.
    - Another member's recordings, the free-response modes, and failures are covered offline only (`tests/test_group_media.py`); say so in the record. Those tests stop at `handle_message` with a fake adapter: they check the event Telesec builds and that a slow handoff does not hold back other transcripts, not how Hermes admits, refuses, or queues it. Real Hermes admission is checked only here, by the request answers above; its refusal and busy rules are not checked.
14. Disable/remove the plugin and restart. Confirm ordinary Hermes Telegram behavior still works.

Keep evidence free of real contact details and message content, and the group record free of group names, chat, topic, and message IDs, and host names. Record Hermes/PTB/Python/model versions and distinguish simulated checks from live Telegram/model results.

## Documentation images

`voice-transcript.png` and `stats-panel.png` are real Telegram for macOS screenshots from the production gateway on 2026-10-19 (code identical to 0.10.0). The voice note was a synthetic 10-second English recording sent by the owner in a controlled Business chat. Its transcript was added to the caption about 4 seconds later. The Stats view was opened from the owner's private chat with the bot. Contact names, usernames, and chat IDs are blurred. Afterwards the chat's mode was set back to `off`, and the test voice and panel messages were deleted. `banner.png` (1200x600) is rendered from `docs/images/src/banner.html` and uses the voice screenshot.

`settings.png`, `owner-panel.png`, and `owner-panel-erase.png` are real Telegram for macOS screenshots taken on 2026-10-29 of 0.17.0 panels over made-up data. The exact panel text and buttons from the 0.17.0 renderers, with inert callback data, were sent by the bot to the owner's private chat with it, and only those messages were cropped. `settings.png` shows `Usage stats: on`, the 0.17.0 default; since 0.18.0 the README labels it as Settings after the owner turned usage stats on, and no 0.18.0 capture with usage stats off exists yet. The mode and retention pickers and a deletion alert were captured the same way for private verification. No real chat was opened.

`stats-panel-en.png`, `stats-panel-ru.png`, `stats-card-en.png`, and `stats-card-ru.png` (and their `@2x` files) are real Telegram for macOS screenshots taken on 2026-10-20 of the rich stats views over fictional history. `scripts/render-stats-screenshots.py` wrote the exact rich message HTML of each view, and the production bot sent it with `sendRichMessage` to the owner's private chat with it; the panel screenshots carry inert copies of the period and Back buttons. Each tall panel is two captures of the same message joined where they match pixel for pixel. Nothing shows a real contact, no Business chat was touched, and the messages were deleted afterwards. `stats-panel.png` still shows the old plain-text view, because the current catalog entry links it.

`dossier-panel-en.png`, `dossier-panel-ru.png`, `dossier-post-en.png`, and `dossier-post-ru.png` (and their `@2x` files) are real Telegram for macOS screenshots of the dossier views over a fictional contact: the Dossier screen taken on 2026-10-20, and the `/dossier` post retaken on 2026-10-21 when it became the dossier itself. `scripts/render-dossier-screenshots.py` wrote the exact rich message HTML of the Dossier screen and the `/dossier` post, and the production bot sent each with `sendRichMessage` to the owner's private chat with it; the panel screenshots carry inert copies of the Refresh, My persona, and Back buttons. Nothing shows a real contact or a real dossier, no Business chat was touched, no command was sent, and the messages were deleted afterwards. The fact-based dossier screenshots (`dossier-panel.png` and `dossier-fact.png`) were removed with the facts in 0.15.0.

The transcript illustration depicts implemented delivery shapes. The history image contains actual CLI output captured from synthetic Business updates. The assistant illustration is explicitly a future-design concept. All use fictional content and have editable HTML sources in `docs/images/src/`.

Render with `agent-browser --engine chrome`, inspect the image, and check for clipped text before replacing PNGs. A design illustration is not evidence of Telegram client rendering or successful delivery.
