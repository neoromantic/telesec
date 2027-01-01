# Telesec

[![CI](https://github.com/neoromantic/telesec/actions/workflows/ci.yml/badge.svg)](https://github.com/neoromantic/telesec/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Usage stats](https://img.shields.io/badge/usage-stats-595b54)](https://www.sergeybaus.com/usage/telesec)

**Telesec — Telegram Business secretary for [Hermes](https://github.com/NousResearch/hermes-agent).** Voice messages, round video notes, and conservatively recognized attached audio files become readable text without a full agent turn. Optional correspondence history preserves text, edits, and deletions for contact-based search. In Telegram groups you list, Telesec also transcribes members' recordings and passes spoken requests to the assistant; [group transcription](#group-transcription) needs no Business account.

[Product demonstration and setup](https://telesec.sergeybaus.com). Telesec is a community plugin and is not affiliated with Nous Research. Something missing, confusing, or broken? [Tell the author](#feedback), even if you found a workaround.

![Telesec in a Telegram Business chat: a client's 0:34 voice message gets a reply with its transcript as an expandable quote, split into paragraphs and a dash list; the owner's own 5-second voice message gets its transcript appended to its caption as a quote and is marked edited.](docs/images/telesec@2x.png)

## Current module: voice transcription

![Real Telegram screenshot: the owner's 10-second voice message in a Business chat with its transcript added to the caption as an expandable quote. The voice was synthetic, recorded for this screenshot.](docs/images/voice-transcript.png)

1. A native Telegram handler intercepts Business `voice`, `video_note`, `audio`, and conservatively identified audio `document` updates before ordinary media processing; generic documents and video are consumed without transcription.
2. Requires a real Telegram Business connection and preserves its `business_connection_id`.
3. Returns `action: skip` so the ordinary auth/agent path does not process the media.
4. Downloads the media transiently and delegates speech recognition to Hermes's configured `transcribe_audio` backend. Attached files must have safe byte/duration metadata, are locally duration-checked when needed, and pass a short mono/16 kHz speech-presence probe before full transcription.
5. Posts the raw speech-to-text at once. For a short outgoing Business message, it appends the transcript to the original voice/video-note caption as an expandable blockquote, retrying the same caption as plain text when Telegram rejects the new entity type. Incoming, expired, or uneditable messages get an expandable Business-scoped reply, with the equivalent plain-text retry.
6. Optionally asks the host-owned `ctx.llm` facade for conservative proofreading or opt-in enrichment with ASR correction, filler cleanup, paragraphing, lists, and long-note titles. Empty output or a catastrophic size change gets one feedback retry.
7. When cleanup returns different text that still fits, edits the same caption or reply in place. Telesec never posts a second transcript. If cleanup fails, times out, returns the same text, or no longer fits, or you edit the transcript yourself meanwhile, the raw text stays.
8. A raw transcript longer than one message is still cleaned first and then posted, in parts.
9. With [history](#correspondence-history) on, saves the transcript Telegram accepted, and its cleanup, to the chat's history. Telegram sends the bot no copy of its own messages, so Telesec saves them itself. Stats do not count a transcript as a message you typed, and dossiers read it as a voice transcript ([voice transcripts](docs/HISTORY.md#voice-transcripts)).

Handled updates are identified from stable Telegram Business connection, chat, update/message, and relationship data, then suppressed in memory for 24 hours. A successful caption edit suppresses the separate transcript reply, so the chat never receives both forms. PTB `BadRequest` is treated as a definite Telegram-side rejection unless it is the recognized `message is not modified` or unsupported-entity case. Failed entity requests are not treated as delivered before their targeted plain-text retry, and ambiguous post-send transport/backend failures suppress the reply fallback unless remote state is verified. The voice pipeline never runs a separate model provider client and never needs its own credentials.

## Group transcription

In a Telegram group or supergroup you list, Telesec transcribes members' voice notes, round videos (circles), and audio files. A recording addressed to the bot becomes a spoken request: Hermes handles it like the member's own voice message. This needs no Telegram Business account. It is off until you list a group.

```yaml
plugins:
  entries:
    telesec:
      settings:
        group_chats:
          - "-1001234567890"
```

Put the list in the Hermes `config.yaml` and restart the gateway. Each entry is a group chat ID, a string or a number. A listed group covers all its forum topics. An empty or missing list turns the feature off. If any entry is not a group chat ID (a negative number), the whole feature is off and the gateway logs one warning. When a group becomes a supergroup, Telegram gives it a new chat ID: Telesec logs a warning, and you need to put the new ID in the list.

The bot must see every message in the group: turn Telegram privacy mode off for it (BotFather → `/setprivacy` → Disable), or make it a group admin.

| Recording | Transcript | Assistant |
|---|---|---|
| Not a request | One transcript that replies to the recording. | Nothing. It never becomes a task and the assistant does not see it. |
| A request | One transcript in the same topic, as its own message. | Hermes handles the request as the member's voice message and replies to the recording. It gets the raw transcript and is told not to repeat it. |
| From a bot, this bot, an anonymous admin, a channel, or an automatic forward | Telesec does nothing. | Hermes handles it as before. |

Which recordings are requests follows the bot's Hermes text settings:

- **Hermes answers every text message here.** This is Hermes's default (`telegram.require_mention` unset or `false`), and also a chat in `telegram.free_response_chats` or a topic in `telegram.free_response_topics`. Then every recording is a request, forwarded ones too, except one whose caption names another bot and not this one. A recording that replies to another member's message may stay unanswered, as such a text may. For passive transcripts of ordinary talk, require mentions.
- **Mentions required** (`telegram.require_mention: true`). Then only an addressed recording is a request: a reply to a message from this bot (a Telesec transcript counts) whose caption names no other bot, or a caption with `@yourbot` or `/command@yourbot`. A forwarded recording, a reply to a forum topic's first message, and mentions of others are not addresses.

Words spoken inside a recording never count, even the bot's name. Telegram apps do not let you add a caption to a voice note or a circle, so a member asks the bot by replying to one of its messages with the recording. An audio file can also carry a caption with `@yourbot`; the request then gets the caption as typed text after the transcript.

Hermes still checks the member's rights when it gets a request, as for their text. A refused request gets no answer, and the transcript stays. Its other group rules do not apply to recordings: `allowed_chats`, `allowed_topics`, `ignored_threads`, wake words (`mention_patterns`), and `guest_mode`. List only groups where the bot should work.

Limits and behavior:

- Voice notes and circles up to 20 MiB, with no duration limit; larger ones are not downloaded. Audio files keep the [attached-audio limits](#configuration) (300 seconds and 20 MiB by default) and the speech check. At most two group recordings are transcribed at once; a long assistant turn does not hold up other transcripts.
- One speech-to-text run per recording, through Hermes's configured STT. Cleanup follows the same switches as in Business chats and edits the posted transcript in place; a transcript longer than one message is not cleaned. The request always uses the raw text.
- A request goes to Hermes only after Telegram accepted every transcript part. If a part fails, or Telesec cannot tell whether it arrived, the request is not sent.
- Failures are silent in the group: no error notices, also with `TELESEC_SEND_ERRORS`. The gateway log gets a line without text, names, or IDs.
- Each recording is handled once. Telesec does not process an edited recording again. `$HERMES_HOME/data/telesec/group-media.json` keeps the bot, chat, and message IDs and the stage of each recording for 24 hours, never text. After a restart, unfinished recordings are marked interrupted and not processed again, so a request cut off by a restart is lost.
- Group messages never reach history, stats, dossiers, or deletion alerts. Per-chat transcription modes are for Business chats only; the transcription switch in [Settings](#settings) covers groups too.

Hermes has no public API to hand a message to the assistant or to read its trigger settings. Telesec builds a Hermes `MessageEvent` and calls the Telegram adapter's `handle_message`, although the Hermes plugin docs describe the adapter as read-only for plugins. It reads `require_mention` and the free-response lists through the adapter's own getters (`_telegram_require_mention`, `_telegram_free_response_chats`, `_telegram_is_free_response_topic`); if they are missing or fail, Telesec assumes mentions are required. A Hermes update can break this. Group transcription is built against Hermes 0.22.6 and tested offline; its live checks are recorded in [VERIFY](docs/VERIFY.md). Business features were run live on 0.21.6 and 0.22.6. For 0.23.1, the top of the allowed range, Telesec was only checked against the Hermes source.

## Settings

Four switches cover all chats: transcription (on by default), history (off by default), dossiers (off by default), and [deletion alerts](#deletion-alerts) (on by default). One more button sets how long history is kept (forever by default). Change them in your private chat with the bot: send `/telesec`, or tap **⚙️ Settings** on any chat's [owner panel](#per-chat-transcription-modes).

```text
Telesec settings · all chats
One chat: Manage Bot in that chat.
Deletion alerts are paused while history is off.
Usage stats: off
Dossier model: ai-gateway / google/gemini-3.8-flash
Voice cleanup: gemini / gemini-3.8-flash
[🎙️ Transcription ✅]
[🗂️ History ❌]
[⏳ Keep history: forever ›]
[📇 Dossiers ❌]
[🔔 Deletion alerts ✅]
[Share usage stats] [• Don't share]
```

Each feature is one button with its emoji and state: tap ✅ to turn it off, ❌ to turn it on.

Settings after the owner turned usage stats on (they are off by default, as in the text above):

![Real Telegram screenshot of Settings in the owner's private chat with the bot over made-up data, after the owner turned usage stats on: "Telesec settings · all chats", Usage stats: on, the dossier and voice cleanup models, then 🎙️ Transcription ✅, 🗂️ History ✅, ⏳ Keep history: forever ›, 📇 Dossiers ❌, 🔔 Deletion alerts ✅, and • Share usage stats / Don't share.](docs/images/settings.png)

Or from the terminal:

```bash
hermes telesec settings
hermes telesec settings --format json
hermes telesec settings set history on
hermes telesec settings set transcription off
hermes telesec settings set retention 90
hermes telesec settings set retention forever
```

A change applies to the next update; no restart is needed. To turn history, the dossier, or deletion alerts off for one chat, use that chat's [owner panel](#per-chat-history-and-dossier); `hermes telesec settings` also counts such chats. Turning dossiers on asks first and names the model that will receive chat text. Dossiers and deletion alerts are built from history, so while history is off they are paused, and Settings says so. Settings speaks Russian when your Telegram app is set to Russian (`Настройки Telesec`).

**⏳ Keep history: forever ›** shows how long saved history is kept and opens a picker: **Forever · 1 year · 90 days · 30 days**, and **‹ Settings** to go back. A shorter time asks first; a longer one applies at once. History is deleted a whole month at a time: once all of a month is older than the chosen time, the next cleanup deletes it, so the current month always stays. The picker and the question say that dossiers may keep what they learned from deleted months; erasing a chat's history deletes its dossier too. Cleanup runs in the background when the gateway connects to Telegram, at most hourly while Business messages arrive, and on `hermes telesec history maintain`. The button stays while history is off, because cleanup keeps running. In the terminal, `hermes telesec settings set retention N` sets any number of days, and the picker shows such a value as its own button (for example `• 45 days`) until you pick another. See [retention and removal](docs/HISTORY.md#retention-and-removal).

The `Usage stats:` line and the **Share usage stats · Don't share** row switch [usage stats](#usage-stats) for this gateway; they are off until you tap **Share usage stats**. While `TELESEC_TELEMETRY=0` or `DO_NOT_TRACK` in the gateway's environment keeps them off, the line names the variable and the row is not shown.

The last lines show the model that writes dossiers (`your main model` when its task follows the main model) and the model that cleans up voice transcripts (or `off`), as configured. They are read-only: choose the dossier model with `hermes model` → Telesec dossiers ([dossier model](#dossier-model)) and the cleanup model in the [configuration](#configuration). A warning line follows the dossier model when its `extra_body` still has the gateway-only `providerOptions` on another provider.

Only an owner of every Business connection the bot knows about can change the switches and retention; another verified owner sees them read-only. Anyone else's `/telesec`, `/telesec` with more text after it, and `/telesec` in a group go to Hermes as usual, where the `/telesec` command only says that Telesec settings are for the Business account owner. Settings are never posted into a Business chat, and a `/telesec` typed in a Business chat never gets an answer there.

Transcription, history, deletion alerts, and retention are stored in `$HERMES_HOME/data/telesec/settings.json`, dossiers in `$HERMES_HOME/data/telesec/dossiers/settings.json`, with `0600` permissions and atomic writes. The files hold only the switches, the retention in days (`0` is forever), and when and how (`telegram`, `cli`, or `migration`) each was set. If `settings.json` becomes corrupt or unreadable, the gateway keeps the switches it last read (transcription on and history off if it never read any) and logs it; Telegram shows an error instead of overwriting it, and only `hermes telesec settings set` backs it up and starts a new one.

Hermes core has more commands than Telegram's "/" menu holds, so `/telesec` is not in the menu by default. To add it, set this in the Hermes config:

```yaml
platforms:
  telegram:
    extra:
      command_menu:
        priority: [telesec]
```

**Upgrade from 0.11.0 or earlier.** `TELESEC_DISABLE`, `TELESEC_HISTORY_ENABLE`, and the Desktop `history_enable` setting are no longer read. On the first start each value that differs from the default (transcription off, history on) is stored once in Settings, and the gateway log says so. The variable still wins over the Desktop setting, as before, so a `TELESEC_HISTORY_ENABLE=0` that overrides a Desktop `history_enable` is stored as history off. A stored choice is never overwritten. A CLI run without the gateway's environment can store only the Desktop setting's value. After that a leftover variable only causes one log warning per start; remove it once you no longer plan to go back to 0.11.0 or older, which read only the variables and the Desktop setting. No manual step is needed: a gateway with history on keeps it on, transcription stays as it was, and dossiers keep their 0.11.0 switch.

**Upgrade from 0.12.** `TELESEC_HISTORY_RETENTION_DAYS` is no longer read. On the first start a value other than `0` is stored once as the retention in Settings (`via migration`), and the gateway log says so; a stored choice is never overwritten. A `hermes telesec settings set` that creates a new `settings.json` or replaces a corrupt one stores retention as forever, so the variable is not moved in after that; choose the time in Settings. Remove the variable after the upgrade: while it is set, each start logs a warning, and if `settings.json` is deleted, the next start moves it in again. Telesec 0.12 ignores the stored retention, so after going back to it the variable applies again.

## Per-chat transcription modes

Each Business chat has one mode that covers voice messages, round videos, and attached audio:

| Mode | Transcribes |
|---|---|
| `both` (default) | Your messages and the contact's. |
| `own` | Only your own messages. |
| `peer` | Only the contact's messages. |
| `off` | Nothing in this chat. |

The main control is the owner panel. In any chat where the Business bot is connected, Telegram shows you, the account owner, a "Manage Bot" button. It opens your private chat with the bot, and the bot answers there with that chat's panel:

```text
Owner panel: Casey (@casey) · chat 991
[🎙️ Transcription: off ›]
[🗂️ History ✅]
[📇 Dossier ✅]
[🔔 Deletion alerts ✅]
[📊 Stats] [📖 Open dossier]
[⚙️ Settings] [🔄 Refresh]
```

**🎙️ Transcription** shows the mode and opens a picker in the same message:

```text
Owner panel: Casey (@casey) · chat 991
🎙️ Transcription: off
both: yours and the contact's · own: only yours · peer: only the contact's · off: none
[both] [own] [peer] [• off]
[Reset to default]
[« Back]
```

![Real Telegram screenshot of the owner panel in the owner's private chat with the bot for a made-up contact, Casey Demo: 🎙️ Transcription: both ›, 🗂️ History ✅, 📇 Dossier ❌, 🔔 Deletion alerts ✅, 📊 Stats, 📖 Open dossier, ⚙️ Settings, and 🔄 Refresh.](docs/images/owner-panel.png)

Tap a mode to set it, or Reset to return to the default; the panel message goes back to the main view with the new mode. The history, dossier, and deletion alert buttons below it switch those for this chat ([per-chat history and dossier](#per-chat-history-and-dossier)). The header always ends with `chat <id>`, so when you reply to a panel message to ask the agent about that chat, the reply names the chat. The panel speaks Russian when your Telegram app is set to Russian (`Панель владельца`, `🎙️ Расшифровка: выкл ›`, mode buttons `все`, `мои`, `собеседника`, `выкл`) and English otherwise; modes are still stored as `both`, `own`, `peer`, and `off`. Only you see the panel: it lives in your private chat with the bot and the contact sees nothing. Only a verified owner gets the panel. Anyone else's `/start bizChat…` is treated as an ordinary message, and a panel button pressed by anyone else gets a short "Not allowed" alert.

To confirm you are the owner, the bot asks Telegram who owns the Business connections it knows: ones Telegram reported connecting since the gateway started, ones with any Business message since the gateway started (both kept in memory only), ones whose owner the modes file records, ones it already looked up the owner for, and the connections in the history catalog (read even while history is off). So any message in the chat, yours or the contact's, is enough; no command is needed. While the gateway knows no Business connection at all, Manage Bot answers with a hint to send any message in that chat and tap Manage Bot again. Once it knows one, the `/start` of someone whose connection it does not know yet is handled as an ordinary message. The panel reads and shows per-chat data (such as stats) only for a connection that history lists for the chat or that a message was seen on; otherwise a section says the connection is not known yet. Mode buttons work for the chat right away, even after a restart and before the contact writes again; modes are stored per owner, so your change never touches another owner's chat with the same contact. With transcription off in [Settings](#settings), the panel says so and shows no transcription button. Other features add their own panel sections, such as the chat's [contact dossier](docs/DOSSIERS.md#in-telegram).

Panel taps and all Business message updates stop update propagation before Hermes' group-99 dispatch counter, so after a quiet period the core "Telegram ingress is healthy but deaf" warning can report a stale gap. The gap resets on reconnect and needs no action.

There are two in-chat commands, both only for you, and the contact sees what each one posts: [`/dossier`](#contact-dossiers-opt-in) posts the contact's dossier without your note, and `/stats` turns into a stats card ([details](docs/STATS.md#in-a-business-chat-stats)). `/stats` is a chat command because its point is to share the numbers with the contact. Everything only for you, including the full stats, stays in the owner panel. Any other text you type in a Business chat, including `/transcribe`, is ordinary text that the contact sees.

The same modes are available from the CLI:

```bash
hermes telesec mode list
hermes telesec mode get 991
hermes telesec mode set @alice off
hermes telesec mode reset 991
hermes telesec mode get 991 --format json
```

`mode list` and `mode get` take `--format json`. Each chat has `mode` (the stored mode, or `null`), `effective_mode` (what the next voice note gets), and `source`: `stored`, `default`, or `disabled` when transcription is off in [Settings](#settings).

The agent knows these commands too. On Hermes with plugin system prompt sections, the plugin adds a short neutral reference to each new session: the `mode`, `chat`, `stats`, and `settings` commands with `--format json`, the `history` and `dossiers` skills, the rule never to quote a private dossier, owner note, or persona into a Business chat, and the rule that a reply to a panel message is about the panel's `chat <id>`. So you can reply to a panel message with a question like "how much did we talk this month?".

A chat is a numeric `chat_id` or, with history enabled, a `@username` or name resolved through the history contact catalog. Ambiguous names need the numeric `chat_id` or `--connection`. Without `--owner USER_ID`, a chat on a Business connection whose owner the modes file records belongs to that owner. The connection comes from `--connection`, from the history entry of a chat named by `@username` or name, or, for a numeric `chat_id`, from history when exactly one connection lists that chat. Otherwise the CLI uses the only known owner, where an owner is known once the modes file stores a mode for them or records them as a connection's owner. It does so only when history lists at most one Business connection, or only connections recorded for that owner, since a connection with no recorded owner may belong to another Business account; in every other case pass `--owner`. History does not record owner ids, so on a fresh install the first `set` or `reset` needs `--owner USER_ID`, or one mode change in the owner panel first (Refresh records nothing); `list` and `get` report the default. `set` warns about an `--owner` it has not seen before. If the modes file cannot be read or is corrupt, the CLI reports an error instead of the default; only `set` or `reset` with `--owner` backs a corrupt file up and starts a new one.

Modes are stored per (owner, chat) in `$HERMES_HOME/data/telesec/transcription-modes.json` with `0600` permissions and atomic writes. Each entry holds only the mode, when and how (`chat` or `cli`; a panel change is stored as `chat` so 0.9.0 can still read it) it was set, and a display label for the chat. The file also records which owner each Business connection belongs to: a panel change records it when the panel knows the chat's connection (from history or a message seen since the gateway started), and so does the gateway when it looks up the owner for media in a chat with a non-default mode. The gateway's own lookup never records a connection whose chats all use the default, and a recorded connection stays recorded after its chats return to the default. Telegram's report that the bot was connected is never recorded, since any Business account can connect the bot. It never holds message text or transcripts. The gateway re-reads the file when it changes, so a CLI change applies to the next message without a restart.

The mode is checked once, before any download, speech recognition, or cleanup. A skipped note is still consumed silently: nothing is posted and the ordinary Hermes path does not see it. Logs record the decision and its reason, never content. When something is uncertain the plugin errs toward transcribing:

- A missing modes file, or an empty one (zero bytes or only whitespace), means every chat uses `both`. If the file becomes corrupt or cannot be read, the gateway keeps the modes it last read successfully (`both` everywhere if it never read any) and logs it. A panel change never overwrites a corrupt file and shows an error instead, while the panel still shows the mode the gateway is applying. While the file is corrupt or unreadable, the gateway also stops recording connection owners. Only `set` or `reset` with `--owner` from the CLI backs a corrupt file up and starts a new one.
- Under `own` or `peer`, a message whose direction cannot be determined is transcribed as usual.
- If the Business owner lookup fails, the plugin uses the owner it last recorded for that Business connection, both to pick the mode (so `off` stays off) and to tell own from peer messages under `own`/`peer`. A connection with no recorded owner falls back to transcribing, so one owner's mode never applies to another owner's chat with the same contact.

## Per-chat history and dossier

The same owner panel turns history, the dossier, and deletion alerts on or off for one chat. Each is one button that shows its state; a tap switches it.

| Button | States | Default |
|---|---|---|
| 🗂️ History | ✅ on, ❌ off | on |
| 📇 Dossier | ✅ on, ❌ off | on |
| 🔔 Deletion alerts | ✅ on, ❌ off | on |

- **🗂️ History ❌** stops history for this chat: new messages, edits, and deletions are not recorded. The chat's dossier pauses too, because dossiers are built from history.
- **📇 Dossier ❌** keeps history but skips the chat's dossier: the worker leaves it out of contact and persona updates, a running Refresh stops, and `/dossier` in the chat posts nothing (the bot tells you why in your private chat with it). The stored dossier stays as it was and you can still read it with **📖 Open dossier**, without Refresh.
- **🔔 Deletion alerts ❌** stops [deletion alerts](#deletion-alerts) for this chat; history and the dossier go on.
- **🗑 Erase saved history** shows under the history button, or under the `History: off in Settings` line, when history holds messages from the chat and the chat saves nothing now: its history is off, the [old server scope](#moving-from-the-history-environment-variables) keeps it out, or history is off in Settings. It asks first, in the same message: `Erase 12 saved messages from this chat? Its dossier is deleted too. This cannot be undone.` **Erase** stops a running dossier refresh, deletes every saved message of this chat on your Business connection and the chat's entry in the contact list, and then its dossier. Stats then show no history for the chat, and the chat keeps its setting. Erased history does not come back by itself: to bring it back, turn the chat's history on (**🗂️ History ❌**) and run [`history import`](docs/HISTORY.md#import-past-messages) again. The button refuses while the chat saves history (`Turn 🗂️ History off for this chat first`) or while chat settings can't be read (`Chat settings can't be read; try again later`), so an old or repeated tap erases nothing. It never touches another owner's chat with the same contact.

![Real Telegram screenshot of the owner panel for a made-up contact whose chat saves nothing: 🎙️ Transcription: both ›, 🗂️ History ❌, 🗑 Erase saved history, 📊 Stats, 📖 Open dossier, ⚙️ Settings, and 🔄 Refresh.](docs/images/owner-panel-erase.png)

In Russian the buttons read «🗂️ История», «📇 Досье», «🔔 Уведомления об удалении», and «🗑 Стереть сохранённую историю». A button that cannot apply is hidden, and a short line says why: `History: off in Settings` (history is off for all chats), `Dossier: off in Settings`, `Dossier: needs history` (this chat saves no history), `Deletion alerts: off in Settings`, or `Deletion alerts: need history`. A chat the [old server scope](#moving-from-the-history-environment-variables) keeps out shows **🗂️ History ❌** and the line `History: off by the old server scope` («История: выключена старой настройкой сервера»); a tap turns it on. A group chat has no dossier button, since dossiers cover private chats only. On is the default for history, the dossier, and deletion alerts and is not stored (except history turned on over the old server scope), so turning one on clears the setting. Older panel messages keep working: their buttons still set what they say, and the message then shows the new layout.

**Off is not delete.** History already saved stays until you erase it (above, or `hermes telesec history forget` below), and retention and the size cap still prune it ([removal](docs/HISTORY.md#retention-and-removal)). Edits and deletions of older messages that arrive while the chat is paused are not recorded, and turning history back on leaves a gap. A paused dossier stays frozen; `hermes telesec dossier forget` deletes it. History keeps recording while the dossier is off, so turning it back on later catches up and sends what was written meanwhile to the model. The persona leaves a paused chat out of its next rebuild; only erasing or forgetting the chat resets it at once.

From the terminal:

```bash
hermes telesec chat list
hermes telesec chat get 991
hermes telesec chat set 991 --history off
hermes telesec chat set @alice --dossier off
hermes telesec chat set 991 --history on --dossier on
hermes telesec chat set 991 --alerts off
hermes telesec chat get 991 --format json
hermes telesec chat scope
hermes telesec chat scope clear --yes
hermes telesec history forget --chat 991
hermes telesec history forget --chat 991 --yes
```

`chat` uses the same chat selectors and owner rules as [`mode`](#per-chat-transcription-modes) (`--owner`, `--connection`). When those rules find no owner, it uses the one owner who has a setting for that chat. A numeric chat id is stored as Telegram sends it, so `0991` means chat `991`. `get` shows the stored values and the values in effect, with the reason when something is off elsewhere (`scope`, `settings`, `needs_history`, `no_history`, `private_only`, or `unreadable`). In JSON, `chat list` and `chat get` report `effective_history`, `effective_dossier`, and `effective_alerts`; `mode list` and `mode get` report the first two. They use each chat's type from history, so a list shows the same values as the panel. When no owner can be found, a chat that some owner paused reads as off. A change applies to the next update; no restart is needed.

`history forget` erases one chat's saved history and its dossier, like the panel's Erase button. It takes the same chat selectors as `history show` (`--chat`, `--contact`, `--connection`). Without `--yes` it only prints what it would erase and exits with code 1. It also works while the chat still saves history, and then says that new messages are saved again. `hermes telesec history forget --all --yes` erases all saved history and every dossier, including the owner persona; Telegram has no button for that. A running gateway notices the erase the next time it reads the chat; no restart is needed.

The settings are stored per (owner, chat) in `$HERMES_HOME/data/telesec/chat-settings.json` with `0600` permissions and atomic writes. Only "off" values are stored, and "on" for a chat's history turned on over the old server scope, with when and how (`chat` or `cli`) they were set; no message text and no names. The old server scope rule, if any, is stored there too, under `legacy_scope`. Your setting covers only your own chat with the contact, never another owner's. A panel change also records the chat's connection owner in the modes file, so history can check the setting without asking Telegram.

The checks fail closed. If one owner paused a chat id and the owner of another connection with the same chat id cannot be found, that connection's history for the chat is skipped until Telegram answers (this only happens when several Business accounts use one bot). If `chat-settings.json` becomes corrupt or unreadable, the gateway keeps the values it last read; if it never read any, history and dossiers pause for every chat, the log warns once, and the panel says `Chat settings can't be read; history, dossiers and deletion alerts are paused.` Telegram never overwrites a corrupt file and shows an error instead; `hermes telesec chat set <chat> ... --owner ID` backs it up and starts a new one. The new file keeps the [old server scope rule](#moving-from-the-history-environment-variables) from the damaged one when that part can still be read, or stores it again from the `TELESEC_HISTORY_*` variables when they are set. Otherwise the command and the log say the rule was lost with the backup, and the chats it kept out start saving history.

Telesec 0.11.0 and older do not read `chat-settings.json`: after a downgrade, a chat's history and dossier switches stop applying and those chats are recorded again. Telesec 0.16 and older do not know deletion alerts: they keep a chat's stored `alerts: off` until they rewrite that chat's entry, which can drop it.

### Moving from the history environment variables

Telesec 0.13 and older chose which chats history records with `TELESEC_HISTORY_CONNECTIONS`, `TELESEC_HISTORY_CHATS`, and `TELESEC_HISTORY_CHAT_TYPES`. Since 0.14 history is set per chat in Telegram, and group chats are never recorded.

On the first start with any of them set, the plugin keeps the old filter as a stored rule: it saves the filter as 0.13 and older read it under `legacy_scope` in `chat-settings.json` and records that it ran. The rule still works per connection and chat, as before: a chat it keeps out saves no history and its dossier pauses, and that holds for a chat that never wrote to you before too. A value that matched nothing before, such as a misspelled chat type, still matches nothing. An empty variable is no filter, as before, so it stores nothing. Until the rule is stored, for example while `chat-settings.json` can't be written, the variables keep applying, and the next start tries again.

While the variables stay set, they apply too: a chat is kept out when the stored rule or the variables keep it out. Telesec 0.13 and older read only the variables, so keep them set while you may go back to 0.13 or older, and remove them from the profile's environment after that. Going back can also undo turning history on for a chat the rule keeps out: when you change any setting of that chat in 0.13 and no "off" is left, 0.13 deletes the chat's entry, so the chat follows the variables again.

- In a chat's panel, a chat the rule keeps out on every connection it records through shows **🗂️ History ❌** and the line `History: off by the old server scope`. A tap turns it on, and so does `hermes telesec chat set <chat> --history on`: the chat is then stored with history on, which overrides the rule and the variables.
- `hermes telesec chat scope` shows the stored rule and the variables in effect, with counts only. `chat list`, `chat get`, and `hermes telesec settings` say when they apply.
- `hermes telesec chat scope clear --yes` drops the stored rule. Chats it kept out start saving history with their next message, except chats with history off and chats the variables keep out while they are set. A later start never stores the variables as the rule again. Without `--yes` it only explains and exits with code 1.

A filter that kept no private chat out stores no rule. The gateway log says what was stored, with counts only. Each later start logs one warning for every variable still set.

## Correspondence history

Turn history on in [Settings](#settings) (**🗂️ History**), or from the terminal; no restart is needed:

```bash
hermes telesec settings set history on
```

History then records text in private Business chats. To leave one chat out, tap **🗂️ History ✅** in its [owner panel](#per-chat-history-and-dossier) or run `hermes telesec chat set 991 --history off`. Then search by contact:

```bash
hermes telesec history contacts --search alice --limit 20
hermes telesec history show --contact @alice --since 7d --limit 100
hermes telesec history search --contact @alice --text estimate --since 30d --limit 100
hermes telesec history deletions --status unexplained --limit 20
```

History captures new text messages, edits, and deletions as Telegram delivers them. It preserves deleted text and distinguishes likely corrections, duplicates, unexplained deletions, and missing originals. It does not fetch old conversations, but you can import one chat's earlier messages from a Telegram Desktop export with `hermes telesec history import result.json --chat 991` ([import past messages](docs/HISTORY.md#import-past-messages)). Contact names and observed aliases are searchable; ambiguous names require an explicit choice.

Canonical storage is profile-local JSONL with a rebuildable contact catalog. Capture and search require no LLM. Media and captions are excluded from history in this version, except the [voice transcripts](docs/HISTORY.md#voice-transcripts) Telesec posts. [History configuration, retention, and CLI](docs/HISTORY.md).

## Deletion alerts

With history on, Telesec tells you in your private chat with the bot when a contact deletes a message that no later message explains. It is on by default for every private Business chat; groups are never recorded.

```text
🔔 Deleted message: Casey (@casey) · chat 991
Unexplained: no later message replaced it.
[👁 Show text] [Chat panel]
```

- **Quiet by design.** History waits about two minutes after a deletion, then classifies it. A likely correction (deleted and sent again with a small change) or a likely duplicate (the same text sent again) sends nothing, and neither does a deletion of your own message.
- **Text on request.** The alert names the contact and the class, never the text. **👁 Show text** adds the deleted text to the alert as a quote, read from history at that moment; after an erase it says `The text is no longer saved`. **Chat panel** opens that chat's [owner panel](#per-chat-transcription-modes).
- **Once.** Classification and alert delivery are stored separately in history. The gateway resumes pending alerts at startup without another Business message. A successful delivery is not replayed after restart, and older classifications without pending-delivery evidence are not replayed.
- **Off switches.** **🔔 Deletion alerts** in [Settings](#settings) turns alerts off for all chats, and the same button in a chat's panel for that chat, or `hermes telesec settings set alerts off` and `hermes telesec chat set 991 --alerts off`. Alerts need history and pause while it is off.

Alerts speak Russian after you use the bot with a Russian Telegram app (`🔔 Удалённое сообщение`). Alert taps never reach the Hermes agent. Telesec classifies a deletion when its timer fires or maintenance runs. A classification made during startup or terminal maintenance keeps its pending alert for the gateway to deliver. `hermes telesec history deletions --status unexplained` lists the same deletions ([history](docs/HISTORY.md)).

## Correspondence stats

Automatic transcript cleanup is excluded from sent edits only after Telegram confirms success. A rejected cleanup request cannot hide your manual revision.

`stats` counts, per contact, text messages received and sent, active days, conversation sessions, latest activity, and deletions over retained history. It also measures the conversation: each side's share, turns, reply times (median and p90), who is waiting for a reply, message length, edits, busy hours and weekdays, activity over time, streaks, the longest silence, and a comparison with the previous period:

```bash
hermes telesec stats --since 30d
hermes telesec stats --contact @alice --since 2026-10-01 --tz Europe/Moscow
hermes telesec stats --contact @alice --format json
```

Messages are placed by Telegram send time, in the Hermes time zone or UTC. Only text messages are counted. The report needs no LLM, stores nothing new, and never prints message text; it reads text only to count its characters. [Counting rules, options, and a synthetic example](docs/STATS.md).

A compact view of the same stats for one chat is in Telegram, in Russian or English: tap **Manage Bot** in a Business chat, then **📊 Stats** in your private chat with the bot. It is never posted into the Business chat. It is a Telegram rich message: one balance bar (the contact 🟦, you 🟩), one table with a column for each side, emoji heat maps of when you talk, a few tiles, and a short footer. [Owner panel stats](docs/STATS.md#in-telegram-owner-panel).

![Screenshot of the 📊 Stats view in the owner panel for a fictional contact, Alex Rivera, over 30 days, with 7d, 30d, 90d, All, and Back buttons.](docs/images/stats-panel-en.png)

It is a real Telegram screenshot of the view over fictional history ([in Russian](docs/images/stats-panel-ru@2x.png)).

To share stats with the contact, type `/stats` (all history) or `/stats 7d`, `30d`, or `90d` in the Business chat. Only the owner can. The bot edits the command into a short rich card for both of you: messages, each side's share, reply times, message length, when you talk, the longest streak, and sessions. The contact sees the card. It never shows deletions, edits, who is waiting, p90, missing history, or message text, and the command and card are never kept in history or counted. [In-chat `/stats`](docs/STATS.md#in-a-business-chat-stats).

![Screenshot of the /stats card for a fictional owner, Sam, and contact, Alex Rivera, over all history.](docs/images/stats-card-en.png)

## Contact dossiers (opt-in)

With history enabled, turn dossiers on in [Settings](#settings) (**📇 Dossiers**, with a confirmation; offered only to an owner of every Business connection the bot knows about) or with `hermes telesec settings set dossiers on` (`hermes telesec dossier enable` still works); no restart is needed. A gateway-only background worker then keeps one short document for every private Business contact (tap **📇 Dossier ✅** in a chat's [owner panel](#per-chat-history-and-dossier) to skip one), plus one owner writing persona. A dossier is written for you to read: who the contact is, what you agreed, dates and amounts, open questions, and how to work with them. A few minutes after a chat goes quiet, the model rewrites the document with what changed: new messages, edits, and deletions. It keeps the previous version, so you can see the last change.

To correct a dossier, add to its owner note. The note is your own truth: the model follows it, including a request to leave something out, and never copies it into the document. A changed note rewrites the dossier on the next cycle. `--append` adds a paragraph to the note; `--text` replaces the whole note, and for a note converted from an older version, or one over 500 characters, it needs `--replace` ([owner note](docs/DOSSIERS.md#owner-note)).

```bash
hermes telesec dossier list
hermes telesec dossier show --contact @alice
hermes telesec dossier note --contact @alice --append "The contract is in my name, not my wife's. We don't discuss discounts."
hermes telesec dossier run --contact @alice
hermes telesec dossier show --contact @alice --previous
```

In Telegram, the panel's **📖 Open dossier** button shows the chat's dossier as a rich message in your app's language (Russian or English): the document, your note marked as not posted, and one status line, with **Refresh** and **My persona** (the owner persona) buttons. Message refs such as `[m123]` stay in the stored document and are never shown: not on the screen, in the `/dossier` post, or in the default `show` and `export` output. Before the first persona is written, **My persona** says whether it still needs 10 sent messages or comes at the next dossier cycle. The on/off switch is in Settings.

Sending exactly `/dossier` in a private Business chat, as the owner, deletes the command and posts that contact's dossier there, titled "Dossier" («Досье»): the same document as the Dossier screen, without your note, refs, or owner-only details such as the model or update times. If the chat has new, edited, or deleted messages the dossier has not seen, your note changed, or there is no dossier yet, the bot first refreshes it once, like **Refresh**; if that fails, nothing is posted. If a message is edited or deleted, or the note changes, during that refresh, nothing is posted either. The dossier is written for you, and the contact reads it as it is, so check the Dossier screen first. The model uses your note when it writes the dossier, so a fact from the note can be in it. Telegram allows the post only if the contact wrote in the last 24 hours; any message counts, including voice, photos, stickers, and files. Telesec refuses at once only when it knows the contact has not written for 24 hours; otherwise it tries. If Telegram refuses because the contact has not written for 24 hours, you get that reason; any other refusal names Telegram's error, with the 24-hour rule as one possible cause when Telesec saw no recent message from the contact. Unlike the owner panel, `/dossier` is deliberately visible to the contact: its purpose is to share the dossier with them. When nothing is posted, the bot tells you why in your private chat with it instead ([`/dossier` in a chat](docs/DOSSIERS.md#dossier-in-a-chat)). When the send times out or loses its connection, the dossier may be in the chat, so the bot says that and asks you to check the chat before you send `/dossier` again.

![Screenshot of the Dossier screen in the owner panel for a fictional contact, Mira Tanaka: the update line, a one-line summary, the Project, Agreements, How to work with her, and Contact details sections, the owner note marked as not posted, and Refresh, My persona, and Back buttons.](docs/images/dossier-panel-en.png)

![Screenshot of a /dossier post for the same fictional contact: "Dossier" with the one-line summary, the Project, Agreements, How to work with her, and Contact details sections, and the footer that says it was prepared automatically and may contain mistakes.](docs/images/dossier-post-en.png)

These are real Telegram screenshots of the views over a fictional contact ([Dossier screen](docs/images/dossier-panel-ru@2x.png) and [post](docs/images/dossier-post-ru@2x.png) in Russian).

Enabling dossiers sends private chat text to the [dossier model](#dossier-model): by default Vercel AI Gateway, which passes it to Google with zero data retention; history capture alone never does. Telesec posts a dossier into a chat only when you send `/dossier` there, and never your note or the persona; the `/stats` card the contact also sees has counts and times only. [Dossiers, Telegram views, privacy, and a synthetic example](docs/DOSSIERS.md).

## Planned assistant

The first layer is implemented: opt-in [contact dossiers and an owner persona](docs/DOSSIERS.md) keep short, readable context from history that you correct with a note. Contextual reply drafts with **Send / Edit / Discard**, plus explicitly enabled per-chat automatic replies with pause and human handover, are planned. Drafts and automatic replies are requirements, not runtime capabilities yet.

See the [roadmap](docs/ROADMAP.md) and [assistant design](docs/ASSISTANT.md).

## Requirements

- Hermes Agent 0.21.6 or newer, below 1.2.0 (`requires_hermes: ">=0.21.6,<1.2.0"`; Hermes does not load Telesec outside this range). The newest version checked is 1.1.2; newer 1.1.x patches are allowed but not checked. The newest version run live with Telegram is 0.22.6. 1.1.2, 1.1.1, 1.0.8, 1.0.4, 1.0.2, 1.0.0, 0.23.3, and 0.23.2 ran in a local gateway against a fake Telegram Bot API with synthetic data, not live Telegram (records: [1.1.2](docs/VERIFY.md#tinyasr-speech-to-text-2027-01-01), [1.1.1](docs/VERIFY.md#hermes-111-local-gateway-check-2026-12-26)); 1.1.0, 1.0.5 to 1.0.7, 1.0.3, 1.0.1, 0.23.4 to 0.23.6, and 0.23.1 were checked against their source only. Hermes must provide `ctx.register_telegram_handler`, CLI/skill registration, `pre_gateway_dispatch`, `ctx.llm`, and plugin model tasks (`ctx.register_auxiliary_task`, used by dossiers). Catalog validation targets Hermes 0.22.2 and PTB 22.8. Group transcription is built against Hermes 0.22.6. [Compatibility evidence](docs/VERIFY.md).
- Python 3.11 or newer.
- A configured Telegram gateway. The Business features need a Telegram Business connection; [group transcription](#group-transcription) does not.
- A working Hermes STT provider. Configure it with `hermes setup` or the [`stt` settings](https://hermes-agent.nousresearch.com/docs/user-guide/configuration), or use [TinyASR](#local-speech-to-text-with-tinyasr) on your own machine, without an API key.
- `ffprobe` and `ffmpeg` on `PATH` for attached-audio duration verification, prefix extraction, and normalization. Voice messages and video notes do not use these gates.

Business voice messages, round videos, and audio are transcribed for every contact, whether or not they are in the ordinary DM allowlist; per-chat modes and [Settings](#settings) decide what is transcribed. No variable is needed.

The plugin registers native Telegram handlers in group `-100`, before ordinary Hermes handlers. After history capture and transcription routing, every `business_message`, `edited_business_message`, and `deleted_business_messages` update is consumed with `ApplicationHandlerStop`. Ordinary Business text from either the owner or a contact never becomes an agent turn, even with history or transcription disabled or after a history-write failure. Normal bot DMs, including the owner panel, keep their existing routing. Transcribing a contact's Business media does not authorize their ordinary bot messages.

Owners who deliberately want unhandled Business updates to continue into Hermes can set `TELESEC_AGENT_ENABLE=1` in the active profile's `.env` and restart the gateway. The ordinary core auth/agent rules then apply; handled media and owner controls remain consumed.

History has its own switch in [Settings](#settings) and records eligible Business text updates independently of the ordinary DM allowlist. Telegram's selected Business-chat scope, a chat's history switch, and the [old server scope](#moving-from-the-history-environment-variables) rule, if one is stored, determine what is captured.

## Upgrade from 0.9.x

The runtime ID and catalog key are now `telesec`; the repository is `neoromantic/telesec`. GitHub redirects old repository URLs.

Hermes keys installation directories by plugin name. Stop the gateway and run the upgrade script from a checkout of this version with the gateway's `HERMES_HOME` and Python environment:

```bash
bash scripts/upgrade-telesec.sh
hermes gateway restart
```

The script migrates data and configuration before removing the old installation, then runs `hermes plugins remove telegram-business-voice-transcriber` and `hermes plugins install neoromantic/telesec --enable --yes-deps`. The explicit dependency consent makes the script work non-interactively. First startup also performs the same idempotent migration: `data/telegram-business`, the old plugin cache and plugin state directories, `plugins.entries.telegram-business-voice-transcriber`, and enabled/disabled lists move to `telesec`. History, the contact catalog, transcription modes, and dossiers retain their contents; files remain private (`0600`). A conflicting destination is preserved and reported rather than overwritten. Keep the gateway stopped while resolving a conflict.

For 0.10.x, `hermes telegram-business` remains a deprecated CLI alias. Old `HERMES_TELEGRAM_BUSINESS_*` and `TG_BUSINESS_*` variables are accepted at startup with one deprecation warning; `TELESEC_*` values take precedence. Update your profile environment or systemd drop-ins to the names below. These aliases are removed in the next release.

## Install

```bash
hermes plugins install neoromantic/telesec --enable
hermes gateway restart
```

Hermes scans the plugin, lists caution findings and asks `Install anyway?`, then asks to prepare the Python dependencies. Answer `y` to both to finish. Without a terminal the install stops at the scan; `--force --yes-deps` gives both answers.

Inspect the installation:

```bash
hermes plugins list --user
```

Plugins are profile-scoped. Set `HERMES_HOME` or use the appropriate Hermes profile before installing when the gateway does not use the default profile.

## Local speech-to-text with TinyASR

Telesec adds [TinyASR](https://pypi.org/project/tinyasr/) to the speech-to-text providers of Hermes. It runs on the CPU of the gateway's machine: no API key, and recordings are not sent to a speech service. It is off until you choose it. Install the command for the user that runs the gateway, select it, and restart:

```bash
uv tool install --python 3.12 --no-build tinyasr
hermes config set stt.provider tinyasr
hermes gateway restart
```

- Installing or updating Telesec never changes your `stt` settings. `stt.provider` belongs to Hermes, so it also applies to voice messages sent to your Hermes bot. To go back, and before you remove Telesec, set it to the provider you had.
- The first recording downloads about 40 MB of models, so it takes longer and needs the Internet.
- The default model, `en-ru-uk`, covers English, Russian, and Ukrainian and detects the language. For other languages, set `stt.tinyasr.model` to another model ID (`tinyasr transcribe --help` lists them), such as `en-es-it-pt`. Set `stt.tinyasr.language` only if every recording is in one language: speech in another one can come out empty. The general `stt.language` is not used, because Hermes sets it to `en` by default.
- It is a small model and makes mistakes in words; [cleanup](#llm-trust-gate) can fix some of them.
- TinyASR is a separate program under GPL-3.0-or-later, not a part of Telesec. Version 0.3.0 has ready builds for macOS 14 or newer on Apple silicon, Linux x86-64, and Windows x86-64.

## Update and remove

```bash
hermes plugins update telesec
hermes gateway restart
```

```bash
hermes plugins remove telesec
hermes gateway restart
```

After a Hermes update past `requires_hermes`, Hermes keeps Telesec installed and enabled but does not load it until a Telesec release accepts the new version. To move to an exact release before the Hermes catalog pins it, stop the gateway and install that release's full commit SHA (on its GitHub release page) in the gateway's profile:

```bash
hermes plugins install neoromantic/telesec --ref <40-character commit SHA> --force --enable --yes-deps
hermes plugins list --plain --no-bundled
```

Hermes scans a commit the catalog has not reviewed and asks you to confirm its caution findings; `--force` gives that confirmation when no terminal can answer, and also replaces the installed copy. A dangerous verdict still blocks. Plugin settings in `config.yaml` and the data under `$HERMES_HOME/data/telesec/` stay as they are. Then start the gateway.

`hermes plugins update` uses the Git remote retained by the installer. Both the old redirected source URL and the canonical repository URL remain supported; do not copy the directory manually if you want supported updates. Hermes core updates and this plugin's updates are independent: the installed plugin persists across a core update, while the command above advances the plugin itself.

Removing the plugin leaves its data under `$HERMES_HOME/data/telesec/`: history, dossiers, transcription modes, and settings. `hermes telesec history forget --all --yes` erases all history and every dossier while the plugin is installed. To erase everything, stop the gateway, remove that directory and any backups or exports you own, then restart. Remove the plugin's environment settings from the active profile too.

## Configuration

All plugin variables are optional. Hermes Desktop's plugin settings form exposes `cleanup_style` and `agent_enable`; `group_chats` turns on [group transcription](#group-transcription), and `business_owner_id` limits Telesec to [one Business account](#serve-only-one-business-account); these two have no variable. They are read through `ctx.get_config` under `plugins.entries.telesec.settings`; environment variables override the form. Settings are re-read when used. Restart the gateway after changing environment variables or these settings. Transcription, history, dossiers, and history retention have no variable or Desktop setting: they are set in [Settings](#settings) (`/telesec` or `hermes telesec settings set`), with no restart. On upgrade, an old `TELESEC_DISABLE`, `TELESEC_HISTORY_ENABLE`, Desktop `history_enable`, `TELESEC_DOSSIER_ENABLE`, Desktop `dossier_enable`, or `TELESEC_HISTORY_RETENTION_DAYS` value is moved into Settings once and then ignored.

```yaml
plugins:
  entries:
    telesec:
      settings:
        cleanup_style: conservative
        agent_enable: false
```

See the [Hermes plugin settings API](https://hermes-agent.nousresearch.com/docs/developer-guide/plugins#store-settings-and-runtime-state).

### Serve only one Business account

Anyone with Telegram Business can connect your bot to their own account. By default Telesec serves every account that does, with your speech-to-text and model keys. To serve only yours, set `business_owner_id` to your numeric Telegram user ID and restart the gateway:

```yaml
plugins:
  entries:
    telesec:
      settings:
        business_owner_id: 123456789
```

**Your ID** is the number you put in `TELEGRAM_ALLOWED_USERS` when you set up the Hermes bot. If you do not have it, message [@userinfobot](https://t.me/userinfobot) from the account that connects the bot. A username or a phone number does not work.

**Another account's connection** gets nothing: no download, transcription, cleanup, history, dossier, stats, commands, panel, Settings, or alerts, and its Business updates do not reach the Hermes agent either. Telesec takes the owner from Telegram's record of the Business connection, not from who sent the message.

- If Telegram does not tell who owns a connection, Telesec does not serve that message and writes the reason to the log. It asks again at the next message, so a failed request does not switch your account off. The skipped message is not transcribed later.
- If the value is not a numeric user ID, no Business account is served, and the log says so. An empty value is the same as no setting.
- What Telesec saved from other accounts before you set this stays on disk and is no longer updated. `hermes telesec history forget` [erases it](docs/HISTORY.md#erase-one-chat), one chat at a time.
- After you set it, dossiers of your chats may wait for the first Business message on your account, because that is when Telesec learns which connection is yours.
- Groups in `group_chats` work as before, for all their members.

| Variable | Default | Meaning |
|---|---:|---|
| `TELESEC_AGENT_ENABLE` | false | Allow unhandled Business updates into the ordinary Hermes auth/agent path. By default all Business message updates are consumed after history capture and transcription routing. |
| `TELESEC_SEND_ERRORS` | false | Reply with a short STT error notice. |
| `TELESEC_CLEANUP_DISABLE` | false | Skip LLM cleanup and post raw STT text. |
| `TELESEC_CLEANUP_PROVIDER` | `gemini` | Host provider requested for cleanup. |
| `TELESEC_CLEANUP_MODEL` | `gemini-3.8-flash` | Host model requested for cleanup. |
| `TELESEC_CLEANUP_STYLE` | `conservative` | Use `enriched` for filler removal, active editing, paragraph/list structure, and long-note titles. |
| `TELESEC_CLEANUP_TIMEOUT` | `45` | Cleanup timeout in seconds. |
| `TELESEC_CLEANUP_MIN_CHARS` | `81` | Minimum transcript length for cleanup. |
| `TELESEC_CLEANUP_MIN_WORDS` | `1` | Minimum word count for cleanup. |
| `TELESEC_TITLE_MIN_CHARS` | `700` | Add an enriched-mode title at this transcript length. |
| `TELESEC_TITLE_MIN_WORDS` | `120` | Add an enriched-mode title at this word count. |
| `TELESEC_AUDIO_FILE_MAX_DURATION_SECONDS` | `300` | Maximum attached-audio duration; bounded to 1–3600 seconds. |
| `TELESEC_AUDIO_FILE_MAX_BYTES` | `20971520` | Maximum attached-audio size; bounded to 1024–104857600 bytes. Missing or zero metadata is rejected before download. |
| `TELESEC_AUDIO_FILE_PROBE_SECONDS` | `10` | Prefix duration extracted locally for speech probing; bounded to 1–60 seconds and capped at the configured maximum duration. |
| `TELESEC_AUDIO_FILE_MIN_WORDS` | `3` | Minimum lexical words in the probe transcript; bounded to 1–20. Continuous-script text uses an equivalent conservative letter threshold. |
| `TELESEC_HISTORY_CORRECTION_WINDOW` | `120` | History: post-delete replacement window and classification delay, in seconds. |
| `TELESEC_HISTORY_NEARBY_BEFORE_SECONDS` | `15` | History: pre-delete replacement window, in seconds. |
| `TELESEC_HISTORY_MAX_BYTES` | `1073741824` | History: disk-safety limit for operators. Above this total size the oldest closed months are pruned, whatever the retention in Settings. |
| `TELESEC_DOSSIER_INTERVAL_MINUTES` | `30` | Pause between dossier cycles; bounded to 5–1440. |
| `TELESEC_DOSSIER_QUIET_MINUTES` | `10` | Minutes a chat must be quiet before a dossier refresh; bounded to 0–1440. |
| `TELESEC_DOSSIER_BACKFILL_DAYS` | `90` | First-pass and tracking window for dossiers, in days; bounded to 1–3650. |
| `TELESEC_DOSSIER_BACKFILL_MESSAGES` | `500` | First-build message cap per contact; bounded to 10–5000. |
| `TELESEC_DOSSIER_MAX_CALLS_PER_MINUTE` | `20` | Dossier model calls per minute; bounded to 1–600. |
| `TELESEC_TELEMETRY` | unset | [Usage stats](#usage-stats): `0`, `off`, or `false` keeps them off, whatever Settings or `hermes telesec telemetry` say. `1`, `on`, and `true` change nothing: only the owner's choice turns them on or off. `debug` prints each event to stderr instead of sending it while the owner has them on. |
| `DO_NOT_TRACK` | unset | Any value but `0` or `false` turns usage stats off, before `TELESEC_TELEMETRY`. |

Boolean values accept `1`, `true`, `yes`, or `on` (case-insensitive).

Attached-audio probing is deliberately a conservative speech-presence heuristic, not a perfect content classifier. Empty/failed STT, degenerate text, common no-speech hallucinations, or too little lexical content suppresses full transcription. Telegram audio tracks carrying both title and performer tags are treated as music and skipped. Untagged music with clearly recognized vocals can still be a false positive and proceed to full STT. Files no longer than the probe window reuse the successful probe transcript rather than making a duplicate STT call.

### Dossier model

Dossiers use their own Hermes model task, `telesec_dossier`, shown as **Telesec dossiers** in `hermes model`. The plugin registers it with these defaults and passes no provider or model of its own, so it needs no `plugins.entries.telesec.llm` trust config:

```yaml
auxiliary:
  telesec_dossier:
    provider: ai-gateway
    model: google/gemini-3.8-flash
    timeout: 120
    reasoning_effort: low
    extra_body:
      max_tokens: 8192
      providerOptions:
        gateway:
          zeroDataRetention: true
```

Hermes needs `AI_GATEWAY_API_KEY` for the `ai-gateway` provider (Vercel AI Gateway), which passes the text to Google. Zero data retention asks the gateway to use only providers that keep no prompts or answers. To choose another model, run `hermes model` → Telesec dossiers and pick reasoning `low`, or put your values under `auxiliary.telesec_dossier` in `config.yaml`. Each key you set wins over its default, but an `extra_body` you set replaces the default one whole. Until you choose a model there, `hermes model` may list the task as `auto`; the defaults still apply.

`providerOptions` is for `ai-gateway` only. `hermes model` does not change `extra_body`, so with any other provider, or `auto`, the default one stays and the provider may reject every dossier call. Set an `extra_body` for that provider. For example, the native `gemini` provider:

```yaml
auxiliary:
  telesec_dossier:
    provider: gemini
    model: gemini-3.8-flash
    timeout: 120
    reasoning_effort: low
    extra_body: {}
```

Hermes builds the request for the native `gemini` provider itself. It ignores `max_tokens` and `providerOptions` in `extra_body`, so an answer can use the model's whole output limit: this provider has no output cap, and `status` says so, also when `extra_body` has `max_tokens`. A provider that gets the body as it is, such as OpenRouter, keeps the cap with `extra_body: {max_tokens: 8192}`; `status` shows the cap only there and on `ai-gateway`, and `asked for, may not apply` elsewhere. GPT-5 models on OpenAI's own API reject `max_tokens` in the body, so use `extra_body: {}` there. On `ai-gateway`, copy both `max_tokens` and `providerOptions` into your `extra_body`. `hermes telesec dossier status` shows the model in effect and the model that answered last, and warns when the task follows the main model (`auto`), uses reasoning other than `low`, has no output cap or zero data retention, or keeps `providerOptions` on another provider. Settings shows that last warning under the dossier model too.

If the dossier model fails, Hermes may retry with its fallback chain and then with the main model. Telesec cannot turn this off; `status` flags an answer from another model as a host fallback.

On a Hermes without plugin model tasks, dossiers call `ai-gateway` / `google/gemini-3.8-flash` directly. That call needs the [trust config](#llm-trust-gate) for that provider and model, and `status` warns.

`TELESEC_DOSSIER_PROVIDER` and `TELESEC_DOSSIER_MODEL` are deprecated. While `TELESEC_DOSSIER_PROVIDER` is set and `config.yaml` names no `auxiliary.telesec_dossier.provider`, dossiers use that provider with `TELESEC_DOSSIER_MODEL` (else `gemini-3.8-flash` for `gemini` or `google`, and `google/gemini-3.8-flash` for any other provider). This route still needs the trust config, and `status` warns. `TELESEC_DOSSIER_MODEL` alone is ignored. Remove both to use the task. `TELESEC_CLEANUP_PROVIDER` and `TELESEC_CLEANUP_MODEL` no longer affect dossiers.

These two direct routes are the only dossier calls that the trust config's `allowed_providers` and `allowed_models` apply to; the task route needs no trust config. They ask for an output cap of 16,384 tokens with every call, as 0.14 did. Hermes passes it on to some providers, such as native `gemini`, but never to `ai-gateway`, so the direct `ai-gateway` call has no cap. They cannot ask for zero data retention. `status` shows both.

Two optional steps send chat text to one more processor each. Both are off by default:

- **Message check:** `hermes telesec dossier gate auto`. Before a routine refresh, TypeSafe Jev reads the current dossier and the new messages through the same AI Gateway, with zero data retention, and the refresh waits when they add nothing new. It needs `AI_GATEWAY_API_KEY` (and an `https` `AI_GATEWAY_BASE_URL` when one is set) and runs only while the dossier model is on the gateway. See [message check](docs/DOSSIERS.md#message-check).
- **Fact extraction:** `hermes telesec dossier clairic on`. New messages of a contact also go to Cloudflare Workers AI (Clairic, a preview model), which picks out dates, amounts, and contact details as hints for the writer. It needs `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. See [fact extraction](docs/DOSSIERS.md#fact-extraction).

Telesec reads these keys, and `AI_GATEWAY_BASE_URL`, through the Hermes secret scope of the active profile when it calls the check or the extraction. It never stores or logs them and sends them only to the gateway or the Cloudflare API, with no redirects.

### LLM trust gate

Cleanup uses Hermes's host-owned `ctx.llm`; no provider key belongs in this repository or in plugin-specific files. Explicit provider/model overrides are fail-closed in Hermes. Permit only the provider and model you intend to use:

```yaml
plugins:
  entries:
    telesec:
      llm:
        allow_provider_override: true
        allowed_providers: [gemini]
        allow_model_override: true
        allowed_models: [gemini-3.8-flash]
```

The default is [Gemini 3.8 Flash](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash). Cleanup does not pass sampling parameters, following [current Gemini guidance](https://ai.google.dev/gemini-api/docs/whats-new-gemini-3.8). Select another model through `TELESEC_CLEANUP_MODEL` and update the allowlist to match; there is no automatic provider/model switch.

If the trust gate, provider, or model is unavailable, the plugin logs the cleanup failure and posts the raw STT transcript. To use different environment values, update the allowlists to match. To avoid any cleanup LLM call, set `TELESEC_CLEANUP_DISABLE=1`.

Contact dossiers use the same facade but their own [model task](#dossier-model), which needs no allowlist. Only the deprecated `TELESEC_DOSSIER_PROVIDER` route and a Hermes without plugin model tasks pass a provider and model, and those need the allowlist to name them. A trust-gate denial stops the dossier cycle, and `hermes telesec dossier status` reports it. `TELESEC_CLEANUP_DISABLE` does not affect dossiers; they make model calls only while they and history are switched on ([Enable](docs/DOSSIERS.md#enable)).

`conservative` preserves conversational wording and accepts almost exclusively punctuation, paragraphing, and obvious ASR fixes. `enriched` actively edits ASR errors and filler, structures topics into paragraphs or real enumerations into lists, and adds a short title to long notes. Its prompt asks the model to preserve the complete meaning, but the runtime deliberately does not attempt token-level semantic proof: any non-empty result between 20% and 200% of the source word count is usable. Output outside that broad structural range gets one feedback retry; raw STT is used only when both candidates are structurally unusable or the cleanup call fails.

## Current module architecture

The plugin registers native Telegram handlers, a `pre_gateway_dispatch` hook, the `telesec` CLI, and the `history` and `dossiers` skills. Business text observations are persisted before normal dispatch; supported media is consumed directly before Hermes downloads it. The voice pipeline normalizes Telegram Business updates before its module sees them. The immutable event includes stable identity, Business connection, chat/user/message/update identifiers, known direction, message/edit timestamps, reply/edit/delete relationships, and provider-neutral media metadata. Direction remains `unknown` when Telegram supplies no outgoing marker; the voice module retains its existing asynchronous Business-owner lookup before editing a caption.

All four native PTB handlers use group `-100`, before Hermes's ordinary Telegram handlers. PTB runs only the first matching handler in a group:

| Handler | Scope and propagation |
|---|---|
| `BusinessHandler` | Business messages, edits, and deletions. Captures history and routes transcription, then raises `ApplicationHandlerStop` unless unhandled agent routing is explicitly enabled. The owner's `/stats` and `/dossier` commands, the `/stats` card, and handled media always stop. So does everything from an account that [`business_owner_id`](#serve-only-one-business-account) leaves out, in this handler and the next two. |
| `OwnerPanelHandler` | Manage Bot `/start bizChat…`, an exact `/telesec` in a private chat, and callback data starting with `tb:` only. Claimed panel actions raise `ApplicationHandlerStop`. |
| `BusinessConnectionHandler` | Business connection updates only; records in-memory connection knowledge and lets core continue. |
| `GroupMediaHandler` | A human member's voice note, round video, or audio in a group listed in `group_chats` (`message` updates only). Schedules the [group transcription](#group-transcription) and always raises `ApplicationHandlerStop`, so Hermes runs no STT of its own. |

There is no `CallbackQueryHandler` registration. The custom panel handler checks the `tb:` prefix before matching, so it leaves core and other plugins' button callbacks alone. Any future `CallbackQueryHandler` must declare `pattern=r"^tb:"` and use the same scoped payload parser.

Source files:

- `__init__.py`: registration, the Telegram handlers and dispatch hook, and the voice pipeline.
- `group_media.py`: group transcription helpers: the `group_chats` list, senders, addressing, forum topics, the request prompt, and the `group-media.json` state.
- `history_support.py`: history capture and storage, the contact catalog, and the `history` CLI.
- `dossier_support.py`: the opt-in dossier worker, its settings and model route, the refresh of contacts and the persona, and forget.
- `dossier_doc.py`: the dossier file (`document.json`): the document, its previous version, the owner note, and counters.
- `dossier_writer.py`: the dossier prompts, model inputs, and answer checks, plus the optional message check and fact extraction.
- `model_client.py`: the direct HTTPS calls of the optional message check (Vercel AI Gateway) and fact extraction (Cloudflare Workers AI).
- `dossier_post.py`: what `/dossier` may post: the stored dossier once it has seen the chat, after one refresh when it has not.
- `dossier_migrate.py`: the one-time move of old fact-based dossiers to documents.
- `dossier_cli.py`: the `dossier` CLI.
- `dossier_view.py`: pure Telegram views of dossiers and the `/dossier` post (rich HTML, plain fallback, buttons).
- `dossier_panel.py`: the panel's Dossier section and the owner's `/dossier` command.
- `owner_panel.py`: the owner panel's callbacks, section registry, and rendering.
- `chat_settings.py`: per-chat history, dossier, and deletion alert switches and the `chat` CLI.
- `deletion_alerts.py`: deletion alerts in the owner's private chat with the bot.
- `global_settings.py`: the switches for all chats, their one-time migration, and the `settings` CLI.
- `settings_panel.py`: the panel's Settings section, also opened with `/telesec`.

Modules are a small ordered tuple. Each module has its own enable check, declares whether it may receive the host-owned LLM facade, and explicitly returns `handled` or `pass_through`. A pass-through result tries the next module; the native handler consumes the remaining Business update unless agent routing is explicitly enabled. A handled result returns `action: skip` immediately and schedules any slow work outside gateway dispatch:

```text
Telegram gateway event
  -> normalize Telegram Business identity and relationships
  -> enabled modules in order
       -> pass_through: try next module
       -> handled: duplicate guard + action: skip (no agent turn)
  -> unhandled Business update: stop propagation unless agent routing is enabled
  -> asynchronous module work
  -> voice/video note: unchanged transient download -> full STT
  -> attached audio: metadata gate -> authoritative getFile-size gate -> transient download -> local ffprobe verification -> ffmpeg prefix probe
  -> unsupported attached-audio container: transient mono/16 kHz WAV normalization
  -> Hermes transcribe_audio (configured host STT; probe first for attached files)
  -> raw publish: short outgoing message: edit_message_caption(..., caption_entities=[expandable], business_connection_id=...)
                  otherwise: send_message(..., entities=[expandable], business_connection_id=...)
  -> optional ctx.llm structured cleanup
  -> minimal structural sanity check / one feedback retry / raw stays
  -> changed and still fits: edit the same caption or reply (editMessageCaption / editMessageText)
  -> raw longer than one message: cleanup first, then publish in parts
  -> history on: save each accepted publish and cleanup edit (source=transcript; Telegram sends no copy)
```

Outgoing direction is checked against the owner returned by Telegram's `getBusinessConnection`; `sender_business_bot` is also accepted as an explicit outgoing signal. Caption text is plain text and limited conservatively to Telegram's 1024 UTF-16 code-unit ceiling. An existing caption is retained unchanged at the start, including its entities, then separated from the transcript by a blank line. A UTF-16-positioned `expandable_blockquote` entity covers only the appended transcript block.

Incoming messages, transcripts that do not fit in one caption, messages outside Telegram's 48-hour Business edit window, uncertain direction, and definite caption-edit rejection, including generic PTB `BadRequest`, use the existing reply path. The first response chunk replies to the original message; continuation chunks use the same Business connection. Caption and reply surfaces follow the same capability policy: use `expandable_blockquote` first, then retry the selected surface once as plain text only after a recognized unsupported-entity rejection. Ambiguous caption-edit transport/backend failures after Telegram may already have seen the request suppress the separate reply instead of risking duplicate transcript delivery.

## Privacy and data

- **Feedback.** Sent only by `hermes telesec feedback send`, by a person or, once the person turns agent reports on, the agent: the message, its source and optional category, the Telesec version, and a contact only when the person adds one. Nothing else is attached. See [Feedback](#feedback).
- **Usage stats.** Off by default. Only when the owner turns them on, in Settings or with `hermes telesec telemetry on`, the plugin sends usage stats to the author through `https://usage.sergeybaus.com` (PostHog): event and feature names from a fixed list, error types, version and OS, and a random install ID, never message content, names, or IDs. See [Usage stats](#usage-stats). No self-updater is included.
- **Network.** The gateway's Telegram Bot API client downloads media, looks up Business owners, edits captions, sends transcripts/status messages and edits them in place after cleanup, sends deletion alerts to the owner's private chat with the bot, and handles owner-panel buttons. For the owner's `/dossier` it deletes that command and posts the contact's dossier into the same Business chat; when it posts nothing, the reason goes only to the owner's private chat with the bot. For the owner's `/stats` it edits that command into a stats card (`editMessageText` with a rich message), sends the card (`sendRichMessage`, else plain text) or a short notice into the same Business chat when the edit fails, and deletes the command and notice (`deleteBusinessMessages`). STT goes to the backend configured in Hermes, which may be local or external. Optional cleanup sends transcripts through `ctx.llm`; opt-in dossiers send retained private-chat text through the same host facade to their own [model task](#dossier-model), by default Vercel AI Gateway → Google with zero data retention, and Hermes may retry a failed call with its fallback chain or main model. When turned on, the dossier message check calls TypeSafe Jev through Vercel AI Gateway and fact extraction calls Cloudflare Workers AI, both directly over HTTPS. Provider retention and costs follow your selected backend. [Usage stats](#usage-stats) go over HTTPS to `https://usage.sergeybaus.com`. The plugin has no separate credential store and does not read credential files: the message check reads `AI_GATEWAY_API_KEY` and `AI_GATEWAY_BASE_URL`, and fact extraction `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`, through the Hermes secret scope of the active profile, and never stores or logs them.
- **Local processes.** Attached-audio checks run `ffprobe` for duration and `ffmpeg` for prefix extraction and normalization, using argument lists without a shell. They operate on transient media in the active profile's cache. If you select [TinyASR](#local-speech-to-text-with-tinyasr), its command runs the same way, without the environment variables that look like keys, tokens, or passwords.
- **Background work.** Claimed transcription runs asynchronously. Opt-in history schedules deletion classification and maintenance; dossiers use a gateway background thread that starts on adapter connect even while they are off and then only checks the stored switch every minute. Once they are on, cycles start at least 3 minutes after connection and normally 30 minutes apart, and send eligible private-chat text to the dossier model without another prompt; disable dossiers to stop new cycles.
- **The owner's chat with the bot.** Telegram delivers your own chat with the bot (the owner panel and your agent chat) as Business updates too. The plugin ignores those copies: they are not captured, transcribed, counted, or used for dossiers, and the ordinary update for the same message still reaches Hermes.
- **Stored data and retention.** `$HERMES_HOME/data/telesec/` holds the switches for all chats, owner/chat modes and connection-owner mappings, per-chat history, dossier, and deletion alert switches, opt-in history JSONL and its contact catalog, and opt-in dossier documents with their previous versions, owner notes, the persona, and worker state. Modes and dossiers remain until explicitly removed. History is kept forever by default (Settings can keep it 1 year, 90 days, or 30 days) with a 1 GiB size target; pruning removes closed monthly partitions, so the current month and pending classifications can exceed the target. See [history removal](docs/HISTORY.md#retention-and-removal), [dossier removal](docs/DOSSIERS.md#storage-and-privacy), and [Update and remove](#update-and-remove).
- Voice/video/audio data is written only to the active Hermes profile's cache while it is processed. The newly created download, attached-audio probe, and any normalized full-file WAV are deleted in a `finally` block after success or failure.
- The configured STT backend receives the media. Depending on your Hermes configuration, that backend may be local or external.
- When cleanup is enabled, the configured host LLM receives the transcript. The system prompt treats transcript contents as untrusted data and forbids following embedded instructions.
- The plugin does not log transcript text. Operational logs include media type, message/chat identifiers, character counts, and errors.
- Error replies are disabled by default. When enabled, the first line of an exception may be sent to the Business chat.
- Voice transcription uses an in-process duplicate key for 24 hours; it resets with the gateway. History uses durable event identities in its JSONL log.
- History is off until turned on in Settings. Once enabled, retained text includes earlier edits and deleted messages. Telegram deletion is not erasure of the local archive; [retention and removal](docs/HISTORY.md#retention-and-removal) are separate controls. **Erase saved history** in a chat's panel or `history forget` deletes one chat's history and its dossier.
- Deletion alerts go only to the owner's private chat with the bot and hold no message text; the deleted text shows only after a tap on **Show text**, read from local history.
- Contact dossiers are off until turned on in Settings, and pause while history is off. History or the dossier off in a chat's panel, or the old server scope rule, pauses that chat's dossier and keeps its messages out of the persona. Once enabled, private chat text from the backfill window and later messages goes to the [dossier model](#dossier-model), and, when they are on, to the message check and fact extraction; groups are never processed. Telesec posts a dossier into a chat only on the owner's `/dossier`, and never adds the owner note or the persona to it; a fact the model took from the note into the dossier is part of it. The post goes out only once the dossier has seen every deletion and edit Telesec recorded in the backfill window; older ones and those Telesec never saw are unknown, the dossier keeps what it learned from messages retention pruned, and the model that drops deleted facts can miss one. Dossiers keep a short document and its previous version, not a second archive; the owner note can reach the dossier model and, through the document, the message check. Their logs carry counts, codes, and error types only. `dossier forget` deletes a dossier and its owner note without touching history, and forgetting or erasing a chat that the persona or its previous version read resets the persona at once ([storage and privacy](docs/DOSSIERS.md#storage-and-privacy)).
- [Group transcription](#group-transcription) is off until you list a group. In a listed group the bot downloads members' recordings, sends transcripts as ordinary bot messages, and edits them after cleanup. The recording goes to the configured STT backend, and the transcript to cleanup when it is on. A request's raw transcript and caption go to the Hermes assistant like the member's own voice message. `group-media.json` keeps only IDs and stages for 24 hours.
- Existing Hermes/Telegram media caches are outside this plugin's ownership and are never scanned or deleted.

## Usage stats

Telesec can send usage stats to its author, so he can see how many installs run, which features they use, and which errors they hit. They are off by default, and nothing is sent until the owner turns them on. The notice the owner gets once in the private chat with the bot:

> Telesec can share usage stats with its author: how often it runs, which features are used, error codes, version and OS, tied to a random install ID. Never message text, transcripts, names, or chat IDs. Usage stats are off: nothing is sent unless you turn them on with the button below, in Settings, or with `hermes telesec telemetry on`. Details: https://usage.sergeybaus.com

- **Turn them on.** Only the owner turns them on, with one of: **Enable usage stats** under the notice, **Share usage stats** in Settings (`/telesec`), or `hermes telesec telemetry on`. Getting or reading the notice, in Telegram or in a terminal, turns nothing on, and neither does `TELESEC_TELEMETRY=1`, even on an install updated from 0.17. An install updated from 0.17, which sent usage stats by default once the owner had seen its notice, stops sending; one where the owner turned them on keeps them on.
- **What is sent.** `app_installed` once, `app_started` when the gateway starts, `feature_used` with a name from a fixed list in [`usage_stats.py`](usage_stats.py) (such as `voice transcribed`, `transcript cleanup`, `group transcript`, `group request`, `history capture`, `dossier update`, `owner panel`, `settings changed`, or a command such as `history stats`), and `error_occurred` with an error type or code only (such as `stt.failed` or `dossier.timeout`). Each event goes at most once a UTC day. Every event carries the Telesec version, the OS and its version, the CPU architecture, the Python version, `channel` and `mode` (both `plugin`), and a random install ID.
- **Never sent.** Message text, transcripts, captions, contact or chat names, chat, user, or connection IDs, file names, paths, settings values, keys, or the text of an error.
- **The notice.** The gateway sends it once, while the owner has not chosen, at the next Business message or when the owner opens the owner panel or Settings. Only an owner of every connected account gets it, because only that owner can switch usage stats in Settings. It is recorded as sent only once Telegram has accepted it.
- **Turn them off.** Any one of these: **Don't share** in Settings, `hermes telesec telemetry off`, `TELESEC_TELEMETRY=0`, or `DO_NOT_TRACK=1` in the gateway's environment. Settings and the command apply at the gateway's next event, with no restart; a variable needs a restart. `off` deletes the install ID and the daily counters. Usage stats are also off in CI, in test runs, and in development versions.
- **Where it goes.** Each event is one HTTPS request to `https://usage.sergeybaus.com`, which passes it to PostHog (US), the processor. PostHog receives the gateway's IP address, derives the country from it, and keeps the address with the event; it keeps no person profiles. What is collected, the public numbers, and how to have your events deleted with your install ID: https://usage.sergeybaus.com.
- **On disk.** `$HERMES_HOME/data/telesec/telemetry.json` holds the install ID, the switch, the notice version, and the last day each event went; `usage-notice-sent` next to it records that the gateway sent the notice.

```bash
hermes telesec telemetry            # status: on or off, why, and the install ID
hermes telesec telemetry on
hermes telesec telemetry off
hermes telesec telemetry status --format json
```

## Feedback

Tell the author when Telesec gets in your way: a command or setting you looked for and did not find, docs that misled you, an error, or a workaround, even one that let the task succeed ("there was no date filter, so I exported everything and filtered it myself"). Thanks are welcome too. You need no account; the report goes privately to the author, and you get a receipt ID.

```bash
hermes telesec feedback send --source human --category friction "I couldn't find how to export one week of history."
hermes telesec feedback send --source human --category thanks --contact you@example.com "Voice notes are a joy now."
```

- **What is sent.** Your message (up to 4000 characters), `--source`, an optional `--category` (`friction`, `bug`, `feature`, `thanks`, or `frustration`), the Telesec version, and `--contact` (up to 200 characters) only if you add it because you want an answer. No logs, files, command lines, chat content, or IDs are attached. Feedback is separate from [usage stats](#usage-stats) and is never counted there.
- **Where it goes.** One HTTPS request to `https://www.sergeybaus.com/api/feedback` with a new `Idempotency-Key` per report. Redirects are never followed. Only an answer with a receipt ID counts as sent.
- **When it fails.** `Not sent: the receiver refused it` means nothing was stored; after a refusal with 409 the key belongs to another report, so send again without `--key`. `Not sent: the receiver is busy` (429) means nothing was stored yet: wait as long as it says, then repeat with the `--key` it shows. `Delivery unconfirmed` (no answer, a timeout, a server error, or an answer without a receipt) means the author may or may not have it; Telesec has already tried twice more with the same key, and the message shows `--key` to repeat it later, so the author gets it at most once. The receiver's own answer is never printed.
- **Your agent.** Telesec's `feedback` skill asks the Hermes agent to report what it ran into in its own words, labelled `--source agent`, and never to describe your feelings: an agent report has no contact and no `thanks` or `frustration` category. Until you turn agent reports on, the agent only shows you a draft; ask it to send the draft and it goes as yours (`--source human`).
- **Turning agent reports on and off.** Only you turn them on: run `hermes telesec feedback agent on` in a terminal and type `yes`. It refuses when an agent or a script runs it. `hermes telesec feedback agent off` turns them off again, and the agent may run it when you ask. `hermes telesec feedback agent` shows the state.
- **Who can send.** In Telegram only the owner can send, from the private chat with the bot. A contact who writes in a Business chat cannot make the agent send feedback, even with `TELESEC_AGENT_ENABLE=1`, and the skill tells the agent never to include Telegram messages, transcripts, names, or chat IDs.

```bash
hermes telesec feedback agent --format json   # {"agent_reports": false}
hermes telesec feedback send --source agent --category friction --format json "..."
# {"sent": true, "id": "..."}, or {"sent": false, "reason": "agent-reports-off" | "refused" | "busy" | "unconfirmed" | "not-owner", ...}
```

## Known limitations

- Without [`business_owner_id`](#serve-only-one-business-account), Telesec serves every Business account that connects the bot.
- In a gateway that serves several profiles, each profile uses its own keys and data. Put its keys in its own `.env`: Hermes 0.21.6 to 0.22.2 ignore keys that are only in the gateway's environment there. `TELESEC_*` environment variables are shared by all profiles of the gateway.
- Native Telegram handlers require Hermes's in-process plugin mode; `plugins.isolation: host` cannot pass the Telegram Application to this plugin.
- STT calls Hermes's internal `tools.transcription_tools.transcribe_audio`. This produces a catalog warning. Hermes 1.0.8 added a public call for plugins, `ctx.media.transcribe`; Telesec does not use it yet, because older supported Hermes versions do not have it ([NousResearch/hermes-agent#142505](https://github.com/NousResearch/hermes-agent/issues/142505)). Hermes 0.23.6 moved the module ([NousResearch/hermes-agent#156570](https://github.com/NousResearch/hermes-agent/pull/156570)) and keeps the old name importable for pinned catalog plugins: the plugin guide of Hermes 1.1.1 says "supported through v1.2 and removed no earlier than v1.3.0". Telesec keeps the old name, because the new one is internal too. `requires_hermes` allows every Hermes below 1.2.0, but the newest one Telesec was checked on is 1.1.2: newer 1.1.x patches are allowed but not checked. If one of them drops the old name, Telesec stops transcribing on it until a new release. Tracked in [#118](https://github.com/neoromantic/telesec/issues/118); [submission notes](docs/CATALOG_SUBMISSION.md) explain the dependency.
- History starts when enabled and captures text only; it cannot retrieve old chats, media, or captions. Transcripts posted before 0.17.1 never reached history, and the upgrade does not add them back. Local history preserves deleted text until retention, an erase, or explicit removal.
- Dossiers need history and a separate opt-in. They cover private contacts (a chat's 📇 Dossier switch skips one) and keep what they learned after retention prunes history. A dossier is a model's summary and can be wrong; correct it with an owner note. Drafts and automatic replies are planned.
- Attached-audio speech detection is a heuristic; recognized vocals may pass. LLM cleanup can change meaning; the contact may read the raw transcript before cleanup edits it, and a cleaned reply shows Telegram's "edited" mark. The surface is chosen from the raw text: a raw reply stays a reply even when the cleaned text would fit a caption.
- Claimed updates stop before Hermes's group-99 ingress counter, which can produce a stale health warning. Telegram permissions and edit/send windows still apply.
- [Group transcription](#group-transcription) depends on Hermes internals that have no public API. Telesec cannot see whether Hermes accepted or refused a request. In a shared forum topic a request follows Hermes's busy rules and can interrupt another member's turn. Hermes's observe mode for unmentioned messages does not apply to spoken requests. Hermes sends the answer itself, so its own fallbacks decide where it goes when a topic was deleted. A spoken request adds one line to the channel prompt, so in a session that mixes typed and spoken requests Hermes rebuilds its cached agent more often, and its later automatic turns there (such as goal follow-ups) keep that line. Gateways with `multiplex_profiles` are not verified.

## Failure behavior

- Non-Telegram and non-Business events pass through untouched, except recordings in a group listed for [group transcription](#group-transcription). Generic documents and video in Business chats are consumed without transcription unless agent routing is explicitly enabled.
- Media skipped by a chat's [transcription mode](#per-chat-transcription-modes) is claimed before download and posts nothing. A modes file that was never readable, unknown direction under `own`/`peer`, or a failed owner lookup on a connection with no recorded owner transcribe as usual. With [`business_owner_id`](#serve-only-one-business-account) set, an unknown owner is not served at all.
- A chat with [history off](#per-chat-history-and-dossier) records nothing, and so does a chat id that some owner paused while the owner of the update's connection is unknown. A chat the [old server scope](#moving-from-the-history-environment-variables) keeps out records nothing unless its owner turned it on, and an unknown owner counts as not. A `chat-settings.json` that was never readable pauses history and dossiers for every chat.
- Disabled and pass-through modules do not consume the event's duplicate identity.
- A module enable/route exception is logged and contained, and later modules still receive the event.
- Background module exceptions are contained and cannot crash the gateway.
- Missing bot or Business connection data stops processing without invoking an agent.
- STT failure sends nothing unless error replies are enabled.
- Empty STT output sends nothing.
- Attached audio with missing/zero/oversize byte metadata, excessive known duration, unknown local duration, probe extraction/STT failure, or no meaningful probe speech is silently suppressed after being claimed; it never invokes the agent path.
- The raw transcript is visible before cleanup starts. An initial cleanup call that times out or is denied by the trust gate leaves it as it is. In `enriched` mode, empty output or a catastrophic size change gets one feedback retry. Ordinary shortening, semantic edits, missing numbers, changed negations, and absent paragraph breaks are not validator failures; the first structurally usable enhancement is published.
- Caption direction checks, length checks, edit-window checks, and definite caption-edit rejections fall back to a separate expandable transcript reply.
- A recognized unsupported-entity response retries the selected caption or reply surface once without the new entity; PTB `BadRequest` counts as a definite caption rejection unless it is the recognized not-modified or unsupported-entity case, while `TimedOut`, other `NetworkError` failures, and unrelated exceptions suppress the reply fallback to avoid duplicates.
- A successful caption edit never also sends a transcript reply.
- A cleanup edit that Telegram rejects, that loses its connection, or that targets a deleted or owner-edited transcript leaves the raw text; Telesec never truncates text to make an edit fit. A gateway restart during cleanup also leaves the raw text.
- A deletion alert that cannot be sent (unknown owner, Telegram error) is logged and dropped; history keeps the deletion.

## Testing

Tests cover the history CLI and disk recovery, transcript behavior, and real PTB handler/HTTP contracts with simulated Telegram responses. They need no Telegram token, provider credential, network call, or running gateway.

```bash
uv sync
uv run --with pytest-xdist pytest -q -n auto
```

Live Telegram client rendering and provider cleanup quality require a separate configured smoke test. The [verification guide](docs/VERIFY.md) records the boundary.

## License

[MIT](LICENSE)

Made by [Sergey Baus](https://www.sergeybaus.com).
