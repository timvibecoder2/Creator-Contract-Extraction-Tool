"""
CSV export utilities for creator data.
"""

import csv
import os
from typing import Dict, List, Any, Optional
from datetime import datetime

import pandas as pd

from config import CSV_COLUMNS, OUTPUT_DIR, CSV_ENCODING, get_output_filename, ensure_directories


def export_to_csv(
    records: List[Dict[str, Any]],
    filename: Optional[str] = None,
    output_dir: Optional[str] = None,
    include_empty: bool = True
) -> str:
    """
    Export creator records to CSV file.
    
    Args:
        records: List of creator records
        filename: Output filename (auto-generated if not provided)
        output_dir: Output directory (uses default if not provided)
        include_empty: Include records with empty contact info
        
    Returns:
        Path to created CSV file
    """
    ensure_directories()
    
    output_dir = output_dir or OUTPUT_DIR
    filename = filename or get_output_filename("creators")
    filepath = os.path.join(output_dir, filename)
    
    if not include_empty:
        records = [r for r in records if r.get("Email") or r.get("Phone")]
    
    normalized_records = []
    for record in records:
        normalized = {col: record.get(col, "") for col in CSV_COLUMNS}
        normalized_records.append(normalized)
    
    df = pd.DataFrame(normalized_records, columns=CSV_COLUMNS)
    
    df.to_csv(filepath, index=False, encoding=CSV_ENCODING)
    
    return filepath


def export_to_csv_simple(
    records: List[Dict[str, Any]],
    filepath: str
) -> str:
    """
    Export creator records to CSV using built-in csv module.
    
    Args:
        records: List of creator records
        filepath: Full path to output file
        
    Returns:
        Path to created CSV file
    """
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    with open(filepath, "w", newline="", encoding=CSV_ENCODING) as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        
        for record in records:
            row = {col: record.get(col, "") for col in CSV_COLUMNS}
            writer.writerow(row)
    
    return filepath


def append_to_csv(
    record: Dict[str, Any],
    filepath: str
) -> None:
    """
    Append a single record to existing CSV file.
    
    Args:
        record: Creator record to append
        filepath: Path to CSV file
    """
    file_exists = os.path.exists(filepath)
    
    with open(filepath, "a", newline="", encoding=CSV_ENCODING) as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        
        if not file_exists:
            writer.writeheader()
        
        row = {col: record.get(col, "") for col in CSV_COLUMNS}
        writer.writerow(row)


def load_existing_csv(filepath: str) -> List[Dict[str, Any]]:
    """
    Load existing CSV file into list of records.
    
    Args:
        filepath: Path to CSV file
        
    Returns:
        List of creator records
    """
    if not os.path.exists(filepath):
        return []
    
    try:
        df = pd.read_csv(filepath, encoding=CSV_ENCODING, keep_default_na=False)
        df = df.fillna("")
        return df.to_dict("records")
    except Exception:
        with open(filepath, "r", encoding=CSV_ENCODING) as f:
            reader = csv.DictReader(f)
            return list(reader)


def create_empty_record() -> Dict[str, Any]:
    """
    Create an empty creator record with all required fields.
    
    Returns:
        Dictionary with empty values for all CSV columns
    """
    record = {col: "" for col in CSV_COLUMNS}
    record["Data Collected"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return record


def generate_summary_report(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Generate a summary report of extracted data.
    
    Args:
        records: List of creator records
        
    Returns:
        Summary statistics dictionary
    """
    total = len(records)
    
    with_email = sum(1 for r in records if r.get("Email"))
    with_phone = sum(1 for r in records if r.get("Phone"))
    with_contact = sum(1 for r in records if r.get("Email") or r.get("Phone"))
    with_patreon = sum(1 for r in records if r.get("Patreon Link"))
    with_website = sum(1 for r in records if r.get("Website"))
    
    youtube_count = sum(1 for r in records if r.get("YouTube URL"))
    instagram_count = sum(1 for r in records if r.get("Instagram URL"))
    x_count = sum(1 for r in records if r.get("X URL"))
    
    return {
        "total_records": total,
        "with_email": with_email,
        "with_phone": with_phone,
        "with_patreon": with_patreon,
        "with_website": with_website,
        "youtube_profiles": youtube_count,
        "instagram_profiles": instagram_count,
        "x_profiles": x_count,
        "email_rate": f"{(with_email / total * 100):.1f}%" if total > 0 else "0%",
        "contact_rate": f"{(with_contact / total * 100):.1f}%" if total > 0 else "0%",
    }


def print_summary(records: List[Dict[str, Any]]) -> None:
    """
    Print extraction summary to console.
    
    Args:
        records: List of creator records
    """
    summary = generate_summary_report(records)
    
    print("\n" + "=" * 50)
    print("EXTRACTION SUMMARY")
    print("=" * 50)
    print(f"Total Records:      {summary['total_records']}")
    print(f"With Email:         {summary['with_email']} ({summary['email_rate']})")
    print(f"With Phone:         {summary['with_phone']}")
    print(f"With Patreon:       {summary['with_patreon']}")
    print(f"With Website:       {summary['with_website']}")
    print("-" * 50)
    print(f"YouTube Profiles:   {summary['youtube_profiles']}")
    print(f"Instagram Profiles: {summary['instagram_profiles']}")
    print(f"X/Twitter Profiles: {summary['x_profiles']}")
    print("=" * 50 + "\n")
