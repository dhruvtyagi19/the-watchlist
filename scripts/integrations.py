"""Inspect service setup or explicitly sync the fictional catalog to a service."""

import argparse
import json
from pathlib import Path
import sys

from dotenv import load_dotenv

from app.services import IntegrationError, service_status, sync_neo4j, sync_pinecone


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "pinecone", "neo4j"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")
    try:
        if args.action == "status":
            output = service_status()
        else:
            titles = json.loads((root / "app/catalog.json").read_text(encoding="utf-8"))
            output = sync_pinecone(titles) if args.action == "pinecone" else sync_neo4j(titles)
        print(json.dumps(output, indent=2))
        return 0
    except IntegrationError as error:
        print(f"Integration action did not complete: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
