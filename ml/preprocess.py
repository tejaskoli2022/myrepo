"""Reproducible text preprocessing, PII redaction, and multilingual normalization.

Implements:
- Unicode NFKC normalization
- Improved PII redaction (emails, phones, Aadhaar-like 12-digit IDs, PAN-like IDs) with false-positive guards
- Language detection for English, Hindi (Devanagari), Marathi (Devanagari), and Hinglish
- Civic concept & negation normalization preserving meaning across supported languages
"""

from __future__ import annotations

import re
import unicodedata

PRESERVED_CIVIC_TERMS = {
    "no",
    "not",
    "never",
    "none",
    "off",
    "out",
    "over",
    "down",
    "up",
    "since",
    "days",
    "near",
    "water",
    "light",
    "power",
    "road",
    "drain",
    "waste",
    "health",
}

GENERIC_STOPWORDS = {
    "a", "an", "the", "is", "am", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "shall", "should",
    "can", "could", "may", "might", "must", "i", "we", "you", "they", "he", "she",
    "it", "my", "our", "your", "their", "this", "that", "these", "those", "to",
    "from", "in", "on", "at", "by", "for", "with", "of", "and", "or", "but", "so",
    "if", "as", "please", "kindly", "sir", "madam", "hello", "hi", "dear", "regarding",
    "mein", "hai", "hain", "ko", "ka", "ki", "ke", "se", "par", "aur", "aa", "raha", "rahi",
    "aahe", "ahe", "aahet", "madhe", "var", "kade", "pasun",
} - PRESERVED_CIVIC_TERMS

# Structured PII regexes with guards against complaint IDs (GRV-2026-0001) & short house/ward numbers
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_AADHAAR_LIKE_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
# Matches 10-digit Indian mobile numbers or +91 prefixed / bracketed numbers without matching 4-digit years/IDs
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+91[\s-]?)?(?:0)?[6-9]\d{9}(?!\d)"
    r"|(?<!\d)(?:\+\d{1,3}[\s-])?\(?\d{3}\)?[\s-]\d{3}[\s-]\d{4}(?!\d)"
)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_MULTISPACE_RE = re.compile(r"\s+")
_NON_ALNUM_OR_DEV_RE = re.compile(r"[^a-z0-9\u0900-\u097F\s]")

MARATHI_MARKERS = {
    "आमच्या", "नाही", "आहे", "आहेत", "येत", "रस्त्यावर", "रस्ता", "खड्डा", "खड्डे",
    "पाणी", "कचरा", "गटार", "उचलला", "जात", "परिसरात", "विजेचा", "दिवा", "बंद", "साचले",
}

HINDI_MARKERS = {
    "हमारे", "नहीं", "है", "हैं", "रहा", "रही", "सड़क", "गड्ढा", "पानी", "कचरा",
    "नाली", "नाला", "बिजली", "खंभा", "अंधेरा", "मोहल्ले", "इलाके", "दवाई", "मच्छर",
}

HINGLISH_MARKERS = {
    "paani", "pani", "nahi", "nhi", "bijli", "sadak", "khadda", "gaddha", "kachra",
    "naali", "naala", "gatar", "hamare", "humare", "gali", "ilake", "mohalle",
    "kal", "raha", "rahi", "band", "padi", "pada", "dawai", "machhar", "macchar",
    "saaf", "safai", "pipeline", "chalu", "zyada", "bahut", "karo", "kijiye",
}

# Multilingual lexical normalization map (appends normalized civic English equivalents while keeping original cues)
MULTILINGUAL_CONCEPT_MAP: dict[str, str] = {
    # Negation
    "nahi": "no not",
    "nhi": "no not",
    "नहीं": "no not",
    "नाही": "no not",
    "band": "off closed stopped",
    "बंद": "off closed stopped",
    # Water Supply
    "paani": "water supply tap",
    "pani": "water supply tap",
    "पानी": "water supply tap",
    "पाणी": "water supply tap",
    "nal": "tap water",
    "नल": "tap water",
    "ganda": "dirty contaminated",
    "गंदा": "dirty contaminated",
    "घाणेरडे": "dirty contaminated",
    # Roads
    "sadak": "road street asphalt",
    "सड़क": "road street asphalt",
    "रस्ता": "road street asphalt",
    "रस्त्यावर": "road street asphalt",
    "khadda": "pothole crater road",
    "gaddha": "pothole crater road",
    "गड्ढा": "pothole crater road",
    "खड्डा": "pothole crater road",
    "खड्डे": "pothole crater road",
    "footpath": "footpath pavement",
    # Electricity
    "bijli": "electricity power voltage",
    "बिजली": "electricity power voltage",
    "वीज": "electricity power voltage",
    "विजेचा": "electricity streetlight pole",
    "khamba": "electric pole streetlight",
    "खंभा": "electric pole streetlight",
    "andhera": "darkness streetlight off",
    "अंधेरा": "darkness streetlight off",
    "दिवा": "streetlight lamp",
    # Sanitation
    "kachra": "garbage waste bin trash",
    "कचरा": "garbage waste bin trash",
    "safai": "sanitation sweeping cleaning",
    "सफाई": "sanitation sweeping cleaning",
    "उचलला": "collected pickup garbage",
    "dabba": "garbage bin",
    # Drainage
    "naali": "drainage drain sewer",
    "naala": "drainage nullah drain",
    "gatar": "drainage sewer manhole",
    "नाली": "drainage drain sewer",
    "नाला": "drainage nullah drain",
    "गटार": "drainage sewer manhole",
    "गटाराचे": "drainage sewer",
    "bah": "overflowing",
    "साचले": "stagnant waterlogging drain",
    # Public Health
    "dawai": "medicine clinic health",
    "दवाई": "medicine clinic health",
    "औषध": "medicine clinic health",
    "machhar": "mosquito dengue fogging health",
    "macchar": "mosquito dengue fogging health",
    "मच्छर": "mosquito dengue fogging health",
    "डास": "mosquito dengue fogging health",
    "bimari": "illness fever health",
    "बीमारी": "illness fever health",
    "दवाखाना": "clinic dispensary health",
    "अस्पताल": "hospital clinic health",
    # Others
    "shor": "noise nuisance",
    "शोर": "noise nuisance",
    "आवाज": "noise nuisance",
    "bagicha": "park garden",
    "उद्यान": "park garden",
}


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Redact direct personal identifiers before storage/training/inference."""
    applied: list[str] = []
    cleaned = text

    if _EMAIL_RE.search(cleaned):
        cleaned = _EMAIL_RE.sub(" [EMAIL] ", cleaned)
        applied.append("email")
    if _PAN_RE.search(cleaned):
        cleaned = _PAN_RE.sub(" [PAN_ID] ", cleaned)
        applied.append("pan_id")
    if _AADHAAR_LIKE_RE.search(cleaned):
        cleaned = _AADHAAR_LIKE_RE.sub(" [ID_NUMBER] ", cleaned)
        applied.append("id_number")
    if _PHONE_RE.search(cleaned):
        cleaned = _PHONE_RE.sub(" [PHONE] ", cleaned)
        applied.append("phone")

    cleaned = _MULTISPACE_RE.sub(" ", cleaned).strip()
    return cleaned, applied


def detect_language(text: str) -> str:
    """Detect whether text is English (en), Hindi (hi), Marathi (mr), or Hinglish."""
    if not text or not isinstance(text, str):
        return "en"

    if _DEVANAGARI_RE.search(text):
        tokens = set(re.findall(r"[\u0900-\u097F]+", text))
        mr_hits = len(tokens & MARATHI_MARKERS)
        hi_hits = len(tokens & HINDI_MARKERS)
        if mr_hits > hi_hits:
            return "mr"
        return "hi"

    lower_tokens = set(re.findall(r"[a-z]+", text.lower()))
    if len(lower_tokens & HINGLISH_MARKERS) >= 2:
        return "hinglish"
    if len(lower_tokens & HINGLISH_MARKERS) == 1 and len(lower_tokens & {"kal", "aaj", "hamare", "mere", "nahi", "hai", "aa"}) >= 1:
        return "hinglish"
    return "en"


def preprocess_text(text: str, remove_stopwords: bool = True, multilingual_expand: bool = True) -> str:
    """Normalize, PII-redact, and optionally expand multilingual civic terms consistently."""
    if not isinstance(text, str):
        return ""

    normalized = unicodedata.normalize("NFKC", text)
    redacted, _ = redact_pii(normalized)
    lowered = redacted.lower()
    cleaned = _NON_ALNUM_OR_DEV_RE.sub(" ", lowered)

    tokens = [tok for tok in cleaned.split() if len(tok) > 1 or _DEVANAGARI_RE.match(tok)]
    if remove_stopwords:
        tokens = [tok for tok in tokens if tok not in GENERIC_STOPWORDS]

    if multilingual_expand:
        expanded: list[str] = []
        for tok in tokens:
            expanded.append(tok)
            mapped = MULTILINGUAL_CONCEPT_MAP.get(tok)
            if mapped:
                expanded.extend(mapped.split())
        tokens = expanded

    return " ".join(tokens)


def validate_complaint_text(text: str | None, min_chars: int = 8, max_chars: int = 2000) -> tuple[bool, str | None]:
    """Validate incoming citizen complaint text per FR-02 / TC-03."""
    if text is None or not isinstance(text, str):
        return False, "Complaint description is required."
    stripped = text.strip()
    if not stripped:
        return False, "Complaint description cannot be blank."
    if len(stripped) < min_chars:
        return False, f"Complaint description must be at least {min_chars} characters long."
    if len(stripped) > max_chars:
        return False, f"Complaint description cannot exceed {max_chars} characters."
    if not any(ch.isalpha() for ch in stripped):
        return False, "Complaint description must contain descriptive words, not only numbers or symbols."
    return True, None
