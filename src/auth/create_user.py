import argparse
from getpass import getpass
from src.database.database import Base, engine, SessionLocal
from src.database import models  # register operational tables
from src.auth.models import User
from src.auth.service import create_user


def main():
    parser = argparse.ArgumentParser(description="Create a ReliefWeave AI user")
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", required=True, choices=["Coordinator", "Hospital", "Stakeholder"])
    args = parser.parse_args()
    password = getpass("Password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = create_user(db, args.username, password, args.role)
        print(f"Created user '{user.username}' with role '{user.role}'.")
    except ValueError as exc:
        raise SystemExit(str(exc))
    finally:
        db.close()


if __name__ == "__main__":
    main()
