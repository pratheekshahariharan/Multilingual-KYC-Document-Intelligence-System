"""
highlight.py - Draw coloured bounding boxes on document images.

Uses pytesseract word-level data to locate and highlight extracted fields.
Falls back to a simple colour-coded legend overlay if bounding boxes
cannot be matched to specific fields.
"""

import re
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import Dict, Optional

# Colour palette per field category (BGR for OpenCV, RGB for PIL)
FIELD_COLORS = {
    "Name":                 {"bgr": (255, 140,   0), "rgb": (255, 140,   0), "label": "Name"},
    "Father's Name":        {"bgr": (255, 100,  50), "rgb": (255, 100,  50), "label": "Father's Name"},
    "Date of Birth":        {"bgr": ( 50, 200,  50), "rgb": ( 50, 200,  50), "label": "DOB"},
    "Aadhaar Number":       {"bgr": (200,  50, 200), "rgb": (200,  50, 200), "label": "Aadhaar"},
    "PAN Number":           {"bgr": (200,  50, 200), "rgb": (200,  50, 200), "label": "PAN"},
    "Passport Number":      {"bgr": (200,  50, 200), "rgb": (200,  50, 200), "label": "Passport No"},
    "Account Number":       {"bgr": (200,  50, 200), "rgb": (200,  50, 200), "label": "Account No"},
    "Address":              {"bgr": ( 50, 150, 255), "rgb": ( 50, 150, 255), "label": "Address"},
    "Gender":               {"bgr": (255, 200,   0), "rgb": (255, 200,   0), "label": "Gender"},
    "Nationality":          {"bgr": (  0, 200, 200), "rgb": (  0, 200, 200), "label": "Nationality"},
    "Bank Name":            {"bgr": (100, 200, 100), "rgb": (100, 200, 100), "label": "Bank"},
    "Balance":              {"bgr": (  0, 180, 100), "rgb": (  0, 180, 100), "label": "Balance"},
    "IFSC Code":            {"bgr": (180, 100,   0), "rgb": (180, 100,   0), "label": "IFSC"},
    "Account Holder Name":  {"bgr": (255, 140,   0), "rgb": (255, 140,   0), "label": "Name"},
    "Expiry Date":          {"bgr": (220,  80,  80), "rgb": (220,  80,  80), "label": "Expiry"},
    "Place of Issue":       {"bgr": (100, 100, 220), "rgb": (100, 100, 220), "label": "Place"},
}


def highlight_fields_on_image(
    pil_image: Image.Image,
    fields: Dict[str, Optional[str]],
    ocr_data: Optional[dict] = None,
) -> Image.Image:
    """
    Draw coloured bounding boxes around extracted field values on the image.

    Parameters
    ----------
    pil_image : Original (or preprocessed) PIL image.
    fields    : Extracted fields dict {field_name: value}.
    ocr_data  : pytesseract image_to_data dict (optional).
                If provided, boxes are drawn precisely around matched words.
                If None, a legend overlay is drawn instead.

    Returns
    -------
    PIL image with highlights drawn.
    """
    img = pil_image.convert("RGB").copy()

    if ocr_data:
        img = _highlight_with_ocr_data(img, fields, ocr_data)
    else:
        img = _highlight_with_legend(img, fields)

    return img


def _highlight_with_ocr_data(
    pil_image: Image.Image,
    fields: Dict[str, Optional[str]],
    ocr_data: dict,
) -> Image.Image:
    """Match field values to OCR word positions and draw boxes."""
    cv_img = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
    n = len(ocr_data["text"])

    for field_name, field_value in fields.items():
        if not field_value:
            continue
        color_info = FIELD_COLORS.get(field_name, {"bgr": (200, 200, 200)})
        color = color_info["bgr"]

        # Tokenise the field value and find its words in OCR data
        value_words = [w.lower() for w in str(field_value).split() if len(w) > 1]
        matched_boxes = []

        for i in range(n):
            word = str(ocr_data["text"][i]).lower().strip()
            if not word:
                continue
            for vw in value_words:
                if vw in word or word in vw:
                    x = ocr_data["left"][i]
                    y = ocr_data["top"][i]
                    w = ocr_data["width"][i]
                    h = ocr_data["height"][i]
                    matched_boxes.append((x, y, w, h))

        for (x, y, w, h) in matched_boxes:
            cv2.rectangle(cv_img, (x - 2, y - 2), (x + w + 2, y + h + 2), color, 2)

        # Draw field label above the first matched box
        if matched_boxes:
            x0, y0, _, _ = matched_boxes[0]
            label = color_info.get("label", field_name)
            cv2.putText(
                cv_img, label,
                (x0, max(y0 - 5, 12)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA,
            )

    return Image.fromarray(cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB))


def _highlight_with_legend(
    pil_image: Image.Image,
    fields: Dict[str, Optional[str]],
) -> Image.Image:
    """
    When OCR bounding box data is unavailable, draw a colour-coded legend
    panel on the right side of the image.
    """
    w, h = pil_image.size
    legend_width = 220
    padding = 10
    row_height = 28

    present_fields = {k: v for k, v in fields.items() if v}
    legend_height = len(present_fields) * row_height + padding * 2 + 30

    # Create canvas: original image + legend strip
    canvas = Image.new("RGB", (w + legend_width, max(h, legend_height)), (30, 30, 30))
    canvas.paste(pil_image, (0, 0))

    draw = ImageDraw.Draw(canvas)

    # Legend header
    draw.rectangle([(w, 0), (w + legend_width, legend_height)], fill=(20, 20, 20))
    draw.text((w + padding, padding), "Extracted Fields", fill=(220, 220, 220))
    draw.line([(w + padding, padding + 20), (w + legend_width - padding, padding + 20)], fill=(80, 80, 80))

    y = padding + 30
    for field_name, value in present_fields.items():
        color_info = FIELD_COLORS.get(field_name, {"rgb": (180, 180, 180), "label": field_name[:12]})
        rgb = color_info["rgb"]
        label = color_info.get("label", field_name[:12])

        # Colour dot
        draw.ellipse([(w + padding, y + 6), (w + padding + 10, y + 16)], fill=rgb)
        # Field label
        draw.text((w + padding + 16, y + 2), label, fill=(200, 200, 200))
        # Value (truncated)
        short_val = str(value)[:18] + ("…" if len(str(value)) > 18 else "")
        draw.text((w + padding + 16, y + 14), short_val, fill=(150, 150, 150))

        y += row_height

    return canvas


def create_confidence_heatmap(
    pil_image: Image.Image,
    ocr_data: dict,
) -> Image.Image:
    """
    Create a heatmap overlay showing OCR confidence across the document.
    Green = high confidence, Red = low confidence.
    """
    img = np.array(pil_image.convert("RGB"))
    overlay = img.copy()
    n = len(ocr_data["text"])

    for i in range(n):
        conf = int(ocr_data.get("conf", [-1] * n)[i])
        if conf < 0 or not str(ocr_data["text"][i]).strip():
            continue

        x = ocr_data["left"][i]
        y = ocr_data["top"][i]
        w = ocr_data["width"][i]
        h = ocr_data["height"][i]

        # Map confidence 0-100 to Red→Green
        r = int(255 * (1 - conf / 100))
        g = int(255 * (conf / 100))
        cv2.rectangle(overlay, (x, y), (x + w, y + h), (r, g, 0), -1)

    # Blend overlay with original
    blended = cv2.addWeighted(img, 0.65, overlay, 0.35, 0)
    return Image.fromarray(blended)
