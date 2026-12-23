"""Reads settings from the environment. Secrets are never written in the code."""

import os
from datetime import date

from dotenv import load_dotenv

load_dotenv()  # reads .env locally; on Render the dashboard variables are used

DATABASE_URL = os.environ.get("DATABASE_URL", "")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Copy .env.example to .env and fill it in.")

# The synthetic data ends on this day. Delinquency is measured against it, not
# against today; otherwise every open loan would look late as time goes by.
AS_OF_DATE = date(2026, 12, 1)
