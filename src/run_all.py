"""Run the whole Python pipeline in order.

    python src/run_all.py            # download -> clean -> RFM -> charts
    python src/run_all.py --mysql    # also create and load the MySQL database (needs .env)
"""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
STEPS = ["download_data.py", "build_dataset.py", "rfm.py", "make_charts.py"]


def run(script: str) -> None:
    print(f"\n=== {script} ===")
    result = subprocess.run([sys.executable, str(SRC / script)], cwd=SRC)
    if result.returncode != 0:
        sys.exit(f"{script} failed (exit code {result.returncode})")


def main() -> None:
    steps = list(STEPS)
    if "--mysql" in sys.argv:
        steps.insert(1, "load_to_mysql.py")
    for step in steps:
        run(step)
    print("\nPipeline finished. Open notebooks/ecommerce_analysis.ipynb or see reports/findings.md")


if __name__ == "__main__":
    main()
