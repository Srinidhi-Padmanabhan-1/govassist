import importlib.util
import json
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _load_nlu_module():
    nlu_path = Path(__file__).resolve().parent / "08_nlu_engine.py"
    spec = importlib.util.spec_from_file_location("nlu_engine_mod", nlu_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nlu_mod = _load_nlu_module()


def format_indian_number(amount) -> str:
    sign = "-" if amount < 0 else ""
    s = str(abs(int(round(amount))))
    if len(s) <= 3:
        return f"{sign}{s}"
    last_three = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return f"{sign}{','.join(groups)},{last_three}"


class DialogueManager:
    def __init__(self, schemas_path: Optional[Path] = None):
        path = Path(schemas_path or config.FORM_SCHEMAS_PATH)
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}. Run Phase 1B first.")
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        self.slot_prompts: dict[str, dict[str, str]] = payload["slot_prompts"]
        self.schemes: dict[str, dict] = payload["schemes"]

    def new_state(self, language: str = "en") -> dict:
        return {
            "active_scheme": None,
            "language": language,
            "filled_slots": {},
            "last_asked_slot": None,
            "eligibility_status": "PENDING",   # PENDING | ELIGIBLE | INELIGIBLE
            "eligibility_reason": "",
            "turn_count": 0,
            "last_intent": None,
        }

    def _bind_contextual_reply(self, text: str, last_asked: Optional[str], slots: dict) -> dict:
        """
        Fixes Mock Bug #1:
        If the bot just asked for a specific slot and the user replies with a bare value
        (e.g. '20', '1.8', 'हाँ', 'Karnataka', 'Tailoring'), bind it directly to `last_asked`.
        """
        if not last_asked or last_asked in slots:
            return slots

        cleaned = (text or "").strip()
        if not cleaned:
            return slots

        updated = dict(slots)

        if last_asked == "land_hectares":
            val = nlu_mod.parse_land_hectares(cleaned, allow_bare_number=True)
            if val is not None:
                updated["land_hectares"] = val
        elif last_asked == "annual_income":
            val = nlu_mod.parse_income_inr(cleaned, allow_bare_number=True)
            if val is not None:
                updated["annual_income"] = val
        elif last_asked in ("age", "girl_child_age"):
            val = nlu_mod.parse_age_years(cleaned, allow_bare_number=True)
            if val is not None:
                updated[last_asked] = val
        elif last_asked in ("aadhaar_bank_linked", "ration_card", "owns_pucca_house"):
            yn = nlu_mod.parse_yes_no(cleaned)
            if yn is not None:
                updated[last_asked] = yn
        elif last_asked == "state":
            val = nlu_mod.lookup_mapped_value(cleaned, nlu_mod.STATE_MAP)
            updated["state"] = val or cleaned.title()
        elif last_asked == "gender":
            val = nlu_mod.lookup_mapped_value(cleaned, nlu_mod.GENDER_MAP)
            if val:
                updated["gender"] = val
        elif last_asked == "caste_category":
            val = nlu_mod.lookup_mapped_value(cleaned, nlu_mod.CASTE_MAP)
            if val:
                updated["caste_category"] = val
        elif last_asked == "occupation":
            val = nlu_mod.lookup_mapped_value(cleaned, nlu_mod.OCCUPATION_MAP)
            updated["occupation"] = val or cleaned.title()
        elif last_asked == "course":
            val = nlu_mod.extract_course(cleaned)
            updated["course"] = val or cleaned
        elif last_asked == "business_type":
            if len(cleaned) <= 60:
                updated["business_type"] = cleaned

        return updated

    def evaluate_eligibility(self, scheme_code: str, filled_slots: dict) -> tuple[str, str]:
        scheme = self.schemes.get(scheme_code)
        if not scheme:
            return "PENDING", ""

        rules = scheme.get("rules", {})
        reasons = []

        if "max_income" in rules and "annual_income" in filled_slots:
            if filled_slots["annual_income"] > rules["max_income"]:
                reasons.append(
                    f"Annual income ₹{format_indian_number(filled_slots['annual_income'])} "
                    f"exceeds the scheme limit of ₹{format_indian_number(rules['max_income'])}."
                )

        if "min_age" in rules and "age" in filled_slots:
            if filled_slots["age"] < rules["min_age"]:
                reasons.append(f"Age {filled_slots['age']} is below minimum required age {rules['min_age']}.")

        if "max_age" in rules and "age" in filled_slots:
            if filled_slots["age"] > rules["max_age"]:
                reasons.append(f"Age {filled_slots['age']} exceeds maximum allowed age {rules['max_age']}.")

        if "max_girl_child_age" in rules and "girl_child_age" in filled_slots:
            if filled_slots["girl_child_age"] > rules["max_girl_child_age"]:
                reasons.append(
                    f"Girl child age {filled_slots['girl_child_age']} exceeds the 10-year limit for Sukanya Samriddhi."
                )

        if "required_occupation" in rules and "occupation" in filled_slots:
            allowed = [x.lower() for x in rules["required_occupation"]]
            if filled_slots["occupation"].lower() not in allowed:
                reasons.append(
                    f"Occupation '{filled_slots['occupation']}' does not match required occupation ({', '.join(rules['required_occupation'])})."
                )

        if "required_caste" in rules and "caste_category" in filled_slots:
            allowed = [x.lower() for x in rules["required_caste"]]
            if filled_slots["caste_category"].lower() not in allowed:
                reasons.append(
                    f"Category '{filled_slots['caste_category']}' does not match required category ({', '.join(rules['required_caste'])})."
                )

        if "required_gender" in rules and "gender" in filled_slots:
            allowed = [x.lower() for x in rules["required_gender"]]
            if filled_slots["gender"].lower() not in allowed:
                reasons.append(f"This scheme is specifically reserved for {', '.join(rules['required_gender'])} applicants.")

        if "required_state" in rules and "state" in filled_slots:
            allowed = [x.lower() for x in rules["required_state"]]
            if filled_slots["state"].lower() not in allowed:
                reasons.append(f"This state scheme requires residence in {', '.join(rules['required_state'])}.")

        if rules.get("require_aadhaar_link") and filled_slots.get("aadhaar_bank_linked") is False:
            reasons.append("An Aadhaar-seeded bank account is mandatory for Direct Benefit Transfer (DBT).")

        if rules.get("must_not_own_pucca_house") and filled_slots.get("owns_pucca_house") is True:
            reasons.append("Families already owning a pucca house are not eligible under PMAY.")

        if reasons:
            return "INELIGIBLE", " ".join(reasons)

        missing = [s for s in scheme["required_slots"] if s not in filled_slots]
        if not missing:
            return "ELIGIBLE", "All eligibility rules satisfied. Application form is complete and ready for export."

        return "PENDING", ""

    def get_slot_prompt(self, slot_name: str, lang: str) -> str:
        prompts = self.slot_prompts.get(slot_name, {})
        return prompts.get(lang) or prompts.get("en") or f"Please provide your {slot_name.replace('_', ' ')}."

    def build_form_preview(self, state: dict) -> dict:
        scheme_code = state.get("active_scheme")
        if not scheme_code or scheme_code not in self.schemes:
            return {
                "status": "No active application selected yet",
                "detected_language": state.get("language", "en"),
                "collected_profile": state.get("filled_slots", {}),
            }

        scheme = self.schemes[scheme_code]
        fields = {}
        for slot in scheme["required_slots"]:
            if slot in state["filled_slots"]:
                val = state["filled_slots"][slot]
                if slot == "annual_income" and isinstance(val, int):
                    fields[slot] = f"₹{format_indian_number(val)}"
                elif slot == "land_hectares":
                    fields[slot] = f"{val} hectares"
                elif isinstance(val, bool):
                    fields[slot] = "Yes" if val else "No"
                else:
                    fields[slot] = val
            else:
                fields[slot] = "[ Pending... ]"

        return {
            "scheme_code": scheme_code,
            "scheme_title": scheme["title"],
            "jurisdiction": scheme["state"],
            "language": state["language"],
            "eligibility_status": state["eligibility_status"],
            "eligibility_note": state["eligibility_reason"] or "Collecting required details...",
            "application_fields": fields,
            "required_documents": scheme["documents"],
            "official_url": scheme.get("official_url", "https://www.myscheme.gov.in"),
        }

    def step(self, state: dict, nlu_output: dict) -> tuple[dict, dict]:
        """
        Updates dialogue state and returns (updated_state, action_plan).
        action_plan['action'] is one of:
          - 'greeting'
          - 'answer_rag_info'        (benefits / documents / general scheme search)
          - 'ask_slot'               (continue collecting form slots)
          - 'form_complete'          (all slots filled + ELIGIBLE)
          - 'ineligible_guardrail'   (hard rule failed -> stop form & explain)
        """
        state = {
            **state,
            "filled_slots": dict(state.get("filled_slots", {})),
            "turn_count": state.get("turn_count", 0) + 1,
            "language": nlu_output["language"],
            "last_intent": nlu_output["intent"],
        }

        text = nlu_output["text"]
        intent = nlu_output["intent"]
        extracted = dict(nlu_output["slots"])

        # Switch active scheme if a flagship scheme was mentioned
        mentioned_scheme = extracted.pop("scheme_code", None)
        if mentioned_scheme and mentioned_scheme in self.schemes:
            if state["active_scheme"] != mentioned_scheme:
                state["active_scheme"] = mentioned_scheme
                state["last_asked_slot"] = None

        # Bind contextual bare replies (e.g., '20', 'हाँ') to last_asked_slot
        if state["active_scheme"] and state.get("last_asked_slot"):
            extracted = self._bind_contextual_reply(text, state["last_asked_slot"], extracted)

        # Merge newly extracted slots into session memory
        for k, v in extracted.items():
            state["filled_slots"][k] = v

        # Handle greeting when no slot was provided
        if intent == "fallback_greeting" and not extracted and not state["active_scheme"]:
            return state, {
                "action": "greeting",
                "language": state["language"],
                "scheme_code": None,
                "next_slot": None,
                "prompt": None,
            }

        # Information-only queries (benefits / documents) -> answer via RAG without losing form progress
        if intent in ("required_documents", "scheme_benefits") and not state.get("last_asked_slot"):
            return state, {
                "action": "answer_rag_info",
                "info_type": intent,
                "language": state["language"],
                "scheme_code": state["active_scheme"],
                "scheme_info": self.schemes.get(state["active_scheme"]),
                "next_slot": None,
            }

        # If we have an active flagship scheme, evaluate rules & collect missing slots
        if state["active_scheme"]:
            scheme = self.schemes[state["active_scheme"]]
            status, reason = self.evaluate_eligibility(state["active_scheme"], state["filled_slots"])
            state["eligibility_status"] = status
            state["eligibility_reason"] = reason

            if status == "INELIGIBLE":
                state["last_asked_slot"] = None
                return state, {
                    "action": "ineligible_guardrail",
                    "language": state["language"],
                    "scheme_code": state["active_scheme"],
                    "scheme_info": scheme,
                    "reason": reason,
                }

            missing_slots = [s for s in scheme["required_slots"] if s not in state["filled_slots"]]
            if not missing_slots:
                state["last_asked_slot"] = None
                return state, {
                    "action": "form_complete",
                    "language": state["language"],
                    "scheme_code": state["active_scheme"],
                    "scheme_info": scheme,
                }

            next_slot = missing_slots[0]
            state["last_asked_slot"] = next_slot
            return state, {
                "action": "ask_slot",
                "language": state["language"],
                "scheme_code": state["active_scheme"],
                "scheme_info": scheme,
                "next_slot": next_slot,
                "prompt": self.get_slot_prompt(next_slot, state["language"]),
                "filled_count": len(scheme["required_slots"]) - len(missing_slots),
                "total_slots": len(scheme["required_slots"]),
            }

        # No flagship scheme active yet -> general multilingual RAG search across all 4,693 schemes
        return state, {
            "action": "answer_rag_info",
            "info_type": intent,
            "language": state["language"],
            "scheme_code": None,
            "scheme_info": None,
            "next_slot": None,
        }


if __name__ == "__main__":
    engine = nlu_mod.NLUEngine()
    dm = DialogueManager()

    print("\n" + "=" * 70)
    print("TEST 1: Hindi Multi-Turn PM-KISAN + Bare '20' Bug Regression Check")
    print("=" * 70)
    state = dm.new_state()
    hindi_turns = [
        "मैं महाराष्ट्र से किसान हूँ मुझे पीएम-किसान के लिए आवेदन करना है",
        "20",
        "मेरी आय 1.8 लाख है",
        "हाँ",
    ]
    for turn in hindi_turns:
        nlu_out = engine.analyze(turn, prev_lang=state["language"])
        state, action = dm.step(state, nlu_out)
        print(f"\nUser   : {turn}")
        print(f"NLU    : lang={nlu_out['language']} | intent={nlu_out['intent']} ({nlu_out['intent_confidence']:.2f}) | raw={nlu_out['raw_entities']}")
        print(f"Action : {action['action']} | next_slot={action.get('next_slot')} | status={state['eligibility_status']}")
        if action.get("prompt"):
            print(f"Prompt : {action['prompt']}")
        print(f"Slots  : {state['filled_slots']}")

    print("\n" + "=" * 70)
    print("TEST 2: Real-Time Ineligibility Guardrail (8 Lakh Income on OBC Scholarship)")
    print("=" * 70)
    state2 = dm.new_state()
    msg2 = "I am a 22 year old OBC student from Maharashtra doing MCA with 8 lakh income, apply for OBC scholarship"
    nlu_out2 = engine.analyze(msg2, prev_lang=state2["language"])
    state2, action2 = dm.step(state2, nlu_out2)
    print(f"User   : {msg2}")
    print(f"Action : {action2['action']} | status={state2['eligibility_status']}")
    print(f"Reason : {action2.get('reason')}")