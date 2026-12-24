# noxma monitoring — external dead-man check

`heartbeat_check.py` is run by `.github/workflows/noxma-heartbeat.yml` every 5 minutes from GitHub Actions (external to `noxma-server`).

It fetches `HEARTBEAT_URL` (repo variable; default `http://103.208.24.131/_heartbeat/health.json`) and sends a Telegram alert when:

- the heartbeat endpoint is unreachable / invalid, or
- the server heartbeat `epoch` is older than 15 minutes (`MAX_AGE_SECONDS=900`), or
- any bot heartbeat listed in `bots` is older than 15 minutes.

Repo configuration:

- Secret `TELEGRAM_BOT_TOKEN` — Telegram bot token (same bot as server monitoring)
- Secret `TELEGRAM_CHAT_ID` — target chat id
- Variable `HEARTBEAT_URL` — optional override; defaults to the noxma-server IP URL above

Manual test:

```bash
gh workflow run noxma-heartbeat.yml -R akarat27/infra-noxma
# or with a stricter max age for stale-heartbeat testing:
gh workflow run noxma-heartbeat.yml -R akarat27/infra-noxma -f max_age_seconds=1
```

Note: GitHub disables scheduled workflows after 60 days without repository activity; any commit to this repository re-enables them.
