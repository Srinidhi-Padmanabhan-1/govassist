import re
import sys
import time
from pathlib import Path
from typing import Optional

import torch
from transformers import (
    AutoModelForSequenceClassification,
    AutoModelForTokenClassification,
    AutoTokenizer,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


MARATHI_CUES = {
    "आहे", "आहेत", "तुम्ही", "माझे", "माझा", "माझ्याकडे", "मला", "साठी",
    "आणि", "नाही", "हो", "शेतकरी", "विद्यार्थी", "शिष्यवृत्ती", "उत्पन्न",
    "वर्षे", "कोणत्या", "अर्ज", "करायचा", "मिळेल", "हवी", "कागदपत्रे", "लागतात",
    "आधारशी", "बँक", "खाते", "शेती", "जमीन", "प्रवर्ग", "रहिवासी",
}

STATE_MAP = {
    "maharashtra": "Maharashtra", "महाराष्ट्र": "Maharashtra", "ಮಹಾರಾಷ್ಟ್ರ": "Maharashtra", "மகாராஷ்டிரா": "Maharashtra", "mh": "Maharashtra",
    "karnataka": "Karnataka", "कर्नाटक": "Karnataka", "ಕರ್ನಾಟಕ": "Karnataka", "கர்நாடகா": "Karnataka", "ka": "Karnataka",
    "tamil nadu": "Tamil Nadu", "tamilnadu": "Tamil Nadu", "தமிழ்நாடு": "Tamil Nadu", "ತಮಿಳುನಾಡು": "Tamil Nadu", "tn": "Tamil Nadu",
    "uttar pradesh": "Uttar Pradesh", "उत्तर प्रदेश": "Uttar Pradesh", "up": "Uttar Pradesh",
    "gujarat": "Gujarat", "गुजरात": "Gujarat",
    "rajasthan": "Rajasthan", "राजस्थान": "Rajasthan",
    "bihar": "Bihar", "बिहार": "Bihar",
    "madhya pradesh": "Madhya Pradesh", "मध्य प्रदेश": "Madhya Pradesh", "mp": "Madhya Pradesh",
    "goa": "Goa", "गोवा": "Goa", "ಗೋವಾ": "Goa",
    "haryana": "Haryana", "हरियाणा": "Haryana",
    "kerala": "Kerala", "ಕೇರಳ": "Kerala", "கேரளா": "Kerala",
    "puducherry": "Puducherry", "புதுச்சேரி": "Puducherry",
    "uttarakhand": "Uttarakhand", "उत्तराखंड": "Uttarakhand",
    "delhi": "Delhi", "दिल्ली": "Delhi",
}

OCCUPATION_MAP = {
    "farmer": "Farmer", "kisan": "Farmer", "किसान": "Farmer", "शेतकरी": "Farmer", "ರೈತ": "Farmer", "விவசாயி": "Farmer",
    "student": "Student", "chhatra": "Student", "छात्र": "Student", "विद्यार्थी": "Student", "ವಿದ್ಯಾರ್ಥಿ": "Student", "மாணவர்": "Student",
    "artisan": "Artisan", "carpenter": "Artisan", "tailor": "Artisan", "कारीगर": "Artisan", "बढ़ई": "Artisan",
    "कारागीर": "Artisan", "ಕುಶಲಕರ್ಮಿ": "Artisan", "கைவினைஞர்": "Artisan",
    "worker": "Worker", "labourer": "Worker", "मजदूर": "Worker", "कामगार": "Worker", "ಕಾರ್ಮಿಕ": "Worker", "தொழிலாளி": "Worker",
    "shopkeeper": "Self-Employed", "business": "Self-Employed", "self-employed": "Self-Employed",
    "दुकानदार": "Self-Employed", "ವ್ಯಾಪಾರಿ": "Self-Employed", "வணிகர்": "Self-Employed",
}

CASTE_MAP = {
    "obc": "OBC", "ओबीसी": "OBC", "ಒಬಿಸಿ": "OBC", "ஓபிசி": "OBC",
    "sc": "SC", "एससी": "SC", "ಎಸ್‌ಸಿ": "SC", "எஸ்சி": "SC",
    "st": "ST", "एसटी": "ST", "ಎಸ್‌ಟಿ": "ST", "எஸ்டி": "ST",
    "general": "General", "open": "General", "खुला": "General", "सामान्य": "General",
}

GENDER_MAP = {
    "female": "Female", "woman": "Female", "girl": "Female", "महिला": "Female", "स्त्री": "Female", "ಮಹಿಳೆ": "Female", "பெண்": "Female",
    "male": "Male", "man": "Male", "boy": "Male", "पुरुष": "Male", "ಪುರುಷ": "Male", "ஆண்": "Male",
    "other": "Other", "अन्य": "Other", "इतर": "Other", "ಇತರೆ": "Other", "மற்றவை": "Other",
}

COURSE_LIST = ["BCA", "MCA", "B.Tech", "BTech", "M.Tech", "MTech", "BSc", "MSc", "BA", "MA", "MBA", "BCom", "MCom", "MBBS", "Diploma", "Engineering", "ITI"]

SCHEME_ALIASES = {
    "PM-KISAN": ["pm-kisan", "pm kisan", "kisan samman", "पीएम-किसान", "पीएम किसान", "ಪಿಎಂ-ಕಿಸಾನ್", "ಪಿಎಂ ಕಿಸಾನ್", "பிஎம்-கிசான்"],
    "AYUSHMAN-BHARAT": ["ayushman", "pm-jay", "pmjay", "jan arogya", "आयुष्मान", "ಆಯುಷ್ಮಾನ್", "ஆயுஷ்மான்"],
    "POST-MATRIC-OBC": ["obc scholarship", "post matric obc", "ओबीसी स्कॉलरशिप", "ओबीसी शिष्यवृत्ती", "ಒಬಿಸಿ ವಿದ್ಯಾರ್ಥಿವೇತನ", "ஓபிசி உதவித்தொகை"],
    "POST-MATRIC-SC": ["sc scholarship", "post matric sc", "एससी स्कॉलरशिप", "एससी शिष्यवृत्ती", "ಎಸ್‌ಸಿ ವಿದ್ಯಾರ್ಥಿವೇತನ", "எஸ்சி உதவித்தொகை"],
    "PMAY-HOUSING": ["pmay", "awaas", "awas yojana", "आवास योजना", "ಆವಾಸ್ ಯೋಜನೆ", "ஆவாஸ் யோஜனா"],
    "PM-UJJWALA": ["ujjwala", "pmuy", "उज्ज्वला", "ಉಜ್ವಲ", "உஜ்வாலா"],
    "PM-MUDRA": ["mudra", "pmmy", "मुद्रा", "ಮುದ್ರಾ", "முத்ரா"],
    "SUKANYA-SAMRIDDHI": ["sukanya", "samriddhi", "ssy", "सुकन्या", "ಸುಕನ್ಯಾ", "சுகன்யா"],
    "ATAL-PENSION": ["atal pension", "apy", "अटल पेंशन", "अटल पेन्शन", "ಅಟಲ್ ಪಿಂಚಣಿ", "அடல் ஓய்வூதிய"],
    "PM-VISHWAKARMA": ["vishwakarma", "विश्वकर्मा", "ವಿಶ್ವಕರ್ಮ", "விஸ்வகர்மா"],
    "MAHADBT-SHAHU-SCHOLARSHIP": ["shahu maharaj", "mahadbt", "shikshan shulkh", "शाहू महाराज"],
    "KARNATAKA-GRUHA-LAKSHMI": ["gruha lakshmi", "griha lakshmi", "ಗೃಹ ಲಕ್ಷ್ಮಿ", "गृह लक्ष्मी"],
}

YES_WORDS = {"yes", "y", "yeah", "yep", "haan", "ha", "han", "हाँ", "हां", "हो", "होय", "ಹೌದು", "ஆம்", "true", "linked"}
NO_WORDS = {"no", "n", "nope", "nahi", "nahin", "नहीं", "नही", "नाही", "ಇಲ್ಲ", "இல்லை", "false", "not linked"}

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
KANNADA_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")
TAMIL_DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")


def normalize_digits(text: str) -> str:
    return text.translate(DEVANAGARI_DIGITS).translate(KANNADA_DIGITS).translate(TAMIL_DIGITS)


def detect_language_sticky(text: str, prev_lang: str = "en", forced_lang: Optional[str] = None) -> str:
    """
    Fixes Mock Bug #2:
    Numeric, punctuation-only, or short yes/no turns retain `prev_lang`
    instead of resetting the conversation back to English.
    """
    if forced_lang and forced_lang in config.SUPPORTED_LANGUAGES:
        return forced_lang

    cleaned = (text or "").strip()
    if not cleaned:
        return prev_lang

    if re.search(r"[\u0C80-\u0CFF]", cleaned):
        return "kn"
    if re.search(r"[\u0B80-\u0BFF]", cleaned):
        return "ta"
    if re.search(r"[\u0900-\u097F]", cleaned):
        if "ळ" in cleaned:
            return "mr"
        words = set(re.findall(r"[\u0900-\u097F]+", cleaned))
        marathi_hits = len(words & MARATHI_CUES)
        if marathi_hits >= 2 or (marathi_hits >= 1 and prev_lang == "mr"):
            return "mr"
        return "hi"

    # No native Indian script found: check if turn is bare numeric / short reply
    ascii_norm = normalize_digits(cleaned).lower()
    letters = re.findall(r"[a-zA-Z]+", ascii_norm)
    if not letters:
        return prev_lang

    if prev_lang != "en":
        # Keep sticky regional language on bare yes/no, short course codes, or numeric+unit answers
        if ascii_norm in YES_WORDS or ascii_norm in NO_WORDS:
            return prev_lang
        if len(letters) <= 2 and re.search(r"\d", ascii_norm):
            return prev_lang
        if len(cleaned) <= 5:
            return prev_lang

    return "en"


def parse_income_inr(text: str, allow_bare_number: bool = False) -> Optional[int]:
    t = normalize_digits(text or "").lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|l\b|लाख|ಲಕ್ಷ|லட்சம்)", t)
    if m:
        return int(round(float(m.group(1)) * 100000))
    m = re.search(r"(\d+(?:\.\d+)?)\s*(crore|crores|cr\b|करोड़|ಕೋಟಿ|கோடி)", t)
    if m:
        return int(round(float(m.group(1)) * 10000000))
    m = re.search(r"(\d+(?:\.\d+)?)\s*(thousand|k\b|हज़ार|हजार|ಸಾವಿರ|ஆயிரம்)", t)
    if m:
        return int(round(float(m.group(1)) * 1000))
    m = re.search(r"\b(\d{4,8})\b", t)
    if m:
        val = int(m.group(1))
        if val >= 5000:
            return val
    if allow_bare_number:
        m = re.search(r"(\d+(?:\.\d+)?)", t)
        if m:
            val = float(m.group(1))
            if val <= 50:
                return int(round(val * 100000))
            return int(round(val))
    return None


def parse_land_hectares(text: str, allow_bare_number: bool = False) -> Optional[float]:
    t = normalize_digits(text or "").lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(hectare|hectares|ha\b|हेक्टेयर|हेक्टर|ಹೆಕ್ಟೇರ್|ஹெக்டேர்)", t)
    if m:
        return round(float(m.group(1)), 2)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(acre|acres|एकड़|एकर|ಎಕರೆ|ஏக்கர்)", t)
    if m:
        return round(float(m.group(1)) * 0.4047, 2)
    if allow_bare_number:
        m = re.search(r"(\d+(?:\.\d+)?)", t)
        if m:
            return round(float(m.group(1)), 2)
    return None


def parse_age_years(text: str, allow_bare_number: bool = False) -> Optional[int]:
    t = normalize_digits(text or "").lower()
    if allow_bare_number:
        m = re.search(r"\b(\d{1,3})\b", t)
        if m:
            val = int(m.group(1))
            if 0 <= val <= 120:
                return val
    m = re.search(r"(?:age|उम्र|वय|ವಯಸ್ಸು|வಯಸ್ಸು)\D{0,10}(\d{1,3})", t)
    if m:
        val = int(m.group(1))
        if 0 <= val <= 120:
            return val
    m = re.search(r"\b(\d{1,2})\s*(?:years|year|yrs|yr|साल|वर्षे|ವರ್ಷ|வயது)", t)
    if m:
        val = int(m.group(1))
        if 0 <= val <= 120:
            return val
    return None


def parse_yes_no(text: str) -> Optional[bool]:
    t = (text or "").strip().lower()
    tokens = set(re.findall(r"[^\s,?.!।]+", t))
    if tokens & NO_WORDS or any(w in t for w in ["do not", "don't", "not linked", "नहीं", "नाही", "ಇಲ್ಲ", "இல்லை"]):
        return False
    if tokens & YES_WORDS or any(w in t for w in ["linked", "हाँ", "हां", "हो", "ಹೌದು", "ஆம்"]):
        return True
    return None


def resolve_scheme_code(text: str, extracted_scheme: Optional[str] = None) -> Optional[str]:
    haystack = f"{extracted_scheme or ''} {text or ''}".lower()
    for code, aliases in SCHEME_ALIASES.items():
        for alias in aliases:
            if alias in haystack:
                return code
    if "scholarship" in haystack or "स्कॉलरशिप" in haystack or "शिष्यवृत्ती" in haystack or "ವಿದ್ಯಾರ್ಥಿವೇತನ" in haystack or "உதவித்தொகை" in haystack:
        if re.search(r"\bsc\b", haystack) or "एससी" in haystack or "ಎಸ್‌ಸಿ" in haystack or "எஸ்சி" in haystack:
            return "POST-MATRIC-SC"
        return "POST-MATRIC-OBC"
    return None


def lookup_mapped_value(text: str, mapping: dict[str, str]) -> Optional[str]:
    t = (text or "").lower()
    for key in sorted(mapping.keys(), key=len, reverse=True):
        if key.isascii():
            if re.search(rf"\b{re.escape(key)}\b", t):
                return mapping[key]
        else:
            if key in t:
                return mapping[key]
    return None


def extract_course(text: str) -> Optional[str]:
    for course in COURSE_LIST:
        if re.search(rf"\b{re.escape(course)}\b", text or "", flags=re.IGNORECASE):
            return course.upper() if len(course) <= 4 else course
    return None


class NLUEngine:
    def __init__(self, device: str = "cpu"):
        self.device = torch.device(device)
        t0 = time.time()
        print(f"Loading Intent model from {config.HF_INTENT_REPO} ...")
        self.intent_tokenizer = AutoTokenizer.from_pretrained(
            config.HF_INTENT_REPO, token=config.HF_TOKEN, use_fast=True
        )
        self.intent_model = AutoModelForSequenceClassification.from_pretrained(
            config.HF_INTENT_REPO, token=config.HF_TOKEN
        ).to(self.device)
        self.intent_model.eval()

        print(f"Loading NER model from {config.HF_NER_REPO} ...")
        self.ner_tokenizer = AutoTokenizer.from_pretrained(
            config.HF_NER_REPO, token=config.HF_TOKEN, use_fast=True
        )
        self.ner_model = AutoModelForTokenClassification.from_pretrained(
            config.HF_NER_REPO, token=config.HF_TOKEN
        ).to(self.device)
        self.ner_model.eval()
        print(f"NLU Engine ready in {time.time() - t0:.2f}s (device={self.device})")

    def predict_intent(self, text: str) -> tuple[str, float, dict[str, float]]:
        inputs = self.intent_tokenizer(
            text, truncation=True, max_length=128, return_tensors="pt"
        ).to(self.device)
        with torch.no_grad():
            logits = self.intent_model(**inputs).logits
            probs = torch.softmax(logits, dim=-1)[0].cpu().tolist()

        id2label = self.intent_model.config.id2label
        prob_map = {
            id2label.get(i, id2label.get(str(i), config.ID2INTENT[i])): round(float(p), 4)
            for i, p in enumerate(probs)
        }
        best_intent = max(prob_map, key=prob_map.get)
        return best_intent, prob_map[best_intent], prob_map

    def predict_ner(self, text: str) -> tuple[list[tuple[str, str]], dict[str, str]]:
        words = text.strip().split()
        if not words:
            return [], {}

        enc = self.ner_tokenizer(
            words,
            is_split_into_words=True,
            truncation=True,
            max_length=128,
            return_tensors="pt",
        )
        word_ids = enc.word_ids(batch_index=0)
        model_inputs = {k: v.to(self.device) for k, v in enc.items()}

        with torch.no_grad():
            logits = self.ner_model(**model_inputs).logits[0]
            pred_ids = torch.argmax(logits, dim=-1).cpu().tolist()

        id2label = self.ner_model.config.id2label
        word_tags = []
        seen_word_idx = set()
        for tok_idx, w_idx in enumerate(word_ids):
            if w_idx is None or w_idx in seen_word_idx:
                continue
            seen_word_idx.add(w_idx)
            pid = pred_ids[tok_idx]
            tag = id2label.get(pid, id2label.get(str(pid), config.ID2NER[pid]))
            word_tags.append((words[w_idx], tag))

        # Group BIO spans into clean entity strings
        entities: dict[str, str] = {}
        current_type = None
        current_tokens = []

        def flush():
            nonlocal current_type, current_tokens
            if current_type and current_tokens:
                entities[current_type] = " ".join(current_tokens)
            current_type = None
            current_tokens = []

        for word, tag in word_tags:
            if tag.startswith("B-"):
                flush()
                current_type = tag[2:]
                current_tokens = [word]
            elif tag.startswith("I-") and current_type == tag[2:]:
                current_tokens.append(word)
            else:
                flush()
        flush()

        return word_tags, entities

    def normalize_slots(self, text: str, ner_entities: dict[str, str]) -> dict:
        slots = {}

        scheme_code = resolve_scheme_code(text, ner_entities.get("SCHEME"))
        if scheme_code:
            slots["scheme_code"] = scheme_code

        state_val = lookup_mapped_value(ner_entities.get("STATE", ""), STATE_MAP) or lookup_mapped_value(text, STATE_MAP)
        if state_val:
            slots["state"] = state_val

        occ_val = lookup_mapped_value(ner_entities.get("OCCUPATION", ""), OCCUPATION_MAP) or lookup_mapped_value(text, OCCUPATION_MAP)
        if occ_val:
            slots["occupation"] = occ_val

        caste_val = lookup_mapped_value(ner_entities.get("CASTE", ""), CASTE_MAP) or lookup_mapped_value(text, CASTE_MAP)
        if caste_val:
            slots["caste_category"] = caste_val

        gender_val = lookup_mapped_value(text, GENDER_MAP)
        if gender_val:
            slots["gender"] = gender_val

        income_val = parse_income_inr(ner_entities.get("INCOME", ""), allow_bare_number=True) if "INCOME" in ner_entities else parse_income_inr(text, allow_bare_number=False)
        if income_val is not None:
            slots["annual_income"] = income_val

        land_val = parse_land_hectares(ner_entities.get("LAND", ""), allow_bare_number=True) if "LAND" in ner_entities else parse_land_hectares(text, allow_bare_number=False)
        if land_val is not None:
            slots["land_hectares"] = land_val

        age_val = parse_age_years(ner_entities.get("AGE", ""), allow_bare_number=True) if "AGE" in ner_entities else parse_age_years(text, allow_bare_number=False)
        if age_val is not None:
            slots["age"] = age_val

        course_val = extract_course(ner_entities.get("COURSE", "")) or extract_course(text)
        if course_val:
            slots["course"] = course_val

        # Explicit boolean slot mentions in full sentences
        t_low = text.lower()
        if any(k in t_low for k in ["aadhaar", "aadhar", "आधार", "ಆಧಾರ್", "ஆதார்"]):
            yn = parse_yes_no(text)
            if yn is not None:
                slots["aadhaar_bank_linked"] = yn
        if any(k in t_low for k in ["ration", "bpl", "राशन", "रेशन", "ರೇಷನ್", "ரேஷன்"]):
            yn = parse_yes_no(text)
            if yn is not None:
                slots["ration_card"] = yn
        if any(k in t_low for k in ["pucca", "पक्का", "पक्के", "ಪಕ್ಕಾ", "கான்கிரீட்"]):
            yn = parse_yes_no(text)
            if yn is not None:
                slots["owns_pucca_house"] = yn

        return slots

    def analyze(self, text: str, prev_lang: str = "en", forced_lang: Optional[str] = None) -> dict:
        t0 = time.time()
        language = detect_language_sticky(text, prev_lang=prev_lang, forced_lang=forced_lang)
        intent, confidence, intent_probs = self.predict_intent(text)
        word_tags, raw_entities = self.predict_ner(text)
        normalized_slots = self.normalize_slots(text, raw_entities)
        latency_ms = round((time.time() - t0) * 1000, 1)

        return {
            "text": text,
            "language": language,
            "intent": intent,
            "intent_confidence": confidence,
            "intent_probs": intent_probs,
            "word_tags": word_tags,
            "raw_entities": raw_entities,
            "slots": normalized_slots,
            "latency_ms": latency_ms,
        }


if __name__ == "__main__":
    engine = NLUEngine()
    samples = [
        ("मैं महाराष्ट्र से किसान हूँ मुझे पीएम-किसान के लिए आवेदन करना है", "en"),
        ("20", "hi"),
        ("I am a 21 year old OBC student from Maharashtra doing MCA with 1.8 lakh income", "en"),
        ("ಕರ್ನಾಟಕದ ಗೃಹ ಲಕ್ಷ್ಮಿ ಯೋಜನೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು", "en"),
    ]
    for msg, prev_l in samples:
        out = engine.analyze(msg, prev_lang=prev_l)
        print("=" * 70)
        print(f"Input   : {msg} (prev_lang={prev_l})")
        print(f"Lang    : {out['language']} | Intent: {out['intent']} ({out['intent_confidence']:.3f}) | {out['latency_ms']} ms")
        print(f"NER Raw : {out['raw_entities']}")
        print(f"Slots   : {out['slots']}")