"""Download the original Goteo files from Harvard Dataverse and verify them.

The DOI often quoted for this dataset (10.6084/m9.figshare.12053847) is only a
2.5 KB *metadata record*. That record points to the real deposit on Harvard
Dataverse, 10.7910/DVN/KTIX3D, which is what this script downloads.

Usage:  python scripts/download_data.py [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
META_FILE = ROOT / "data" / "metadata" / "source_manifest.json"

DATAVERSE = "https://dataverse.harvard.edu"
DATASET_DOI = "doi:10.7910/DVN/KTIX3D"
DATASET_VERSION = "3.0"
FIGSHARE_API = "https://api.figshare.com/v2/articles/12053847"
# Dataverse returns 403 to the library-default "python-requests/x" agent, so the
# script identifies itself by its own name. It carries no personal details.
HEADERS = {"User-Agent": "FundLens-data-pipeline/1.0"}


def digest(path: Path, algorithm: str) -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def get_json(url: str, **params: str) -> dict:
    response = requests.get(url, params=params, headers=HEADERS, timeout=60)
    response.raise_for_status()
    return response.json()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="download again even if present")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    META_FILE.parent.mkdir(parents=True, exist_ok=True)

    figshare = get_json(FIGSHARE_API)
    dataset = get_json(
        f"{DATAVERSE}/api/datasets/:persistentId/versions/{DATASET_VERSION}",
        persistentId=DATASET_DOI,
    )["data"]
    citation = {f["typeName"]: f["value"] for f in dataset["metadataBlocks"]["citation"]["fields"]}

    previous = {}
    if META_FILE.exists():
        previous = {f["file_name"]: f for f in json.loads(META_FILE.read_text("utf-8"))["files"]}

    files = []
    for entry in dataset["files"]:
        data_file = entry["dataFile"]
        # Dataverse converts CSV uploads to .tab; format=original returns the authors' own bytes.
        is_tabular = bool(data_file.get("originalFileName"))
        name = data_file.get("originalFileName") or entry["label"]
        target = RAW_DIR / Path(name).name
        url = f"{DATAVERSE}/api/access/datafile/{data_file['id']}"
        if is_tabular:
            url += "?format=original"

        if args.force or not target.exists():
            print(f"downloading {target.name}")
            with requests.get(url, headers=HEADERS, stream=True, timeout=180) as response:
                response.raise_for_status()
                partial = target.with_suffix(target.suffix + ".tmp")
                with partial.open("wb") as fh:
                    for chunk in response.iter_content(1 << 20):
                        fh.write(chunk)
                partial.replace(target)

        size, sha256 = target.stat().st_size, digest(target, "sha256")
        expected_size = data_file.get("originalFileSize") or data_file["filesize"]
        if size != expected_size:
            print(f"ERROR {target.name}: {size} bytes, expected {expected_size}", file=sys.stderr)
            return 1
        # Dataverse publishes an MD5 for the stored version only, so originals of
        # converted CSVs are checked by size here and pinned by our own SHA-256.
        if not is_tabular and digest(target, "md5") != data_file["md5"]:
            print(f"ERROR {target.name}: MD5 mismatch", file=sys.stderr)
            return 1
        pinned = previous.get(target.name, {}).get("sha256")
        if pinned and pinned != sha256:
            print(f"ERROR {target.name}: SHA-256 differs from the manifest", file=sys.stderr)
            return 1

        files.append(
            {
                "file_name": target.name,
                "dataverse_file_id": data_file["id"],
                "download_url": url,
                "size_bytes": size,
                "sha256": sha256,
                "publisher_md5": None if is_tabular else data_file["md5"],
                "description": entry.get("description", "").strip(),
                "acquired_at": previous.get(target.name, {}).get("acquired_at")
                or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        )
        print(f"ok  {target.name:40s} {size:>10,} bytes  sha256={sha256[:16]}...")

    manifest = {
        "dataset_title": citation["title"].strip('"'),
        "dataset_doi": "https://doi.org/10.7910/DVN/KTIX3D",
        "repository": "Harvard Dataverse",
        "version": DATASET_VERSION,
        "license": dataset["license"]["name"],
        "license_url": dataset["license"]["uri"],
        "authors": [a["authorName"]["value"] for a in citation["author"]],
        "publication": {
            "title": figshare["resource_title"],
            "doi": f"https://doi.org/{figshare['resource_doi']}",
            "journal": "Scientific Data (Nature Research), 2020",
            "license": "CC-BY-4.0",
        },
        "metadata_record": {
            "doi": f"https://doi.org/{figshare['doi']}",
            "note": "Metadata only. It names the Dataverse DOI as the data repository.",
            "total_size_bytes": figshare["size"],
        },
        "files": files,
    }
    META_FILE.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(f"manifest: {META_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
