import importlib.util
import sys
import time
from pathlib import Path

import gradio as gr

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
import config


def load_module(mod_name: str, rel_path: str):
    full_path = BASE_DIR / rel_path
    spec = importlib.util.spec_from_file_location(mod_name, full_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


print("=" * 64)
print("Starting GovAssist Production v2 (IndicBERT-v2 + ChromaDB RAG)")
print("=" * 64)

retriever_mod = load_module("retriever_mod", "phase3_rag/07_retriever.py")
nlu_mod = load_module("nlu_mod", "phase4_core/08_nlu_engine.py")
dm_mod = load_module("dm_mod", "phase4_core/09_dialogue_manager.py")
resp_mod = load_module("resp_mod", "phase4_core/10_response_generator.py")

NLU_ENGINE = nlu_mod.NLUEngine(device="cpu")
RETRIEVER = retriever_mod.SchemeRetriever()
DIALOGUE_MGR = dm_mod.DialogueManager()
RESPONSE_GEN = resp_mod.ResponseGenerator()

print("All production components initialized and ready.\n")

LANG_CHOICES = [
    ("Auto-Detect (Sticky Session)", "auto"),
    ("English (en)", "en"),
    ("Hindi (hi)", "hi"),
    ("Marathi (mr)", "mr"),
    ("Kannada (kn)", "kn"),
    ("Tamil (ta)", "ta"),
]


def init_session():
    state = DIALOGUE_MGR.new_state(language="en")
    state["last_rag_hits"] = []
    return state


def handle_chat(user_message: str, history: list, state: dict, lang_choice: str):
    if not user_message or not user_message.strip():
        return "", history, state, DIALOGUE_MGR.build_form_preview(state), {}

    if not state:
        state = init_session()

    forced_lang = None if lang_choice == "auto" else lang_choice
    prev_lang = state.get("language", "en")

    # 1. Fine-tuned IndicBERT-v2 NLU (Intent + NER + Sticky Language)
    nlu_out = NLU_ENGINE.analyze(user_message, prev_lang=prev_lang, forced_lang=forced_lang)

    # 2. Stateful Dialogue Management & Rule Validation
    prev_scheme = state.get("active_scheme")
    prev_rag_hits = state.get("last_rag_hits", [])
    state, action = DIALOGUE_MGR.step(state, nlu_out)

    # 3. Grounded ChromaDB RAG Retrieval
    rag_t0 = time.time()
    rag_hits = prev_rag_hits
    should_query_rag = (
        action["action"] == "answer_rag_info"
        or (state.get("active_scheme") and state.get("active_scheme") != prev_scheme)
        or (not prev_rag_hits and action["action"] != "greeting")
    )

    if should_query_rag:
        state_filter = state["filled_slots"].get("state")
        section_filter = None
        if nlu_out["intent"] == "required_documents":
            section_filter = "eligibility_documents"
        elif nlu_out["intent"] == "scheme_benefits":
            section_filter = "overview_benefits"

        scheme_info = action.get("scheme_info")
        rag_query = f"{scheme_info['title']} {user_message}" if scheme_info else user_message
        rag_hits = RETRIEVER.retrieve_schemes(
            rag_query,
            state_filter=state_filter,
            section_filter=section_filter,
            top_k=3,
        )
        state["last_rag_hits"] = rag_hits
    else:
        state["last_rag_hits"] = prev_rag_hits

    rag_ms = round((time.time() - rag_t0) * 1000, 1) if should_query_rag else 0.0

    # 4. Multilingual Grounded Response Generation
    bot_reply = RESPONSE_GEN.generate_response(state, action, rag_hits)

    # 5. Update Gradio 6 Dictionary Chat History & Live Panels
    history = list(history or [])
    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": bot_reply})

    form_preview = DIALOGUE_MGR.build_form_preview(state)

    debug_trace = {
        "session_language_sticky": state["language"],
        "predicted_intent": nlu_out["intent"],
        "intent_confidence": nlu_out["intent_confidence"],
        "all_intent_probabilities": nlu_out["intent_probs"],
        "ner_bio_tags": [f"{w}/{t}" for w, t in nlu_out["word_tags"] if t != "O"],
        "raw_ner_entities": nlu_out["raw_entities"],
        "normalized_slots_this_turn": nlu_out["slots"],
        "dialogue_action": action["action"],
        "last_asked_slot": state.get("last_asked_slot"),
        "latency_ms": {
            "indicbert_nlu_ms": nlu_out["latency_ms"],
            "chromadb_rag_ms": rag_ms,
            "total_ms": round(nlu_out["latency_ms"] + rag_ms, 1),
        },
        "rag_sources_top3": [
            {
                "name": h["name"],
                "state": h["state"],
                "section": h["section"],
                "score": h["score"],
                "url": h["official_url"],
            }
            for h in rag_hits[:3]
        ],
    }

    return "", history, state, form_preview, debug_trace


def reset_session():
    fresh = init_session()
    return "", [], fresh, DIALOGUE_MGR.build_form_preview(fresh), {}, None, None


def do_export_pdf(state: dict):
    preview = DIALOGUE_MGR.build_form_preview(state or init_session())
    return RESPONSE_GEN.export_pdf(preview)


def do_export_json(state: dict):
    preview = DIALOGUE_MGR.build_form_preview(state or init_session())
    return RESPONSE_GEN.export_json(preview)


CUSTOM_CSS = """
.gov-header {
    background: linear-gradient(135deg, #1B365D 0%, #0F766E 100%);
    color: white;
    padding: 10px 16px;
    border-radius: 8px;
    margin-bottom: 8px;
}
.gov-header h1 { color: white !important; margin: 0 0 2px 0; font-size: 1.3rem; }
.gov-header p { color: #E2E8F0 !important; margin: 0; font-size: 0.85rem; }

/* Compact chat layout for dense multi-turn screenshots */
#compact-chat .message-wrap,
#compact-chat .bubble-wrap {
    gap: 4px !important;
    padding-left: 8px !important;
    padding-right: 8px !important;
    padding-bottom: 6px !important;
}

#compact-chat .message-row { margin: 0 !important; padding: 0 !important; gap: 2px !important; }
#compact-chat .message {
    padding: 5px 10px !important;
    font-size: 0.88rem !important;
    line-height: 1.28 !important;
    border-radius: 8px !important;
}
#compact-chat .message p { margin: 0 0 2px 0 !important; line-height: 1.28 !important; }
#compact-chat .message p:last-child { margin-bottom: 0 !important; }
#compact-chat .message-row .icon-button-wrapper,
#compact-chat [class*="message-buttons"] { display: none !important; }
"""

with gr.Blocks(title="GovAssist — Multilingual E-Governance Agent") as demo:
    session_state = gr.State(init_session())

    gr.HTML(
        """
        <div class="gov-header">
            <h1>GovAssist — Context-Aware Multilingual E-Governance Agent</h1>
            <p>Powered by Fine-Tuned IndicBERT-v2 (Intent + BIO NER) &bull; Multilingual-E5-Small + ChromaDB RAG (4,693 Official Schemes)</p>
        </div>
        """
    )

    with gr.Row():
        # LEFT COLUMN: Conversation & Quick Multilingual Demos
        with gr.Column(scale=6):
            with gr.Row():
                lang_dropdown = gr.Dropdown(
                    choices=LANG_CHOICES,
                    value="auto",
                    label="Conversation Language",
                    scale=3,
                )
                reset_btn = gr.Button("New Session / Reset", variant="secondary", scale=1)

            chatbot = gr.Chatbot(
                label="Citizen Assistant (English / Hindi / Marathi / Kannada / Tamil)",
                height=560,
                elem_id="compact-chat",
            )

            with gr.Row():
                msg_box = gr.Textbox(
                    placeholder="Type in English, हिंदी, मराठी, ಕನ್ನಡ, or தமிழ் (e.g., 'I am a farmer from Maharashtra...')",
                    show_label=False,
                    scale=5,
                )
                send_btn = gr.Button("Send", variant="primary", scale=1)

            gr.Markdown("**Quick Demo Prompts (Click to auto-fill & test):**")
            with gr.Row():
                ex1 = gr.Button("HI: PM-KISAN Farmer", size="sm")
                ex2 = gr.Button("MR: OBC Scholarship", size="sm")
                ex3 = gr.Button("KN: Gruha Lakshmi", size="sm")
                ex4 = gr.Button("EN: 8 Lakh Guardrail", size="sm")
                ex5 = gr.Button("TA: PMAY Housing RAG", size="sm")

        # RIGHT COLUMN: Live Application Form + Exports + Behind the Scenes
        with gr.Column(scale=5):
            gr.Markdown("### Live Pre-Filled Application Form")
            form_json = gr.JSON(
                value=DIALOGUE_MGR.build_form_preview(init_session()),
                label="Real-Time Slot & Eligibility State",
            )

            with gr.Row():
                pdf_btn = gr.Button("Export Pre-Filled PDF", variant="primary")
                json_btn = gr.Button("Export JSON Payload", variant="secondary")

            with gr.Row():
                pdf_file = gr.File(label="PDF Download")
                json_file = gr.File(label="JSON Download")

            with gr.Accordion("Behind the Scenes (Live IndicBERT-v2 NLU + ChromaDB RAG)", open=False):
                debug_json = gr.JSON(value={}, label="Per-Turn Model Trace & Latency")

    # Wire main chat events
    chat_inputs = [msg_box, chatbot, session_state, lang_dropdown]
    chat_outputs = [msg_box, chatbot, session_state, form_json, debug_json]

    msg_box.submit(handle_chat, inputs=chat_inputs, outputs=chat_outputs)
    send_btn.click(handle_chat, inputs=chat_inputs, outputs=chat_outputs)

    reset_btn.click(
        reset_session,
        inputs=[],
        outputs=[msg_box, chatbot, session_state, form_json, debug_json, pdf_file, json_file],
    )

    pdf_btn.click(do_export_pdf, inputs=[session_state], outputs=[pdf_file])
    json_btn.click(do_export_json, inputs=[session_state], outputs=[json_file])

    # Wire quick demo buttons
    ex1.click(lambda: "मैं महाराष्ट्र से किसान हूँ मुझे पीएम-किसान के लिए आवेदन करना है", outputs=[msg_box])
    ex2.click(lambda: "मी महाराष्ट्रातून ओबीसी विद्यार्थी आहे मला ओबीसी शिष्यवृत्तीसाठी अर्ज करायचा आहे", outputs=[msg_box])
    ex3.click(lambda: "ನಾನು ಕರ್ನಾಟಕದ ಮಹಿಳೆ ನನಗೆ ಗೃಹ ಲಕ್ಷ್ಮಿ ಯೋಜನೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು", outputs=[msg_box])
    ex4.click(lambda: "I am a 22 year old OBC student from Maharashtra doing MCA with 8 lakh income, apply for OBC scholarship", outputs=[msg_box])
    ex5.click(lambda: "வீடு கட்ட அரசு மானியம் பிரதமர் ஆவாஸ் யோஜனா தகுதி மற்றும் ஆவணங்கள் என்ன", outputs=[msg_box])


if __name__ == "__main__":
    demo.launch(
        server_name="127.0.0.1",
        server_port=7860,
        theme=gr.themes.Soft(),
        css=CUSTOM_CSS,
    )