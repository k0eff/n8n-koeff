import json
import sys
from pathlib import Path

from n8n_api import request_json


def main():
    execution_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not execution_id:
        raise SystemExit("Usage: fetch_execution.py <execution_id>")

    data = request_json(f"/executions/{execution_id}?includeData=true")
    artifacts_dir = Path(__file__).resolve().parent / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    output_path = artifacts_dir / f"execution_{execution_id}.json"
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"Saved execution data to {output_path}")


if __name__ == "__main__":
    main()

