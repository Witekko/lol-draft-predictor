"""Download Oracle's Elixir match data CSVs from the public Google Drive folder.

Usage:
    python -m src.download 2024 2025 2026
    python -m src.download --list
"""
import argparse
from pathlib import Path

import gdown

FOLDER_URL = "https://drive.google.com/drive/folders/1gLSw0RLjBbtaNy0dgnGQDAZOHIgCe-HH"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def list_files():
    """Return the files in the Drive folder without downloading them."""
    return gdown.download_folder(FOLDER_URL, skip_download=True, quiet=True)


def download_years(years):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    files = list_files()
    for year in years:
        matches = [f for f in files if Path(f.path).name.startswith(f"{year}_LoL_esports_match_data")]
        if not matches:
            print(f"{year}: no file found in folder")
            continue
        f = matches[0]
        out = RAW_DIR / Path(f.path).name
        print(f"{year}: downloading {out.name}")
        try:
            gdown.download(id=f.id, output=str(out), quiet=True)
        except gdown.exceptions.FileURLRetrievalError:
            # Google Drive limits downloads of popular files; usually works again later.
            print(f"{year}: Google Drive download limit reached, try again later")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("years", nargs="*", type=int)
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    if args.list:
        for f in list_files():
            print(f.id, f.path)
    else:
        download_years(args.years)
