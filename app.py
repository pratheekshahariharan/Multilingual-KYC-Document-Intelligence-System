"""
app.py  -  Multilingual KYC Document Intelligence System  (v2.1 - Fixed)
=========================================================================
Fixes:
  - Image components no longer show "Error" (numpy array conversion fixed)
  - Chatbot uses correct {"role","content"} message format for Gradio 4+
  - PDF/Excel download buttons wired correctly
"""

import os, sys, traceback
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

import gradio as gr
from PIL import Image
import numpy as np
import pandas as pd

from utils.preprocess       import preprocess_image
from utils.ocr              import extract_text_from_file, get_ocr_data_with_confidence
from utils.extract_fields   import detect_document_type, extract_fields
from utils.validate         import validate_fields, summarise_validation
from utils.translate        import translate_text, translate_fields, SUPPORTED_LANGUAGES
from utils.qa               import answer_question, build_qa_context
from utils.highlight        import highlight_fields_on_image, create_confidence_heatmap
from utils.report_generator import generate_pdf_report, generate_excel_report
from utils.analytics        import build_analytics_dashboard, get_session_stats
from utils.advanced_features import (
    validate_aadhaar_checksum, check_expiry_warning, detect_and_crop_face,
    detect_tampering, generate_summary, check_duplicate, reset_duplicate_cache,
)
from utils.speech import transcribe_audio_file

_current = {
    "ocr_text":   "",
    "doc_type":   "unknown",
    "fields":     {},
    "validation": {},
    "pil_image":  None,
    "ocr_data":   {},
    "summary":    "",
}
_session_history = []

OUTPUTS_DIR = Path(__file__).parent / "outputs"
OUTPUTS_DIR.mkdir(exist_ok=True)


def _pil_to_numpy(img):
    if img is None:
        return None
    try:
        return np.array(img.convert("RGB"), dtype=np.uint8)
    except Exception:
        return None


def process_document(file_obj, target_language: str, progress=gr.Progress()):
    if file_obj is None:
        return _empty_outputs("Please upload a document first.")
    try:
        file_path = file_obj if isinstance(file_obj, str) else file_obj.name
        filename  = os.path.basename(file_path)

        progress(0.05, desc="Loading document...")
        ocr_text, page_images = extract_text_from_file(file_path)
        raw_pil = page_images[0] if page_images else Image.new("RGB", (400, 300), (200, 200, 200))

        progress(0.20, desc="Preprocessing image...")
        processed_pil = preprocess_image(raw_pil)
        ocr_data      = get_ocr_data_with_confidence(processed_pil)

        progress(0.35, desc="Detecting document type...")
        doc_type = detect_document_type(ocr_text)

        progress(0.50, desc="Extracting fields...")
        fields = extract_fields(ocr_text, doc_type)

        progress(0.65, desc="Validating fields...")
        validation      = validate_fields(fields, doc_type)
        validation_text = summarise_validation(validation)

        progress(0.72, desc="Running advanced checks...")
        checksum_msg = ""
        if doc_type == "aadhaar" and fields.get("Aadhaar Number"):
            _, checksum_msg = validate_aadhaar_checksum(fields["Aadhaar Number"])
        expiry_warning = check_expiry_warning(fields) or ""
        tamper         = detect_tampering(raw_pil, filename)
        tamper_msg     = tamper["message"]
        _, dup_msg     = check_duplicate(raw_pil)
        summary        = generate_summary(doc_type, fields, validation)

        progress(0.80, desc="Highlighting fields...")
        highlighted_pil = highlight_fields_on_image(raw_pil, fields, ocr_data or None)
        heatmap_pil     = create_confidence_heatmap(processed_pil, ocr_data) if ocr_data else processed_pil

        progress(0.87, desc="Detecting face...")
        face_pil = detect_and_crop_face(raw_pil)

        progress(0.92, desc="Translating...")
        if target_language and target_language != "English":
            translated_text   = translate_text(ocr_text[:3000], target_language)
            translated_fields = translate_fields(fields, target_language)
        else:
            translated_text   = "(Select a non-English language to see translation)"
            translated_fields = {}

        progress(0.97, desc="Building results...")
        rows = [
            {"Field": f, "Value": v or "—", "Status": validation.get(f, "—")}
            for f, v in fields.items()
        ]
        fields_df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["Field", "Value", "Status"])

        advanced_parts = [summary, ""]
        if checksum_msg:   advanced_parts.append(checksum_msg)
        if expiry_warning: advanced_parts.append(expiry_warning)
        advanced_parts += [tamper_msg, dup_msg]
        advanced_text = "\n".join(advanced_parts)

        _current.update({
            "ocr_text":   ocr_text,
            "doc_type":   doc_type,
            "fields":     fields,
            "validation": validation,
            "pil_image":  raw_pil,
            "ocr_data":   ocr_data,
            "summary":    summary,
        })
        _session_history.append({
            "doc_type":   doc_type,
            "fields":     fields,
            "validation": validation,
            "summary":    summary,
            "timestamp":  datetime.now().strftime("%H:%M:%S"),
            "filename":   filename,
        })

        doc_label  = _doc_label(doc_type)
        conf_score = _avg_confidence(ocr_data)
        translated_fields_str = "\n".join(
            f"{k}: {v}" for k, v in translated_fields.items() if v
        ) if translated_fields else ""

        progress(1.0, desc="Done!")
        return (
            _pil_to_numpy(highlighted_pil),
            _pil_to_numpy(heatmap_pil),
            _pil_to_numpy(face_pil),
            ocr_text,
            fields_df,
            validation_text,
            translated_text,
            translated_fields_str,
            advanced_text,
            doc_label,
            f"{conf_score:.0f}%",
            summary,
        )
    except Exception as exc:
        tb = traceback.format_exc()
        print(tb)
        return _empty_outputs(f"Error: {exc}\n\n{tb}")


def chat_ask(user_message: str, history: list):
    if not user_message or not user_message.strip():
        return "", history
    if not _current["ocr_text"]:
        bot = "Please upload and process a document first."
    else:
        context = build_qa_context(_current["ocr_text"], _current["fields"])
        answer, confidence = answer_question(user_message, context)
        conf_str = f"  (confidence: {confidence:.0%})" if confidence > 0 else ""
        bot = f"{answer}{conf_str}"
    history = history or []
    history.append({"role": "user",      "content": user_message})
    history.append({"role": "assistant", "content": bot})
    return "", history


def handle_voice_input(audio_file):
    if audio_file is None:
        return "No audio file received."
    path = audio_file if isinstance(audio_file, str) else audio_file.name
    text, status = transcribe_audio_file(path)
    return text if text else status


def generate_pdf_report_file(target_language: str):
    if not _current["fields"]:
        return None
    path = str(OUTPUTS_DIR / f"KYC_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
    translated = (
        translate_fields(_current["fields"], target_language)
        if target_language != "English" else {}
    )
    return generate_pdf_report(
        doc_type=_current["doc_type"], fields=_current["fields"],
        validation=_current["validation"], ocr_text=_current["ocr_text"],
        output_path=path, summary_text=_current["summary"],
        translated_fields=translated or None,
    )


def generate_excel_report_file():
    if not _session_history:
        return None
    path = str(OUTPUTS_DIR / f"KYC_Session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    return generate_excel_report(_session_history, path)


def refresh_analytics():
    return build_analytics_dashboard(_session_history)


def get_session_table():
    if not _session_history:
        return pd.DataFrame(columns=["#", "File", "Type", "Fields", "Valid", "Time"])
    rows = []
    for i, e in enumerate(_session_history, 1):
        valid = sum(1 for s in e.get("validation", {}).values() if s == "Valid")
        rows.append({"#": i, "File": e.get("filename","—"), "Type": e.get("doc_type","—"),
                     "Fields": len(e.get("fields",{})), "Valid": valid, "Time": e.get("timestamp","—")})
    return pd.DataFrame(rows)


def clear_session():
    global _session_history
    _session_history = []
    reset_duplicate_cache()
    return (
        pd.DataFrame(columns=["#", "File", "Type", "Fields", "Valid", "Time"]),
        "<div style='text-align:center;padding:2rem;color:#8b949e'>Process documents to see analytics.</div>",
    )


def _doc_label(doc_type):
    return {"aadhaar":"Aadhaar Card","pan":"PAN Card","passport":"Passport",
            "bank_statement":"Bank Statement","unknown":"Unknown Document"}.get(doc_type,"Unknown")


def _avg_confidence(ocr_data):
    if not ocr_data or "conf" not in ocr_data:
        return 0.0
    confs = [c for c in ocr_data["conf"] if isinstance(c,(int,float)) and c >= 0]
    return sum(confs)/len(confs) if confs else 0.0


def _empty_outputs(msg=""):
    return (None, None, None, msg,
            pd.DataFrame(columns=["Field","Value","Status"]),
            "", "", "", "", "—", "—", "")


def _metric_html(total, valid_rate, last_type, last_time):
    card = lambda val, lbl, color="#58a6ff": (
        f'<div style="background:#1c2330;border:1px solid #30363d;border-radius:8px;'
        f'padding:12px;text-align:center">'
        f'<div style="font-size:1.5rem;font-weight:700;color:{color};line-height:1">{val}</div>'
        f'<div style="font-size:0.68rem;color:#8b949e;margin-top:3px;font-family:monospace">{lbl}</div>'
        f'</div>'
    )
    return (
        '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:12px">'
        + card(total, "Documents Processed")
        + card(f"{valid_rate}%", "Avg Validation Rate", "#3fb950")
        + card(last_type, "Last Document Type")
        + card(last_time, "Last Processed At")
        + "</div>"
    )


def update_metrics():
    if not _session_history:
        return _metric_html(0, 0, "—", "—")
    total = len(_session_history)
    rates = []
    for e in _session_history:
        v = e.get("validation", {})
        if v:
            rates.append(sum(1 for s in v.values() if s=="Valid") / len(v) * 100)
    avg_rate  = round(sum(rates)/len(rates), 1) if rates else 0
    last_type = _session_history[-1].get("doc_type","—")
    last_time = _session_history[-1].get("timestamp","—")
    return _metric_html(total, avg_rate, last_type, last_time)


CSS = """
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=Sora:wght@300;400;500;700&display=swap');
body, .gradio-container { background:#0d1117 !important; color:#e6edf3 !important; font-family:'Sora',sans-serif !important; }
.kyc-header { padding:1.8rem 2rem 1.2rem; border-bottom:1px solid #30363d; display:flex; align-items:center; gap:1.2rem; margin-bottom:1rem; }
.kyc-header h1 { font-size:1.4rem; font-weight:700; margin:0; color:#e6edf3; }
.kyc-header p  { font-size:0.78rem; color:#8b949e; margin:0.2rem 0 0; }
.sec-lbl { font-family:'IBM Plex Mono',monospace; font-size:0.68rem; font-weight:600; text-transform:uppercase; letter-spacing:0.1em; color:#58a6ff; margin-bottom:5px; }
.gradio-container input, .gradio-container textarea, .gradio-container select { background:#1c2330 !important; border:1px solid #30363d !important; color:#e6edf3 !important; border-radius:6px !important; }
.tab-nav button { background:transparent !important; border-bottom:2px solid transparent !important; color:#8b949e !important; font-family:'IBM Plex Mono',monospace !important; font-size:0.72rem !important; }
.tab-nav button.selected, .tab-nav button[aria-selected="true"] { border-bottom-color:#58a6ff !important; color:#58a6ff !important; }
.mono-out { font-family:'IBM Plex Mono',monospace !important; font-size:0.78rem !important; white-space:pre-wrap !important; }
table { background:#1c2330 !important; font-family:'IBM Plex Mono',monospace !important; font-size:0.8rem !important; }
th { background:#161b22 !important; color:#58a6ff !important; border-bottom:1px solid #30363d !important; }
td { border-bottom:1px solid #30363d !important; color:#e6edf3 !important; }
.kyc-footer { text-align:center; padding:1rem; color:#8b949e; font-size:0.68rem; font-family:'IBM Plex Mono',monospace; border-top:1px solid #30363d; margin-top:0.5rem; }
"""


def build_app():
    with gr.Blocks(css=CSS, title="KYC Intelligence System") as demo:

        gr.HTML("""
        <div class="kyc-header">
          <span style="font-size:2rem">&#128269;</span>
          <div>
            <h1>Multilingual KYC Document Intelligence System</h1>
            <p>OCR &middot; Extract &middot; Validate &middot; Translate &middot; Q&amp;A &middot; Analyse &middot; Report</p>
          </div>
        </div>
        """)

        metric_html = gr.HTML(_metric_html(0, 0, "—", "—"))

        with gr.Row(equal_height=False):

            with gr.Column(scale=1, min_width=270):
                gr.HTML('<div class="sec-lbl">Upload Document</div>')
                file_input = gr.File(
                    label="JPG / PNG / PDF",
                    file_types=[".jpg",".jpeg",".png",".pdf"],
                    type="filepath",
                )
                gr.HTML('<div class="sec-lbl" style="margin-top:10px">Output Language</div>')
                lang_dd = gr.Dropdown(
                    choices=SUPPORTED_LANGUAGES, value="English",
                    label="Translate output to", interactive=True,
                )
                process_btn = gr.Button("Process Document", variant="primary", size="lg")

                gr.HTML('<div style="margin-top:10px"><div class="sec-lbl">Detected Type</div></div>')
                doc_type_box = gr.Textbox(interactive=False, value="—", label="")

                gr.HTML('<div style="margin-top:6px"><div class="sec-lbl">OCR Confidence</div></div>')
                confidence_box = gr.Textbox(interactive=False, value="—", label="")

                gr.HTML('<div style="margin-top:6px"><div class="sec-lbl">AI Summary</div></div>')
                summary_box = gr.Textbox(interactive=False, lines=3, label="")

                gr.HTML('<div style="margin-top:10px"><div class="sec-lbl">Download Reports</div></div>')
                with gr.Row():
                    pdf_btn   = gr.Button("PDF Report",   variant="secondary", size="sm")
                    excel_btn = gr.Button("Excel Export", variant="secondary", size="sm")
                pdf_file   = gr.File(label="PDF Report")
                excel_file = gr.File(label="Excel Report")

                gr.HTML('<div style="margin-top:10px"><div class="sec-lbl">Voice Input</div></div>')
                audio_input = gr.Audio(type="filepath", label="Upload audio question")
                voice_btn   = gr.Button("Transcribe Audio", variant="secondary", size="sm")

            with gr.Column(scale=2):
                with gr.Tabs():

                    with gr.Tab("Images"):
                        with gr.Row():
                            with gr.Column():
                                gr.HTML('<div class="sec-lbl">Highlighted Fields</div>')
                                highlighted_img = gr.Image(label="", height=300, type="numpy", interactive=False)
                            with gr.Column():
                                gr.HTML('<div class="sec-lbl">Confidence Heatmap</div>')
                                heatmap_img = gr.Image(label="", height=300, type="numpy", interactive=False)
                        gr.HTML('<div class="sec-lbl" style="margin-top:8px">Detected Face</div>')
                        face_img = gr.Image(label="", height=180, type="numpy", interactive=False)

                    with gr.Tab("OCR Output"):
                        ocr_output = gr.Textbox(label="Raw extracted text", lines=18,
                                                interactive=False, elem_classes=["mono-out"])

                    with gr.Tab("Extracted Fields"):
                        fields_df_out = gr.Dataframe(headers=["Field","Value","Status"],
                                                     interactive=False, wrap=True)

                    with gr.Tab("Validation"):
                        validation_out = gr.Textbox(label="Validation report", lines=15,
                                                    interactive=False, elem_classes=["mono-out"])

                    with gr.Tab("Translation"):
                        translation_doc = gr.Textbox(label="Translated document text",
                                                     lines=9, interactive=False)
                        translation_fields_out = gr.Textbox(label="Translated fields",
                                                            lines=7, interactive=False)

                    with gr.Tab("Advanced"):
                        advanced_out = gr.Textbox(
                            label="Checksum / Expiry / Tamper / Duplicate",
                            lines=12, interactive=False, elem_classes=["mono-out"])

                    with gr.Tab("Chat Q&A"):
                        chatbot = gr.Chatbot(height=360,
                                             label="Ask anything about the document")
                        with gr.Row():
                            chat_input = gr.Textbox(placeholder="e.g. What is the Aadhaar number?",
                                                    label="", scale=5)
                            chat_send  = gr.Button("Send", variant="primary", scale=1)

                    with gr.Tab("Analytics"):
                        analytics_html = gr.HTML("<div style='text-align:center;padding:2rem;color:#8b949e'>Process documents to see analytics.</div>")
                        refresh_btn = gr.Button("Refresh Charts", variant="secondary", size="sm")

                    with gr.Tab("Session History"):
                        history_df = gr.Dataframe(
                            headers=["#","File","Type","Fields","Valid","Time"],
                            interactive=False)
                        with gr.Row():
                            refresh_hist_btn = gr.Button("Refresh", variant="secondary", size="sm")
                            clear_btn        = gr.Button("Clear Session", variant="secondary", size="sm")

        gr.HTML("""
        <div class="kyc-footer">
          KYC Intelligence System &nbsp;|&nbsp; OCR: Tesseract/EasyOCR &nbsp;|&nbsp;
          QA: deepset/roberta-base-squad2 &nbsp;|&nbsp; Translation: deep-translator &nbsp;|&nbsp; Charts: Plotly
        </div>
        """)

        all_outputs = [
            highlighted_img, heatmap_img, face_img,
            ocr_output, fields_df_out, validation_out,
            translation_doc, translation_fields_out,
            advanced_out, doc_type_box, confidence_box, summary_box,
        ]

        process_btn.click(
            fn=process_document,
            inputs=[file_input, lang_dd],
            outputs=all_outputs,
        ).then(fn=update_metrics, outputs=[metric_html])

        chat_send.click(fn=chat_ask, inputs=[chat_input, chatbot], outputs=[chat_input, chatbot])
        chat_input.submit(fn=chat_ask, inputs=[chat_input, chatbot], outputs=[chat_input, chatbot])
        voice_btn.click(fn=handle_voice_input, inputs=[audio_input], outputs=[chat_input])
        pdf_btn.click(fn=generate_pdf_report_file, inputs=[lang_dd], outputs=[pdf_file])
        excel_btn.click(fn=generate_excel_report_file, outputs=[excel_file])
        refresh_btn.click(fn=refresh_analytics, outputs=[analytics_html])
        refresh_hist_btn.click(fn=get_session_table, outputs=[history_df])
        clear_btn.click(fn=clear_session, outputs=[history_df, analytics_html])

    return demo


if __name__ == "__main__":
    print("=" * 60)
    print("  KYC Document Intelligence System  (v2.1 - Fixed)")
    print("=" * 60)
    build_app().launch(server_name="0.0.0.0", server_port=7860,
                       share=False, show_error=True, inbrowser=True)