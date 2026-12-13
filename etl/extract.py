"""Read the raw files as text and enforce the source schema. No cleaning here."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from etl.config import METADATA_DIR, RAW_DIR, rules

DONATION_COLUMNS = [
    "PROJECT ID", "D_STATUS", "D_AMOUNT", "D_USER", "D_DATETIME", "REWARD RESIGN",
    "D_CALL", "D_MATCHER", "D_MATCHES", "D_MATCHED", "SUPPORT MSG",
]  # fmt: skip
CAMPAIGN_COLUMNS = [
    "PROJECT ID", "NAME", "SUBTITLE", "URL", "FUNDING TYPE", "MATCHFUNDING CALL", "MATCHER",
    "MATCHFUNDING_D", "MATCHER_D", "PUBLISHED", "FINISHED", "LANG", "DESCRIPTION", "GOAL",
    "MOTIVATION", "ABOUT", "LEGAL TYPE", "LOCATION", "SOCIAL COMMITMENT", "SC ID",
    *[f"sdg_{i}" for i in range(1, 18)], "FP ID 1", "FP ID 2", "FP ID 3", "STATUS", "AMOUNT",
    "BACKERS", "NEW BACKERS", "MULTIBACKERS", "MINCOST", "MAXCOST", "% REACHED", "REACH DATE",
    "DAYS TO REACH", "NUM REWARDS OFFERED", "TOTAL REWARDS CHOSEN", "TOTAL REWARDS RESIGN",
    "AMOUNT RETURNED", "AMOUNT REINVESTED", "AMOUNT BACKED", "AMOUNT MATCHED",
]  # fmt: skip


class SchemaError(ValueError):
    """The source file does not have the columns the pipeline was built for."""


@dataclass
class RawData:
    donations: pd.DataFrame
    campaigns: pd.DataFrame
    sdgs: pd.DataFrame
    categories: pd.DataFrame


def check_schema(frame: pd.DataFrame, expected: list[str], label: str) -> pd.DataFrame:
    """Trim header whitespace (the source has "AMOUNT ") and reject any drift."""
    frame = frame.rename(columns=str.strip)
    missing = [c for c in expected if c not in frame.columns]
    extra = [c for c in frame.columns if c not in expected]
    if missing or extra:
        raise SchemaError(f"{label}: missing columns {missing}, unexpected columns {extra}")
    return frame[expected]


def read_text_csv(path: Path) -> pd.DataFrame:
    """Everything stays text so that type problems surface in transform, with a reason."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def extract(raw_dir: Path = RAW_DIR) -> RawData:
    source = rules()["source"]
    donations = check_schema(
        read_text_csv(raw_dir / source["donations"]), DONATION_COLUMNS, "donations"
    )
    donations.insert(0, "source_row", range(2, len(donations) + 2))  # line number in the CSV
    campaigns = check_schema(
        read_text_csv(raw_dir / source["campaigns"]), CAMPAIGN_COLUMNS, "campaigns"
    )
    book = raw_dir / source["categories"]
    return RawData(
        donations=donations,
        campaigns=campaigns,
        sdgs=pd.read_excel(book, sheet_name="sdgs", engine="odf"),
        categories=pd.read_excel(book, sheet_name="social_commitments", engine="odf"),
    )


def source_fingerprint(raw_dir: Path = RAW_DIR) -> str:
    """Hash of the raw files plus the rules: the key for skipping an unchanged load."""
    h = hashlib.sha256()
    for name in ("donations", "campaigns", "categories"):
        h.update((raw_dir / rules()["source"][name]).read_bytes())
    h.update(json.dumps(rules(), sort_keys=True, default=str).encode())
    return h.hexdigest()


def verify_checksums(raw_dir: Path = RAW_DIR) -> None:
    """The raw files must be byte-identical to the ones recorded at download time."""
    manifest = json.loads((METADATA_DIR / "source_manifest.json").read_text("utf-8"))
    wanted = {rules()["source"][k] for k in ("donations", "campaigns", "categories")}
    for entry in manifest["files"]:
        if entry["file_name"] in wanted:
            actual = hashlib.sha256((raw_dir / entry["file_name"]).read_bytes()).hexdigest()
            if actual != entry["sha256"]:
                raise SchemaError(f"{entry['file_name']}: checksum differs from the manifest")
