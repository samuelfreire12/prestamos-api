"""Runs dbt with the connection settings taken from .env.

Usage:  python -m scripts.run_dbt build
        python -m scripts.run_dbt build --target snowflake
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from psycopg.conninfo import conninfo_to_dict

from app.config import DATABASE_URL
from scripts.snowflake_pipeline import PRIVATE_KEY

DBT_DIR = Path(__file__).parent.parent / "dbt"


def dbt_environment() -> dict[str, str]:
    db = conninfo_to_dict(DATABASE_URL)
    return {
        **os.environ,
        # dbt relies on session settings, so it skips Neon's connection pooler.
        "LOANS_DB_HOST": str(db.get("host", "localhost")).replace("-pooler.", ".", 1),
        "LOANS_DB_PORT": str(db.get("port", 5432)),
        "LOANS_DB_USER": str(db.get("user", "")),
        "LOANS_DB_PASSWORD": str(db.get("password", "")),
        "LOANS_DB_NAME": str(db.get("dbname", "")),
        "LOANS_DB_SSLMODE": str(db.get("sslmode", "prefer")),
        "LOANS_SNOWFLAKE_KEY": str(PRIVATE_KEY),
        "DBT_PROFILES_DIR": str(DBT_DIR),
    }


def main() -> int:
    # Prefer the dbt installed next to this Python, not another one on the computer.
    dbt = shutil.which("dbt", path=str(Path(sys.executable).parent)) or shutil.which("dbt")
    if dbt is None:
        print("dbt is not installed. Run: pip install -r requirements-dbt.txt")
        return 1
    return subprocess.run([dbt, *(sys.argv[1:] or ["build"])], cwd=DBT_DIR, env=dbt_environment()).returncode


if __name__ == "__main__":
    sys.exit(main())
