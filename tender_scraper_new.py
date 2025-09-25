# -*- coding: utf-8 -*-
"""
Production Vietnamese Tender Scraper
Scrapes tender data from https://tender.vietsov.com.vn/Pages/Home.aspx
Implements advanced text node parsing for Vietnamese tender announcements

Features:
- Advanced text node parsing for 'Thời gian bán HSMT từ: ... đến: ...' patterns
- Vietnamese datetime parsing with SA/CH (AM/PM) support
- Accent normalization for keyword matching
- UTC+7 timezone handling
- Dynamic daily filtering and keyword-based filtering
- Outputs: organized tender data for production use
"""

import re
import json
import sys
import time
import unicodedata
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

# Configuration
TENDER_URL = "https://tender.vietsov.com.vn/Pages/Home.aspx"

# VSP Data folder organization
VSP_DATA_DIR = "vsp_data"
DATA_DIR = "data"

# VSP data files in vsp_data folder - only keep what backend actually uses
OUTPUT_VSP_ALL = f"{VSP_DATA_DIR}/vsp_tenders_all.json"      # Used by backend for VSP daily
OUTPUT_VSP_TODAY = f"{VSP_DATA_DIR}/vsp_tenders_today.json"  # Legacy compatible format
OUTPUT_VSP_KEYWORDS = f"{VSP_DATA_DIR}/vsp_tenders_keywords.json"  # Used by backend for filter keywords

# Backend integration files in data directory
OUTPUT_VSP_DAILY = f"{DATA_DIR}/vsp_daily_data.json"           # Main VSP data
OUTPUT_COMBINED = f"{DATA_DIR}/combined_data.json"             # Combined data for backend
OUTPUT_LATEST_RESULTS = f"{DATA_DIR}/latest_results.json"      # Latest results format

# Regex patterns for tender code extraction (DV- or VT- prefixes)
TENDER_CODE_PATTERN = re.compile(r"\b(?:(DV|VT)-[0-9A-Za-z./-]+)", re.UNICODE)

# Regex for time range extraction from Vietnamese text
TIME_RANGE_PATTERN = re.compile(
    r"Thời\s*gia?n\s*bán\s*HSMT\s*từ:\s*(.*?)\s*đến:\s*(.*)",
    re.IGNORECASE | re.UNICODE,
)

# Date pattern for fallback extraction
DATE_PATTERN = re.compile(r"(\d{1,2}/\d{1,2}/\d{4})")

# Keywords for filtering (specific projects and technical terms only)
SEARCH_KEYWORDS = [
    "Kình Ngư Trắng Nam", "KNT", "KNTN",      # Specific project names
    "Thiên Nga Hải Âu", "TNHA",              # Specific project names
    "liên lạc", "telecom", "điện thoại",      # Communication technology
    "CCTV", "Radio", "truyền dẫn",            # Technical equipment
    "fire", "báo cháy"                        # Safety systems
    # Removed: "vietsovpetro", "việt nga" (too broad - matches all company references)
]

def get_vietnam_timezone():
    """Get Vietnam timezone (UTC+7)"""
    return timezone(timedelta(hours=7))

def normalize_vietnamese_text(text: str) -> str:
    """
    Normalize Vietnamese text by removing accents and converting to lowercase
    Used for accent-insensitive keyword matching
    """
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    return text.lower()

# Pre-normalize keywords for efficient matching
NORMALIZED_KEYWORDS = [normalize_vietnamese_text(keyword) for keyword in SEARCH_KEYWORDS]

def fetch_webpage_content(url: str, max_retries: int = 3, timeout: int = 20) -> str:
    """
    Fetch webpage content with retry mechanism and proper headers
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "vi,vi-VN;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1"
    }
    
    last_error = None
    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            
            # Ensure proper encoding
            if response.encoding is None:
                response.encoding = response.apparent_encoding or "utf-8"
            
            return response.text
            
        except Exception as error:
            last_error = error
            if attempt < max_retries - 1:
                print(f"Attempt {attempt + 1} failed, retrying in 1 second...")
                time.sleep(1.0)
    
    raise SystemExit(f"Failed to fetch webpage after {max_retries} attempts: {last_error}")

def extract_tender_code(text: str) -> Optional[str]:
    """
    Extract tender code starting with DV- or VT- from text
    """
    if not text:
        return None
    
    match = TENDER_CODE_PATTERN.search(text)
    if not match:
        return None
    
    code = match.group(0).strip()
    # Clean up trailing punctuation
    return code.rstrip(").,;")

def parse_time_range_from_text(text_content) -> Optional[Tuple[str, str]]:
    """
    Parse time range from Vietnamese text containing 'Thời gian bán HSMT từ: ... đến: ...'
    Returns tuple of (start_time, end_time) as raw strings if found, None otherwise
    """
    # Handle both string and BeautifulSoup text nodes
    if isinstance(text_content, str):
        raw_text = " ".join(text_content.split())
    else:
        raw_text = ""
    
    # Search for time pattern in the text
    match = TIME_RANGE_PATTERN.search(raw_text)
    
    # If not found and we have a BeautifulSoup node, try parent element
    if not match and hasattr(text_content, "parent"):
        parent_text = " ".join(text_content.parent.get_text(separator=" ").split())
        match = TIME_RANGE_PATTERN.search(parent_text)
    
    if not match:
        return None
    
    start_time = match.group(1).strip()
    end_time = match.group(2).strip()
    
    return start_time, end_time

def parse_vietnamese_datetime(datetime_str: str) -> Optional[datetime]:
    """
    Parse Vietnamese datetime string with various formats
    Supports: 'dd/mm/yyyy HH:MM:SS SA/CH' and variations
    Returns datetime object with Vietnam timezone
    """
    if not datetime_str:
        return None
    
    # Clean and normalize the string
    clean_str = datetime_str.strip()
    
    # Convert Vietnamese AM/PM indicators to English
    clean_str = clean_str.replace(" SA", " AM").replace(" CH", " PM")
    clean_str = clean_str.replace("sa", " AM").replace("ch", " PM")
    
    # Try different datetime patterns
    datetime_patterns = [
        "%d/%m/%Y %I:%M:%S %p",  # 12-hour with seconds
        "%d/%m/%Y %I:%M %p",     # 12-hour without seconds
        "%d/%m/%Y %H:%M:%S",     # 24-hour with seconds
        "%d/%m/%Y %H:%M",        # 24-hour without seconds
        "%d/%m/%Y",              # Date only
    ]
    
    for pattern in datetime_patterns:
        try:
            dt = datetime.strptime(clean_str, pattern)
            # Add Vietnam timezone
            return dt.replace(tzinfo=get_vietnam_timezone())
        except ValueError:
            continue
    
    return None

def is_same_date_vietnam(datetime_str: str, target_date: datetime) -> bool:
    """
    Check if datetime string represents the same date as target_date
    Uses Vietnam timezone and includes fallback date extraction
    """
    # Try full datetime parsing first
    parsed_dt = parse_vietnamese_datetime(datetime_str)
    if parsed_dt:
        return parsed_dt.date() == target_date.date()
    
    # Fallback: extract date using regex
    date_match = DATE_PATTERN.search(datetime_str or "")
    if date_match:
        day_str, month_str, year_str = date_match.group(1).split("/")
        try:
            fallback_date = datetime(
                int(year_str), int(month_str), int(day_str), 
                tzinfo=get_vietnam_timezone()
            )
            return fallback_date.date() == target_date.date()
        except ValueError:
            return False
    
    return False

def extract_tender_data(html_content: str) -> List[Dict[str, Optional[str]]]:
    """
    Extract tender data from HTML using text node parsing approach
    """
    soup = BeautifulSoup(html_content, "lxml")
    
    # Find all text nodes containing time information
    time_text_nodes = soup.find_all(
        string=lambda text: isinstance(text, str) and "Thời" in text and "HSMT" in text
    )
    
    tender_records = []
    processed_records = set()  # Prevent duplicates
    
    for text_node in time_text_nodes:
        # Parse time range from the text node
        time_range = parse_time_range_from_text(text_node)
        if not time_range:
            continue
        
        start_time, end_time = time_range
        
        # Find the closest preceding <a> tag for the tender title
        title_link = text_node.find_previous("a")
        title = None
        
        if title_link and title_link.get_text(strip=True):
            title = title_link.get_text(strip=True)
        else:
            # Fallback: look for title in nearby block elements
            title_element = text_node.find_previous(["p", "div", "li", "span"])
            if title_element:
                title = title_element.get_text(strip=True)
        
        if not title:
            continue
        
        # Create unique key to prevent duplicates
        record_key = (title, start_time, end_time)
        if record_key in processed_records:
            continue
        processed_records.add(record_key)
        
        # Extract tender code from title
        tender_code = extract_tender_code(title)
        
        # Create tender record
        tender_record = {
            "ma_tbmht": tender_code,
            "noi_dung": title,
            "thoi_gian_sua_tbmht": start_time,
            "thoi_diem_dong_thau": end_time,
        }
        
        tender_records.append(tender_record)
    
    return tender_records

def filter_today_tenders(tenders: List[Dict[str, Optional[str]]], today: datetime) -> List[Dict[str, Optional[str]]]:
    """
    Filter tenders that were POSTED today (Vietnam timezone) - based on posting date only
    """
    today_tenders = []
    
    for tender in tenders:
        # Only check posting date (thoi_gian_sua_tbmht), not closing date
        start_time = tender.get("thoi_gian_sua_tbmht") or ""
        
        # Check if posting date matches today
        if is_same_date_vietnam(start_time, today):
            today_tenders.append(tender)
    
    return today_tenders

def matches_keywords(tender: Dict[str, Optional[str]]) -> bool:
    """
    Check if tender matches any of the predefined keywords
    Uses accent-insensitive matching
    """
    # Combine tender content and code for searching
    search_text = " ".join([
        tender.get("noi_dung") or "",
        tender.get("ma_tbmht") or ""
    ])
    
    # Normalize for comparison
    normalized_text = normalize_vietnamese_text(search_text)
    
    # Check if any keyword is contained in the text
    return any(keyword in normalized_text for keyword in NORMALIZED_KEYWORDS)

def filter_keyword_tenders(tenders: List[Dict[str, Optional[str]]]) -> List[Dict[str, Optional[str]]]:
    """
    Filter tenders that match predefined keywords
    """
    return [tender for tender in tenders if matches_keywords(tender)]

def save_json_file(filepath: str, data) -> None:
    """
    Save data to JSON file with proper Unicode handling
    """
    # Ensure directory exists
    import os
    directory = os.path.dirname(filepath)
    if directory:  # Only create directory if filepath has a directory component
        os.makedirs(directory, exist_ok=True)
    
    with open(filepath, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

def convert_to_backend_format(tenders: List[Dict[str, Optional[str]]], source: str = "vietsov_tender") -> List[Dict]:
    """
    Convert tender data from our format to backend-expected format
    """
    backend_data = []
    
    for tender in tenders:
        # Map our field names to backend expected names
        backend_tender = {
            "ma_tbmt": tender.get("ma_tbmht") or "",  # ma_tbmht -> ma_tbmt
            "noi_dung": tender.get("noi_dung") or "",
            "ngay_dang_tai": tender.get("thoi_gian_sua_tbmht") or "",  # start time -> posting date
            "ngay_dong_thau": tender.get("thoi_diem_dong_thau") or "",  # end time -> closing date
            "source": source,
            "source_url": source
        }
        backend_data.append(backend_tender)
    
    return backend_data

def convert_to_latest_results_format(tenders: List[Dict[str, Optional[str]]], source: str = "vietsov_tender") -> Dict:
    """
    Convert tender data to latest_results.json format expected by backend
    """
    backend_tenders = []
    
    for tender in tenders:
        # Convert to full backend format with all expected fields
        backend_tender = {
            "ma_tbmt": tender.get("ma_tbmht") or "",
            "noi_dung": tender.get("noi_dung") or "",
            "ben_moi_thau": "Liên doanh Việt-Nga Vietsovpetro",
            "chu_dau_tu": "Vietsovpetro", 
            "thoi_diem_dong_thau": tender.get("thoi_diem_dong_thau") or "",
            "thoi_gian_sua_tbmt": tender.get("thoi_gian_sua_tbmht") or "",
            "source_keyword": f"vietsov ({source})",
            "source_url": source
        }
        backend_tenders.append(backend_tender)
    
    return {
        "results": backend_tenders,
        "total": len(backend_tenders),
        "source": "tender.vietsov.com.vn",
        "last_updated": datetime.now(get_vietnam_timezone()).isoformat(),
        "extraction_method": "text_node_parsing"
    }

def main():
    """
    Main execution function
    """
    print("Starting Vietnamese tender scraper...")
    print(f"Fetching data from: {TENDER_URL}")
    
    # Fetch webpage content
    html_content = fetch_webpage_content(TENDER_URL)
    print("Successfully fetched webpage content")
    
    # Extract all tender data
    all_tenders = extract_tender_data(html_content)
    print(f"Extracted {len(all_tenders)} tender records")
    
    # Get current date in Vietnam timezone
    vietnam_now = datetime.now(get_vietnam_timezone())
    print(f"Vietnam current date: {vietnam_now.strftime('%d/%m/%Y')}")
    
    # Filter today's tenders
    today_tenders = filter_today_tenders(all_tenders, vietnam_now)
    print(f"Found {len(today_tenders)} tenders for today")
    
    # Filter keyword-matched tenders
    keyword_tenders = filter_keyword_tenders(all_tenders)
    print(f"Found {len(keyword_tenders)} tenders matching keywords")
    
    # Save only the files actually used by backend (no duplicates)
    save_json_file(OUTPUT_VSP_ALL, all_tenders)        # Backend loads this for VSP daily
    save_json_file(OUTPUT_VSP_TODAY, today_tenders)    # Legacy compatible format
    save_json_file(OUTPUT_VSP_KEYWORDS, keyword_tenders)  # Backend loads this for filter keywords
    
    # Save backend integration files
    print("Converting data for backend integration...")
    
    # Convert to backend format
    backend_all = convert_to_backend_format(all_tenders, "vietsov_all")
    backend_today = convert_to_backend_format(today_tenders, "vietsov_today") 
    backend_keywords = convert_to_backend_format(keyword_tenders, "vietsov_keywords")
    
    # Save VSP daily data (main source for backend) - Use TODAY's tenders for VSP tab
    save_json_file(OUTPUT_VSP_DAILY, backend_today)
    
    # Save combined data (for multi-source aggregation)
    save_json_file(OUTPUT_COMBINED, backend_keywords)  # Use keyword matches for combined
    
    # Save latest results format
    latest_results = convert_to_latest_results_format(all_tenders, "vietsov_primary")
    save_json_file(OUTPUT_LATEST_RESULTS, latest_results)
    
    print(f"Saved VSP data files (no duplicates):")
    print(f"  All tenders: {OUTPUT_VSP_ALL} (used by backend for VSP daily)")
    print(f"  Today's tenders: {OUTPUT_VSP_TODAY} (legacy format)")
    print(f"  Keywords: {OUTPUT_VSP_KEYWORDS} (used by backend for filter keywords)")
    print(f"Backend Integration:")
    print(f"  VSP Daily Data: {OUTPUT_VSP_DAILY} ({len(backend_today)} records) - TODAY'S TENDERS ONLY")
    print(f"  Combined Data: {OUTPUT_COMBINED} ({len(backend_keywords)} records)")
    print(f"  Latest Results: {OUTPUT_LATEST_RESULTS} ({len(all_tenders)} records)")
    
    # Display sample data for verification (only if run manually, not from monitoring)
    import os
    is_monitoring = os.environ.get('SCRAPER_MONITORING_MODE', 'false').lower() == 'true'
    
    if not is_monitoring:
        print("\n" + "="*60)
        for label, tender_list in [
            ("ALL TENDERS", all_tenders), 
            ("TODAY'S TENDERS", today_tenders), 
            ("KEYWORD TENDERS", keyword_tenders)
        ]:
            print(f"\n{label} (showing first 2 records):")
            for i, tender in enumerate(tender_list[:2], 1):
                try:
                    # Safe printing - avoid Vietnamese characters that cause encoding issues
                    tender_safe = {
                        "ma_tbmht": tender.get("ma_tbmht", "N/A"),
                        "record_length": len(str(tender.get("noi_dung", ""))),
                        "dates": f"{tender.get('thoi_gian_sua_tbmht', 'N/A')[:10]} to {tender.get('thoi_diem_dong_thau', 'N/A')[:10]}"
                    }
                    print(f"  {i}. {tender_safe}")
                except UnicodeEncodeError:
                    print(f"  {i}. [Tender with Unicode content - encoding skipped]")
    else:
        print("Sample data display skipped in monitoring mode")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nScraping interrupted by user")
        sys.exit(0)
    except Exception as error:
        print(f"Error occurred: {error}", file=sys.stderr)
        sys.exit(1)
