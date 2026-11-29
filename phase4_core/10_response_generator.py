import datetime
import json
import sys
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

EXPORTS_DIR = config.DATA_DIR / "exports"

UI_STRINGS = {
    "greeting": {
        "en": "Namaste! I am **GovAssist**, your multilingual Indian e-governance assistant. Ask me about benefits, eligibility, or documents for any of 4,693+ central and state schemes—or tell me which scheme you want to apply for.",
        "hi": "नमस्ते! मैं **GovAssist** हूँ, आपका बहुभाषी सरकारी योजना सहायक। आप 4,693+ केंद्र और राज्य योजनाओं के लाभ, पात्रता या दस्तावेज़ों के बारे में पूछ सकते हैं, या आवेदन फॉर्म भरना शुरू कर सकते हैं।",
        "mr": "नमस्कार! मी **GovAssist** आहे, तुमचा बहुभाषिक सरकारी योजना सहाय्यक. तुम्ही 4,693+ केंद्र व राज्य योजनांचे फायदे, पात्रता किंवा कागदपत्रांबद्दल विचारू शकता किंवा अर्ज भरायला सुरुवात करू शकता.",
        "kn": "ನಮಸ್ಕಾರ! ನಾನು **GovAssist**, ನಿಮ್ಮ ಬಹುಭಾಷಾ ಸರ್ಕಾರಿ ಯೋಜನೆ ಸಹಾಯಕ. ನೀವು 4,693+ ಕೇಂದ್ರ ಮತ್ತು ರಾಜ್ಯ ಯೋಜನೆಗಳ ಪ್ರಯೋಜನಗಳು, ಅರ್ಹತೆ ಅಥವಾ ದಾಖಲೆಗಳ ಬಗ್ಗೆ ಕೇಳಬಹುದು ಅಥವಾ ಅರ್ಜಿ ಸಲ್ಲಿಸಲು ಪ್ರಾರಂಭಿಸಬಹುದು.",
        "ta": "வணக்கம்! நான் **GovAssist**, உங்கள் பன்மொழி அரசு திட்ட உதவியாளர். 4,693+ மத்திய மற்றும் மாநில திட்டங்களின் நன்மைகள், தகுதி அல்லது ஆவணங்கள் குறித்து கேட்கலாம் அல்லது விண்ணப்பப் படிவத்தை நிரப்பத் தொடங்கலாம்.",
    },
    "progress_header": {
        "en": "**Application:** {title} ({filled}/{total} fields filled)",
        "hi": "**आवेदन:** {title} ({filled}/{total} विवरण भरे गए)",
        "mr": "**अर्ज:** {title} ({filled}/{total} तपशील भरले)",
        "kn": "**ಅರ್ಜಿ:** {title} ({filled}/{total} ವಿವರಗಳನ್ನು ಭರ್ತಿ ಮಾಡಲಾಗಿದೆ)",
        "ta": "**விண்ணப்பம்:** {title} ({filled}/{total} விவரங்கள் நிரப்பப்பட்டன)",
    },
    "form_complete": {
        "en": "**All eligibility rules verified!** Your pre-filled application for **{title}** is complete.\n\n**Benefits:** {benefits}\n**Required Documents:** {docs}\n**Official Portal:** {url}\n\nClick **Export Pre-Filled PDF** or **Export JSON Payload** on the right panel to download your application.",
        "hi": "**सभी पात्रता शर्तें सत्यापित हो गई हैं!** **{title}** के लिए आपका आवेदन तैयार है।\n\n**लाभ:** {benefits}\n**आवश्यक दस्तावेज़:** {docs}\n**आधिकारिक पोर्टल:** {url}\n\nअपना भरा हुआ फॉर्म डाउनलोड करने के लिए दाईं ओर **Export Pre-Filled PDF** या **Export JSON Payload** पर क्लिक करें।",
        "mr": "**सर्व पात्रता निकष तपासले गेले आहेत!** **{title}** साठी तुमचा अर्ज पूर्ण झाला आहे.\n\n**फायदे:** {benefits}\n**आवश्यक कागदपत्रे:** {docs}\n**अधिकृत पोर्टल:** {url}\n\nतुमचा अर्ज डाउनलोड करण्यासाठी उजव्या बाजूला **Export Pre-Filled PDF** किंवा **Export JSON Payload** वर क्लिक करा.",
        "kn": "**ಎಲ್ಲಾ ಅರ್ಹತಾ ನಿಯಮಗಳು ದೃಢೀಕರಿಸಲ್ಪಟ್ಟಿವೆ!** **{title}** ಗಾಗಿ ನಿಮ್ಮ ಅರ್ಜಿ ಪೂರ್ಣಗೊಂಡಿದೆ.\n\n**ಪ್ರಯೋಜನಗಳು:** {benefits}\n**ಅಗತ್ಯವಿರುವ ದಾಖಲೆಗಳು:** {docs}\n**ಅಧಿಕೃತ ಪೋರ್ಟಲ್:** {url}\n\nನಿಮ್ಮ ಅರ್ಜಿಯನ್ನು ಡೌನ್‌ಲೋಡ್ ಮಾಡಲು ಬಲಭಾಗದಲ್ಲಿರುವ **Export Pre-Filled PDF** ಅಥವಾ **Export JSON Payload** ಕ್ಲಿಕ್ ಮಾಡಿ.",
        "ta": "**அனைத்து தகுதி விதிகளும் சரிபார்க்கப்பட்டன!** **{title}** க்கான உங்கள் விண்ணப்பம் தயாராக உள்ளது.\n\n**நன்மைகள்:** {benefits}\n**தேவையான ஆவணங்கள்:** {docs}\n**அதிகாரப்பூர்வ தளம்:** {url}\n\nவலது பக்கத்தில் உள்ள **Export Pre-Filled PDF** அல்லது **Export JSON Payload** பொத்தானை அழுத்தி பதிவிறக்கம் செய்யவும்.",
    },
    "ineligible": {
        "en": "**Eligibility Guardrail Triggered ({title})**\n\nBased on official scheme rules, you are currently **not eligible**:\n- {reason}\n\nIf you believe your household qualifies under a state exception, please verify with your nearest **Common Service Centre (CSC)** or **Gram Panchayat**. Ask me to search alternative schemes matching your profile!",
        "hi": "**पात्रता जांच चेतावनी ({title})**\n\nआधिकारिक नियमों के अनुसार आप वर्तमान में **पात्र नहीं हैं**:\n- {reason}\n\nयदि किसी राज्य विशेष छूट की संभावना है, तो कृपया अपने नजदीकी **कॉमन सर्विस सेंटर (CSC)** या **ग्राम पंचायत** से संपर्क करें। आप अपनी प्रोफ़ाइल के अनुसार अन्य योजनाएं भी पूछ सकते हैं।",
        "mr": "**पात्रता तपासणी सूचना ({title})**\n\nअधिकृत नियमांनुसार तुम्ही सध्या **अपात्र आहात**:\n- {reason}\n\nअधिक माहितीसाठी कृपया जवळच्या **आपले सरकार सेवा केंद्र (CSC)** किंवा **ग्रामपंचायत** कार्यालयाशी संपर्क साधा. तुम्ही इतर पर्यायी योजनांबद्दल विचारू शकता.",
        "kn": "**ಅರ್ಹತಾ ಪರಿಶೀಲನೆ ಎಚ್ಚರಿಕೆ ({title})**\n\nಅಧಿಕೃತ ನಿಯಮಗಳ ಪ್ರಕಾರ ನೀವು ಪ್ರಸ್ತುತ **ಅರ್ಹರಲ್ಲ**:\n- {reason}\n\nಹೆಚ್ಚಿನ ಪರಿಶೀಲನೆಗಾಗಿ ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮೀಪದ **ಸಾಮಾನ್ಯ ಸೇವಾ ಕೇಂದ್ರ (CSC)** ಅಥವಾ **ಗ್ರಾಮ ಪಂಚಾಯತ್** ಸಂಪರ್ಕಿಸಿ. ನಿಮ್ಮ ಪ್ರೊಫೈಲ್‌ಗೆ ಸರಿಹೊಂದುವ ಬೇರೆ ಯೋಜನೆಗಳ ಬಗ್ಗೆ ಕೇಳಬಹುದು.",
        "ta": "**தகுதி சரிபார்ப்பு எச்சரிக்கை ({title})**\n\nஅதிகாரப்பூர்வ விதிகளின்படி நீங்கள் தற்போது **தகுதியற்றவர்**:\n- {reason}\n\nமேலும் தகவலுக்கு அருகிலுள்ள **பொது சேவை மையம் (CSC)** அல்லது **கிராம பஞ்சாயத்து** அலுவலகத்தை அணுகவும். உங்கள் தகுதிக்கேற்ற மாற்றுத் திட்டங்களைக் கேட்கலாம்.",
    },
    "rag_header": {
        "en": "Here are the most relevant official government schemes grounded in `myscheme.gov.in` records:",
        "hi": "`myscheme.gov.in` के आधिकारिक रिकॉर्ड के आधार पर सबसे उपयुक्त सरकारी योजनाएं यहाँ हैं:",
        "mr": "`myscheme.gov.in` च्या अधिकृत नोंदींवर आधारित सर्वात संबंधित सरकारी योजना खालीलप्रमाणे आहेत:",
        "kn": "`myscheme.gov.in` ಅಧಿಕೃತ ದಾಖಲೆಗಳ ಆಧಾರದ ಮೇಲೆ ಅತ್ಯಂತ ಸೂಕ್ತವಾದ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಇಲ್ಲಿವೆ:",
        "ta": "`myscheme.gov.in` அதிகாரப்பூர்வ பதிவுகளின் அடிப்படையில் மிகவும் பொருத்தமான அரசு திட்டங்கள் இங்கே:",
    },
    "rag_footer": {
        "en": "_Tip: Tell me which flagship scheme you want to apply for (e.g., PM-KISAN, Ayushman Bharat, OBC/SC Scholarship, PMAY) to start guided form-filling. For offline verification, visit your nearest CSC or Gram Panchayat._",
        "hi": "_सुझाव: फॉर्म भरना शुरू करने के लिए किसी योजना का नाम बताएं (जैसे पीएम-किसान, आयुष्मान भारत, ओबीसी स्कॉलरशिप)। ऑफ़लाइन सहायता के लिए नजदीकी CSC या ग्राम पंचायत जाएं।_",
        "mr": "_सूचना: अर्ज भरणे सुरू करण्यासाठी योजनेचे नाव सांगा (उदा. पीएम-किसान, आयुष्मान भारत, ओबीसी शिष्यवृत्ती). ऑफलाइन मदतीसाठी जवळच्या CSC केंद्रात जा._",
        "kn": "_ಸಲಹೆ: ಅರ್ಜಿ ಭರ್ತಿ ಪ್ರಾರಂಭಿಸಲು ಯೋಜನೆಯ ಹೆಸರನ್ನು ತಿಳಿಸಿ (ಉದಾ: ಪಿಎಂ-ಕಿಸಾನ್, ಆಯುಷ್ಮಾನ್ ಭಾರತ್, ಗೃಹ ಲಕ್ಷ್ಮಿ). ಆಫ್‌ಲೈನ್ ಸಹಾಯಕ್ಕಾಗಿ ಸಮೀಪದ CSC ಕೇಂದ್ರಕ್ಕೆ ಭೇಟಿ ನೀಡಿ._",
        "ta": "_குறிப்பு: விண்ணப்பப் படிவத்தை நிரப்பத் தொடங்க திட்டத்தின் பெயரைக் குறிப்பிடவும் (எ.கா. PM-KISAN, ஆயுஷ்மான் பாரத், PMAY). நேரடி உதவிக்கு அருகிலுள்ள CSC மையத்தை அணுகவும்._",
    },
    "no_rag_hits": {
        "en": "I could not find an exact scheme match for that query in the local index. Please try including a keyword (like farmer, scholarship, housing, pension, health) or consult your nearest Common Service Centre (CSC).",
        "hi": "स्थानीय डेटाबेस में इस प्रश्न के लिए सटीक योजना नहीं मिली। कृपया किसान, छात्रवृत्ति, आवास, पेंशन या स्वास्थ्य जैसे शब्द जोड़ें या नजदीकी CSC केंद्र से संपर्क करें।",
        "mr": "स्थानिक डेटाबेसमध्ये अचूक योजना सापडली नाही. कृपया शेतकरी, शिष्यवृत्ती, घरकुल, पेन्शन असे शब्द वापरा किंवा जवळच्या CSC केंद्राशी संपर्क साधा.",
        "kn": "ಸ್ಥಳೀಯ ಡೇಟಾಬೇಸ್‌ನಲ್ಲಿ ನಿಖರವಾದ ಯೋಜನೆ ಕಂಡುಬಂದಿಲ್ಲ. ದಯವಿಟ್ಟು ರೈತ, ವಿದ್ಯಾರ್ಥಿವೇತನ, ವಸತಿ ಅಥವಾ ಪಿಂಚಣಿ ಎಂಬ ಪದಗಳನ್ನು ಬಳಸಿ ಅಥವಾ ಸಮೀಪದ CSC ಕೇಂದ್ರವನ್ನು ಸಂಪರ್ಕಿಸಿ.",
        "ta": "உள்ளூர் தரவுத்தளத்தில் சரியான திட்டம் கிடைக்கவில்லை. விவசாயி, உதவித்தொகை, வீடு அல்லது ஓய்வூதியம் போன்ற சொற்களைச் சேர்த்து முயற்சிக்கவும் அல்லது அருகிலுள்ள CSC மையத்தை அணுகவும்.",
    },
}


def _safe_ascii_for_pdf(text) -> str:
    """Standard ReportLab built-in Helvetica handles Latin-1; replace Rupee symbol cleanly."""
    s = str(text or "")
    s = s.replace("₹", "Rs. ").replace("—", "-").replace("–", "-")
    return s.encode("latin-1", "replace").decode("latin-1")


class ResponseGenerator:
    def __init__(self, exports_dir: Optional[Path] = None):
        self.exports_dir = Path(exports_dir or EXPORTS_DIR)
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    def _pick(self, key: str, lang: str) -> str:
        table = UI_STRINGS.get(key, {})
        return table.get(lang) or table.get("en") or ""

    def generate_response(self, state: dict, action: dict, rag_hits: list[dict]) -> str:
        lang = action.get("language") or state.get("language") or "en"
        act = action.get("action")

        if act == "greeting":
            return self._pick("greeting", lang)

        if act == "ineligible_guardrail":
            scheme = action["scheme_info"]
            return self._pick("ineligible", lang).format(
                title=scheme["title"],
                reason=action.get("reason", "Eligibility criteria not satisfied."),
            )

        if act == "form_complete":
            scheme = action["scheme_info"]
            return self._pick("form_complete", lang).format(
                title=scheme["title"],
                benefits=scheme.get("benefits", ""),
                docs=", ".join(scheme.get("documents", [])),
                url=scheme.get("official_url", "https://www.myscheme.gov.in"),
            )

        if act == "ask_slot":
            scheme = action["scheme_info"]
            header = self._pick("progress_header", lang).format(
                title=scheme["title"],
                filled=action.get("filled_count", 0),
                total=action.get("total_slots", len(scheme["required_slots"])),
            )
            prompt = action.get("prompt", "")
            return f"{header}  \n{prompt}"

        # Default: answer_rag_info (benefits, documents, or general search across 4,693 schemes)
        lines = []
        scheme = action.get("scheme_info")
        info_type = action.get("info_type")

        if scheme:
            lines.append(f"### {scheme['title']} ({scheme['state']})")
            if info_type == "required_documents":
                lines.append("**Required Documents:**\n" + "\n".join(f"- {d}" for d in scheme["documents"]))
            elif info_type == "scheme_benefits":
                lines.append(f"**Benefits:** {scheme['benefits']}")
            else:
                lines.append(f"**Benefits:** {scheme['benefits']}")
                lines.append("**Documents:** " + ", ".join(scheme["documents"]))
            lines.append(f"**Official Link:** {scheme.get('official_url', 'https://www.myscheme.gov.in')}")

        if rag_hits:
            if lines:
                lines.append("\n---\n" + self._pick("rag_header", lang))
            else:
                lines.append(self._pick("rag_header", lang))

            seen_slugs = set()
            shown = 0
            for hit in rag_hits:
                if hit["slug"] in seen_slugs:
                    continue
                seen_slugs.add(hit["slug"])
                shown += 1
                snippet = hit["text"]
                if len(snippet) > 360:
                    snippet = snippet[:360].rsplit(" ", 1)[0] + "..."
                lines.append(
                    f"\n**{shown}. {hit['name']}** (`{hit['state']}` | Score: `{hit['score']:.3f}`)\n"
                    f"{snippet}\n"
                    f"Source: {hit['official_url']}"
                )
                if shown >= 3:
                    break
            lines.append("\n" + self._pick("rag_footer", lang))
        elif not lines:
            return self._pick("no_rag_hits", lang)

        return "\n".join(lines)

    def export_json(self, form_preview: dict) -> str:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        code = (form_preview.get("scheme_code") or "GOV_PROFILE").replace(" ", "_")
        out_path = self.exports_dir / f"GovAssist_{code}_{ts}.json"
        payload = {
            "generated_by": "GovAssist Multilingual E-Governance Agent",
            "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
            **form_preview,
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        return str(out_path)

    def export_pdf(self, form_preview: dict) -> str:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        code = (form_preview.get("scheme_code") or "GOV_PROFILE").replace(" ", "_")
        out_path = self.exports_dir / f"GovAssist_{code}_{ts}.pdf"

        doc = SimpleDocTemplate(
            str(out_path),
            pagesize=A4,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "GovTitle", parent=styles["Heading1"], fontSize=16,
            textColor=colors.HexColor("#1B365D"), spaceAfter=6,
        )
        sub_style = ParagraphStyle(
            "GovSub", parent=styles["Normal"], fontSize=9.5,
            textColor=colors.HexColor("#475569"), spaceAfter=12,
        )
        h2_style = ParagraphStyle(
            "GovH2", parent=styles["Heading2"], fontSize=12,
            textColor=colors.HexColor("#0F766E"), spaceBefore=10, spaceAfter=6,
        )
        body_style = ParagraphStyle("GovBody", parent=styles["Normal"], fontSize=10, leading=14)

        story = []
        scheme_title = _safe_ascii_for_pdf(form_preview.get("scheme_title") or "Citizen Profile Summary")
        story.append(Paragraph("GovAssist - Pre-Filled E-Governance Application Summary", title_style))
        story.append(Paragraph(
            f"Generated: {datetime.datetime.now().strftime('%d %b %Y, %I:%M %p')}  |  "
            f"Scheme: {scheme_title}  |  Status: {_safe_ascii_for_pdf(form_preview.get('eligibility_status', 'PENDING'))}",
            sub_style,
        ))

        # Application fields table
        story.append(Paragraph("1. Applicant & Scheme Details", h2_style))
        fields = form_preview.get("application_fields") or form_preview.get("collected_profile") or {}
        table_data = [["Field", "Captured Value"]]
        table_data.append(["Scheme Code", _safe_ascii_for_pdf(form_preview.get("scheme_code", "N/A"))])
        table_data.append(["Jurisdiction", _safe_ascii_for_pdf(form_preview.get("jurisdiction", "N/A"))])
        table_data.append(["Session Language", _safe_ascii_for_pdf(form_preview.get("language", form_preview.get("detected_language", "en")))])
        table_data.append(["Eligibility Status", _safe_ascii_for_pdf(form_preview.get("eligibility_status", "PENDING"))])
        table_data.append(["Eligibility Note", _safe_ascii_for_pdf(form_preview.get("eligibility_note", ""))])

        for k, v in fields.items():
            label = k.replace("_", " ").title()
            table_data.append([_safe_ascii_for_pdf(label), _safe_ascii_for_pdf(v)])

        tbl = Table(table_data, colWidths=[2.2 * inch, 4.5 * inch])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B365D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(tbl)

        docs = form_preview.get("required_documents") or []
        if docs:
            story.append(Spacer(1, 10))
            story.append(Paragraph("2. Document Checklist (Carry Originals / Scanned Copies)", h2_style))
            for d in docs:
                story.append(Paragraph(f"[  ]  {_safe_ascii_for_pdf(d)}", body_style))

        url = _safe_ascii_for_pdf(form_preview.get("official_url", "https://www.myscheme.gov.in"))
        story.append(Spacer(1, 14))
        story.append(Paragraph(f"<b>Official Portal:</b> {url}", body_style))
        story.append(Paragraph(
            "<i>Disclaimer: This pre-filled draft is generated for citizen convenience. Final submission and verification occur on the official government portal or at an authorized Common Service Centre (CSC).</i>",
            sub_style,
        ))

        doc.build(story)
        return str(out_path)