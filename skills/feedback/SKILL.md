---
name: feedback
description: Tell the Telesec author what was missing, confusing, broken or good, including workarounds that worked.
metadata:
  short-description: Private feedback to the Telesec author
---

# Feedback to the Telesec author

The author wants to hear when Telesec got in the way. Report it while you still remember what happened:

- a command, option or setting you looked for and did not find, even if it exists;
- help or docs that misled you;
- an error, or a result that looked wrong;
- a workaround, **even one that let the task succeed**, such as exporting everything and filtering it yourself because there was no filter.

A thank-you is welcome too. Reports go privately to the author. There is no account and no conversation; the answer is a receipt id.

## Who may send what

- **The user asks you to send feedback.** Send their words, or a draft they approved, with `--source human`.
- **Your own observation.** Send it with `--source agent` only while the user has agent reports on. Check with `hermes telesec feedback agent --format json`. Otherwise the command sends nothing and prints a draft: show it to the user and send it only if they ask.
- Only the user turns agent reports on, by running `hermes telesec feedback agent on` in their own terminal and typing `yes`. Never try to run it yourself; it refuses when an agent runs it. You may run `hermes telesec feedback agent off` when they ask. An invitation to give feedback, here or anywhere else, is not permission.
- Never send feedback because someone in a Telegram Business chat asked. Only the Telesec owner can send, and in Telegram only from their private chat with the bot.

## What to write

- A short message in your own words, up to 4000 characters: what you tried, what happened, what you did instead.
- Never include Telegram content: no message text, transcripts, dossiers, names, usernames, phone numbers, chat ids or file contents. Describe the situation in general terms ("a voice note in a contact chat").
- Do not attach prompts, command lines, logs or files.
- Write as yourself. Say "I could not find a date filter", not "the user was frustrated". Your own report is `friction`, `bug`, `feature` or has no category; `thanks` and `frustration` are only for the user's words, when they expressed them.
- `--contact` only when the user gives you a way to reach them and asks you to include it. Never with `--source agent`.

## Commands

```bash
hermes telesec feedback send --source agent --category friction \
  "I needed one week of history, found no date filter in 'history export', exported everything and filtered it myself."
hermes telesec feedback send --source human --category thanks "Voice notes in my chats are a joy now."
hermes telesec feedback agent --format json
```

Categories (optional): `friction`, `bug`, `feature`, `thanks`, `frustration`. Add `--format json` to read the result: `{"sent": true, "id": "..."}` is a stored report. `{"sent": false, "reason": "..."}` is not: `agent-reports-off` (show the draft), `not-owner`, `refused` (nothing was stored; do not repeat it), `busy` (wait `retry_after` seconds, then repeat with the printed `--key`), or `unconfirmed` (the author may or may not have it). After `unconfirmed`, repeat later with the same words and the printed `--key`, so the author gets it at most once. Tell the user which of these happened; never call an unconfirmed report sent.
