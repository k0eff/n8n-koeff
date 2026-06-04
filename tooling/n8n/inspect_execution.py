import json
import sys

from n8n_api import request_json


def main():
    execution_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not execution_id:
        raise SystemExit("Usage: inspect_execution.py <execution_id>")

    data = request_json(f"/executions/{execution_id}?includeData=true")
    result_data = data.get("data", {}).get("resultData", {})
    run_data = result_data.get("runData", {})

    print("Execution:", data.get("id"))
    print("Status:", data.get("status"))
    print("Mode:", data.get("mode"))
    print("Started:", data.get("startedAt"))
    print("Stopped:", data.get("stoppedAt"))
    print("Last node:", result_data.get("lastNodeExecuted"))

    if result_data.get("error"):
        print("Error:", json.dumps(result_data["error"], ensure_ascii=False, indent=2)[:4000])

    for node_name, runs in run_data.items():
        for run in runs:
            outputs = run.get("data", {}).get("main", [])
            counts = [None if output is None else len(output) for output in outputs]
            print(f"- {node_name}: outputs={counts} error={bool(run.get('error'))}")


if __name__ == "__main__":
    main()

