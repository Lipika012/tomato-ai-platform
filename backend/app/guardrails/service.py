import re

PII_PATTERNS = {
    "email": r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
    "phone": r"\+?\d{10,15}",
    "aadhaar": r"\d{4}\s\d{4}\s\d{4}",
    "pan": r"[A-Z]{5}[0-9]{4}[A-Z]{1}",
}

class GuardrailService:
    @staticmethod
    def redact_pii(text: str) -> str:
        redacted = text
        for name, pattern in PII_PATTERNS.items():
            redacted = re.sub(pattern, f"[{name.upper()}_REDACTED]", redacted)
        return redacted

    @staticmethod
    def check_restricted_topics(text: str, restricted_topics: list[str]) -> bool:
        for topic in restricted_topics:
            if topic.lower() in text.lower():
                return False
        return True
