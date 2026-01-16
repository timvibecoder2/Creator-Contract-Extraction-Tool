"""
YouTube channel extractor for contact information.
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
from urllib.parse import urlparse, parse_qs, unquote

from utils.validators import extract_emails, extract_phones, validate_url
from utils.data_cleaner import clean_text, create_empty_record

logger = logging.getLogger(__name__)


def parse_youtube_redirect(url: str) -> str:
    """
    Parse YouTube redirect URL to extract actual destination.
    
    YouTube wraps external links in redirect URLs like:
    https://www.youtube.com/redirect?...&q=https%3A%2F%2Fexample.com
    
    Args:
        url: YouTube redirect URL or regular URL
        
    Returns:
        Actual destination URL
    """
    if not url:
        return url
    
    if "youtube.com/redirect" in url:
        try:
            parsed = urlparse(url)
            params = parse_qs(parsed.query)
            if "q" in params:
                return unquote(params["q"][0])
        except Exception:
            pass
    
    return url


class YouTubeExtractor:
    """Extract contact information from YouTube channels."""
    
    def __init__(self, use_selenium: bool = True):
        """
        Initialize YouTube extractor.
        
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
    
    def _normalize_channel_url(self, url: str) -> str:
        """
        Normalize YouTube URL to channel about page.
        
        Args:
            url: YouTube URL
            
        Returns:
            Normalized about page URL
        """
        url = url.rstrip("/")
        
        if "/about" in url:
            return url
        
        if "/@" in url:
            base = url.split("/@")[0] + "/@" + url.split("/@")[1].split("/")[0]
            return f"{base}/about"
        elif "/channel/" in url:
            channel_id = url.split("/channel/")[1].split("/")[0].split("?")[0]
            return f"https://www.youtube.com/channel/{channel_id}/about"
        elif "/c/" in url:
            custom_name = url.split("/c/")[1].split("/")[0].split("?")[0]
            return f"https://www.youtube.com/c/{custom_name}/about"
        elif "/user/" in url:
            username = url.split("/user/")[1].split("/")[0].split("?")[0]
            return f"https://www.youtube.com/user/{username}/about"
        
        return url + "/about"
    
    def _extract_with_selenium(self, url: str) -> Dict[str, Any]:
        """
        Extract data using Selenium for JavaScript-rendered content.
        
        Args:
            url: YouTube channel URL
            
        Returns:
            Extracted data dictionary
        """
        self._init_selenium()
        
        record = create_empty_record()
        record["YouTube URL"] = url.replace("/about", "")
        record["Source Platform"] = "YouTube"
        
        try:
            about_url = self._normalize_channel_url(url)
            self.driver.get(about_url)
            time.sleep(3)
            
            try:
                title = self.driver.title
                if " - YouTube" in title:
                    record["Creator Name"] = title.replace(" - YouTube", "").strip()
            except Exception:
                pass
            
            if not record["Creator Name"]:
                try:
                    channel_name = self.driver.find_element(By.CSS_SELECTOR, "#channel-name, #text.ytd-channel-name, yt-formatted-string.ytd-channel-name")
                    if channel_name.text:
                        record["Creator Name"] = clean_text(channel_name.text)
                except Exception:
                    pass
            
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, "html.parser")
            
            description_selectors = [
                "yt-attributed-string#description",
                "#description-container",
                "yt-formatted-string#description",
                "[id*='description']",
            ]
            
            description_text = ""
            for selector in description_selectors:
                elements = soup.select(selector)
                for elem in elements:
                    description_text += " " + elem.get_text()
            
            scripts = soup.find_all("script")
            for script in scripts:
                if script.string and "description" in script.string.lower():
                    description_text += " " + script.string
            
            emails = extract_emails(description_text)
            if emails:
                record["Email"] = "; ".join(emails[:3])
            
            links = soup.find_all("a", href=True)
            for link in links:
                href = link.get("href", "")
                
                for platform, pattern in MONETIZATION_PATTERNS.items():
                    if re.search(pattern, href, re.IGNORECASE):
                        if platform == "patreon" and not record["Patreon Link"]:
                            record["Patreon Link"] = href
                        elif not record["Other Contact"]:
                            record["Other Contact"] = href
                        else:
                            record["Other Contact"] += f"; {href}"
                
                actual_url = parse_youtube_redirect(href)
                
                if "instagram.com" in actual_url and not record["Instagram URL"]:
                    record["Instagram URL"] = actual_url
                elif ("twitter.com" in actual_url or "x.com" in actual_url) and not record["X URL"]:
                    record["X URL"] = actual_url
                elif self._is_personal_website(actual_url) and not record["Website"]:
                    record["Website"] = actual_url
            
            try:
                links_section = self.driver.find_elements(By.CSS_SELECTOR, "#links-section a, #link-list-container a")
                for link in links_section:
                    href = link.get_attribute("href") or ""
                    self._process_link(href, record)
            except Exception:
                pass
            
        except Exception as e:
            logger.error(f"Selenium extraction failed for {url}: {e}")
        
        return record
    
    def _extract_with_requests(self, url: str) -> Dict[str, Any]:
        """
        Extract data using requests (fallback method).
        
        Args:
            url: YouTube channel URL
            
        Returns:
            Extracted data dictionary
        """
        record = create_empty_record()
        record["YouTube URL"] = url.replace("/about", "")
        record["Source Platform"] = "YouTube"
        
        try:
            about_url = self._normalize_channel_url(url)
            response = self.session.get(about_url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, "html.parser")
            
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text()
                if " - YouTube" in title:
                    record["Creator Name"] = title.replace(" - YouTube", "").strip()
            
            meta_desc = soup.find("meta", {"name": "description"})
            if meta_desc:
                description = meta_desc.get("content", "")
                emails = extract_emails(description)
                if emails:
                    record["Email"] = "; ".join(emails[:3])
            
            full_text = soup.get_text()
            emails = extract_emails(full_text)
            if emails and not record["Email"]:
                record["Email"] = "; ".join(emails[:3])
            
            phones = extract_phones(full_text)
            if phones:
                record["Phone"] = "; ".join(phones[:2])
            
        except Exception as e:
            logger.error(f"Requests extraction failed for {url}: {e}")
        
        return record
    
    def _process_link(self, href: str, record: Dict[str, Any]) -> None:
        """Process a link and update record."""
        if not href:
            return
        
        actual_url = parse_youtube_redirect(href)
        
        for platform, pattern in MONETIZATION_PATTERNS.items():
            if re.search(pattern, actual_url, re.IGNORECASE):
                if platform == "patreon" and not record["Patreon Link"]:
                    record["Patreon Link"] = actual_url
                return
        
        if "instagram.com" in actual_url and not record["Instagram URL"]:
            record["Instagram URL"] = actual_url
        elif ("twitter.com" in actual_url or "x.com" in actual_url) and not record["X URL"]:
            record["X URL"] = actual_url
        elif self._is_personal_website(actual_url) and not record["Website"]:
            record["Website"] = actual_url
    
    def _is_personal_website(self, url: str) -> bool:
        """Check if URL appears to be a personal website."""
        if not url or len(url) < 5:
            return False
        
        if not url.startswith(("http://", "https://")):
            return False
        
        excluded_domains = [
            "youtube.com", "youtubekids.com", "instagram.com", "twitter.com", "x.com",
            "facebook.com", "tiktok.com", "patreon.com", "ko-fi.com",
            "buymeacoffee.com", "gumroad.com", "paypal.com", "paypal.me",
            "linktr.ee", "linktree.com", "bit.ly", "t.co", "google.com",
        ]
        
        url_lower = url.lower()
        return not any(domain in url_lower for domain in excluded_domains)
    
    def extract(self, url: str) -> Dict[str, Any]:
        """
        Extract contact information from YouTube channel.
        
        Args:
            url: YouTube channel URL
            
        Returns:
            Creator record dictionary
        """
        logger.info(f"Extracting YouTube channel: {url}")
        
        if self.use_selenium:
            record = self._extract_with_selenium(url)
        else:
            record = self._extract_with_requests(url)
        
        record["Data Collected"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        time.sleep(DELAY_BETWEEN_REQUESTS)
        
        return record
    
    def extract_batch(self, urls: List[str]) -> List[Dict[str, Any]]:
        """
        Extract contact information from multiple YouTube channels.
        
        Args:
            urls: List of YouTube channel URLs
            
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
                error_record["YouTube URL"] = url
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
