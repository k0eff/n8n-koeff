import argparse
import json
from pathlib import Path

from n8n_api import request_json


def workflow_payload(workflow):
    return {
        "name": workflow["name"],
        "nodes": workflow["nodes"],
        "connections": workflow["connections"],
        "settings": workflow.get("settings", {}),
    }


def main():
    parser = argparse.ArgumentParser(description="Create or update an n8n workflow JSON.")
    parser.add_argument("workflow_json", help="Path to workflow JSON")
    parser.add_argument("--workflow-id", help="Existing workflow ID to update")
    parser.add_argument("--activate", action="store_true", help="Activate workflow after upload")
    args = parser.parse_args()

    workflow = json.loads(Path(args.workflow_json).read_text())
    payload = workflow_payload(workflow)

    if args.workflow_id:
        result = request_json(f"/workflows/{args.workflow_id}", method="PUT", payload=payload)
    else:
        result = request_json("/workflows", method="POST", payload=payload)

    workflow_id = result["id"]
    print(f"Workflow saved: {workflow_id}")

    if args.activate:
        activated = request_json(f"/workflows/{workflow_id}/activate", method="POST")
        print(f"Workflow active: {activated.get('active')}")


if __name__ == "__main__":
    main()

