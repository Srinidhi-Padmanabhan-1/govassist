import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

HF_TOKEN = os.getenv("HF_TOKEN")
HF_USERNAME = "Srinidhi42"

# Data directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
TRAINING_DATA_DIR = DATA_DIR / "training"
CHROMA_DB_DIR = DATA_DIR / "chroma_db"

RAW_SCHEMES_PATH = RAW_DATA_DIR / "schemes_raw.json"
CLEAN_SCHEMES_PATH = PROCESSED_DATA_DIR / "schemes_clean.json"
FORM_SCHEMAS_PATH = PROCESSED_DATA_DIR / "form_schemas.json"

# Hugging Face dataset candidates (primary + active 4.69k-row mirrors)
SCHEME_DATASET_CANDIDATES = [
    "smartduketech/indian-government-schemes-2025",
    "siva0072/indian-government-schemes-2025",
    "lakshya2476/indian-government-schemes-2025",
]

# Models
BASE_NLU_MODEL = "ai4bharat/IndicBERTv2-MLM-only"
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
HF_INTENT_REPO = f"{HF_USERNAME}/indicbert-gov-intent"
HF_NER_REPO = f"{HF_USERNAME}/indicbert-gov-ner"

# Supported languages
SUPPORTED_LANGUAGES = ["en", "hi", "mr", "kn", "ta"]

# Intent classification labels
INTENT_LABELS = [
    "apply_scheme",
    "check_eligibility",
    "required_documents",
    "scheme_benefits",
    "provide_slot_info",
    "fallback_greeting",
]
INTENT2ID = {label: i for i, label in enumerate(INTENT_LABELS)}
ID2INTENT = {i: label for i, label in enumerate(INTENT_LABELS)}

# Token classification (NER) BIO labels
NER_LABELS = [
    "O",
    "B-SCHEME", "I-SCHEME",
    "B-STATE", "I-STATE",
    "B-INCOME", "I-INCOME",
    "B-AGE",
    "B-CASTE",
    "B-OCCUPATION",
    "B-LAND", "I-LAND",
    "B-COURSE",
]
NER2ID = {label: i for i, label in enumerate(NER_LABELS)}
ID2NER = {i: label for i, label in enumerate(NER_LABELS)}