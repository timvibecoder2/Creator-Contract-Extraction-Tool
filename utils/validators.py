"""
Validation utilities for email, URL, phone, and platform identification.
"""

import re
from typing import Optional, List, Tuple
from urllib.parse import urlparse

try:
    from email_validator import validate_email as _validate_email, EmailNotValidError
    EMAIL_VALIDATOR_AVAILABLE = True
except ImportError:
    EMAIL_VALIDATOR_AVAILABLE = False

from config import PLATFORM_PATTERNS, EMAIL_PATTERNS, PHONE_PATTERNS


def validate_email(email: str) -> Tuple[bool, Optional[str]]:
    """
    Validate an email address.
    
    Args:
        email: Email address to validate
        
    Returns:
        Tuple of (is_valid, normalized_email or None)
    """
    if not email or not isinstance(email, str):
        return False, None
    
    email = email.strip().lower()
    
    if EMAIL_VALIDATOR_AVAILABLE:
        try:
            result = _validate_email(email, check_deliverability=False)
            return True, result.normalized
        except EmailNotValidError:
            return False, None
    else:
        pattern = re.compile(EMAIL_PATTERNS[0], re.IGNORECASE)
        if pattern.match(email):
            return True, email
        return False, None


def extract_emails(text: str) -> List[str]:
    """
    Extract all email addresses from text.
    
    Args:
        text: Text to search for emails
        
    Returns:
        List of unique validated email addresses
    """
    if not text:
        return []
    
    emails = set()
    for pattern in EMAIL_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            is_valid, normalized = validate_email(match)
            if is_valid and normalized:
                emails.add(normalized)
    
    return list(emails)


def validate_url(url: str) -> Tuple[bool, Optional[str]]:
    """
    Validate and normalize a URL.
    
    Args:
        url: URL to validate
        
    Returns:
        Tuple of (is_valid, normalized_url or None)
    """
    if not url or not isinstance(url, str):
        return False, None
    
    url = url.strip()
    
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    
    try:
        parsed = urlparse(url)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return True, url
        return False, None
    except Exception:
        return False, None


def validate_phone(phone: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a phone number.
    
    Args:
        phone: Phone number to validate
        
    Returns:
        Tuple of (is_valid, cleaned_phone or None)
    """
    if not phone or not isinstance(phone, str):
        return False, None
    
    cleaned = re.sub(r"[^\d+]", "", phone.strip())
    
    if len(cleaned) >= 10 and len(cleaned) <= 15:
        return True, phone.strip()
    
    return False, None


def extract_phones(text: str) -> List[str]:
    """
    Extract phone numbers from text.
    
    Args:
        text: Text to search for phone numbers
        
    Returns:
        List of phone numbers found
    """
    if not text:
        return []
    
    phones = set()
    for pattern in PHONE_PATTERNS:
        matches = re.findall(pattern, text)
        for match in matches:
            is_valid, cleaned = validate_phone(match)
            if is_valid and cleaned:
                phones.add(cleaned)
    
    return list(phones)


def identify_platform(url: str) -> Optional[str]:
    """
    Identify which platform a URL belongs to.
    
    Args:
        url: URL to identify
        
    Returns:
        Platform name ('youtube', 'instagram', 'x') or None
    """
    if not url:
        return None
    
    url = url.lower().strip()
    
    for platform, patterns in PLATFORM_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return platform
    
    return None


def extract_username_from_url(url: str, platform: Optional[str] = None) -> Optional[str]:
    """
    Extract username/handle from a social media URL.
    
    Args:
        url: Social media URL
        platform: Platform name (optional, will auto-detect)
        
    Returns:
        Username or None
    """
    if not url:
        return None
    
    if platform is None:
        platform = identify_platform(url)
    
    url = url.rstrip("/")
    
    try:
        if platform == "youtube":
            if "/@" in url:
                return url.split("/@")[-1].split("/")[0].split("?")[0]
            elif "/channel/" in url:
                return url.split("/channel/")[-1].split("/")[0].split("?")[0]
            elif "/c/" in url:
                return url.split("/c/")[-1].split("/")[0].split("?")[0]
            elif "/user/" in url:
                return url.split("/user/")[-1].split("/")[0].split("?")[0]
        
        elif platform == "instagram":
            parsed = urlparse(url)
            path = parsed.path.strip("/")
            if path and not path.startswith(("p/", "reel/", "stories/")):
                return path.split("/")[0]
        
        elif platform == "x":
            parsed = urlparse(url)
            path = parsed.path.strip("/")
            if path and not path.startswith(("i/", "hashtag/", "search")):
                return path.split("/")[0]
    
    except Exception:
        pass
    
    return None


def is_valid_profile_url(url: str) -> bool:
    """
    Check if URL is a valid social media profile URL.
    
    Args:
        url: URL to check
        
    Returns:
        True if valid profile URL
    """
    platform = identify_platform(url)
    if not platform:
        return False
    
    username = extract_username_from_url(url, platform)
    return username is not None and len(username) > 0
