"""
Data cleaning and deduplication utilities.
"""

import re
from typing import Dict, List, Any, Optional
from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import urlparse

from config import CSV_COLUMNS


def _normalize_url_for_match(url: str) -> str:
    if not url:
        return ""

    url = str(url).strip()
    if not url:
        return ""

    try:
        parsed = urlparse(url if url.startswith(("http://", "https://")) else f"https://{url}")
        netloc = (parsed.netloc or "").lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]

        netloc = netloc.replace("twitter.com", "x.com")

        path = (parsed.path or "").rstrip("/")
        return f"{netloc}{path}".lower()
    except Exception:
        return url.rstrip("/").lower()


def _is_invalid_website_value(url: str) -> bool:
    if not url:
        return False

    url = str(url).strip().lower()
    if url in {"/", "#"}:
        return True

    invalid_fragments = [
        "about.meta.com",
        "meta.com",
        "meta.ai",
        "threads.com",
        "play.google.com",
        "apps.apple.com",
        "com.instagram.android",
        "instagramweb",
        "loginpage",
        "accounts/login",
        "help.instagram.com",
        "privacycenter.instagram.com",
    ]

    return any(frag in url for frag in invalid_fragments)


def sanitize_record(record: Dict[str, Any]) -> Dict[str, Any]:
    sanitized = record.copy()

    website = sanitized.get("Website", "")
    if _is_invalid_website_value(website):
        sanitized["Website"] = ""

    return sanitized


def sanitize_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [sanitize_record(r) for r in records]


def clean_text(text: Optional[str]) -> str:
    """
    Clean and normalize text content.
    
    Args:
        text: Text to clean
        
    Returns:
        Cleaned text string
    """
    if not text:
        return ""
    
    text = str(text).strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", text)
    
    return text


def normalize_name(name: str) -> str:
    """
    Normalize a creator name for comparison.
    
    Args:
        name: Creator name
        
    Returns:
        Normalized name
    """
    if not name:
        return ""
    
    name = name.lower().strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", " ", name)
    
    return name


def similarity_score(str1: str, str2: str) -> float:
    """
    Calculate similarity between two strings.
    
    Args:
        str1: First string
        str2: Second string
        
    Returns:
        Similarity score between 0 and 1
    """
    if not str1 or not str2:
        return 0.0
    
    return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()


def create_empty_record() -> Dict[str, Any]:
    """
    Create an empty creator record with all fields.
    
    Returns:
        Dictionary with empty values for all columns
    """
    return {
        "Creator Name": "",
        "YouTube URL": "",
        "Instagram URL": "",
        "X URL": "",
        "Email": "",
        "Phone": "",
        "Patreon Link": "",
        "Website": "",
        "Other Contact": "",
        "Data Collected": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Source Platform": "",
    }


def merge_creator_data(existing: Dict[str, Any], new_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge two creator records, preferring non-empty values.
    
    Args:
        existing: Existing creator record
        new_data: New data to merge
        
    Returns:
        Merged record
    """
    merged = existing.copy()
    
    for key, value in new_data.items():
        if key == "Website" and _is_invalid_website_value(value):
            continue

        if key not in merged or not merged[key] or (key == "Website" and _is_invalid_website_value(merged.get(key, ""))):
            merged[key] = value
        elif value and key == "Email":
            existing_emails = set(merged[key].split("; ")) if merged[key] else set()
            new_emails = set(value.split("; ")) if value else set()
            all_emails = existing_emails | new_emails
            merged[key] = "; ".join(sorted(filter(None, all_emails)))
        elif value and key == "Phone":
            existing_phones = set(merged[key].split("; ")) if merged[key] else set()
            new_phones = set(value.split("; ")) if value else set()
            all_phones = existing_phones | new_phones
            merged[key] = "; ".join(sorted(filter(None, all_phones)))
        elif value and key == "Source Platform":
            existing_sources = set(merged[key].split("/")) if merged[key] else set()
            new_sources = set(value.split("/")) if value else set()
            all_sources = existing_sources | new_sources
            merged[key] = "/".join(sorted(filter(None, all_sources)))
        elif value and key == "Other Contact":
            existing_contacts = merged[key] if merged[key] else ""
            if value not in existing_contacts:
                merged[key] = f"{existing_contacts}; {value}".strip("; ")
    
    merged["Data Collected"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if _is_invalid_website_value(merged.get("Website", "")):
        merged["Website"] = ""
    
    return merged


def deduplicate_creators(
    records: List[Dict[str, Any]], 
    similarity_threshold: float = 0.85
) -> List[Dict[str, Any]]:
    """
    Deduplicate creator records based on name similarity and URL matching.
    
    Args:
        records: List of creator records
        similarity_threshold: Minimum similarity for name matching
        
    Returns:
        Deduplicated list of records
    """
    if not records:
        return []
    
    deduplicated: List[Dict[str, Any]] = []
    
    for record in records:
        found_match = False
        record_name = normalize_name(record.get("Creator Name", ""))
        record_urls_raw = [
            record.get("YouTube URL", ""),
            record.get("Instagram URL", ""),
            record.get("X URL", ""),
        ]
        record_urls = {_normalize_url_for_match(u) for u in record_urls_raw if u}
        
        for i, existing in enumerate(deduplicated):
            existing_name = normalize_name(existing.get("Creator Name", ""))
            existing_urls_raw = [
                existing.get("YouTube URL", ""),
                existing.get("Instagram URL", ""),
                existing.get("X URL", ""),
            ]
            existing_urls = {_normalize_url_for_match(u) for u in existing_urls_raw if u}
            
            url_match = bool(record_urls & existing_urls)
            name_match = (
                record_name and existing_name and 
                similarity_score(record_name, existing_name) >= similarity_threshold
            )
            
            if url_match or name_match:
                deduplicated[i] = merge_creator_data(existing, record)
                found_match = True
                break
        
        if not found_match:
            deduplicated.append(record.copy())
    
    return deduplicated


def validate_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate and clean a creator record.
    
    Args:
        record: Creator record to validate
        
    Returns:
        Validated record with flags
    """
    validated = record.copy()
    
    for key in validated:
        if isinstance(validated[key], str):
            validated[key] = clean_text(validated[key])
    
    has_contact = bool(
        validated.get("Email") or 
        validated.get("Phone") or 
        validated.get("Website")
    )
    
    has_name = bool(validated.get("Creator Name"))
    has_platform = bool(
        validated.get("YouTube URL") or 
        validated.get("Instagram URL") or 
        validated.get("X URL")
    )
    
    validated["_is_complete"] = has_name and has_platform
    validated["_has_contact"] = has_contact
    
    return validated


def filter_incomplete_records(
    records: List[Dict[str, Any]], 
    require_contact: bool = False
) -> List[Dict[str, Any]]:
    """
    Filter out incomplete records.
    
    Args:
        records: List of creator records
        require_contact: If True, only keep records with contact info
        
    Returns:
        Filtered list of records
    """
    filtered = []
    
    for record in records:
        validated = validate_record(record)
        
        if not validated.get("_is_complete"):
            continue
        
        if require_contact and not validated.get("_has_contact"):
            continue
        
        clean_record = {k: v for k, v in validated.items() if not k.startswith("_")}
        filtered.append(clean_record)
    
    return filtered
