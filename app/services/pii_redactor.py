
import re


PATTERNS = [
    (r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b', '[EMAIL REDACTED]'),
    (r'(?<!\d)[6-9]\d{9}(?!\d)', '[PHONE REDACTED]'),
    (r'\b\d{12}\b', '[ID REDACTED]'),
    (r'\b\d{10,12}\b', '[ID REDACTED]'),
]


def redact_pii(text: str) -> str:
    """Redact common personal identifiers before external LLM calls."""

    for pattern, replacement in PATTERNS:
        text = re.sub(pattern, replacement, text)

    # Redact values following common personal-information labels.
    labels = [
        "Name of the Applicant",
        "Name of the Applicant's Mother",
        "Address for Communication",
        "Email-ID",
        "Contact Number",
    ]

    for label in labels:
        pattern = re.compile(
            rf"({re.escape(label)}\s*\n)\s*([^\n]+)",
            re.IGNORECASE,
        )
        text = pattern.sub(r"\1[PERSONAL INFORMATION REDACTED]", text)

    return text
