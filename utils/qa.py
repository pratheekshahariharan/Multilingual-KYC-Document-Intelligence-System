"""
qa.py - Question answering functionality.
"""

from typing import Dict, Any

def build_qa_context(ocr_text: str, fields: Dict[str, Any]) -> str:
    """
    Build context for question answering.
    
    Parameters
    ----------
    ocr_text : OCR text.
    fields : Extracted fields.
    
    Returns
    -------
    Context string.
    """
    context = ocr_text + "\n\nExtracted Fields:\n"
    for key, value in fields.items():
        context += f"{key}: {value}\n"
    return context

def answer_question(question: str, context: str) -> str:
    """
    Answer a question based on context.
    
    Parameters
    ----------
    question : Question string.
    context : Context string.
    
    Returns
    -------
    Answer string.
    """
    # Placeholder: simple keyword matching
    if 'name' in question.lower() and 'Name' in context:
        return "The name is extracted from the document."
    else:
        return "I don't have enough information to answer that."