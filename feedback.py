"""Feedback to the Telesec author: ``hermes telesec feedback``.

A short message in the sender's own words goes privately to the author: POST ``ENDPOINT`` with JSON
``{product, message, source, category?, version?, contact?}`` and an ``Idempotency-Key`` header, a UUID per
report that every retry of it reuses. A 2xx answer with ``{"id": "..."}`` means the report is stored; ``id``
is the receipt. No account is needed. Redirects are never followed, so the report goes only to ``ENDPOINT``.

Outcomes: sent (a receipt), refused (the receiver said no: nothing stored), busy (429: nothing stored, wait
``Retry-After`` before the same ``--key``), and delivery unconfirmed (no answer, a timeout, 408, 425, 5xx, or a
2xx without a receipt: the author may or may not have it, and the same ``--key`` repeats it at most once).
The receiver's answer is never printed.

``source`` is ``human`` when a person asked to send the report (their words, or a draft they approved) and
``agent`` when an agent sends its own observation. The agent may do that only after the person runs
``feedback agent on`` in a terminal and types yes; until then the command prints a draft and sends nothing.
An agent report has no contact and no ``thanks`` or ``frustration``: those are a person's to give.

Feedback is not usage stats: it is never counted there, and nothing is attached automatically besides the
product and its version. In a Telegram session only a Business owner may send, from their private chat with
the bot, so a Business contact who reaches the agent can never send a report in the owner's name.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from . import transcription_modes as _modes
from . import usage_stats as _usage

logger = logging.getLogger(__name__)

PRODUCT = "telesec"
ENDPOINT = "https://www.sergeybaus.com/api/feedback"
CATEGORIES = ("friction", "bug", "feature", "thanks", "frustration")
AGENT_CATEGORIES = ("friction", "bug", "feature")  # thanks and frustration are a person's feelings
SOURCES = ("human", "agent")
MAX_MESSAGE = 4000  # UTF-16 code units after trimming, as the receiver counts
MAX_CONTACT = 200
DEFAULT_RETRY_AFTER = 600
TIMEOUT = 10.0
RETRY_DELAYS = (1.0, 3.0)  # then delivery is unconfirmed; the same key makes a later repeat safe
STATE_FILE = "feedback.json"
# Set in processes an agent starts: a Hermes session's tools, and other coding agents' terminals.
AGENT_ENV = ("HERMES_SESSION_ID", "HERMES_SESSION_KEY", "HERMES_SESSION_PLATFORM", "CLAUDECODE", "CODEX_THREAD_ID",
             "CODEX_SANDBOX", "CURSOR_AGENT", "GEMINI_CLI")
ON_COMMAND = "hermes telesec feedback agent on"
OFF_COMMAND = "hermes telesec feedback agent off"


class Refused(Exception):
    """The receiver answered that it will not take the report; sending it again changes nothing."""

    def __init__(self, status: int) -> None:
        super().__init__(f"the receiver refused it ({status})")
        self.status = status


class Unconfirmed(Exception):
    """No receipt: the report may or may not be stored."""


class Busy(Exception):
    """429: not stored; the receiver asks to wait ``retry_after`` seconds before the same key is sent again."""

    def __init__(self, retry_after: int) -> None:
        super().__init__("the receiver is busy (429)")
        self.retry_after = retry_after


def skill_path() -> Path:
    return Path(__file__).resolve().parent / "skills" / "feedback" / "SKILL.md"


# --- The person's consent to agent reports ---------------------------------------------------------


def _state_path() -> Path:
    return _usage.state_dir() / STATE_FILE


def agent_reports_allowed() -> bool:
    try:
        state = json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(state, dict) and state.get("agent_reports") is True


def set_agent_reports(on: bool) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False,
                                     prefix=".feedback-", suffix=".tmp") as tmp:
        json.dump({"agent_reports": on}, tmp)
    os.replace(tmp.name, path)


def run_by_agent() -> bool:
    """Is this process started by an agent? Hermes itself sets AI_AGENT=hermes-agent in every `hermes` run."""
    if any(os.environ.get(name, "").strip() for name in AGENT_ENV):
        return True
    return os.environ.get("AI_AGENT", "").strip() not in ("", "hermes-agent")


def session_refusal() -> str | None:
    """Why this Hermes session may not send, or None. Outside Telegram the host's own access rules apply."""
    if os.environ.get("HERMES_SESSION_PLATFORM", "").strip().casefold() != "telegram":
        return None
    actor = (os.environ.get("HERMES_SESSION_ACTOR_ID") or os.environ.get("HERMES_SESSION_USER_ID") or "").strip()
    chat = os.environ.get("HERMES_SESSION_CHAT_ID", "").strip()
    try:
        owners = set(_modes.default_store().snapshot().owners())
    except Exception:  # noqa: BLE001 - fail closed
        owners = set()
    if actor and actor == chat and actor in owners:
        return None
    return ("In Telegram, only the Telesec owner can send feedback, from their private chat with the bot. "
            "Never send it for someone else in a Business chat.")


# --- Sending ---------------------------------------------------------------------------------------


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None  # the 3xx surfaces as an HTTPError: a private report never goes to another URL


_OPENER = urllib.request.build_opener(_NoRedirect)


def payload(message: str, source: str, *, category: str | None = None, contact: str | None = None,
            version: str | None = None) -> dict[str, str]:
    body = {"product": PRODUCT, "message": message.strip(), "source": source}
    if category:
        body["category"] = category
    version = _usage.plugin_version() if version is None else version
    if version:
        body["version"] = version
    if contact and contact.strip():
        body["contact"] = contact.strip()
    return body


def _post_once(body: dict[str, str], key: str) -> str:
    request = urllib.request.Request(
        ENDPOINT, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json", "Idempotency-Key": key,
                 "User-Agent": f"{PRODUCT}/{body.get('version') or 'dev'}"})
    try:
        with _OPENER.open(request, timeout=TIMEOUT) as response:
            status, raw = response.status, response.read(65536)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise Busy(_retry_after(exc.headers.get("Retry-After"))) from None
        if exc.code in (408, 425) or exc.code >= 500:
            raise Unconfirmed(f"the receiver answered {exc.code}") from None
        raise Refused(exc.code) from None
    except (urllib.error.URLError, OSError) as exc:  # a timeout too
        raise Unconfirmed(f"no answer from the receiver ({type(exc).__name__})") from None
    try:
        receipt = json.loads(raw).get("id")
    except (ValueError, AttributeError):
        receipt = None
    if not isinstance(receipt, str) or not receipt.strip():
        raise Unconfirmed(f"the receiver answered {status} without a receipt")
    return receipt


def _retry_after(value: str | None) -> int:
    """Seconds from a Retry-After header (seconds only; the receiver sends no dates)."""
    try:
        return max(1, int(str(value).strip()))
    except ValueError:
        return DEFAULT_RETRY_AFTER


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def send(body: dict[str, str], key: str) -> str:
    """POST the report, trying again with the same key while delivery is unconfirmed. Returns the receipt."""
    delays = iter(RETRY_DELAYS)
    while True:
        try:
            return _post_once(body, key)
        except Unconfirmed:
            delay = next(delays, None)
            if delay is None:
                raise
            time.sleep(delay)


# --- CLI: hermes telesec feedback send ... | agent [status|on|off] -----------------------------------


def add_parser(subs: Any) -> None:
    parser = subs.add_parser(
        "feedback", help="Tell the Telesec author what was missing, confusing, broken or good",
        description="Send a short private note to the Telesec author. Workarounds are worth reporting too, "
                    "even ones that worked. No account; you get a receipt id.")
    actions = parser.add_subparsers(dest="feedback_action")
    send_parser = actions.add_parser("send", help="Send a note (an agent without consent gets a draft)")
    send_parser.add_argument("message", help="What happened, in your own words; '-' reads standard input")
    send_parser.add_argument("--source", choices=SOURCES, required=True,
                             help="human: a person asked to send it; agent: the agent's own observation")
    send_parser.add_argument("--category", choices=CATEGORIES,
                             help=f"Optional; an agent uses only {', '.join(AGENT_CATEGORIES)}")
    send_parser.add_argument("--contact", help="How to reach you, only if you want an answer (never for an agent)")
    send_parser.add_argument("--key", help="The key printed when delivery was unconfirmed, to repeat it safely")
    agent_parser = actions.add_parser("agent", help="Show or change whether agents may send their own feedback")
    agent_parser.add_argument("state", nargs="?", choices=("status", "on", "off"), default="status")
    for sub in (send_parser, agent_parser):
        sub.add_argument("--format", choices=("text", "json"), default="text")


def _emit(as_json: bool, result: dict[str, Any], text: str, code: int) -> int:
    print(json.dumps(result, ensure_ascii=False) if as_json else text)
    return code


def _send(args: argparse.Namespace, as_json: bool) -> int:
    message = sys.stdin.read(65536) if args.message == "-" else args.message
    if not message.strip():
        return _emit(as_json, {"sent": False, "reason": "empty"}, "error: the message is empty", 2)
    if utf16_length(message.strip()) > MAX_MESSAGE:
        return _emit(as_json, {"sent": False, "reason": "too-long"},
                     f"error: the message is longer than {MAX_MESSAGE} characters; shorten it", 2)
    if args.contact and utf16_length(args.contact.strip()) > MAX_CONTACT:
        return _emit(as_json, {"sent": False, "reason": "too-long"},
                     f"error: --contact is longer than {MAX_CONTACT} characters", 2)
    if args.source == "agent" and args.contact:
        return _emit(as_json, {"sent": False, "reason": "contact-from-agent"},
                     "error: --contact is the person's to give; an agent's own observation goes without one", 2)
    if args.source == "agent" and args.category not in (None, *AGENT_CATEGORIES):
        return _emit(as_json, {"sent": False, "reason": "category-from-agent"},
                     f"error: an agent's own observation is {', '.join(AGENT_CATEGORIES)} or has no category", 2)
    if args.key is not None:
        try:
            key = str(uuid.UUID(args.key))
        except ValueError:
            return _emit(as_json, {"sent": False, "reason": "bad-key"}, "error: --key must be a UUID", 2)
    else:
        key = str(uuid.uuid4())
    refusal = session_refusal()
    if refusal:
        return _emit(as_json, {"sent": False, "reason": "not-owner"}, f"Not sent. {refusal}", 1)
    body = payload(message, args.source, category=args.category, contact=args.contact)
    if args.source == "agent" and not agent_reports_allowed():
        text = (f"Draft, not sent: agents send their own feedback only once the person runs `{ON_COMMAND}`.\n"
                "Show the person this draft. If they ask you to send it, run the same command with --source human."
                f"\n\n  {body['message']}")
        return _emit(as_json, {"sent": False, "reason": "agent-reports-off", "draft": body}, text, 1)
    try:
        receipt = send(body, key)
    except Refused as exc:
        hint = " This --key belongs to another report: send again without --key." if exc.status == 409 else ""
        return _emit(as_json, {"sent": False, "reason": "refused", "error": str(exc)},
                     f"Not sent: {exc}. Nothing was stored.{hint}", 1)
    except Busy as exc:
        text = (f"Not sent: {exc}. Wait {exc.retry_after} seconds, then run the same command again with --key {key}.")
        return _emit(as_json, {"sent": False, "reason": "busy", "retry_after": exc.retry_after, "key": key}, text, 1)
    except Unconfirmed as exc:
        text = (f"Delivery unconfirmed: {exc}. The author may or may not have it.\n"
                f"Run the same command again with --key {key}: the author gets it at most once.")
        return _emit(as_json, {"sent": False, "reason": "unconfirmed", "error": str(exc), "key": key}, text, 1)
    return _emit(as_json, {"sent": True, "id": receipt}, f"Sent to the Telesec author. Receipt: {receipt}", 0)


def _agent(args: argparse.Namespace, as_json: bool) -> int:
    if args.state == "off":
        set_agent_reports(False)
    elif args.state == "on":
        if run_by_agent() or not sys.stdin.isatty():
            return _emit(as_json, {"agent_reports": agent_reports_allowed(), "reason": "person-only"},
                         f"Not changed: only the person turns this on. Run `{ON_COMMAND}` yourself, in a terminal.", 1)
        print("Let AI agents send the Telesec author their own observations, such as a missing option or a "
              "workaround, without asking you each time? They never attach Telegram content, files, logs, or your "
              "contact. Type yes to allow: ", end="", file=sys.stderr, flush=True)
        if sys.stdin.readline(64).strip().casefold() != "yes":
            return _emit(as_json, {"agent_reports": agent_reports_allowed(), "reason": "not-confirmed"},
                         "Nothing changed.", 1)
        set_agent_reports(True)
    on = agent_reports_allowed()
    text = (f"Agents may send their own feedback about Telesec. `{OFF_COMMAND}` stops them." if on else
            f"Agents only draft feedback for you to send. `{ON_COMMAND}` lets them send their own.")
    return _emit(as_json, {"agent_reports": on}, text, 0)


def handle_cli(args: argparse.Namespace) -> int:
    action = getattr(args, "feedback_action", None)
    as_json = getattr(args, "format", None) == "json"
    if action == "send":
        return _send(args, as_json)
    if action == "agent":
        return _agent(args, as_json)
    print("Usage: hermes telesec feedback <send|agent> ...")
    return 1
