import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve project root independently of the current working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"

# Load environment variables from the project-root .env file.
load_dotenv(dotenv_path=ENV_FILE, override=False)


def get_env_variable(variable_name: str) -> str:
    value = os.getenv(variable_name)

    if not value or not value.strip():
        raise ValueError(
            f"Environment variable '{variable_name}' is missing"
        )

    return value.strip()