import argparse
import sys
from pathlib import Path

import httpx
from botocore.exceptions import BotoCoreError, ClientError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from . import references
from .tools import catalog


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud architecture reference and catalog utilities")
    parser.add_argument("command", choices=["update-references", "fetch-services", "fetch-prices"])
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
    except (OSError, RuntimeError, ValueError, httpx.HTTPError, BotoCoreError,
            ClientError, GoogleAPIError, GoogleAuthError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
