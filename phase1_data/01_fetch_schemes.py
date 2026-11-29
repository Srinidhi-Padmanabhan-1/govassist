import json
import sys
from pathlib import Path

# Allow importing config.py from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datasets import load_dataset
import config


def fetch_schemes():
    if not config.HF_TOKEN:
        print("[ERROR] HF_TOKEN not found in .env")
        sys.exit(1)

    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    dataset = None
    used_repo = None

    for repo_id in config.SCHEME_DATASET_CANDIDATES:
        print(f"Trying Hugging Face dataset: {repo_id} ...")
        try:
            dataset = load_dataset(repo_id, split="train", token=config.HF_TOKEN)
            used_repo = repo_id
            print(f"[SUCCESS] Loaded {len(dataset)} rows from {repo_id}\n")
            break
        except Exception as e:
            print(f"[SKIP] Could not load {repo_id}: {e}\n")

    if dataset is None:
        print("[ERROR] All dataset mirrors failed.")
        print("Open https://huggingface.co/datasets/smartduketech/indian-government-schemes-2025 in your browser,")
        print("click 'Agree and access repository', then re-run this script.")
        sys.exit(1)

    records = dataset.to_list()
    with open(config.RAW_SCHEMES_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    print(f"Saved raw dataset to: {config.RAW_SCHEMES_PATH}")
    print(f"Source repo: {used_repo}")
    print(f"Total schemes: {len(records)}")
    print(f"Columns ({len(dataset.column_names)}): {dataset.column_names}\n")

    print("--- Sample Record (Truncated) ---")
    sample = records[0]
    for k, v in sample.items():
        val_str = str(v).replace("\n", " ")
        if len(val_str) > 120:
            val_str = val_str[:120] + "..."
        print(f"  {k}: {val_str}")


if __name__ == "__main__":
    fetch_schemes()