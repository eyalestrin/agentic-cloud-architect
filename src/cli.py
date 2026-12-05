import argparse
import json
import sys
from pathlib import Path

from langgraph.types import Command
from pydantic import ValidationError
import httpx
from botocore.exceptions import BotoCoreError, ClientError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from . import llm, references
from .agent import build_graph, generate_terraform
from .sessions import new_session
from .state import ArchitectureRequest
from .tools import catalog


def main() -> None:
    parser = argparse.ArgumentParser(description="Requirements-first multi-cloud architect")
    parser.add_argument("command", nargs="?", choices=["run", "update-references", "fetch-services", "fetch-prices"], default="run")
    parser.add_argument("--requirements", type=Path, help="Reuse a previous requirements.json")
    parser.add_argument("--provider", choices=["aws", "azure", "gcp"], help="Cloud provider for catalog commands")
    parser.add_argument("--service", help="Service code, name, or GCP service ID for pricing")
    parser.add_argument("--region", help="Provider region code for pricing")
    parser.add_argument("--output", type=Path, help="Output JSON Lines file")
    args = parser.parse_args()
    if args.command in {"fetch-services", "fetch-prices"}:
        if not args.provider:
            parser.error("--provider is required for catalog commands")
        if args.command == "fetch-prices" and (not args.service or not args.region):
            parser.error("fetch-prices requires --service and --region")
        if args.command == "fetch-services" and (args.service or args.region):
            parser.error("--service and --region are only supported by fetch-prices")
    try:
        if args.command in {"fetch-services", "fetch-prices"}:
            kind = "services" if args.command == "fetch-services" else "prices"
            output = args.output or Path.home() / "agentic-cloud-architect" / "catalogs" / f"{args.provider}-{kind}.jsonl"
            print(f"Fetching {args.provider} {kind}; this may take a long time...", file=sys.stderr)
            count = catalog.export(kind, args.provider, output, service=args.service or "", region=args.region or "")
            print(f"Saved {count} records to {output.expanduser()}")
            return
        if args.command == "update-references":
            for path in references.refresh():
                print(path)
            return
        llm.configuration()
        llm.configuration(True)
        if args.requirements:
            data = json.loads(args.requirements.read_text(encoding="utf-8"))
            print("Previous business case:", data.get("business_problem", ""))
            updated = input("Updated business case (Enter to keep): ").strip()
            if updated:
                data["business_problem"] = updated
        else:
            data = {"business_problem": input("Describe the business case in free text: ").strip()}
        data["output_directory"] = input("Output parent directory [~/agentic-cloud-architect]: ").strip() or data.get("output_directory", "")
        request = ArchitectureRequest.model_validate(data)
        thread_id, state = new_session(request)
        graph = build_graph()
        config = {"configurable": {"thread_id": thread_id}}
        command = state
        while True:
            for event in graph.stream(command, config, stream_mode="updates"):
                if "__interrupt__" in event:
                    gate = event["__interrupt__"][0].value
                    if gate["type"] == "clarification_required":
                        command = Command(resume={q["id"]: input(f"{q['question']} ").strip() for q in gate["questions"]})
                    else:
                        print(json.dumps(gate, indent=2))
                        provider = input("Choose provider (AWS/Azure/GCP): ").strip()
                        reason = input("Override reason (if applicable): ").strip()
                        command = Command(resume={"provider": provider, "reason": reason})
                    break
                print("Completed:", next(iter(event)))
            else:
                break
        result = graph.get_state(config).values
        print(json.dumps({"provider": result["provider"], "evaluation": result["evaluation"],
                          "design": result["design"], "costs": result["costs"], "review": result["review"],
                          "research_model": llm.configuration()[1], "review_model": llm.configuration(True)[1]}, indent=2))
        print("Artifacts:", state["output_dir"])
        if input("Are you happy with this result and want Terraform drafts? [y/N] ").strip().lower() in {"y", "yes"}:
            generated = generate_terraform(result)
            print(generated["status"])
    except (OSError, RuntimeError, ValueError, ValidationError, httpx.HTTPError, BotoCoreError,
            ClientError, GoogleAPIError, GoogleAuthError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
