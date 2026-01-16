"""
X (Twitter) profile extractor for contact information.
"""

import re
import time
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

import requests
from bs4 import BeautifulSoup

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

from config import (
    DEFAULT_HEADERS,
    REQUEST_TIMEOUT,
    DELAY_BETWEEN_REQUESTS,
    SELENIUM_HEADLESS,
    SELENIUM_PAGE_LOAD_TIMEOUT,
    SELENIUM_IMPLICIT_WAIT,
    MONETIZATION_PATTERNS,
)
from utils.validators import extract_emails, extract_phones, validate_url, extract_username_from_url
from utils.data_cleaner import clean_text, create_empty_record

logger = logging.getLogger(__name__)


class XExtractor:
    """Extract contact information from X (Twitter) profiles."""
    
    def __init__(self, use_selenium: bool = True):
        """
        Initialize X extractor.
        
        Args:
            use_selenium: Use Selenium for JavaScript rendering (recommended)
        """
        self.use_selenium = use_selenium and SELENIUM_AVAILABLE
        self.driver = None
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
    
    def _init_selenium(self) -> None:
        """Initialize Selenium WebDriver."""
        if self.driver is not None:
            return
        
        options = Options()
        if SELENIUM_HEADLESS:
            options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument(f"user-agent={DEFAULT_HEADERS['User-Agent']}")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        self.driver.set_page_load_timeout(SELENIUM_PAGE_LOAD_TIMEOUT)
        self.driver.implicitly_wait(SELENIUM_IMPLICIT_WAIT)
    
    def _close_selenium(self) -> None:
        """Close Selenium WebDriver."""
        if self.driver:
            self.driver.quit()
            self.driver = None
    
    def _normalize_profile_url(self, url: str) -> str:
        """
        Normalize X/Twitter URL to profile page.
        
        Args:
            url: X/Twitter URL
            
        Returns:
            Normalized profile URL
        """
        url = url.rstrip("/")
        
        if not url.startswith("http"):
            url = "https://" + url
        
        url = url.replace("twitter.com", "x.com")
        
        username = extract_username_from_url(url, "x")
        if username:
            return f"https://x.com/{username}"
        
        return url
    
    def _extract_with_selenium(self, url: str) -> Dict[str, Any]:
        """
        Extract data using Selenium for JavaScript-rendered content.
        
        Args:
            url: X profile URL
            
        Returns:
            Extracted data dictionary
        """
        self._init_selenium()
        
        record = create_empty_record()
        profile_url = self._normalize_profile_url(url)
        record["X URL"] = profile_url
        record["Source Platform"] = "X"
        
        try:
            self.driver.get(profile_url)
            time.sleep(4)
            
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, "html.parser")
            
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text()
                if "(" in title and ")" in title:
                    name_match = re.search(r"^([^(]+)\s*\(", title)
                    if name_match:
                        record["Creator Name"] = clean_text(name_match.group(1))
                elif " / X" in title:
                    record["Creator Name"] = title.split(" / X")[0].strip()
                elif " on X:" in title:
                    record["Creator Name"] = title.split(" on X:")[0].strip()
            
            if not record["Creator Name"]:
                username = extract_username_from_url(profile_url, "x")
                if username:
                    record["Creator Name"] = username
            
            meta_desc = soup.find("meta", {"name": "description"})
            if not meta_desc:
                meta_desc = soup.find("meta", {"property": "og:description"})
            
            if meta_desc:
                description = meta_desc.get("content", "")
                
                emails = extract_emails(description)
                if emails:
                    record["Email"] = "; ".join(emails[:3])
                
                phones = extract_phones(description)
                if phones:
                    record["Phone"] = "; ".join(phones[:2])
            
            bio_selectors = [
                "[data-testid='UserDescription']",
                "div[data-testid='UserDescription'] span",
                "[class*='ProfileHeaderCard-bio']",
            ]
            
            bio_text = ""
            for selector in bio_selectors:
                try:
                    elements = soup.select(selector)
                    for elem in elements:
                        bio_text += " " + elem.get_text()
                except Exception:
                    pass
            
            if bio_text:
                emails = extract_emails(bio_text)
                if emails and not record["Email"]:
                    record["Email"] = "; ".join(emails[:3])
                
                phones = extract_phones(bio_text)
                if phones and not record["Phone"]:
                    record["Phone"] = "; ".join(phones[:2])
            
            website_selectors = [
                "[data-testid='UserUrl'] a",
                "[data-testid='UserProfileHeader_Items'] a",
                "a[href*='t.co']",
            ]
            
            for selector in website_selectors:
                try:
                    elements = soup.select(selector)
                    for elem in elements:
                        href = elem.get("href", "")
                        displayed_url = elem.get_text()
                        
                        if displayed_url and not displayed_url.startswith("http"):
                            displayed_url = "https://" + displayed_url
                        
                        if displayed_url and self._is_personal_website(displayed_url):
                            if not record["Website"]:
                                record["Website"] = displayed_url
                        
                        self._process_link(href, record)
                        if displayed_url != href:
                            self._process_link(displayed_url, record)
                except Exception:
                    pass
            
            links = soup.find_all("a", href=True)
            for link in links:
                href = link.get("href", "")
                self._process_link(href, record)
            
            full_text = soup.get_text()
            if not record["Email"]:
                emails = extract_emails(full_text)
                if emails:
                    record["Email"] = "; ".join(emails[:3])
            
            try:
                pinned_tweet = soup.select_one("[data-testid='tweet']")
                if pinned_tweet:
                    pinned_text = pinned_tweet.get_text()
                    emails = extract_emails(pinned_text)
                    if emails and not record["Email"]:
                        record["Email"] = "; ".join(emails[:3])
                    
                    pinned_links = pinned_tweet.find_all("a", href=True)
                    for link in pinned_links:
                        href = link.get("href", "")
                        self._process_link(href, record)
            except Exception:
                pass
            
        except Exception as e:
            logger.error(f"Selenium extraction failed for {url}: {e}")
        
        return record
    
    def _extract_with_requests(self, url: str) -> Dict[str, Any]:
        """
        Extract data using requests (limited functionality).
        
        Args:
            url: X profile URL
            
        Returns:
            Extracted data dictionary
        """
        record = create_empty_record()
        profile_url = self._normalize_profile_url(url)
        record["X URL"] = profile_url
        record["Source Platform"] = "X"
        
        try:
            response = self.session.get(profile_url, timeout=REQUEST_TIMEOUT)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")
                
                title_tag = soup.find("title")
                if title_tag:
                    title = title_tag.get_text()
                    if "(" in title:
                        name_match = re.search(r"^([^(]+)\s*\(", title)
                        if name_match:
                            record["Creator Name"] = clean_text(name_match.group(1))
                
                meta_desc = soup.find("meta", {"name": "description"})
                if not meta_desc:
                    meta_desc = soup.find("meta", {"property": "og:description"})
                
                if meta_desc:
                    description = meta_desc.get("content", "")
                    emails = extract_emails(description)
                    if emails:
                        record["Email"] = "; ".join(emails[:3])
            else:
                logger.warning(f"X returned status {response.status_code} for {url}")
                username = extract_username_from_url(profile_url, "x")
                if username:
                    record["Creator Name"] = username
                    
        except Exception as e:
            logger.error(f"Requests extraction failed for {url}: {e}")
            username = extract_username_from_url(profile_url, "x")
            if username:
                record["Creator Name"] = username
        
        return record
    
    def _process_link(self, href: str, record: Dict[str, Any]) -> None:
        """Process a link and update record."""
        if not href or href.startswith("#") or href.startswith("javascript"):
            return
        
        if "t.co/" in href:
            return
        
        for platform, pattern in MONETIZATION_PATTERNS.items():
            if re.search(pattern, href, re.IGNORECASE):
                if platform == "patreon" and not record["Patreon Link"]:
                    record["Patreon Link"] = href
                elif not record.get("Other Contact"):
                    record["Other Contact"] = href
                else:
                    if href not in record["Other Contact"]:
                        record["Other Contact"] += f"; {href}"
                return
        
        if "youtube.com" in href and not record["YouTube URL"]:
            record["YouTube URL"] = href
        elif "instagram.com" in href and not record["Instagram URL"]:
            record["Instagram URL"] = href
        elif self._is_personal_website(href) and not record["Website"]:
            record["Website"] = href
    
    def _is_personal_website(self, url: str) -> bool:
        """Check if URL appears to be a personal website."""
        excluded_domains = [
            "youtube.com", "instagram.com", "twitter.com", "x.com",
            "facebook.com", "tiktok.com", "patreon.com", "ko-fi.com",
            "buymeacoffee.com", "gumroad.com", "paypal.com", "paypal.me",
            "linktr.ee", "linktree.com", "bit.ly", "t.co",
        ]
        
        url_lower = url.lower()
        return not any(domain in url_lower for domain in excluded_domains)
    
    def extract(self, url: str) -> Dict[str, Any]:
        """
        Extract contact information from X profile.
        
        Args:
            url: X profile URL
            
        Returns:
            Creator record dictionary
        """
        logger.info(f"Extracting X profile: {url}")
        
        if self.use_selenium:
            record = self._extract_with_selenium(url)
        else:
            record = self._extract_with_requests(url)
        
        record["Data Collected"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        time.sleep(DELAY_BETWEEN_REQUESTS)
        
        return record
    
    def extract_batch(self, urls: List[str]) -> List[Dict[str, Any]]:
        """
        Extract contact information from multiple X profiles.
        
        Args:
            urls: List of X profile URLs
            
        Returns:
            List of creator records
        """
        records = []
        
        for url in urls:
            try:
                record = self.extract(url)
                records.append(record)
                logger.info(f"Extracted: {record.get('Creator Name', 'Unknown')}")
            except Exception as e:
                logger.error(f"Failed to extract {url}: {e}")
                error_record = create_empty_record()
                error_record["X URL"] = url
                error_record["Other Contact"] = f"Error: {str(e)}"
                records.append(error_record)
        
        return records
    
    def close(self) -> None:
        """Clean up resources."""
        self._close_selenium()
        self.session.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
