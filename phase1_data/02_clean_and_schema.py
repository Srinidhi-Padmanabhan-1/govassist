import json
import re
import sys
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config


def clean_text(val):
    if val is None:
        return ""
    text = str(val).strip()
    if text.lower() in ("none", "null", "nan", "n/a"):
        return ""
    if "<" in text and ">" in text:
        text = BeautifulSoup(text, "html.parser").get_text(separator=" ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_list_field(val):
    if val is None:
        return []
    if isinstance(val, list):
        return [clean_text(x) for x in val if clean_text(x)]
    text = str(val).strip()
    if not text or text.lower() in ("none", "null", "[]"):
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [clean_text(x) for x in parsed if clean_text(x)]
        except json.JSONDecodeError:
            pass
    return [clean_text(x) for x in text.split(",") if clean_text(x)]


def parse_number(val, as_int=False):
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val) if as_int else float(val)
    text = str(val).strip()
    if not text or text.lower() in ("none", "null", "nan"):
        return None
    try:
        num = float(text.replace(",", ""))
        return int(num) if as_int else num
    except ValueError:
        return None


def parse_bool(val):
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().lower() in ("true", "1", "yes")


def normalize_state(raw_state, eligibility_states):
    st = clean_text(raw_state)
    central_aliases = {"", "all", "all india", "central", "india", "national", "ministry"}
    if st.lower() in central_aliases:
        if len(eligibility_states) == 1 and eligibility_states[0].lower() not in central_aliases:
            return eligibility_states[0]
        return "Central"
    return st


SLOT_PROMPTS = {
    "state": {
        "en": "Which state do you live in?",
        "hi": "आप किस राज्य के निवासी हैं?",
        "mr": "तुम्ही कोणत्या राज्याचे रहिवासी आहात?",
        "kn": "ನೀವು ಯಾವ ರಾಜ್ಯದ ನಿವಾಸಿ?",
        "ta": "நீங்கள் எந்த மாநிலத்தில் வசிக்கிறீர்கள்?",
    },
    "age": {
        "en": "What is your age (in years)?",
        "hi": "आपकी उम्र कितनी है?",
        "mr": "तुमचे वय किती वर्षे आहे?",
        "kn": "ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?",
        "ta": "உங்கள் வயது என்ன?",
    },
    "gender": {
        "en": "What is your gender (Male / Female / Other)?",
        "hi": "आपका लिंग क्या है (पुरुष / महिला / अन्य)?",
        "mr": "तुमचे लिंग काय आहे (पुरुष / महिला / इतर)?",
        "kn": "ನಿಮ್ಮ ಲಿಂಗ ಯಾವುದು (ಪುರುಷ / ಮಹಿಳೆ / ಇತರೆ)?",
        "ta": "உங்கள் பாலினம் என்ன (ஆண் / பெண் / மற்றவை)?",
    },
    "occupation": {
        "en": "What is your occupation (e.g., Farmer, Student, Artisan, Self-Employed)?",
        "hi": "आपका व्यवसाय क्या है (जैसे किसान, छात्र, कारीगर, स्वरोजगार)?",
        "mr": "तुमचा व्यवसाय काय आहे (उदा. शेतकरी, विद्यार्थी, कारागीर)?",
        "kn": "ನಿಮ್ಮ ವೃತ್ತಿ ಏನು (ಉದಾ: ರೈತ, ವಿದ್ಯಾರ್ಥಿ, ಕುಶಲಕರ್ಮಿ)?",
        "ta": "உங்கள் தொழில் என்ன (எ.கா. விவசாயி, மாணவர், கைவினைஞர்)?",
    },
    "caste_category": {
        "en": "Which category do you belong to (General / OBC / SC / ST)?",
        "hi": "आप किस श्रेणी से हैं (General / OBC / SC / ST)?",
        "mr": "तुम्ही कोणत्या प्रवर्गात येता (General / OBC / SC / ST)?",
        "kn": "ನಿಮ್ಮ ವರ್ಗ ಯಾವುದು (General / OBC / SC / ST)?",
        "ta": "நீங்கள் எந்த பிரிவைச் சேர்ந்தவர் (General / OBC / SC / ST)?",
    },
    "annual_income": {
        "en": "What is your annual family income (in rupees or lakhs)?",
        "hi": "आपकी वार्षिक पारिवारिक आय कितनी है (रुपये या लाख में)?",
        "mr": "तुमचे वार्षिक कौटुंबिक उत्पन्न किती आहे (रुपये किंवा लाखामध्ये)?",
        "kn": "ನಿಮ್ಮ ವಾರ್ಷಿಕ ಕುಟುಂಬದ ಆದಾಯ ಎಷ್ಟು (ರೂಪಾಯಿ ಅಥವಾ ಲಕ್ಷದಲ್ಲಿ)?",
        "ta": "உங்கள் குடும்ப ஆண்டு வருமானம் எவ்வளவு (ரூபாய் அல்லது லட்சத்தில்)?",
    },
    "land_hectares": {
        "en": "How many hectares of cultivable land do you own?",
        "hi": "आपके पास कितनी हेक्टेयर खेती की ज़मीन है?",
        "mr": "तुमच्याकडे किती हेक्टर लागवडीयोग्य शेती आहे?",
        "kn": "ನಿಮ್ಮ ಬಳಿ ಎಷ್ಟು ಹೆಕ್ಟೇರ್ ಕೃಷಿ ಭೂಮಿ ಇದೆ?",
        "ta": "உங்களிடம் எத்தனை ஹெக்டேர் விவசாய நிலம் உள்ளது?",
    },
    "aadhaar_bank_linked": {
        "en": "Is your bank account linked with Aadhaar? (Yes / No)",
        "hi": "क्या आपका बैंक खाता आधार से जुड़ा है? (हाँ / नहीं)",
        "mr": "तुमचे बँक खाते आधारशी लिंक आहे का? (हो / नाही)",
        "kn": "ನಿಮ್ಮ ಬ್ಯಾಂಕ್ ಖಾತೆ ಆಧಾರ್‌ಗೆ ಲಿಂಕ್ ಆಗಿದೆಯೇ? (ಹೌದು / ಇಲ್ಲ)",
        "ta": "உங்கள் வங்கி கணக்கு ஆதாருடன் இணைக்கப்பட்டுள்ளதா? (ஆம் / இல்லை)",
    },
    "course": {
        "en": "Which course are you currently pursuing (e.g., BCA, MCA, B.Tech, BA)?",
        "hi": "आप वर्तमान में कौन सा कोर्स कर रहे हैं (जैसे BCA, MCA, B.Tech)?",
        "mr": "तुम्ही सध्या कोणता अभ्यासक्रम शिकत आहात (उदा. BCA, MCA, B.Tech)?",
        "kn": "ನೀವು ಪ್ರಸ್ತುತ ಯಾವ ಕೋರ್ಸ್ ಓದುತ್ತಿದ್ದೀರಿ (ಉದಾ: BCA, MCA, B.Tech)?",
        "ta": "நீங்கள் தற்போது எந்தப் படிப்பைப் படித்து வருகிறீர்கள் (எ.கா. BCA, MCA, B.Tech)?",
    },
    "ration_card": {
        "en": "Do you have a valid Ration Card / BPL Card? (Yes / No)",
        "hi": "क्या आपके पास वैध राशन कार्ड / बीपीएल कार्ड है? (हाँ / नहीं)",
        "mr": "तुमच्याकडे वैध रेशन कार्ड / बीपीएल कार्ड आहे का? (हो / नाही)",
        "kn": "ನಿಮ್ಮ ಬಳಿ ಮಾನ್ಯವಾದ ರೇಷನ್ ಕಾರ್ಡ್ / ಬಿಪಿಎಲ್ ಕಾರ್ಡ್ ಇದೆಯೇ? (ಹೌದು / ಇಲ್ಲ)",
        "ta": "உங்களிடம் செல்லுபடியாகும் ரேஷன் கார்டு / பிபிஎல் கார்டு உள்ளதா? (ஆம் / இல்லை)",
    },
    "owns_pucca_house": {
        "en": "Do you or your family already own a pucca house? (Yes / No)",
        "hi": "क्या आपके या आपके परिवार के पास पहले से पक्का मकान है? (हाँ / नहीं)",
        "mr": "तुमच्या किंवा तुमच्या कुटुंबाकडे आधीच पक्के घर आहे का? (हो / नाही)",
        "kn": "ನಿಮ್ಮ ಅಥವಾ ನಿಮ್ಮ ಕುಟುಂಬದ ಹೆಸರಿನಲ್ಲಿ ಈಗಾಗಲೇ ಪಕ್ಕಾ ಮನೆ ಇದೆಯೇ? (ಹೌದು / ಇಲ್ಲ)",
        "ta": "உங்களுக்கு அல்லது உங்கள் குடும்பத்திற்கு ஏற்கனவே கான்கிரீட் வீடு உள்ளதா? (ஆம் / இல்லை)",
    },
    "girl_child_age": {
        "en": "What is the girl child's age (in years)?",
        "hi": "बालिका की उम्र कितनी है (वर्षों में)?",
        "mr": "मुलीचे वय किती वर्षे आहे?",
        "kn": "ಹೆಣ್ಣು ಮಗುವಿನ ವಯಸ್ಸು ಎಷ್ಟು?",
        "ta": "பெண் குழந்தையின் வயது என்ன?",
    },
    "business_type": {
        "en": "What type of small business or trade do you run or plan to start?",
        "hi": "आप किस प्रकार का छोटा व्यवसाय या काम चलाते हैं या शुरू करना चाहते हैं?",
        "mr": "तुम्ही कोणत्या प्रकारचा लघु व्यवसाय करता किंवा सुरू करू इच्छिता?",
        "kn": "ನೀವು ಯಾವ ರೀತಿಯ ಸಣ್ಣ ವ್ಯಾಪಾರವನ್ನು ನಡೆಸುತ್ತಿದ್ದೀರಿ ಅಥವಾ ಪ್ರಾರಂಭಿಸಲು ಬಯಸುತ್ತೀರಿ?",
        "ta": "நீங்கள் எந்த வகையான சிறு தொழில் செய்கிறீர்கள் அல்லது தொடங்க விரும்புகிறீர்கள்?",
    },
}


FLAGSHIP_TEMPLATES = [
    {
        "scheme_code": "PM-KISAN",
        "title": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        "state": "Central",
        "search_keywords": ["pradhan mantri kisan samman nidhi", "pm-kisan", "pm kisan"],
        "benefits": "₹6,000 per year in three ₹2,000 installments transferred directly to the farmer's bank account.",
        "documents": ["Aadhaar Card", "Landholding Records (7/12 Extract / Khatauni)", "Aadhaar-Seeded Bank Account"],
        "required_slots": ["state", "occupation", "land_hectares", "annual_income", "aadhaar_bank_linked"],
        "rules": {"required_occupation": ["Farmer"], "max_income": 500000, "require_aadhaar_link": True},
    },
    {
        "scheme_code": "AYUSHMAN-BHARAT",
        "title": "Ayushman Bharat Pradhan Mantri Jan Arogya Yojana (PM-JAY)",
        "state": "Central",
        "search_keywords": ["ayushman bharat", "jan arogya yojana", "pm-jay"],
        "benefits": "Cashless health insurance cover up to ₹5,00,000 per family per year for secondary and tertiary hospitalization.",
        "documents": ["Aadhaar Card", "Ration Card / SECC Family ID", "Income Certificate"],
        "required_slots": ["state", "age", "annual_income", "ration_card"],
        "rules": {"max_income": 250000},
    },
    {
        "scheme_code": "POST-MATRIC-OBC",
        "title": "Post-Matric Scholarship for OBC Students",
        "state": "Central",
        "search_keywords": ["post matric scholarship", "obc", "other backward classes"],
        "benefits": "Tuition fee reimbursement and academic maintenance allowance for post-matriculation higher education.",
        "documents": ["OBC Caste Certificate", "Income Certificate", "Aadhaar Card", "College Bonafide & Marksheet"],
        "required_slots": ["state", "age", "caste_category", "occupation", "annual_income", "course"],
        "rules": {"required_caste": ["OBC"], "required_occupation": ["Student"], "max_income": 250000},
    },
    {
        "scheme_code": "POST-MATRIC-SC",
        "title": "Post-Matric Scholarship for SC Students",
        "state": "Central",
        "search_keywords": ["post matric scholarship", "scheduled caste", "sc students"],
        "benefits": "Full compulsory tuition fee coverage and monthly study allowance for Scheduled Caste students.",
        "documents": ["SC Caste Certificate", "Family Income Certificate", "Aadhaar Card", "Previous Marksheet & Bonafide"],
        "required_slots": ["state", "age", "caste_category", "occupation", "annual_income", "course"],
        "rules": {"required_caste": ["SC"], "required_occupation": ["Student"], "max_income": 250000},
    },
    {
        "scheme_code": "PMAY-HOUSING",
        "title": "Pradhan Mantri Awaas Yojana (PMAY)",
        "state": "Central",
        "search_keywords": ["pradhan mantri awaas yojana", "pradhan mantri awas yojana", "pmay"],
        "benefits": "Financial assistance / interest subsidy for constructing or purchasing an affordable pucca house.",
        "documents": ["Aadhaar Card", "Income Certificate", "Ration Card", "Bank Passbook", "No-Pucca-House Affidavit"],
        "required_slots": ["state", "age", "annual_income", "owns_pucca_house", "aadhaar_bank_linked"],
        "rules": {"min_age": 18, "max_income": 600000, "must_not_own_pucca_house": True},
    },
    {
        "scheme_code": "PM-UJJWALA",
        "title": "Pradhan Mantri Ujjwala Yojana (PMUY)",
        "state": "Central",
        "search_keywords": ["ujjwala yojana", "pmuy"],
        "benefits": "Deposit-free LPG connection with financial support for stove and first refill for eligible women.",
        "documents": ["Aadhaar Card", "BPL / Ration Card", "Bank Account Details", "Passport Photo"],
        "required_slots": ["state", "age", "gender", "annual_income", "ration_card"],
        "rules": {"min_age": 18, "required_gender": ["Female"], "max_income": 250000},
    },
    {
        "scheme_code": "PM-MUDRA",
        "title": "Pradhan Mantri Mudra Yojana (PMMY)",
        "state": "Central",
        "search_keywords": ["mudra yojana", "pmmy"],
        "benefits": "Collateral-free micro-enterprise loans (Shishu, Kishore, Tarun) up to ₹10–20 lakh for non-farm businesses.",
        "documents": ["Aadhaar Card", "PAN Card", "Business Plan / Address Proof", "Bank Statements"],
        "required_slots": ["state", "age", "occupation", "business_type", "aadhaar_bank_linked"],
        "rules": {"min_age": 18, "max_age": 65},
    },
    {
        "scheme_code": "SUKANYA-SAMRIDDHI",
        "title": "Sukanya Samriddhi Yojana (SSY)",
        "state": "Central",
        "search_keywords": ["sukanya samriddhi"],
        "benefits": "High-interest, tax-exempt government savings account for a girl child's education and future.",
        "documents": ["Girl Child Birth Certificate", "Parent/Guardian Aadhaar & PAN", "Address Proof"],
        "required_slots": ["state", "girl_child_age", "aadhaar_bank_linked"],
        "rules": {"max_girl_child_age": 10},
    },
    {
        "scheme_code": "ATAL-PENSION",
        "title": "Atal Pension Yojana (APY)",
        "state": "Central",
        "search_keywords": ["atal pension yojana"],
        "benefits": "Guaranteed monthly pension between ₹1,000 and ₹5,000 after age 60 for unorganized sector workers.",
        "documents": ["Aadhaar Card", "Active Savings Bank Account", "Mobile Number"],
        "required_slots": ["state", "age", "occupation", "aadhaar_bank_linked"],
        "rules": {"min_age": 18, "max_age": 40, "require_aadhaar_link": True},
    },
    {
        "scheme_code": "PM-VISHWAKARMA",
        "title": "PM Vishwakarma Yojana",
        "state": "Central",
        "search_keywords": ["vishwakarma"],
        "benefits": "Skill training stipend, ₹15,000 toolkit e-voucher, and collateral-free credit at 5% interest for traditional artisans.",
        "documents": ["Aadhaar Card", "Ration Card", "Bank Account Details", "Artisan Trade Verification"],
        "required_slots": ["state", "age", "occupation", "business_type", "aadhaar_bank_linked"],
        "rules": {"min_age": 18, "require_aadhaar_link": True},
    },
    {
        "scheme_code": "MAHADBT-SHAHU-SCHOLARSHIP",
        "title": "Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavritti (Maharashtra)",
        "state": "Maharashtra",
        "search_keywords": ["shahu maharaj", "shikshan shulkh", "maharashtra"],
        "benefits": "50% tuition and exam fee reimbursement for economically weaker students enrolled in Maharashtra professional courses.",
        "documents": ["Maharashtra Domicile Certificate", "Income Certificate", "CAP Allotment Letter", "Aadhaar Card"],
        "required_slots": ["state", "age", "occupation", "annual_income", "course"],
        "rules": {"required_state": ["Maharashtra"], "required_occupation": ["Student"], "max_income": 800000},
    },
    {
        "scheme_code": "KARNATAKA-GRUHA-LAKSHMI",
        "title": "Gruha Lakshmi Scheme (Karnataka)",
        "state": "Karnataka",
        "search_keywords": ["gruha lakshmi", "karnataka"],
        "benefits": "₹2,000 monthly direct benefit transfer to the woman head of eligible families in Karnataka.",
        "documents": ["Aadhaar Card", "Ration Card (Antyodaya / BPL / APL)", "Aadhaar-Seeded Bank Account"],
        "required_slots": ["state", "age", "gender", "ration_card", "aadhaar_bank_linked"],
        "rules": {"required_state": ["Karnataka"], "required_gender": ["Female"], "min_age": 18, "require_aadhaar_link": True},
    },
]


def find_best_match(template, cleaned_schemes):
    keywords = [k.lower() for k in template["search_keywords"]]
    target_state = template["state"].lower()

    best_score = 0
    best_record = None
    for rec in cleaned_schemes:
        haystack = f"{rec['name']} {rec['slug']}".lower()
        score = sum(2 if kw in haystack else 0 for kw in keywords)
        if score == 0:
            continue
        if rec["state"].lower() == target_state:
            score += 2
        if score > best_score:
            best_score = score
            best_record = rec
    return best_record


def clean_and_build_schemas():
    if not config.RAW_SCHEMES_PATH.exists():
        print(f"[ERROR] Raw file not found: {config.RAW_SCHEMES_PATH}")
        print("Run phase1_data\\01_fetch_schemes.py first.")
        sys.exit(1)

    config.PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(config.RAW_SCHEMES_PATH, "r", encoding="utf-8") as f:
        raw_records = json.load(f)

    cleaned = []
    seen_keys = set()

    for idx, row in enumerate(raw_records):
        name = clean_text(row.get("name"))
        slug = clean_text(row.get("slug")) or f"scheme-{idx}"
        if not name:
            continue

        elig_states = parse_list_field(row.get("eligibility_state"))
        state = normalize_state(row.get("state"), elig_states)

        dedup_key = slug.lower() if slug else f"{name.lower()}::{state.lower()}"
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        record = {
            "slug": slug,
            "name": name,
            "description": clean_text(row.get("description")),
            "ministry": clean_text(row.get("ministry")),
            "department": clean_text(row.get("department")),
            "state": state,
            "category": parse_list_field(row.get("category")),
            "beneficiary_type": parse_list_field(row.get("beneficiary_type")),
            "benefits": clean_text(row.get("benefits")),
            "eligibility_text": clean_text(row.get("eligibility_text")),
            "application_process": clean_text(row.get("application_process")),
            "documents_required": clean_text(row.get("documents_required")),
            "apply_url": clean_text(row.get("apply_url")),
            "official_url": clean_text(row.get("official_url")),
            "eligibility": {
                "age_min": parse_number(row.get("eligibility_age_min"), as_int=True),
                "age_max": parse_number(row.get("eligibility_age_max"), as_int=True),
                "gender": clean_text(row.get("eligibility_gender")) or "all",
                "caste": parse_list_field(row.get("eligibility_caste")),
                "income_max": parse_number(row.get("eligibility_income_max"), as_int=True),
                "residence": clean_text(row.get("eligibility_residence")) or "both",
                "states": elig_states,
                "disability": parse_bool(row.get("eligibility_disability")),
                "bpl": parse_bool(row.get("eligibility_bpl")),
            },
        }
        cleaned.append(record)

    with open(config.CLEAN_SCHEMES_PATH, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, indent=2, ensure_ascii=False)

    # Link flagship form schemas to real myscheme records where found
    schemes_dict = {}
    matched_count = 0

    for tpl in FLAGSHIP_TEMPLATES:
        match = find_best_match(tpl, cleaned)
        entry = {
            "scheme_code": tpl["scheme_code"],
            "title": tpl["title"],
            "state": tpl["state"],
            "benefits": tpl["benefits"],
            "documents": tpl["documents"],
            "required_slots": tpl["required_slots"],
            "rules": tpl["rules"],
            "matched_slug": match["slug"] if match else None,
            "matched_name": match["name"] if match else None,
            "official_url": match["official_url"] if (match and match["official_url"]) else "https://www.myscheme.gov.in",
            "apply_url": match["apply_url"] if (match and match["apply_url"]) else "",
        }
        if match:
            matched_count += 1
        schemes_dict[tpl["scheme_code"]] = entry

    form_schema_payload = {
        "slot_prompts": SLOT_PROMPTS,
        "schemes": schemes_dict,
    }

    with open(config.FORM_SCHEMAS_PATH, "w", encoding="utf-8") as f:
        json.dump(form_schema_payload, f, indent=2, ensure_ascii=False)

    state_counts = Counter(r["state"] for r in cleaned)

    print("=" * 60)
    print("[SUCCESS] Phase 1B Cleaning & Schema Generation Complete")
    print("=" * 60)
    print(f"Raw schemes read      : {len(raw_records)}")
    print(f"Cleaned unique schemes: {len(cleaned)}")
    print(f"Saved clean RAG data  : {config.CLEAN_SCHEMES_PATH}")
    print(f"Saved form schemas    : {config.FORM_SCHEMAS_PATH}")
    print(f"Flagship schemes      : {len(schemes_dict)} ({matched_count} matched to real myscheme records)\n")

    print("Top 10 States / Central Distribution:")
    for st, cnt in state_counts.most_common(10):
        print(f"  - {st}: {cnt}")

    print("\nFlagship Scheme Matches:")
    for code, info in schemes_dict.items():
        status = f"MATCHED -> {info['matched_slug']}" if info["matched_slug"] else "STANDALONE SCHEMA"
        print(f"  - {code}: {status}")


if __name__ == "__main__":
    clean_and_build_schemas()