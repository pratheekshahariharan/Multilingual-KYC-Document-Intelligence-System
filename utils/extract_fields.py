"""
extract_fields.py - Extract fields from OCR text based on document type.
"""

import re
from typing import Dict, Optional

def detect_document_type(ocr_text: str) -> str:
    """
    Detect the type of document from OCR text.
    
    Parameters
    ----------
    ocr_text : OCR extracted text.
    
    Returns
    -------
    Document type string.
    """
    text_lower = ocr_text.lower()
    if 'aadhaar' in text_lower or 'aadhar' in text_lower:
        return 'aadhaar'
    elif 'pan' in text_lower:
        return 'pan'
    elif 'passport' in text_lower:
        return 'passport'
    elif 'bank' in text_lower or 'statement' in text_lower:
        return 'bank_statement'
    else:
        return 'unknown'

def extract_fields(ocr_text: str, doc_type: str) -> Dict[str, Optional[str]]:
    """
    Extract fields from OCR text based on document type.
    
    Parameters
    ----------
    ocr_text : OCR text.
    doc_type : Document type.
    
    Returns
    -------
    Dict of extracted fields.
    """
    fields = {}
    
    if doc_type == 'aadhaar':
        # Extract Aadhaar number
        aadhaar_match = re.search(r'\b\d{4}\s?\d{4}\s?\d{4}\b', ocr_text)
        if aadhaar_match:
            fields['Aadhaar Number'] = aadhaar_match.group().replace(' ', '')
        
        # Extract Name
        name_match = re.search(r'Name\s*:\s*([^\n]+)', ocr_text, re.IGNORECASE)
        if name_match:
            fields['Name'] = name_match.group(1).strip()
        
        # Similarly for other fields
        # This is a basic implementation
    
    # Add more document types as needed
    
    return fields