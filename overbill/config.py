from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("OVERBILL_DATA", ROOT / "data"))
DB_PATH = Path(os.environ.get("OVERBILL_DB", DATA / "overbill.db"))
WEB = Path(__file__).resolve().parent / "web"

# Expense categories as they appear on a landlord's reconciliation statement.
CATEGORIES = {
    "taxes": "Real estate taxes",
    "insurance": "Insurance",
    "utilities": "Utilities",
    "repairs": "Repairs and maintenance",
    "landscaping": "Landscaping and snow",
    "security": "Security",
    "janitorial": "Janitorial",
    "management": "Management fee",
    "admin": "Administrative / professional",
    "capital": "Capital improvements",
    "marketing": "Marketing and promotions",
    "legal": "Legal and eviction costs",
}

# Categories a typical net lease does not allow in CAM unless it says so.
DEFAULT_EXCLUSIONS = ["capital", "marketing", "legal"]

CAP_TYPES = {"none": "No cap", "cumulative": "Cumulative cap (compounding)", "non_cumulative": "Non-cumulative cap"}
