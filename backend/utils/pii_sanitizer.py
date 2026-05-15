"""
PII Sanitizer — intercepts and masks sensitive patterns before they reach the LLM.
Patterns: API keys, credit cards, SSNs, emails, phone numbers, IDs.
"""

import logging
import re
from typing import Tuple

logger = logging.getLogger(__name__)

# (label, regex_pattern, replacement)
PII_PATTERNS = [
    ("API_KEY_GENERIC",  r"(?i)(api[_-]?key|secret[_-]?key|access[_-]?key)\s*[:=]\s*['\"]?([A-Za-z0-9_\-]{20,})['\"]?",
                         r"\1: [REDACTED_API_KEY]"),
    ("AWS_KEY",          r"AKIA[0-9A-Z]{16}",
                         "[REDACTED_AWS_KEY]"),
    ("GITHUB_TOKEN",     r"gh[pors]_[A-Za-z0-9]{36}",
                         "[REDACTED_GITHUB_TOKEN]"),
    ("OPENAI_KEY",       r"sk-[A-Za-z0-9]{48}",
                         "[REDACTED_OPENAI_KEY]"),
    ("CREDIT_CARD",      r"\b(?:\d{4}[- ]){3}\d{4}\b",
                         "[REDACTED_CARD]"),
    ("SSN",              r"\b\d{3}-\d{2}-\d{4}\b",
                         "[REDACTED_SSN]"),
    ("EMAIL",            r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b",
                         "[REDACTED_EMAIL]"),
    ("PHONE_US",         r"\b(?:\+1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b",
                         "[REDACTED_PHONE]"),
    ("UUID",             r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
                         "[REDACTED_ID]"),
    ("PRIVATE_KEY_BLOCK", r"-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----[\s\S]+?-----END (?:RSA |EC |DSA )?PRIVATE KEY-----",
                         "[REDACTED_PRIVATE_KEY]"),
    ("BEARER_TOKEN",     r"(?i)Bearer\s+[A-Za-z0-9\-._~+/]+=*",
                         "Bearer [REDACTED_TOKEN]"),
    ("PASSWORD_FIELD",   r"(?i)(password|passwd|pwd)\s*[:=]\s*\S+",
                         r"\1: [REDACTED_PASSWORD]"),
]

_compiled = [(label, re.compile(pattern, re.MULTILINE), replacement)
             for label, pattern, replacement in PII_PATTERNS]


def sanitize(text: str) -> Tuple[str, list]:
    """
    Scan text, redact PII, return (sanitized_text, list_of_detections).
    detections: [{"type": str, "count": int}]
    """
    detections = {}
    sanitized  = text

    for label, pattern, replacement in _compiled:
        matches = pattern.findall(sanitized)
        if matches:
            sanitized = pattern.sub(replacement, sanitized)
            detections[label] = len(matches)
            logger.warning("PII detected and masked: %s (%d occurrence(s))", label, len(matches))

    detection_list = [{"type": k, "count": v} for k, v in detections.items()]
    return sanitized, detection_list


def has_pii(text: str) -> bool:
    for _, pattern, _ in _compiled:
        if pattern.search(text):
            return True
    return False
