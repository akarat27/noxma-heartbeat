#!/usr/bin/env python3
"""External dead-man check for noxma-server and its bots.

Runs from GitHub Actions every 5 minutes. Fetches the server heartbeat JSON
served by the monitoring-heartbeat container behind Traefik, and sends a
Telegram alert when the heartbeat is unreachable, invalid, or stale.
"""
import json
import os
import sys
import time
import urllib.request


def send_telegram(token, chat_id, text):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        body = json.loads(response.read().decode())
    if not body.get("ok"):
        raise RuntimeError(f"telegram rejected message: {body.get('description')}")
    return (body.get("result") or {}).get("message_id")


def main():
    url = os.environ.get("HEARTBEAT_URL") or "http://103.208.24.131/_heartbeat/health.json"
    max_age = int(os.environ.get("MAX_AGE_SECONDS") or "900")
    token = os.environ.get("TELEGRAM_BOT_TOKEN") or ""
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or ""
    now = int(time.time())
    problem = None
    data = None

    try:
        request = urllib.request.Request(
            url,
            headers={"Cache-Control": "no-cache", "User-Agent": "noxma-heartbeat-check"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            status = response.status
            raw = response.read(65536)
        if status != 200:
            problem = f"heartbeat HTTP {status} from {url}"
        else:
            data = json.loads(raw.decode())
    except Exception as exc:  # noqa: BLE001
        problem = f"heartbeat unreachable or invalid ({url}): {exc}"

    if problem is None and isinstance(data, dict):
        epoch = data.get("epoch") or data.get("timestamp")
        if not isinstance(epoch, (int, float)):
            problem = "heartbeat JSON has no epoch field"
        else:
            age = now - int(epoch)
            if age > max_age:
                problem = (
                    f"noxma-server heartbeat is STALE: last update {age}s ago "
                    f"(limit {max_age}s), status={data.get('status')}, host={data.get('host')}"
                )
            else:
                bots = data.get("bots") or {}
                stale_bots = []
                for name, info in bots.items():
                    bot_epoch = (info or {}).get("epoch")
                    if isinstance(bot_epoch, (int, float)):
                        bot_age = now - int(bot_epoch)
                        if bot_age > max_age:
                            stale_bots.append(f"{name} ({bot_age}s)")
                if stale_bots:
                    problem = f"bot heartbeat STALE: {', '.join(stale_bots)} (limit {max_age}s)"
    elif problem is None:
        problem = "heartbeat JSON root is not an object"

    if problem is None:
        age = now - int(data.get("epoch"))
        print(
            f"OK: heartbeat fresh, age={age}s status={data.get('status')} "
            f"bots={list((data.get('bots') or {}).keys())}"
        )
        return 0

    print(f"ALERT: {problem}")
    if not token or not chat_id:
        print("ERROR: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID secrets are missing; cannot alert", file=sys.stderr)
        return 1
    text = (
        f"🚨 [noxma-server external dead-man] {problem}\n"
        f"checked_at={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now))}\n"
        f"source={url}"
    )
    message_id = send_telegram(token, chat_id, text)
    print(f"Telegram alert sent message_id={message_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
