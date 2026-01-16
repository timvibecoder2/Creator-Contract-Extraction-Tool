"""
Creator Contact Extraction Tool - Main Entry Point

A lightweight automation tool that extracts contact details from 
YouTube, Instagram, and X (Twitter) creators.
"""

import argparse
import logging
import sys
import os
import shutil
from typing import List, Dict, Any, Optional
from datetime import datetime

from config import ensure_directories, OUTPUT_DIR, LOG_DIR, LOG_FORMAT, LOG_DATE_FORMAT
from extractors import YouTubeExtractor, InstagramExtractor, XExtractor
from utils.validators import identify_platform, is_valid_profile_url
from utils.data_cleaner import deduplicate_creators, filter_incomplete_records, sanitize_records
from utils.csv_export import export_to_csv, print_summary, load_existing_csv

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger(__name__)


def setup_file_logging():
    """Set up file logging."""
    ensure_directories()
    log_file = os.path.join(LOG_DIR, f"extraction_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT))
    logging.getLogger().addHandler(file_handler)
    return log_file


def extract_single_url(url: str, use_selenium: bool = True) -> Dict[str, Any]:
    """
    Extract contact information from a single profile URL.
    
    Args:
        url: Profile URL (YouTube, Instagram, or X)
        use_selenium: Use Selenium for JavaScript rendering
        
    Returns:
        Creator record dictionary
    """
    platform = identify_platform(url)
    
    if not platform:
        logger.error(f"Could not identify platform for URL: {url}")
        return {"error": f"Unknown platform: {url}"}
    
    logger.info(f"Detected platform: {platform.upper()}")
    
    if platform == "youtube":
        with YouTubeExtractor(use_selenium=use_selenium) as extractor:
            return extractor.extract(url)
    elif platform == "instagram":
        with InstagramExtractor(use_selenium=use_selenium) as extractor:
            return extractor.extract(url)
    elif platform == "x":
        with XExtractor(use_selenium=use_selenium) as extractor:
            return extractor.extract(url)
    
    return {"error": f"Unsupported platform: {platform}"}


def extract_multiple_urls(
    urls: List[str], 
    use_selenium: bool = True,
    deduplicate: bool = True
) -> List[Dict[str, Any]]:
    """
    Extract contact information from multiple profile URLs.
    
    Args:
        urls: List of profile URLs
        use_selenium: Use Selenium for JavaScript rendering
        deduplicate: Deduplicate results
        
    Returns:
        List of creator records
    """
    records = []
    
    youtube_urls = []
    instagram_urls = []
    x_urls = []
    unknown_urls = []
    
    for url in urls:
        url = url.strip()
        if not url:
            continue
            
        platform = identify_platform(url)
        if platform == "youtube":
            youtube_urls.append(url)
        elif platform == "instagram":
            instagram_urls.append(url)
        elif platform == "x":
            x_urls.append(url)
        else:
            unknown_urls.append(url)
            logger.warning(f"Unknown platform for URL: {url}")
    
    if youtube_urls:
        logger.info(f"Processing {len(youtube_urls)} YouTube URL(s)...")
        with YouTubeExtractor(use_selenium=use_selenium) as extractor:
            records.extend(extractor.extract_batch(youtube_urls))
    
    if instagram_urls:
        logger.info(f"Processing {len(instagram_urls)} Instagram URL(s)...")
        with InstagramExtractor(use_selenium=use_selenium) as extractor:
            records.extend(extractor.extract_batch(instagram_urls))
    
    if x_urls:
        logger.info(f"Processing {len(x_urls)} X URL(s)...")
        with XExtractor(use_selenium=use_selenium) as extractor:
            records.extend(extractor.extract_batch(x_urls))
    
    if deduplicate and records:
        original_count = len(records)
        records = deduplicate_creators(records)
        if len(records) < original_count:
            logger.info(f"Deduplicated {original_count - len(records)} duplicate record(s)")
    
    return records


def extract_from_file(
    filepath: str,
    use_selenium: bool = True,
    deduplicate: bool = True
) -> List[Dict[str, Any]]:
    """
    Extract contact information from URLs listed in a file.
    
    Args:
        filepath: Path to file containing URLs (one per line)
        use_selenium: Use Selenium for JavaScript rendering
        deduplicate: Deduplicate results
        
    Returns:
        List of creator records
    """
    if not os.path.exists(filepath):
        logger.error(f"File not found: {filepath}")
        return []
    
    with open(filepath, "r", encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    
    logger.info(f"Loaded {len(urls)} URL(s) from {filepath}")
    
    return extract_multiple_urls(urls, use_selenium=use_selenium, deduplicate=deduplicate)


def interactive_mode(use_selenium: bool = True):
    """
    Run in interactive mode, prompting user for URLs.
    
    Args:
        use_selenium: Use Selenium for JavaScript rendering
    """
    print("\n" + "=" * 60)
    print("  CREATOR CONTACT EXTRACTION TOOL")
    print("  Interactive Mode")
    print("=" * 60)
    print("\nEnter profile URLs one at a time (YouTube, Instagram, or X).")
    print("Commands: 'done' to finish, 'export' to save, 'quit' to exit.\n")
    
    all_records = []
    
    while True:
        try:
            user_input = input("URL> ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() == "quit":
                print("Exiting without saving.")
                break
            
            if user_input.lower() == "done" or user_input.lower() == "export":
                if all_records:
                    all_records = deduplicate_creators(all_records)
                    print_summary(all_records)
                    
                    filename = input("Output filename (or press Enter for default): ").strip()
                    if not filename:
                        filename = None
                    
                    filepath = export_to_csv(all_records, filename=filename)
                    print(f"[OK] Exported {len(all_records)} record(s) to: {filepath}")
                else:
                    print("No records to export.")
                
                if user_input.lower() == "done":
                    break
                continue
            
            platform = identify_platform(user_input)
            if not platform:
                print(f"[ERROR] Could not identify platform. Supported: YouTube, Instagram, X")
                continue
            
            print(f"Extracting from {platform.upper()}...")
            record = extract_single_url(user_input, use_selenium=use_selenium)
            
            if "error" not in record:
                all_records.append(record)
                name = record.get("Creator Name", "Unknown")
                email = record.get("Email", "Not found")
                print(f"[OK] Extracted: {name}")
                print(f"   Email: {email}")
                print(f"   Total records: {len(all_records)}\n")
            else:
                print(f"[ERROR] {record.get('error')}\n")
                
        except KeyboardInterrupt:
            print("\n\nInterrupted. Use 'export' to save or 'quit' to exit.")
        except Exception as e:
            print(f"[ERROR] {e}\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Extract contact information from creator profiles on YouTube, Instagram, and X.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --url https://youtube.com/@creator
  %(prog)s --url https://instagram.com/creator --url https://x.com/creator
  %(prog)s --file urls.txt --output creators.csv
  %(prog)s --interactive
        """
    )
    
    parser.add_argument(
        "-u", "--url",
        action="append",
        help="Profile URL to extract (can be specified multiple times)"
    )
    
    parser.add_argument(
        "-f", "--file",
        help="File containing URLs (one per line)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Output CSV filename"
    )
    
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="Run in interactive mode"
    )
    
    parser.add_argument(
        "--no-selenium",
        action="store_true",
        help="Disable Selenium (use requests only, limited functionality)"
    )
    
    parser.add_argument(
        "--no-dedupe",
        action="store_true",
        help="Disable deduplication"
    )
    
    parser.add_argument(
        "--append",
        help="Append to existing CSV file"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    parser.add_argument(
        "--log-file",
        action="store_true",
        help="Enable logging to file"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if args.log_file:
        log_file = setup_file_logging()
        logger.info(f"Logging to: {log_file}")
    
    ensure_directories()
    
    use_selenium = not args.no_selenium
    deduplicate = not args.no_dedupe

    append_path = None
    if args.append:
        if os.path.isabs(args.append):
            append_path = args.append
        else:
            candidate_in_output = os.path.join(OUTPUT_DIR, args.append)
            if os.path.exists(candidate_in_output):
                append_path = candidate_in_output
            else:
                append_path = args.append
    
    if args.interactive:
        interactive_mode(use_selenium=use_selenium)
        return
    
    records = []
    
    if args.file:
        records = extract_from_file(args.file, use_selenium=use_selenium, deduplicate=False)
    
    if args.url:
        url_records = extract_multiple_urls(args.url, use_selenium=use_selenium, deduplicate=False)
        records.extend(url_records)
    
    if not records and not args.interactive:
        print("No URLs provided. Use --url, --file, or --interactive.")
        print("Run with --help for usage information.")
        parser.print_help()
        return

    if append_path and os.path.exists(append_path):
        try:
            backup_path = append_path + "." + datetime.now().strftime("%Y%m%d_%H%M%S") + ".bak"
            shutil.copy2(append_path, backup_path)
            logger.info(f"Backup created: {backup_path}")
        except Exception as e:
            logger.warning(f"Failed to create backup for {append_path}: {e}")

        existing = sanitize_records(load_existing_csv(append_path))
        records = existing + records
        logger.info(f"Appending to {len(existing)} existing record(s)")
    
    if deduplicate and records:
        original_count = len(records)
        records = deduplicate_creators(records)
        logger.info(f"Final record count: {len(records)} (deduplicated from {original_count})")

    records = sanitize_records(records)
    
    print_summary(records)

    if args.output:
        filepath = export_to_csv(records, filename=args.output)
    elif append_path:
        filepath = export_to_csv(
            records,
            filename=os.path.basename(append_path),
            output_dir=os.path.dirname(append_path),
        )
    else:
        filepath = export_to_csv(records)

    print(f"[OK] Exported {len(records)} record(s) to: {filepath}")


if __name__ == "__main__":
    main()
