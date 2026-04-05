"""
ocr.py - OCR functionality using pytesseract.
"""

import pytesseract
from PIL import Image
from typing import Tuple, List, Dict, Any

def extract_text_from_file(file_path: str) -> Tuple[str, List[Image.Image]]:
    """
    Extract text from a document file.
    
    Parameters
    ----------
    file_path : Path to the file.
    
    Returns
    -------
    (extracted_text, page_images)
    """
    # For simplicity, assume single page
    try:
        image = Image.open(file_path)
        text = pytesseract.image_to_string(image)
        return text, [image]
    except Exception as e:
        return "", []

def extract_text_from_pil(pil_image: Image.Image) -> str:
    """
    Extract text from a PIL image.
    
    Parameters
    ----------
    pil_image : PIL Image.
    
    Returns
    -------
    Extracted text.
    """
    return pytesseract.image_to_string(pil_image)

def get_ocr_data_with_confidence(pil_image: Image.Image) -> Dict[str, Any]:
    """
    Get OCR data with confidence scores.
    
    Parameters
    ----------
    pil_image : PIL Image.
    
    Returns
    -------
    OCR data dict.
    """
    return pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)