"""Optional failure alert hook supporting Discord webhooks and Telegram bots.

No-ops cleanly (no crash, no network call) when alert secrets are unset.
Never logs or leaks webhook URLs, bot tokens, or API secrets.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

DEFAULT_TIMEOUT_SEC = 10

_LEVEL_PREFIX = {
    "info": "[INFO]",
    "warning": "[WARN]",
    "error": "[ERROR]",
    "critical": "[CRITICAL]",
}

_DISCORD_COLORS = {
    "info": 0x3B82F6,
    "warning": 0xF59E0B,
    "error": 0xEF4444,
    "critical": 0x991B1B,
}

_SECRET_ENV_VARS = (
    "YOUTUBE_REFRESH_TOKEN",
    "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "DISCORD_WEBHOOK_URL",
    "TELEGRAM_BOT_TOKEN",
)


def _redact_secrets(text: str) -> str:
    cleaned = str(text or "")
    for name in _SECRET_ENV_VARS:
        val = os.getenv(name, "").strip()
        if len(val) >= 8 and val in cleaned:
            cleaned = cleaned.replace(val, "[REDACTED]")
    return cleaned


def _post_json(url: str, payload: dict[str, Any], timeout: int = DEFAULT_TIMEOUT_SEC) -> int:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib_request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "moja-ops-alerts/1.0",
        },
        method="POST",
    )
    with urllib_request.urlopen(req, timeout=timeout) as resp:
        return int(getattr(resp, "status", 200))


def send_alert(
    title: str,
    message: str,
    *,
    level: str = "warning",
    context: str = "",
    timeout: int = DEFAULT_TIMEOUT_SEC,
) -> dict[str, Any]:
    """Send a short alert to Discord and/or Telegram if configured; otherwise no-op."""
    discord_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    telegram_ready = bool(tg_token and tg_chat_id)

    if not discord_url and not telegram_ready:
        return {"sent": False, "skipped": True, "channels": {}}

    lvl = level.strip().lower() if level else "warning"
    prefix = _LEVEL_PREFIX.get(lvl, "[ALERT]")
    safe_title = _redact_secrets(title).strip()[:180] or "MojaWire alert"
    safe_message = _redact_secrets(message).strip()
    safe_context = _redact_secrets(context).strip()
    body = safe_message if not safe_context else f"{safe_message}\nContext: {safe_context}"

    channels: dict[str, dict[str, Any]] = {}
    any_sent = False

    if discord_url:
        try:
            payload = {
                "embeds": [
                    {
                        "title": f"{prefix} {safe_title}"[:250],
                        "description": body[:1900],
                        "color": _DISCORD_COLORS.get(lvl, 0xF59E0B),
                    }
                ]
            }
            status = _post_json(discord_url, payload, timeout=timeout)
            ok = 200 <= status < 300
            channels["discord"] = {"ok": ok, "status": status}
            any_sent = any_sent or ok
        except urllib_error.HTTPError as exc:
            channels["discord"] = {"ok": False, "status": int(exc.code)}
            print(f"[alerts] Discord alert failed with HTTP {exc.code}.")
        except Exception as exc:  # noqa: BLE001
            channels["discord"] = {"ok": False, "error": type(exc).__name__}
            print(f"[alerts] Discord alert failed ({type(exc).__name__}).")

    if telegram_ready:
        try:
            tg_url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            text = f"{prefix} {safe_title}\n\n{body}"[:3800]
            payload = {
                "chat_id": tg_chat_id,
                "text": text,
                "disable_web_page_preview": True,
            }
            status = _post_json(tg_url, payload, timeout=timeout)
            ok = 200 <= status < 300
            channels["telegram"] = {"ok": ok, "status": status}
            any_sent = any_sent or ok
        except urllib_error.HTTPError as exc:
            channels["telegram"] = {"ok": False, "status": int(exc.code)}
            print(f"[alerts] Telegram alert failed with HTTP {exc.code}.")
        except Exception as exc:  # noqa: BLE001
            channels["telegram"] = {"ok": False, "error": type(exc).__name__}
            print(f"[alerts] Telegram alert failed ({type(exc).__name__}).")

    return {"sent": any_sent, "skipped": False, "channels": channels}


def _main() -> int:
    parser = argparse.ArgumentParser(description="Send optional Discord/Telegram failure alert.")
    parser.add_argument("--title", required=True)
    parser.add_argument("--message", required=True)
    parser.add_argument("--level", default="warning", choices=["info", "warning", "error", "critical"])
    parser.add_argument("--context", default="")
    args = parser.parse_args()
    result = send_alert(args.title, args.message, level=args.level, context=args.context)
    if result.get("skipped"):
        print("[alerts] Alert secrets not configured; skipped cleanly.")
    else:
        print(f"[alerts] Delivery result: sent={result.get('sent')} channels={result.get('channels')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
