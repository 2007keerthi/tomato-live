"""Create the one admin account. People cannot register as admin through the API.

Usage:
    python -m app.create_admin --name "Ada Admin" --email admin@example.com --password "a-long-password"
"""

import argparse
import sys

from pydantic import ValidationError

from app.db import SessionLocal
from app.errors import ApiError
from app.schemas.auth import NewAdmin
from app.services.auth import create_admin


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin user.")
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    try:
        body = NewAdmin.model_validate({"name": args.name, "email": args.email, "password": args.password})
    except ValidationError as exc:
        print("Invalid admin details:", file=sys.stderr)
        for error in exc.errors():
            path = ".".join(str(part) for part in error["loc"])
            print(f"  {path}: {error['msg']}", file=sys.stderr)
        raise SystemExit(1) from None

    db = SessionLocal()
    try:
        user = create_admin(db, body)
    except ApiError as exc:
        print(exc.message, file=sys.stderr)
        raise SystemExit(1) from None
    finally:
        db.close()
    print(f"Admin created: {user.email} ({user.id})")


if __name__ == "__main__":
    main()
