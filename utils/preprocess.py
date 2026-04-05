"""
preprocess.py - Image preprocessing for OCR.
"""

from PIL import Image
import numpy as np

def preprocess_image(pil_image: Image.Image) -> Image.Image:
    """
    Preprocess the image for better OCR results.
    
    Parameters
    ----------
    pil_image : PIL Image to preprocess.
    
    Returns
    -------
    Processed PIL Image.
    """
    # Convert to grayscale
    if pil_image.mode != 'L':
        pil_image = pil_image.convert('L')
    
    # Enhance contrast or other preprocessing if needed
    # For now, just return the grayscale image
    return pil_image