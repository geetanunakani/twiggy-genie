"""Usage (from backend/): python -m app.services.ingestion [--dry-run]"""
import argparse
import json
import sys
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.services.ingestion import pipeline

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="validate without a database")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()

    if args.dry_run:
        print(json.dumps(pipeline.run(args.data_dir, None), indent=2))
        return 0

    settings = get_settings()  # rejects any database other than twiggy_genie
    uri = settings.mongodb_uri.get_secret_value()
    if not uri:
        print("MONGODB_URI is not set (backend/.env)", file=sys.stderr)
        return 1
    try:
        with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
            client.admin.command("ping")
            db = client[settings.database_name]
            print(json.dumps(pipeline.run(args.data_dir, db), indent=2))
            for name in sorted(db.list_collection_names()):
                print(f"{name}: {db[name].count_documents({})} documents, "
                      f"indexes: {list(db[name].index_information())}")
    except PyMongoError as exc:
        # Type only: messages can contain parts of the URI. Rerunning is safe.
        print(f"MongoDB error ({type(exc).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
