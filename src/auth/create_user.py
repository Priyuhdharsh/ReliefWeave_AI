import argparse
from getpass import getpass

from src.auth.service import create_user
from src.database.database import Base, engine, SessionLocal
from src.database import models  # noqa: F401 - register operational tables
from src.auth.models import User  # noqa: F401 - register users table


def main():
    parser = argparse.ArgumentParser(description="Create a ReliefWeave AI user")
    parser.add_argument("--username", required=True)
    parser.add_argument(
        "--role",
        required=True,
        choices=["Coordinator", "Hospital", "Stakeholder"],
    )
    parser.add_argument(
        "--hospital-id",
        type=int,
        help="Required for Hospital users; must reference an existing hospital",
    )
    args = parser.parse_args()

    if args.role == "Hospital" and args.hospital_id is None:
        parser.error("--hospital-id is required when --role Hospital")
    if args.role != "Hospital" and args.hospital_id is not None:
        parser.error("--hospital-id can only be used with --role Hospital")

    password = getpass("Password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = create_user(
            db,
            args.username,
            password,
            args.role,
            hospital_id=args.hospital_id,
        )
        print(
            f"Created user '{user.username}' with role '{user.role}' "
            f"and hospital_id '{user.hospital_id}'."
        )
    except ValueError as exc:
        raise SystemExit(str(exc))
    finally:
        db.close()


if __name__ == "__main__":
    main()
