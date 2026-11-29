import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RNG = random.Random(42)

# Entity pools per language (single-token guaranteed for AGE, CASTE, OCCUPATION, COURSE)
SCHEMES = {
    "en": [
        "PM-KISAN", "Ayushman Bharat", "PM-JAY", "Post Matric Scholarship",
        "OBC Scholarship", "SC Scholarship", "PMAY", "PM Ujjwala Yojana",
        "Mudra Yojana", "Sukanya Samriddhi Yojana", "Atal Pension Yojana",
        "PM Vishwakarma", "Shahu Maharaj Scholarship", "Gruha Lakshmi",
    ],
    "hi": [
        "पीएम-किसान", "PM-KISAN", "आयुष्मान भारत", "ओबीसी स्कॉलरशिप",
        "एससी स्कॉलरशिप", "पीएम आवास योजना", "उज्ज्वला योजना",
        "मुद्रा योजना", "सुकन्या समृद्धि योजना", "अटल पेंशन योजना", "पीएम विश्वकर्मा",
    ],
    "mr": [
        "पीएम-किसान", "PM-KISAN", "आयुष्मान भारत", "ओबीसी शिष्यवृत्ती",
        "एससी शिष्यवृत्ती", "पीएम आवास योजना", "उज्ज्वला योजना",
        "मुद्रा योजना", "शाहू महाराज शिष्यवृत्ती", "अटल पेन्शन योजना",
    ],
    "kn": [
        "ಪಿಎಂ-ಕಿಸಾನ್", "PM-KISAN", "ಆಯುಷ್ಮಾನ್ ಭಾರತ್", "ಒಬಿಸಿ ವಿದ್ಯಾರ್ಥಿವೇತನ",
        "ಎಸ್‌ಸಿ ವಿದ್ಯಾರ್ಥಿವೇತನ", "ಪಿಎಂ ಆವಾಸ್ ಯೋಜನೆ", "ಉಜ್ವಲ ಯೋಜನೆ",
        "ಮುದ್ರಾ ಯೋಜನೆ", "ಗೃಹ ಲಕ್ಷ್ಮಿ ಯೋಜನೆ", "ಅಟಲ್ ಪಿಂಚಣಿ ಯೋಜನೆ",
    ],
    "ta": [
        "பிஎம்-கிசான்", "PM-KISAN", "ஆயுஷ்மான் பாரத்", "ஓபிசி உதவித்தொகை",
        "எஸ்சி உதவித்தொகை", "பிஎம் ஆவாஸ் யோஜனா", "உஜ்வாலா யோஜனா",
        "முத்ரா யோஜனா", "அடல் ஓய்வூதியத் திட்டம்", "பிஎம் விஸ்வகர்மா",
    ],
    "hinglish": [
        "PM-KISAN", "Ayushman Bharat", "OBC Scholarship", "SC Scholarship",
        "PMAY", "Ujjwala Yojana", "Mudra Yojana", "Atal Pension Yojana",
        "PM Vishwakarma", "Sukanya Samriddhi",
    ],
}

STATES = {
    "en": ["Maharashtra", "Karnataka", "Tamil Nadu", "Uttar Pradesh", "Gujarat", "Rajasthan", "Bihar", "Madhya Pradesh", "Goa", "Haryana"],
    "hi": ["महाराष्ट्र", "कर्नाटक", "उत्तर प्रदेश", "बिहार", "मध्य प्रदेश", "राजस्थान", "गुजरात", "हरियाणा"],
    "mr": ["महाराष्ट्र", "कर्नाटक", "गोवा", "गुजरात", "मध्य प्रदेश"],
    "kn": ["ಕರ್ನಾಟಕ", "ಮಹಾರಾಷ್ಟ್ರ", "ತಮಿಳುನಾಡು", "ಗೋವಾ", "ಕೇರಳ"],
    "ta": ["தமிழ்நாடு", "கர்நாடகா", "மகாராஷ்டிரா", "கேரளா", "புதுச்சேரி"],
    "hinglish": ["Maharashtra", "Karnataka", "UP", "Bihar", "Gujarat", "Rajasthan", "Tamil Nadu", "MP"],
}

INCOMES = {
    "en": ["1.5 lakh", "1.8 lakh", "2 lakh", "2.5 lakh", "3 lakh", "80000", "150000", "220000", "4 lakh", "6 lakh", "8 lakh"],
    "hi": ["1.5 लाख", "1.8 लाख", "2 लाख", "2.5 लाख", "3 लाख", "80000", "150000", "5 लाख", "8 लाख"],
    "mr": ["1.5 लाख", "1.8 लाख", "2 लाख", "2.5 लाख", "3 लाख", "120000", "240000", "6 लाख"],
    "kn": ["1.5 ಲಕ್ಷ", "1.8 ಲಕ್ಷ", "2 ಲಕ್ಷ", "2.5 ಲಕ್ಷ", "3 ಲಕ್ಷ", "90000", "180000", "5 ಲಕ್ಷ"],
    "ta": ["1.5 லட்சம்", "1.8 லட்சம்", "2 லட்சம்", "2.5 லட்சம்", "3 லட்சம்", "100000", "200000", "6 லட்சம்"],
    "hinglish": ["1.5 lakh", "1.8 lakh", "2 lakh", "2.5 lakh", "80000", "180000", "5 lakh", "8 lakh"],
}

AGES = ["18", "19", "20", "21", "22", "24", "26", "30", "35", "40", "45", "52", "60"]

CASTES = {
    "en": ["OBC", "SC", "ST", "General"],
    "hi": ["ओबीसी", "एससी", "एसटी", "OBC", "SC", "General"],
    "mr": ["ओबीसी", "एससी", "एसटी", "OBC", "SC", "खुला"],
    "kn": ["ಒಬಿಸಿ", "ಎಸ್‌ಸಿ", "ಎಸ್‌ಟಿ", "OBC", "SC", "General"],
    "ta": ["ஓபிசி", "எஸ்சி", "எஸ்டி", "OBC", "SC", "General"],
    "hinglish": ["OBC", "SC", "ST", "General"],
}

OCCUPATIONS = {
    "en": ["farmer", "student", "artisan", "carpenter", "tailor", "worker", "shopkeeper"],
    "hi": ["किसान", "छात्र", "कारीगर", "मजदूर", "दुकानदार", "बढ़ई"],
    "mr": ["शेतकरी", "विद्यार्थी", "कारागीर", "कामगार", "दुकानदार"],
    "kn": ["ರೈತ", "ವಿದ್ಯಾರ್ಥಿ", "ಕುಶಲಕರ್ಮಿ", "ಕಾರ್ಮಿಕ", "ವ್ಯಾಪಾರಿ"],
    "ta": ["விவசாயி", "மாணவர்", "கைவினைஞர்", "தொழிலாளி", "வணிகர்"],
    "hinglish": ["farmer", "kisan", "student", "chhatra", "artisan", "worker"],
}

LANDS = {
    "en": ["1 hectare", "1.5 hectares", "2 hectares", "3 acres", "5 acres", "20 hectares", "0.5 hectare"],
    "hi": ["1 हेक्टेयर", "1.5 हेक्टेयर", "2 हेक्टेयर", "3 एकड़", "5 एकड़", "20 हेक्टेयर"],
    "mr": ["1 हेक्टर", "2 हेक्टर", "3 एकर", "5 एकर", "1.5 हेक्टर"],
    "kn": ["1 ಹೆಕ್ಟೇರ್", "2 ಹೆಕ್ಟೇರ್", "3 ಎಕರೆ", "5 ಎಕರೆ", "1.5 ಹೆಕ್ಟೇರ್"],
    "ta": ["1 ஹெக்டேர்", "2 ஹெக்டேர்", "3 ஏக்கர்", "5 ஏக்கர்", "1.5 ஹெக்டேர்"],
    "hinglish": ["1 hectare", "2 hectare", "3 acre", "5 acres", "20 hectares"],
}

COURSES = ["BCA", "MCA", "B.Tech", "BSc", "BA", "MBA", "M.Tech", "Diploma", "BCom", "MBBS"]


def build_tagged_example(segments):
    """
    segments: list of tuples (text_chunk, entity_type_or_None)
    Produces whitespace-tokenized tokens and BIO tags guaranteed to match config.NER2ID.
    """
    tokens = []
    tags = []
    for text_chunk, ent_type in segments:
        words = str(text_chunk).strip().split()
        if not words:
            continue
        for i, w in enumerate(words):
            tokens.append(w)
            if ent_type is None:
                tags.append("O")
            elif i == 0:
                tags.append(f"B-{ent_type}")
            else:
                i_tag = f"I-{ent_type}"
                # Safety fallback if an entity type has no I- tag in config.py
                tags.append(i_tag if i_tag in config.NER2ID else f"B-{ent_type}")

    text = " ".join(tokens)
    assert len(tokens) == len(tags), "Token/tag length mismatch"
    assert all(t in config.NER2ID for t in tags), f"Unknown tag in {tags}"
    return text, tokens, tags


def sample_val(pool, lang):
    return RNG.choice(pool[lang]) if isinstance(pool, dict) else RNG.choice(pool)


def gen_apply_scheme(lang):
    sc = sample_val(SCHEMES, lang)
    st = sample_val(STATES, lang)
    occ = sample_val(OCCUPATIONS, lang)
    inc = sample_val(INCOMES, lang)
    age = sample_val(AGES, lang)
    cas = sample_val(CASTES, lang)
    crs = sample_val(COURSES, lang)
    lnd = sample_val(LANDS, lang)

    templates = {
        "en": [
            [("I want to apply for", None), (sc, "SCHEME"), ("in", None), (st, "STATE")],
            [("I am a", None), (occ, "OCCUPATION"), ("from", None), (st, "STATE"), ("and want to apply for", None), (sc, "SCHEME")],
            [("Help me fill the form for", None), (sc, "SCHEME")],
            [("My age is", None), (age, "AGE"), ("years I am an", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("doing", None), (crs, "COURSE"), ("want to apply for", None), (sc, "SCHEME")],
            [("Register me for", None), (sc, "SCHEME"), ("my income is", None), (inc, "INCOME"), ("and land is", None), (lnd, "LAND")],
            [("Please start my", None), (sc, "SCHEME"), ("application from", None), (st, "STATE")],
        ],
        "hi": [
            [("मैं", None), (st, "STATE"), ("से", None), (occ, "OCCUPATION"), ("हूँ मुझे", None), (sc, "SCHEME"), ("के लिए आवेदन करना है", None)],
            [("मेरी उम्र", None), (age, "AGE"), ("साल है मैं", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("हूँ मुझे", None), (sc, "SCHEME"), ("में अप्लाई करना है", None)],
            [("कृपया", None), (sc, "SCHEME"), ("का फॉर्म भरने में मदद करें", None)],
            [("मैं", None), (crs, "COURSE"), ("का", None), (occ, "OCCUPATION"), ("हूँ और मेरी आय", None), (inc, "INCOME"), ("है मुझे", None), (sc, "SCHEME"), ("के लिए आवेदन करना है", None)],
            [("मेरे पास", None), (lnd, "LAND"), ("जमीन है मुझे", None), (sc, "SCHEME"), ("का लाभ चाहिए", None)],
        ],
        "mr": [
            [("मी", None), (st, "STATE"), ("मधून", None), (occ, "OCCUPATION"), ("आहे मला", None), (sc, "SCHEME"), ("साठी अर्ज करायचा आहे", None)],
            [("माझे वय", None), (age, "AGE"), ("वर्षे आहे मी", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("आहे आणि", None), (crs, "COURSE"), ("करत आहे मला", None), (sc, "SCHEME"), ("हवी आहे", None)],
            [("कृपया", None), (sc, "SCHEME"), ("चा फॉर्म भरण्यास मदत करा", None)],
            [("माझे उत्पन्न", None), (inc, "INCOME"), ("आहे मला", None), (sc, "SCHEME"), ("मध्ये नोंदणी करायची आहे", None)],
            [("माझ्याकडे", None), (lnd, "LAND"), ("शेती आहे मला", None), (sc, "SCHEME"), ("साठी अर्ज करा", None)],
        ],
        "kn": [
            [("ನಾನು", None), (st, "STATE"), ("ರಾಜ್ಯದ", None), (occ, "OCCUPATION"), ("ನನಗೆ", None), (sc, "SCHEME"), ("ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು", None)],
            [("ನನ್ನ ವಯಸ್ಸು", None), (age, "AGE"), ("ವರ್ಷ ನಾನು", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("ನನಗೆ", None), (sc, "SCHEME"), ("ಬೇಕಾಗಿದೆ", None)],
            [("ದಯವಿಟ್ಟು", None), (sc, "SCHEME"), ("ಫಾರ್ಮ್ ತುಂಬಲು ಸಹಾಯ ಮಾಡಿ", None)],
            [("ನಾನು", None), (crs, "COURSE"), ("ಓದುತ್ತಿದ್ದೇನೆ ಆದಾಯ", None), (inc, "INCOME"), ("ಇದೆ", None), (sc, "SCHEME"), ("ಗೆ ಅರ್ಜಿ ಹಾಕಬೇಕು", None)],
            [("ನನ್ನ ಬಳಿ", None), (lnd, "LAND"), ("ಭೂಮಿ ಇದೆ", None), (sc, "SCHEME"), ("ಗೆ ನೋಂದಣಿ ಮಾಡಿ", None)],
        ],
        "ta": [
            [("நான்", None), (st, "STATE"), ("மாநில", None), (occ, "OCCUPATION"), ("எனக்கு", None), (sc, "SCHEME"), ("விண்ணப்பிக்க வேண்டும்", None)],
            [("என் வயது", None), (age, "AGE"), ("நான்", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("எனக்கு", None), (sc, "SCHEME"), ("தேவை", None)],
            [("தயவுசெய்து", None), (sc, "SCHEME"), ("விண்ணப்பப் படிவத்தை நிரப்ப உதவுங்கள்", None)],
            [("நான்", None), (crs, "COURSE"), ("படிக்கிறேன் வருமானம்", None), (inc, "INCOME"), ("உள்ளது", None), (sc, "SCHEME"), ("விண்ணப்பிக்கணும்", None)],
            [("என்னிடம்", None), (lnd, "LAND"), ("நிலம் உள்ளது", None), (sc, "SCHEME"), ("பதிவு செய்ய வேண்டும்", None)],
        ],
        "hinglish": [
            [("Main", None), (st, "STATE"), ("se", None), (occ, "OCCUPATION"), ("hoon mujhe", None), (sc, "SCHEME"), ("apply karna hai", None)],
            [("Meri age", None), (age, "AGE"), ("hai aur main", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("hoon", None), (sc, "SCHEME"), ("ka form bharna hai", None)],
            [("Please", None), (sc, "SCHEME"), ("ke liye apply karwa do mera income", None), (inc, "INCOME"), ("hai", None)],
            [("Main", None), (crs, "COURSE"), ("kar raha hoon", None), (st, "STATE"), ("se", None), (sc, "SCHEME"), ("chahiye", None)],
            [("Mere paas", None), (lnd, "LAND"), ("zameen hai", None), (sc, "SCHEME"), ("apply karna hai", None)],
        ],
    }
    return build_tagged_example(RNG.choice(templates[lang]))


def gen_check_eligibility(lang):
    sc = sample_val(SCHEMES, lang)
    st = sample_val(STATES, lang)
    occ = sample_val(OCCUPATIONS, lang)
    inc = sample_val(INCOMES, lang)
    age = sample_val(AGES, lang)
    cas = sample_val(CASTES, lang)
    crs = sample_val(COURSES, lang)

    templates = {
        "en": [
            [("Am I eligible for", None), (sc, "SCHEME"), ("if my income is", None), (inc, "INCOME")],
            [("Check my eligibility for", None), (sc, "SCHEME"), ("in", None), (st, "STATE")],
            [("Can a", None), (age, "AGE"), ("year old", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("get", None), (sc, "SCHEME")],
            [("What are the eligibility rules for", None), (sc, "SCHEME")],
            [("I am doing", None), (crs, "COURSE"), ("from", None), (st, "STATE"), ("am I eligible for", None), (sc, "SCHEME")],
        ],
        "hi": [
            [("क्या मैं", None), (sc, "SCHEME"), ("के लिए पात्र हूँ मेरी आय", None), (inc, "INCOME"), ("है", None)],
            [(st, "STATE"), ("में", None), (sc, "SCHEME"), ("की पात्रता क्या है", None)],
            [("मेरी उम्र", None), (age, "AGE"), ("साल है और मैं", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("हूँ क्या मुझे", None), (sc, "SCHEME"), ("मिल सकती है", None)],
            [(sc, "SCHEME"), ("के लिए कौन पात्र है", None)],
        ],
        "mr": [
            [("माझे उत्पन्न", None), (inc, "INCOME"), ("आहे मी", None), (sc, "SCHEME"), ("साठी पात्र आहे का", None)],
            [(st, "STATE"), ("मधील", None), (sc, "SCHEME"), ("ची पात्रता काय आहे", None)],
            [("मी", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("आहे वय", None), (age, "AGE"), ("मला", None), (sc, "SCHEME"), ("मिळेल का", None)],
            [(sc, "SCHEME"), ("साठी कोण पात्र ठरते", None)],
        ],
        "kn": [
            [("ನನ್ನ ಆದಾಯ", None), (inc, "INCOME"), ("ಇದೆ ನಾನು", None), (sc, "SCHEME"), ("ಗೆ ಅರ್ಹನೇ", None)],
            [(st, "STATE"), ("ದಲ್ಲಿ", None), (sc, "SCHEME"), ("ಅರ್ಹತೆ ಏನು", None)],
            [("ನನ್ನ ವಯಸ್ಸು", None), (age, "AGE"), ("ನಾನು", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("ನನಗೆ", None), (sc, "SCHEME"), ("ಸಿಗುತ್ತದೆಯೇ", None)],
            [(sc, "SCHEME"), ("ಗೆ ಯಾರು ಅರ್ಹರು", None)],
        ],
        "ta": [
            [("என் வருமானம்", None), (inc, "INCOME"), ("நான்", None), (sc, "SCHEME"), ("தகுதியுடையவரா", None)],
            [(st, "STATE"), ("மாநிலத்தில்", None), (sc, "SCHEME"), ("தகுதி நிபந்தனைகள் என்ன", None)],
            [("என் வயது", None), (age, "AGE"), ("நான்", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("எனக்கு", None), (sc, "SCHEME"), ("கிடைக்குமா", None)],
            [(sc, "SCHEME"), ("யார் விண்ணப்பிக்கலாம்", None)],
        ],
        "hinglish": [
            [("Kya main", None), (sc, "SCHEME"), ("ke liye eligible hoon mera income", None), (inc, "INCOME"), ("hai", None)],
            [(st, "STATE"), ("mein", None), (sc, "SCHEME"), ("ki eligibility check karo", None)],
            [("Meri age", None), (age, "AGE"), ("hai main", None), (cas, "CASTE"), (occ, "OCCUPATION"), ("hoon kya", None), (sc, "SCHEME"), ("milega", None)],
            [(sc, "SCHEME"), ("ke eligibility rules batao", None)],
        ],
    }
    return build_tagged_example(RNG.choice(templates[lang]))


def gen_required_documents(lang):
    sc = sample_val(SCHEMES, lang)
    st = sample_val(STATES, lang)
    templates = {
        "en": [
            [("What documents are required for", None), (sc, "SCHEME")],
            [("List the documents needed to apply for", None), (sc, "SCHEME"), ("in", None), (st, "STATE")],
            [("Which certificates do I need to upload for", None), (sc, "SCHEME")],
            [("Documents checklist for", None), (sc, "SCHEME")],
        ],
        "hi": [
            [(sc, "SCHEME"), ("के लिए कौन से दस्तावेज़ चाहिए", None)],
            [(st, "STATE"), ("में", None), (sc, "SCHEME"), ("के लिए क्या कागज़ात लगते हैं", None)],
            [(sc, "SCHEME"), ("का फॉर्म भरने के लिए जरूरी कागजात बताइए", None)],
        ],
        "mr": [
            [(sc, "SCHEME"), ("साठी कोणती कागदपत्रे लागतात", None)],
            [(st, "STATE"), ("मध्ये", None), (sc, "SCHEME"), ("अर्जासाठी आवश्यक कागदपत्रे सांगा", None)],
            [(sc, "SCHEME"), ("साठी कोणते प्रमाणपत्र अपलोड करावे लागते", None)],
        ],
        "kn": [
            [(sc, "SCHEME"), ("ಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು", None)],
            [(st, "STATE"), ("ದಲ್ಲಿ", None), (sc, "SCHEME"), ("ಅರ್ಜಿಗೆ ಅಗತ್ಯವಿರುವ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ನೀಡಿ", None)],
            [(sc, "SCHEME"), ("ಗೆ ಯಾವ ಪ್ರಮಾಣಪತ್ರಗಳು ಬೇಕಾಗುತ್ತವೆ", None)],
        ],
        "ta": [
            [(sc, "SCHEME"), ("க்கு என்ன ஆவணங்கள் தேவை", None)],
            [(st, "STATE"), ("மாநிலத்தில்", None), (sc, "SCHEME"), ("விண்ணப்பிக்க தேவையான சான்றிதழ்கள் என்ன", None)],
            [(sc, "SCHEME"), ("ஆவணப் பட்டியலைச் சொல்லுங்கள்", None)],
        ],
        "hinglish": [
            [(sc, "SCHEME"), ("ke liye kaunse documents chahiye", None)],
            [(st, "STATE"), ("mein", None), (sc, "SCHEME"), ("ke documents batao", None)],
            [(sc, "SCHEME"), ("apply karne ke liye kya kagaz lagenge", None)],
        ],
    }
    return build_tagged_example(RNG.choice(templates[lang]))


def gen_scheme_benefits(lang):
    sc = sample_val(SCHEMES, lang)
    st = sample_val(STATES, lang)
    templates = {
        "en": [
            [("What are the benefits of", None), (sc, "SCHEME")],
            [("How much money do you get under", None), (sc, "SCHEME")],
            [("Explain", None), (sc, "SCHEME"), ("details in", None), (st, "STATE")],
            [("Tell me about", None), (sc, "SCHEME"), ("financial assistance", None)],
        ],
        "hi": [
            [(sc, "SCHEME"), ("के क्या फायदे हैं", None)],
            [(sc, "SCHEME"), ("में कितने पैसे मिलते हैं", None)],
            [(st, "STATE"), ("में", None), (sc, "SCHEME"), ("की पूरी जानकारी दीजिए", None)],
        ],
        "mr": [
            [(sc, "SCHEME"), ("चे फायदे काय आहेत", None)],
            [(sc, "SCHEME"), ("अंतर्गत किती आर्थिक मदत मिळते", None)],
            [(st, "STATE"), ("मधील", None), (sc, "SCHEME"), ("बद्दल माहिती सांगा", None)],
        ],
        "kn": [
            [(sc, "SCHEME"), ("ಯೋಜನೆಯ ಪ್ರಯೋಜನಗಳೇನು", None)],
            [(sc, "SCHEME"), ("ಅಡಿಯಲ್ಲಿ ಎಷ್ಟು ಹಣ ಸಿಗುತ್ತದೆ", None)],
            [(st, "STATE"), ("ದಲ್ಲಿ", None), (sc, "SCHEME"), ("ಬಗ್ಗೆ ಮಾಹಿತಿ ನೀಡಿ", None)],
        ],
        "ta": [
            [(sc, "SCHEME"), ("திட்டத்தின் நன்மைகள் என்ன", None)],
            [(sc, "SCHEME"), ("கீழ் எவ்வளவு பணம் கிடைக்கும்", None)],
            [(st, "STATE"), ("இல்", None), (sc, "SCHEME"), ("பற்றி விவரம் சொல்லுங்கள்", None)],
        ],
        "hinglish": [
            [(sc, "SCHEME"), ("ke kya benefits hain", None)],
            [(sc, "SCHEME"), ("mein kitna paisa milta hai", None)],
            [(sc, "SCHEME"), ("ki details batao", None)],
        ],
    }
    return build_tagged_example(RNG.choice(templates[lang]))


def gen_provide_slot_info(lang):
    st = sample_val(STATES, lang)
    inc = sample_val(INCOMES, lang)
    age = sample_val(AGES, lang)
    cas = sample_val(CASTES, lang)
    occ = sample_val(OCCUPATIONS, lang)
    lnd = sample_val(LANDS, lang)
    crs = sample_val(COURSES, lang)
    bare_num = RNG.choice(["2", "5", "10", "15", "20", "25", "180000", "250000"])

    templates = {
        "en": [
            [("My annual income is", None), (inc, "INCOME")],
            [("I live in", None), (st, "STATE")],
            [("I have", None), (lnd, "LAND"), ("of land", None)],
            [("My age is", None), (age, "AGE"), ("years", None)],
            [("I belong to", None), (cas, "CASTE"), ("category", None)],
            [("I am pursuing", None), (crs, "COURSE")],
            [("My occupation is", None), (occ, "OCCUPATION")],
            [(inc, "INCOME")],
            [(lnd, "LAND")],
            [(st, "STATE")],
            [(crs, "COURSE")],
            [(bare_num, None)],
            [("Yes my bank account is linked with Aadhaar", None)],
            [("No I do not own a pucca house", None)],
        ],
        "hi": [
            [("मेरी सालाना आय", None), (inc, "INCOME"), ("है", None)],
            [("मैं", None), (st, "STATE"), ("में रहता हूँ", None)],
            [("मेरे पास", None), (lnd, "LAND"), ("खेती की जमीन है", None)],
            [("मेरी उम्र", None), (age, "AGE"), ("साल है", None)],
            [("मेरी श्रेणी", None), (cas, "CASTE"), ("है", None)],
            [("मैं", None), (crs, "COURSE"), ("कर रहा हूँ", None)],
            [("मेरा व्यवसाय", None), (occ, "OCCUPATION"), ("है", None)],
            [(inc, "INCOME")],
            [(lnd, "LAND")],
            [(bare_num, None)],
            [("हाँ मेरा बैंक खाता आधार से जुड़ा है", None)],
            [("नहीं मेरे पास राशन कार्ड नहीं है", None)],
        ],
        "mr": [
            [("माझे वार्षिक उत्पन्न", None), (inc, "INCOME"), ("आहे", None)],
            [("मी", None), (st, "STATE"), ("मध्ये राहतो", None)],
            [("माझ्याकडे", None), (lnd, "LAND"), ("शेतजमीन आहे", None)],
            [("माझे वय", None), (age, "AGE"), ("वर्षे आहे", None)],
            [("माझा प्रवर्ग", None), (cas, "CASTE"), ("आहे", None)],
            [("मी", None), (crs, "COURSE"), ("शिकत आहे", None)],
            [(inc, "INCOME")],
            [(lnd, "LAND")],
            [(bare_num, None)],
            [("हो माझे बँक खाते आधारशी लिंक आहे", None)],
            [("नाही माझ्याकडे पक्के घर नाही", None)],
        ],
        "kn": [
            [("ನನ್ನ ವಾರ್ಷಿಕ ಆದಾಯ", None), (inc, "INCOME"), ("ಇದೆ", None)],
            [("ನಾನು", None), (st, "STATE"), ("ದಲ್ಲಿ ವಾಸಿಸುತ್ತಿದ್ದೇನೆ", None)],
            [("ನನ್ನ ಬಳಿ", None), (lnd, "LAND"), ("ಕೃಷಿ ಭೂಮಿ ಇದೆ", None)],
            [("ನನ್ನ ವಯಸ್ಸು", None), (age, "AGE"), ("ವರ್ಷ", None)],
            [("ನನ್ನ ವರ್ಗ", None), (cas, "CASTE")],
            [("ನಾನು", None), (crs, "COURSE"), ("ಓದುತ್ತಿದ್ದೇನೆ", None)],
            [(inc, "INCOME")],
            [(lnd, "LAND")],
            [(bare_num, None)],
            [("ಹೌದು ನನ್ನ ಬ್ಯಾಂಕ್ ಖಾತೆ ಆಧಾರ್ ಲಿಂಕ್ ಆಗಿದೆ", None)],
            [("ಇಲ್ಲ ನನ್ನ ಬಳಿ ರೇಷನ್ ಕಾರ್ಡ್ ಇಲ್ಲ", None)],
        ],
        "ta": [
            [("என் ஆண்டு வருமானம்", None), (inc, "INCOME")],
            [("நான்", None), (st, "STATE"), ("இல் வசிக்கிறேன்", None)],
            [("என்னிடம்", None), (lnd, "LAND"), ("விவசாய நிலம் உள்ளது", None)],
            [("என் வயது", None), (age, "AGE")],
            [("என் பிரிவு", None), (cas, "CASTE")],
            [("நான்", None), (crs, "COURSE"), ("படிக்கிறேன்", None)],
            [(inc, "INCOME")],
            [(lnd, "LAND")],
            [(bare_num, None)],
            [("ஆம் என் வங்கி கணக்கு ஆதாருடன் இணைக்கப்பட்டுள்ளது", None)],
            [("இல்லை என்னிடம் ரேஷன் கார்டு இல்லை", None)],
        ],
        "hinglish": [
            [("Mera annual income", None), (inc, "INCOME"), ("hai", None)],
            [("Main", None), (st, "STATE"), ("se hoon", None)],
            [("Mere paas", None), (lnd, "LAND"), ("zameen hai", None)],
            [("Meri age", None), (age, "AGE"), ("saal hai", None)],
            [("Meri category", None), (cas, "CASTE"), ("hai", None)],
            [("Main", None), (crs, "COURSE"), ("kar raha hoon", None)],
            [(inc, "INCOME")],
            [(bare_num, None)],
            [("Haan bank account aadhaar se linked hai", None)],
            [("Nahi mere paas pucca ghar nahi hai", None)],
        ],
    }
    return build_tagged_example(RNG.choice(templates[lang]))


def gen_fallback_greeting(lang):
    greetings = {
        "en": [
            "Hello", "Hi there", "Good morning", "Good evening", "Can you help me",
            "Thank you very much", "Thanks for your help", "Who are you",
            "What can you do", "Start over please", "Namaste", "Okay thanks",
            "Bye", "I need help with government schemes", "Show me available services",
        ],
        "hi": [
            "नमस्ते", "नमस्कार", "हेलो", "सुप्रभात", "क्या आप मेरी मदद कर सकते हैं",
            "बहुत बहुत धन्यवाद", "शुक्रिया", "आप क्या कर सकते हैं",
            "मुझे सरकारी योजनाओं में मदद चाहिए", "फिर से शुरू करें", "ठीक है धन्यवाद",
        ],
        "mr": [
            "नमस्कार", "नमस्ते", "हॅलो", "शुभ सकाळ", "तुम्ही मला मदत करू शकता का",
            "खूप खूप धन्यवाद", "आभारी आहे", "तुम्ही काय करू शकता",
            "सरकारी योजनांबद्दल मदत हवी आहे", "पुन्हा सुरू करा",
        ],
        "kn": [
            "ನಮಸ್ಕಾರ", "ಹಲೋ", "ಶುಭೋದಯ", "ನೀವು ನನಗೆ ಸಹಾಯ ಮಾಡಬಹುದೇ",
            "ತುಂಬಾ ಧನ್ಯವಾದಗಳು", "ಧನ್ಯವಾದ", "ನೀವು ಏನು ಮಾಡಬಹುದು",
            "ಸರ್ಕಾರಿ ಯೋಜನೆಗಳ ಬಗ್ಗೆ ಸಹಾಯ ಬೇಕು", "ಮತ್ತೆ ಪ್ರಾರಂಭಿಸಿ",
        ],
        "ta": [
            "வணக்கம்", "ஹலோ", "காலை வணக்கம்", "எனக்கு உதவ முடியுமா",
            "மிக்க நன்றி", "நன்றி", "நீங்கள் என்ன செய்ய முடியும்",
            "அரசு திட்டங்களுக்கு உதவி வேண்டும்", "மீண்டும் தொடங்குங்கள்",
        ],
        "hinglish": [
            "Hello bhai", "Namaste ji", "Hi help chahiye", "Kya aap madad kar sakte ho",
            "Thank you so much", "Shukriya", "Aap kya kar sakte hain",
            "Sarkari yojana ke baare mein help karo", "Naya chat shuru karo",
        ],
    }
    return build_tagged_example([(RNG.choice(greetings[lang]), None)])


GENERATORS = {
    "apply_scheme": (gen_apply_scheme, 100),
    "check_eligibility": (gen_check_eligibility, 80),
    "required_documents": (gen_required_documents, 65),
    "scheme_benefits": (gen_scheme_benefits, 65),
    "provide_slot_info": (gen_provide_slot_info, 100),
    "fallback_greeting": (gen_fallback_greeting, 15),
}


def write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def generate_dataset():
    config.TRAINING_DATA_DIR.mkdir(parents=True, exist_ok=True)

    langs = ["en", "hi", "mr", "kn", "ta", "hinglish"]
    buckets = defaultdict(list)
    seen_texts = set()

    for intent, (fn, target_per_lang) in GENERATORS.items():
        for lang in langs:
            attempts = 0
            max_attempts = target_per_lang * 25
            while len(buckets[(intent, lang)]) < target_per_lang and attempts < max_attempts:
                attempts += 1
                text, tokens, ner_tags = fn(lang)
                dedup_key = (text.lower(), intent)
                if dedup_key in seen_texts:
                    continue
                seen_texts.add(dedup_key)
                buckets[(intent, lang)].append({
                    "lang": lang,
                    "text": text,
                    "intent": intent,
                    "intent_id": config.INTENT2ID[intent],
                    "tokens": tokens,
                    "ner_tags": ner_tags,
                    "ner_tag_ids": [config.NER2ID[t] for t in ner_tags],
                })

    train_data, val_data, test_data = [], [], []

    # Stratified 80 / 10 / 10 split per (intent, lang) bucket
    for key, items in sorted(buckets.items()):
        RNG.shuffle(items)
        n = len(items)
        n_val = max(1, int(round(n * 0.10)))
        n_test = max(1, int(round(n * 0.10)))
        n_train = max(1, n - n_val - n_test)

        train_data.extend(items[:n_train])
        val_data.extend(items[n_train:n_train + n_val])
        test_data.extend(items[n_train + n_val:])

    RNG.shuffle(train_data)
    RNG.shuffle(val_data)
    RNG.shuffle(test_data)

    for split_name, split_rows in [("train", train_data), ("val", val_data), ("test", test_data)]:
        for idx, rec in enumerate(split_rows, 1):
            rec["id"] = f"{split_name}_{idx:04d}"

    train_path = config.TRAINING_DATA_DIR / "train.jsonl"
    val_path = config.TRAINING_DATA_DIR / "val.jsonl"
    test_path = config.TRAINING_DATA_DIR / "test.jsonl"

    write_jsonl(train_path, train_data)
    write_jsonl(val_path, val_data)
    write_jsonl(test_path, test_data)

    all_rows = train_data + val_data + test_data
    intent_counts = Counter(r["intent"] for r in all_rows)
    lang_counts = Counter(r["lang"] for r in all_rows)
    tag_counts = Counter(t for r in all_rows for t in r["ner_tags"] if t != "O")

    print("=" * 60)
    print("[SUCCESS] Phase 1C Multilingual NLU Dataset Generated")
    print("=" * 60)
    print(f"Total unique utterances : {len(all_rows)}")
    print(f"  - train.jsonl         : {len(train_data)} ({train_path})")
    print(f"  - val.jsonl           : {len(val_data)} ({val_path})")
    print(f"  - test.jsonl          : {len(test_data)} ({test_path})\n")

    print("Distribution by Intent:")
    for k, v in intent_counts.most_common():
        print(f"  - {k:20s}: {v}")

    print("\nDistribution by Language:")
    for k, v in lang_counts.most_common():
        print(f"  - {k:10s}: {v}")

    print("\nEntity BIO Tag Counts (Non-O):")
    for k, v in tag_counts.most_common():
        print(f"  - {k:14s}: {v}")

    print("\nSample Tagged Record (English):")
    sample_en = next(r for r in test_data if r["lang"] == "en" and r["intent"] == "apply_scheme")
    print(f"  Text  : {sample_en['text']}")
    print(f"  Intent: {sample_en['intent']} (id={sample_en['intent_id']})")
    print(f"  Pairs : {list(zip(sample_en['tokens'], sample_en['ner_tags']))}")


if __name__ == "__main__":
    generate_dataset()