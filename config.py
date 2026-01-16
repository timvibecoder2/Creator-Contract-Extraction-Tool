"""
Configuration settings for Creator Contact Extraction Tool.
"""

import os
from datetime import datetime

# === Request Settings ===
REQUEST_TIMEOUT = 30  # seconds
DELAY_BETWEEN_REQUESTS = 2.5  # seconds (respectful scraping)
MAX_RETRIES = 3

# === User Agent Settings ===
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# === Request Headers ===
DEFAULT_HEADERS = {
    "User-Agent": DEFAULT_USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

# === Selenium Settings ===
SELENIUM_HEADLESS = True
SELENIUM_WINDOW_SIZE = (1920, 1080)
SELENIUM_PAGE_LOAD_TIMEOUT = 30
SELENIUM_IMPLICIT_WAIT = 10

# === Output Settings ===
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
CSV_ENCODING = "utf-8-sig"  # Excel-compatible UTF-8

# === CSV Column Headers ===
CSV_COLUMNS = [
    "Creator Name",
    "YouTube URL",
    "Instagram URL",
    "X URL",
    "Email",
    "Phone",
    "Patreon Link",
    "Website",
    "Other Contact",
    "Data Collected",
    "Source Platform",
]

# === Platform URL Patterns ===
PLATFORM_PATTERNS = {
    "youtube": [
        r"(?:https?://)?(?:www\.)?youtube\.com/(?:@|channel/|c/|user/)[\w\-]+",
        r"(?:https?://)?(?:www\.)?youtube\.com/[\w\-]+",
    ],
    "instagram": [
        r"(?:https?://)?(?:www\.)?instagram\.com/[\w\.\-]+/?",
    ],
    "x": [
        r"(?:https?://)?(?:www\.)?(?:twitter|x)\.com/[\w]+/?",
    ],
}

# === Email Extraction Patterns ===
EMAIL_PATTERNS = [
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
]

# === Phone Extraction Patterns ===
PHONE_PATTERNS = [
    r"\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}",
    r"\+[0-9]{1,3}[-.\s]?[0-9]{6,14}",
]

# === Monetization Link Patterns ===
MONETIZATION_PATTERNS = {
    "patreon": r"(?:https?://)?(?:www\.)?patreon\.com/[\w\-]+",
    "kofi": r"(?:https?://)?(?:www\.)?ko-fi\.com/[\w\-]+",
    "buymeacoffee": r"(?:https?://)?(?:www\.)?buymeacoffee\.com/[\w\-]+",
    "gumroad": r"(?:https?://)?(?:www\.)?gumroad\.com/[\w\-]+",
    "paypal": r"(?:https?://)?(?:www\.)?paypal\.(?:me|com)/[\w\-]+",
}

# === Logging Settings ===
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def get_output_filename(prefix: str = "creators") -> str:
    """Generate output filename with timestamp."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    return f"{prefix}_{timestamp}.csv"


def ensure_directories():
    """Create necessary directories if they don't exist."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)
