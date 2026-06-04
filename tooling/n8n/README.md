# n8n Tooling

Small helper scripts for inspecting and updating n8n workflows.

## Environment

Set these values locally before running the scripts:

```sh
export N8N_BASE_URL="https://n8n.koeff.com"
export N8N_API_KEY="..."
export DISCORD_WEBHOOK_URL="..."
```

`DISCORD_WEBHOOK_URL` is only needed by workflows or scripts that post to Discord.

Do not commit API keys, Discord webhook URLs, execution dumps, email payloads, or exported live workflow responses.

Runtime artifacts belong in `tooling/n8n/artifacts/`, which is intentionally ignored by git.

## Scripts

- `fetch_execution.py`: fetch one execution with data and save it under `artifacts/`.
- `inspect_execution.py`: print a compact execution summary.
- `upload_workflow.py`: create or update a workflow JSON through the n8n API.
- `test_homeheed_webhook.py`: send small Homeheed-like test payloads to the configured webhook URL.

