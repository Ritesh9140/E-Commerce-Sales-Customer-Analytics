"""Step 1 - Download the 9 Olist CSV files into data/raw/.

Source: https://github.com/olist/work-at-olist-data (official, MIT licence).
Run:  python src/download_data.py
"""
import sys
import requests

from config import RAW_DIR, RAW_FILES, DATA_BASE_URL


def download(name: str, filename: str) -> None:
    target = RAW_DIR / filename
    if target.exists() and target.stat().st_size > 0:
        print(f"  [skip] {filename} already exists")
        return
    url = f"{DATA_BASE_URL}/{filename}"
    print(f"  [get ] {filename}")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        tmp = target.with_suffix(".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
        tmp.replace(target)


def main() -> int:
    print(f"Downloading Olist dataset into {RAW_DIR}")
    for name, filename in RAW_FILES.items():
        try:
            download(name, filename)
        except requests.RequestException as exc:
            print(f"  [fail] {filename}: {exc}")
            print("  You can also download the files manually from Kaggle:")
            print("  https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce")
            return 1
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
