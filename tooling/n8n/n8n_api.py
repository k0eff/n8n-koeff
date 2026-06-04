import json
import os
import urllib.request


def env(name, default=None):
    value = os.environ.get(name, default)
    if value is None or value == "":
        raise SystemExit(f"Missing required environment variable: {name}")
    return value


def base_url():
    return env("N8N_BASE_URL", "https://n8n.koeff.com").rstrip("/")


def headers(content_type=None):
    result = {
        "X-N8N-API-KEY": env("N8N_API_KEY"),
        "User-Agent": "n8n-koeff-tooling/1.0",
    }
    if content_type:
        result["Content-Type"] = content_type
    return result


def request_json(path, method="GET", payload=None):
    data = None
    request_headers = headers()
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers = headers("application/json")

    req = urllib.request.Request(
        f"{base_url()}/api/v1{path}",
        data=data,
        headers=request_headers,
        method=method,
    )
    with urllib.request.urlopen(req) as res:
        body = res.read().decode("utf-8")
        return json.loads(body) if body else {}

