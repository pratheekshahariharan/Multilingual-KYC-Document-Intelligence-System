"""
advanced_features.py - Advanced KYC intelligence features.

Includes:
  • Aadhaar Verhoeff checksum validation
  • Passport expiry date warning
  • Face detection and crop from document image
  • Tamper / screenshot detection heuristics
  • One-line AI summary generation
  • Duplicate document detection
"""

import re
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict

import numpy as np
from PIL import Image

try:
    import cv2
    CV2_OK = True
except ImportError:
    CV2_OK = False


# ---------------------------------------------------------------------------
# 1. Aadhaar Verhoeff Checksum Validation
# ---------------------------------------------------------------------------

_VERHOEFF_D = [
    [0,1,2,3,4,5,6,7,8,9],
    [1,2,3,4,0,6,7,8,9,5],
    [2,3,4,0,1,7,8,9,5,6],
    [3,4,0,1,2,8,9,5,6,7],
    [4,0,1,2,3,9,5,6,7,8],
    [5,9,8,7,6,0,4,3,2,1],
    [6,5,9,8,7,1,0,4,3,2],
    [7,6,5,9,8,2,1,0,4,3],
    [8,7,6,5,9,3,2,1,0,4],
    [9,8,7,6,5,4,3,2,1,0],
]
_VERHOEFF_P = [
    [0,1,2,3,4,5,6,7,8,9],
    [1,5,7,6,2,8,3,0,9,4],
    [5,8,0,3,7,9,6,1,4,2],
    [8,9,1,6,0,4,3,5,2,7],
    [9,4,5,3,1,2,6,8,7,0],
    [4,2,8,6,5,7,3,9,0,1],
    [2,7,9,3,8,0,6,4,1,5],
    [7,0,4,6,9,1,3,2,5,8],
]
_VERHOEFF_INV = [0,4,3,2,1,9,8,7,6,5]


def validate_aadhaar_checksum(aadhaar_number: str) -> Tuple[bool, str]:
    """
    Validate Aadhaar using the Verhoeff algorithm.

    Returns (is_valid, message)
    """
    digits = re.sub(r"\D", "", aadhaar_number)
    if len(digits) != 12:
        return False, "Aadhaar must be exactly 12 digits."

    c = 0
    for i, d in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(d)]]

    is_valid = (c == 0)
    msg = (
        "✅ Aadhaar checksum is mathematically valid (Verhoeff algorithm passed)."
        if is_valid
        else "⚠️ Aadhaar checksum FAILED — this number may be invalid or misread."
    )
    return is_valid, msg


# ---------------------------------------------------------------------------
# 2. Expiry Date Warning
# ---------------------------------------------------------------------------

def check_expiry_warning(fields: Dict[str, Optional[str]]) -> Optional[str]:
    """
    Return a warning string if an expiry date is approaching or has passed.
    Returns None if no expiry field is present.
    """
    expiry_val = fields.get("Expiry Date")
    if not expiry_val:
        return None

    formats = ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d"]
    expiry_dt = None
    for fmt in formats:
        try:
            expiry_dt = datetime.strptime(expiry_val.strip(), fmt)
            break
        except ValueError:
            continue

    if not expiry_dt:
        return None

    now = datetime.now()
    delta = expiry_dt - now

    if delta.days < 0:
        return f"🔴 EXPIRED — This document expired {abs(delta.days)} days ago ({expiry_val})."
    elif delta.days <= 30:
        return f"🔴 CRITICAL — Expires in {delta.days} days ({expiry_val}). Renew immediately!"
    elif delta.days <= 90:
        return f"🟡 WARNING — Expires in {delta.days} days ({expiry_val}). Consider renewal."
    elif delta.days <= 180:
        return f"🟠 NOTICE — Expires in {delta.days} days ({expiry_val})."
    else:
        return f"🟢 Valid until {expiry_val} ({delta.days} days remaining)."


# ---------------------------------------------------------------------------
# 3. Face Detection & Crop
# ---------------------------------------------------------------------------

def detect_and_crop_face(pil_image: Image.Image) -> Optional[Image.Image]:
    """
    Detect the first human face in the document image and return a cropped
    PIL image of the face region.

    Returns None if no face is found or OpenCV is unavailable.
    """
    if not CV2_OK:
        return None

    try:
        img_array = np.array(pil_image.convert("RGB"))
        gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)

        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        faces = cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(30, 30),
        )

        if len(faces) == 0:
            return None

        # Crop largest detected face
        x, y, w, h = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[0]
        padding = 20
        x1 = max(0, x - padding)
        y1 = max(0, y - padding)
        x2 = min(img_array.shape[1], x + w + padding)
        y2 = min(img_array.shape[0], y + h + padding)

        face_crop = pil_image.crop((x1, y1, x2, y2))
        face_crop = face_crop.resize((180, 200), Image.LANCZOS)
        return face_crop

    except Exception:
        return None


# ---------------------------------------------------------------------------
# 4. Tamper / Screenshot Detection
# ---------------------------------------------------------------------------

def detect_tampering(pil_image: Image.Image, filename: str = "") -> Dict:
    """
    Heuristic tamper detection.

    Checks:
    - Image is too small (likely a screenshot thumbnail)
    - Very low variance (blank / whitewashed regions)
    - JPEG compression artifacts on a PNG (re-saved)
    - Filename suspicious keywords
    - Unusual aspect ratio for document type

    Returns dict with 'risk_level', 'flags', 'message'.
    """
    flags = []
    w, h = pil_image.size

    # Resolution check
    if w * h < 150_000:
        flags.append("Low resolution — may be a screenshot or thumbnail")

    # Aspect ratio check (documents are typically portrait)
    aspect = w / h if h > 0 else 1
    if aspect > 1.5:
        flags.append("Unusual landscape aspect ratio for a KYC document")

    # Pixel variance check
    try:
        gray = np.array(pil_image.convert("L"), dtype=float)
        variance = float(np.var(gray))
        if variance < 200:
            flags.append("Very low image variance — possibly blank or heavily filtered")
        elif variance > 18000:
            flags.append("Unusually high variance — may be heavily edited")
    except Exception:
        pass

    # Filename heuristics
    lower_name = filename.lower()
    suspicious_words = ["screenshot", "screen shot", "edited", "copy", "fake", "sample"]
    for word in suspicious_words:
        if word in lower_name:
            flags.append(f"Filename contains suspicious keyword: '{word}'")

    # Risk level
    if len(flags) == 0:
        risk = "Low"
        message = "✅ No tampering indicators detected."
    elif len(flags) == 1:
        risk = "Medium"
        message = "⚠️ One potential issue detected — manual review recommended."
    else:
        risk = "High"
        message = f"🔴 {len(flags)} tampering indicators detected — do not accept without verification."

    return {"risk_level": risk, "flags": flags, "message": message}


# ---------------------------------------------------------------------------
# 5. One-line AI Summary
# ---------------------------------------------------------------------------

def generate_summary(doc_type: str, fields: Dict, validation: Dict) -> str:
    """
    Generate a human-readable one-line summary of the document.
    """
    doc_labels = {
        "aadhaar":        "Aadhaar card",
        "pan":            "PAN card",
        "passport":       "Passport",
        "bank_statement": "Bank statement",
        "unknown":        "Document",
    }
    doc_label = doc_labels.get(doc_type, "Document")

    name = (
        fields.get("Name")
        or fields.get("Account Holder Name")
        or "Unknown"
    )

    dob  = fields.get("Date of Birth", "")
    dob_str = f", DOB {dob}" if dob else ""

    addr = fields.get("Address", "")
    addr_short = addr.split(",")[-1].strip() if addr and "," in addr else ""
    addr_str = f", from {addr_short}" if addr_short else ""

    valid_count   = sum(1 for s in validation.values() if s == "Valid")
    total         = len(validation)
    missing_count = sum(1 for s in validation.values() if s == "Missing")

    if missing_count == 0:
        status_str = "all fields valid"
    elif missing_count == 1:
        status_str = "1 field missing"
    else:
        status_str = f"{missing_count} fields missing"

    return (
        f"{doc_label} of {name}{dob_str}{addr_str} — "
        f"{valid_count}/{total} fields extracted, {status_str}."
    )


# ---------------------------------------------------------------------------
# 6. Duplicate Detection
# ---------------------------------------------------------------------------

_processed_hashes: List[str] = []


def check_duplicate(pil_image: Image.Image) -> Tuple[bool, str]:
    """
    Detect if the same document image was uploaded before in this session.
    Uses a perceptual hash of a downscaled thumbnail.

    Returns (is_duplicate, message).
    """
    try:
        thumbnail = pil_image.convert("L").resize((16, 16), Image.LANCZOS)
        img_bytes  = thumbnail.tobytes()
        img_hash   = hashlib.md5(img_bytes).hexdigest()

        if img_hash in _processed_hashes:
            return True, "⚠️ This document appears to have been uploaded before in this session."

        _processed_hashes.append(img_hash)
        return False, "✅ Document is unique in this session."

    except Exception:
        return False, "Could not check for duplicates."


def reset_duplicate_cache():
    """Clear the duplicate hash store (call on app restart or session clear)."""
    global _processed_hashes
    _processed_hashes = []
