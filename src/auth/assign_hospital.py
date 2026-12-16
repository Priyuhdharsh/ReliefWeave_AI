"""Assign an existing Hospital-role account to its hospital.

Example:
    python -m src.auth.assign_hospital --username hospital1 --hospital-id 3
"""
import argparse

from src.auth.models import User
from src.database.database import SessionLocal
from src.database.models import Hospital  # noqa: F401 - register table


def main():
    parser = argparse.ArgumentParser(
        description="Assign an existing Hospital user to a hospital"
    )
    parser.add_argument("--username", required=True)
    parser.add_argument("--hospital-id", type=int, required=True)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == args.username.strip()).first()
        if user is None:
            raise SystemExit(f"User '{args.username}' was not found.")
        if user.role != "Hospital":
            raise SystemExit("Only users with the Hospital role can be assigned.")
        hospital = (
            db.query(Hospital)
            .filter(Hospital.hospital_id == args.hospital_id)
            .first()
        )
        if hospital is None:
            raise SystemExit(f"Hospital ID {args.hospital_id} does not exist.")

        user.hospital_id = hospital.hospital_id
        db.commit()
        print(
            f"Assigned user '{user.username}' to hospital "
            f"'{hospital.hospital_name}' (ID: {hospital.hospital_id})."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
