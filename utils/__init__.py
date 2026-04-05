# utils/__init__.py  —  package re-exports

from .preprocess        import preprocess_image
from .ocr               import extract_text_from_file, extract_text_from_pil, get_ocr_data_with_confidence
from .extract_fields    import detect_document_type, extract_fields
from .validate          import validate_fields, summarise_validation
from .translate         import translate_text, translate_fields, SUPPORTED_LANGUAGES
from .qa                import answer_question, build_qa_context
from .highlight         import highlight_fields_on_image, create_confidence_heatmap
from .report_generator  import generate_pdf_report, generate_excel_report
from .analytics         import build_analytics_dashboard, get_session_stats
from .advanced_features import (
    validate_aadhaar_checksum,
    check_expiry_warning,
    detect_and_crop_face,
    detect_tampering,
    generate_summary,
    check_duplicate,
    reset_duplicate_cache,
)
from .speech            import transcribe_audio_file, record_from_microphone

__all__ = [
    "preprocess_image", "extract_text_from_file", "extract_text_from_pil",
    "get_ocr_data_with_confidence", "detect_document_type", "extract_fields",
    "validate_fields", "summarise_validation", "translate_text", "translate_fields",
    "SUPPORTED_LANGUAGES", "answer_question", "build_qa_context",
    "highlight_fields_on_image", "create_confidence_heatmap",
    "generate_pdf_report", "generate_excel_report",
    "build_analytics_dashboard", "get_session_stats",
    "validate_aadhaar_checksum", "check_expiry_warning", "detect_and_crop_face",
    "detect_tampering", "generate_summary", "check_duplicate", "reset_duplicate_cache",
    "transcribe_audio_file", "record_from_microphone",
]
