# -*- coding: utf-8 -*-
"""
Backend API for tender search from tender.vietsov.com.vn
Provides search functionality using the production vietsov scraper with text node parsing
"""

import re
import os
import time
import asyncio
import random
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
import hashlib
import json

# Helper function for timestamped logging
def log_with_timestamp(message: str, level: str = "INFO"):
    """Print a message with timestamp in the format: YYYY-MM-DD HH:MM:SS - backend - LEVEL - message"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{timestamp} - backend - {level} - {message}")

app = FastAPI(title="Tender Search API", version="1.0.0")

# Enable CORS for frontend and browser extension
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"]
)

@app.on_event("startup")
async def startup_event():
    """Start monitoring automatically when server starts"""
    log_with_timestamp("🚀 Server starting up...")
    
    # Load previous comparison data if exists
    global previous_results
    comparison_data = load_json_data(COMPARISON_DATA_FILE)
    if comparison_data.get("previous_results"):
        previous_results = comparison_data["previous_results"]
        log_with_timestamp(f"📥 Loaded {len(previous_results)} previous results for comparison")
    else:
        log_with_timestamp("📝 No previous comparison data found, starting fresh")
    
    log_with_timestamp("🔄 Starting automatic monitoring system...")

    # Log weekend status and scraping frequency decision at startup
    if is_weekend():
        log_with_timestamp(f"🌙 WEEKEND DETECTED: Today is {datetime.now().strftime('%A')} - scraping ONCE per day (24 hours)")
    else:
        log_with_timestamp(f"📅 WEEKDAY DETECTED: Today is {datetime.now().strftime('%A')} - scraping every 8-12 minutes (randomized)")

    result = await start_monitoring_async()
    if result["status"] == "started":
        log_with_timestamp("✅ Monitoring system started automatically")
    else:
        print(f"⚠️ Monitoring system status: {result['status']}")

@app.on_event("shutdown")
async def shutdown_event():
    """Stop monitoring when server shuts down"""
    print("🛑 Server shutting down...")
    if monitoring_active:
        print("🔄 Stopping monitoring system...")
        result = stop_monitoring()
        if result["status"] == "stopped":
            print("✅ Monitoring system stopped")
        else:
            print(f"⚠️ Monitoring stop status: {result['status']}")

# Base URL for search  
# NEW: Using tender.vietsov.com.vn as primary source via new scraper
TENDER_PRIMARY_URL = "https://tender.vietsov.com.vn/Pages/Home.aspx"

# Output files for tender data - JSON format only (cleaned up - removed legacy dauthau.asia files)
OUTPUT_FILES = {
    "vietsovpetro_direct": "data/vsp_daily_data.json",       # Direct Vietsovpetro search
    "combined": "data/combined_data.json"
}

# Additional output files
OUTPUT_JSON = OUTPUT_FILES["combined"]  # Main JSON output file

# Headers to avoid being blocked
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119 Safari/537.36",
    "Accept-Language": "vi,vi-VN;q=0.9,en;q=0.8",
}

# Monitoring system variables
monitoring_active = False
monitoring_task = None
previous_results = []
change_alerts = []
last_check_time = None
monitoring_keywords = [
    "Kình Ngư Trắng Nam", "KNT", "KNTN",      # Specific project names
    "Thiên Nga Hải Âu", "TNHA",              # Specific project names
    "liên lạc", "telecom", "điện thoại",      # Communication technology
    "CCTV", "radio", "truyền dẫn",            # Technical equipment
    "fire", "báo cháy",                       # Safety systems
    "microwave"                               # Microwave technology
    # Removed: "Liên doanh Việt-Nga Vietsovpetro" (too broad - matches all company references)
]
MONITORING_INTERVAL = 600  # Base interval: 600 seconds (10 minutes) - will be randomized between 8-12 minutes

def is_weekend():
    """Check if today is Saturday or Sunday"""
    today = datetime.now()
    return today.weekday() >= 5  # 5 = Saturday, 6 = Sunday

def get_monitoring_interval():
    """Get appropriate monitoring interval based on whether it's a weekend"""
    if is_weekend():
        # Weekend: Once per day (24 hours = 86400 seconds)
        return 86400  # 24 hours
    else:
        # Weekday: Randomized 8-12 minutes (480-720 seconds)
        return random.randint(480, 720)

# Persistent storage files
COMPARISON_DATA_FILE = "data/comparison_data.json"
LATEST_RESULTS_FILE = "data/latest_results.json"
# BASELINE_COUNT_FILE = "data/baseline_count.json"  # REMOVED: Unused baseline tracking (functions never called)
FILTER_KEYWORDS_TRACKING_FILE = "data/filter_keywords_tracking.json"

def clean_text(s: str) -> str:
    """Clean and normalize text"""
    s = re.sub(r"\s+", " ", s or "").strip()
    return s

# REMOVED: Unused baseline functions - never called anywhere in the codebase
# def load_baseline_data():
# def save_baseline_data(data):

def load_filter_keywords_tracking():
    """Load filter keywords tracking data from file"""
    try:
        if os.path.exists(FILTER_KEYWORDS_TRACKING_FILE):
            with open(FILTER_KEYWORDS_TRACKING_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Check if we need to reset for a new day
            today = datetime.now().date().isoformat()
            if data.get("date") != today:
                print(f"📅 New day detected, resetting tracking: {data.get('date')} → {today}")
                return reset_filter_keywords_tracking_for_new_day(data)
                
            return data
    except Exception as e:
        print(f"⚠️ Error loading filter keywords tracking data: {e}")
    
    # Create default tracking data for today
    today = datetime.now().date().isoformat()
    yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
    
    return {
        "date": today,
        "number_of_filter_keywords_items": 0,
        "yesterday_baseline": 0,
        "number_of_displayed_badge_today": 0,
        "baseline_set_time": None,
        "last_updated": None,
        "daily_updates": [],
        "reset_info": {
            "last_reset_date": today,
            "auto_reset_enabled": True,
            "reset_hour": 6
        },
        "historical_data": {
            yesterday: {
                "final_count": 0,
                "badge_count": 0,
                "last_updated": None
            }
        }
    }

def save_filter_keywords_tracking(data):
    """Save filter keywords tracking data to file"""
    try:
        os.makedirs(os.path.dirname(FILTER_KEYWORDS_TRACKING_FILE), exist_ok=True)
        with open(FILTER_KEYWORDS_TRACKING_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"⚠️ Error saving filter keywords tracking data: {e}")
        return False

def reset_filter_keywords_tracking_for_new_day(old_data=None):
    """Reset tracking data for a new day, preserving yesterday's FINAL count as baseline"""
    today = datetime.now().date().isoformat()
    yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
    
    # Get yesterday's FINAL count from old data if available
    yesterday_final_count = 0
    if old_data and old_data.get("date"):
        # Use the FINAL count from yesterday (the last count recorded that day)
        yesterday_final_count = old_data.get("number_of_filter_keywords_items", 0)
        old_date = old_data.get("date")
        
        print(f"📅 New day reset: {old_date} final count was {yesterday_final_count}")
        
        # Store yesterday's data in historical data
        historical_data = old_data.get("historical_data", {})
        historical_data[old_date] = {
            "final_count": yesterday_final_count,
            "badge_count": old_data.get("number_of_displayed_badge_today", 0),
            "last_updated": old_data.get("last_updated"),
            "daily_updates_count": len(old_data.get("daily_updates", []))
        }
        
        # Keep only last 7 days of historical data
        dates_to_keep = []
        for i in range(7):
            date_to_keep = (datetime.now().date() - timedelta(days=i)).isoformat()
            dates_to_keep.append(date_to_keep)
        
        historical_data = {k: v for k, v in historical_data.items() if k in dates_to_keep}
    else:
        historical_data = {}
        yesterday_final_count = 0  # First day: no previous data, so baseline is 0
        print(f"📅 First day setup: No previous data found, baseline will be 0")
    
    new_data = {
        "date": today,
        "number_of_filter_keywords_items": 0,  # Will be updated with first check
        "yesterday_baseline": yesterday_final_count,  # Yesterday's FINAL count
        "number_of_displayed_badge_today": 0,
        "baseline_set_time": datetime.now().isoformat(),
        "last_updated": datetime.now().isoformat(),
        "daily_updates": [],
        "reset_info": {
            "last_reset_date": today,
            "auto_reset_enabled": True,
            "reset_hour": 6,
            "baseline_explanation": f"Baseline is yesterday's final count: {yesterday_final_count}"
        },
        "historical_data": historical_data
    }
    
    # Save the new data
    save_filter_keywords_tracking(new_data)
    print(f"✅ Filter keywords tracking reset for {today}")
    print(f"📊 Yesterday's final count (new baseline): {yesterday_final_count}")
    print(f"🏷️ Badge will show: current_count - {yesterday_final_count}")
    
    return new_data

def update_filter_keywords_tracking(current_count, is_badge_shown=False):
    """Update filter keywords tracking with current count"""
    try:
        # Load current tracking data
        tracking_data = load_filter_keywords_tracking()
        
        # Update current count and timestamp
        tracking_data["number_of_filter_keywords_items"] = current_count
        tracking_data["last_updated"] = datetime.now().isoformat()
        
        # Update badge count if badge is being shown
        if is_badge_shown:
            tracking_data["number_of_displayed_badge_today"] = current_count - tracking_data["yesterday_baseline"]
        
        # Add to daily updates log
        current_time = datetime.now().strftime("%H:%M:%S")
        update_entry = {
            "time": current_time,
            "count": current_count,
            "badge_shown": is_badge_shown,
            "new_items": current_count - tracking_data["yesterday_baseline"]
        }
        
        # Keep only last 24 updates per day
        tracking_data["daily_updates"].append(update_entry)
        tracking_data["daily_updates"] = tracking_data["daily_updates"][-24:]
        
        # Save updated data
        save_filter_keywords_tracking(tracking_data)
        
        return tracking_data
        
    except Exception as e:
        print(f"⚠️ Error updating filter keywords tracking: {e}")
        return None

def get_filter_keywords_badge_info():
    """Get badge information for filter keywords based on baseline comparison"""
    try:
        tracking_data = load_filter_keywords_tracking()
        current_count = tracking_data["number_of_filter_keywords_items"]
        yesterday_baseline = tracking_data["yesterday_baseline"]
        
        new_items_count = max(0, current_count - yesterday_baseline)
        
        return {
            "current_count": current_count,
            "yesterday_baseline": yesterday_baseline,
            "new_items_count": new_items_count,
            "badge_should_show": new_items_count > 0,
            "badge_number": new_items_count,
            "tracking_date": tracking_data["date"],
            "last_updated": tracking_data["last_updated"],
            "baseline_was_updated": tracking_data.get("baseline_set_time") is not None
        }
        
    except Exception as e:
        print(f"⚠️ Error getting filter keywords badge info: {e}")
        return {
            "current_count": 0,
            "yesterday_baseline": 0,
            "new_items_count": 0,
            "badge_should_show": False,
            "badge_number": 0,
            "tracking_date": datetime.now().date().isoformat(),
            "last_updated": None,
            "baseline_was_updated": False,
            "error": str(e)
        }

# REMOVED: Unused baseline functions - never called anywhere in the codebase
# def update_daily_count(current_count):
# def get_baseline_info(current_count):

def normalize_space(s: str) -> str:
    """Normalize spaces for consistent text processing"""
    s = re.sub(r"\s+", " ", s, flags=re.UNICODE)
    # Remove leading decoration characters
    s = s.lstrip("_–-• ").strip()
    return s

# Pattern matching for tender codes
RE_IB = re.compile(r"^\(?\s*IB\d{10}(?:-\d+)?\s*\)?$", flags=re.I)
RE_DVN = re.compile(r"^\(?\s*DVN[-A-Z0-9/_.()]+?\s*\)?$", flags=re.I)

def is_code_line(s: str) -> bool:
    """Check if a line is a tender code"""
    return bool(RE_IB.match(s)) or bool(RE_DVN.match(s))

def find_tbmt_table(soup: BeautifulSoup):
    """Find table with TBMT headers for tender data extraction"""
    for table in soup.select("table"):
        ths = [th.get_text(strip=True).upper() for th in table.select("thead th")]
        if not ths:
            ths = [th.get_text(strip=True).upper() for th in table.select("tr th")]
        if {"GÓI THẦU", "NGÀY ĐĂNG TẢI", "ĐÓNG THẦU"} <= set(ths):
            idx = {name: ths.index(name) for name in ["GÓI THẦU", "NGÀY ĐĂNG TẢI", "ĐÓNG THẦU"]}
            return table, idx
    return None, None

def extract_ten_goi(td) -> str:
    """Extract tender package name from table cell"""
    raw = td.get_text(separator="\n", strip=True)
    lines = [normalize_space(ln) for ln in raw.split("\n") if ln.strip()]

    # Remove code lines
    cand = [ln for ln in lines if ln and not is_code_line(ln)]

    # Prioritize lines with lowercase/Vietnamese characters
    cand_lower = [ln for ln in cand if re.search(r"[a-zà-ỹ]", ln, flags=re.IGNORECASE)]
    if cand_lower:
        # Choose longest line to avoid fragments like "/3164)"
        return max(cand_lower, key=len)

    # Fallback: choose longest remaining line
    return max(cand, key=len) if cand else ""

# regex nhận diện mã TBMT kiểu IB2500330944-02 (đuôi -02 có/không đều được)
RE_IB_ANYWHERE = re.compile(r"IB\d{10}(?:-\d+)?", flags=re.I)

def extract_ma_tbmt(td) -> str:
    """Trích mã TBMT (IB...) từ cột GÓI THẦU (ưu tiên text, fallback href/thẻ con)"""
    text = td.get_text(" ", strip=True)
    m = RE_IB_ANYWHERE.search(text)
    if m:
        return m.group(0).upper()
    # Fallback: tìm trong href/title của các thẻ a
    for a in td.select("a[href]"):
        src = (a.get_text(" ", strip=True) or "") + " " + (a.get("href") or "") + " " + (a.get("title") or "")
        m = RE_IB_ANYWHERE.search(src)
        if m:
            return m.group(0).upper()
    return ""

# Removed: scrape_to_json_ab_style function - no longer using dauthau.asia URLs

def save_json_tender_data(data: List[Dict], filename: str) -> bool:
    """Save tender data to JSON file in vietsov scraper format"""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"Error saving tender data to {filename}: {e}")
        return False

def load_json_tender_data(filename: str) -> List[Dict]:
    """Load tender data from JSON file in vietsov scraper format"""
    try:
        if not os.path.exists(filename):
            return []
        
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Validate structure
        if isinstance(data, list):
            return data
        else:
            print(f"Invalid JSON structure in {filename}, expected list")
            return []
            
    except Exception as e:
        print(f"Error loading tender data from {filename}: {e}")
        return []

# Removed TXT extraction functions - using JSON extraction only

# Removed fetch_titles_ab_style - using JSON extraction only

def get_vietnam_current_date():
    """Get current date in Vietnam timezone (UTC+7)"""
    from datetime import timezone, timedelta
    vietnam_tz = timezone(timedelta(hours=7))
    vietnam_now = datetime.now(vietnam_tz)
    return vietnam_now.date()

def get_vietnam_current_time():
    """Get current datetime in Vietnam timezone (UTC+7)"""
    from datetime import timezone, timedelta
    vietnam_tz = timezone(timedelta(hours=7))
    return datetime.now(vietnam_tz)

def is_scraping_allowed():
    """Check if scraping is allowed based on current time (8AM-8PM Vietnam time)"""
    vietnam_time = get_vietnam_current_time()
    current_hour = vietnam_time.hour
    
    # Allow scraping between 8AM (8) and 8PM (20)
    is_allowed = 8 <= current_hour < 20
    
    if not is_allowed:
        next_allowed = vietnam_time.replace(hour=8, minute=0, second=0, microsecond=0)
        if current_hour >= 20:
            # After 8PM, next allowed time is 8AM tomorrow
            next_allowed += timedelta(days=1)
        
        time_until_allowed = next_allowed - vietnam_time
        hours_until = int(time_until_allowed.total_seconds() // 3600)
        minutes_until = int((time_until_allowed.total_seconds() % 3600) // 60)
        
        print(f"🕐 Scraping not allowed at {vietnam_time.strftime('%H:%M:%S')} (Vietnam time)")
        print(f"⏰ Scraping hours: 8AM-8PM | Next allowed in {hours_until}h {minutes_until}m")
        return False
    
    print(f"✅ Scraping allowed at {vietnam_time.strftime('%H:%M:%S')} (Vietnam time)")
    return True

def filter_tenders_by_today(tenders: List[Dict]) -> List[Dict]:
    """Filter tenders to show only tenders posted today - using thoi_gian_sua_tbmht only"""
    vietnam_today = get_vietnam_current_date()
    today_str = vietnam_today.strftime("%d/%m/%Y")
    
    filtered_tenders = []
    log_with_timestamp(f"📅 Filtering tenders for POSTING DATE today: {today_str} (Vietnam timezone)")
    
    for tender in tenders:
        # ONLY check posting date - handle both vietsov scraper and backend field names
        posting_date = tender.get("thoi_gian_sua_tbmt", "") or tender.get("thoi_gian_sua_tbmht", "")
        
        # Check if posting date contains today's date
        if today_str in posting_date:
            filtered_tenders.append(tender)
            log_with_timestamp(f"✅ Posted today: {tender.get('ma_tbmt', 'N/A')} - {posting_date}")
    
    log_with_timestamp(f"📊 Found {len(filtered_tenders)} tenders POSTED today from {len(tenders)} total")
    log_with_timestamp(f"📋 Filter criteria: Only posting date (thoi_gian_sua_tbmt/thoi_gian_sua_tbmht) = {today_str}")
    return filtered_tenders

def fetch_from_new_scraper(data_type: str = "all") -> List[Dict]:
    """Fetch tender data from the new vietsov scraper instead of old URLs"""
    try:
        # Determine which file to load based on data_type
        if data_type == "today":
            # For today: get fresh data from all tenders and filter by current date
            log_with_timestamp("📅 VSP Daily: Loading fresh data and filtering by today's date")
            source_file = "vsp_data/vsp_tenders_all.json"  # Load all data first
            apply_today_filter = True
        elif data_type == "keywords":
            source_file = "vsp_data/vsp_tenders_keywords.json"   # Use vietsov scraper keywords file
            apply_today_filter = False
        else:
            source_file = "data/latest_results.json"  # Contains all data in backend format
            apply_today_filter = False
            
        log_with_timestamp(f"📊 Loading data from new scraper: {source_file}")
        
        if os.path.exists(source_file):
            with open(source_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # Handle different data formats
            if isinstance(data, dict) and "results" in data:
                results = data["results"]
            elif isinstance(data, list):
                results = data
                
                # Convert vietsov scraper format to backend format if needed (for both keywords and today data)
                if results and "ma_tbmht" in results[0]:
                    log_with_timestamp(f"🔄 Converting vietsov scraper format to backend format for {data_type}")
                    converted_results = []
                    for item in results:
                        converted_item = {
                            "ma_tbmt": item.get("ma_tbmht", ""),
                            "noi_dung": item.get("noi_dung", ""),
                            "ben_moi_thau": "Liên doanh Việt-Nga Vietsovpetro",
                            "chu_dau_tu": "Vietsovpetro",
                            "thoi_diem_dong_thau": item.get("thoi_diem_dong_thau", ""),
                            "thoi_gian_sua_tbmt": item.get("thoi_gian_sua_tbmht", ""),
                            "source_keyword": f"vsp_{data_type} (vietsov_scraper)",
                            "source_url": "tender.vietsov.com.vn"
                        }
                        converted_results.append(converted_item)
                    results = converted_results
            else:
                print(f"⚠️ Unexpected data format in {source_file}")
                return []
                
            # Apply today filter if needed for VSP daily tab
            if apply_today_filter and results:
                results = filter_tenders_by_today(results)
                log_with_timestamp(f"🗓️ Applied today filter: {len(results)} tenders remain after filtering")
            
            log_with_timestamp(f"✅ Loaded {len(results)} entries from new scraper ({data_type})")
            return results
        else:
            log_with_timestamp(f"❌ New scraper data file not found: {source_file}")
            return []
            
    except Exception as e:
        print(f"❌ Error loading new scraper data: {e}")
        return []

def fetch_json_ab_style(url: str = None, exclude_sources: List[str] = None) -> List[Dict]:
    """Fetch tender data - NOW USES NEW SCRAPER as primary source"""
    print("🎯 Using NEW SCRAPER as primary data source (replacing dauthau.asia)")
    
    # Always use new scraper data instead of old URLs
    if exclude_sources and "vietsovpetro_direct" in exclude_sources:
        # For filter keywords (excluding VSP direct)
        return fetch_from_new_scraper("keywords")
    else:
        # For all other cases, return all data
        return fetch_from_new_scraper("all")

# Removed fetch_titles_from_single_url - using JSON extraction only

# Removed save_titles_to_file - using JSON format only

def save_json_data(data: dict, filename: str) -> bool:
    """Save data to JSON file with error handling"""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"Error saving JSON data to {filename}: {e}")
        return False

def load_json_data(filename: str) -> dict:
    """Load data from JSON file with error handling"""
    try:
        if not os.path.exists(filename):
            return {}
        
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        # Validate data structure
        if validate_json_data(data, filename):
            return data
        else:
            print(f"Invalid data structure in {filename}, returning empty dict")
            return {}
            
    except Exception as e:
        print(f"Error loading JSON data from {filename}: {e}")
        return {}

def validate_json_data(data: dict, filename: str) -> bool:
    """Validate JSON data structure based on file type"""
    try:
        if filename == LATEST_RESULTS_FILE:
            # Validate latest results structure
            required_fields = ['results', 'total', 'last_updated']
            if not all(field in data for field in required_fields):
                print(f"Missing required fields in {filename}: {required_fields}")
                return False
                
            if not isinstance(data['results'], list):
                print(f"'results' should be a list in {filename}")
                return False
                
            # Validate each result item
            for i, result in enumerate(data['results'][:5]):  # Check first 5 items
                if not validate_tender_item(result):
                    print(f"Invalid tender item at index {i} in {filename}")
                    return False
                    
        elif filename == COMPARISON_DATA_FILE:
            # Validate comparison data structure
            if 'previous_results' in data and not isinstance(data['previous_results'], list):
                print(f"'previous_results' should be a list in {filename}")
                return False
                
        return True
        
    except Exception as e:
        print(f"Error validating {filename}: {e}")
        return False

def validate_tender_item(item: dict) -> bool:
    """Validate individual tender item structure"""
    try:
        # Check if item is a dictionary
        if not isinstance(item, dict):
            return False
            
        # Check for essential fields
        essential_fields = ['ma_tbmt', 'noi_dung']
        if not all(field in item for field in essential_fields):
            return False
            
        # Check field types
        for field in essential_fields:
            if not isinstance(item[field], str):
                return False
                
        return True
        
    except Exception:
        return False

def _parse_posted_datetime(text: str) -> datetime:
    """Parse Vietnamese date/time like 'DD/MM/YYYY' or 'DD/MM/YYYY HH:MM'.

    Returns datetime.min if parsing fails so that missing/invalid dates
    naturally sort to the bottom when sorting descending.
    """
    try:
        if not isinstance(text, str):
            return datetime.min
        # Extract date
        m_date = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
        if not m_date:
            return datetime.min
        day = int(m_date.group(1))
        month = int(m_date.group(2))
        year = int(m_date.group(3))
        # Extract optional time
        m_time = re.search(r"(\d{1,2}):(\d{2})", text)
        hour = int(m_time.group(1)) if m_time else 0
        minute = int(m_time.group(2)) if m_time else 0
        return datetime(year, month, day, hour, minute)
    except Exception:
        return datetime.min

def _sort_results_by_posted_date_desc(results: List[Dict]) -> List[Dict]:
    """Return a new list sorted by 'thoi_gian_sua_tbmt' (Ngày đăng tải) desc."""
    try:
        return sorted(
            results,
            key=lambda r: _parse_posted_datetime(
                (r.get("thoi_gian_sua_tbmt") or r.get("ngay_dang_tai") or "").strip()
            ),
            reverse=True
        )
    except Exception:
        # Fallback to original order on any unexpected error
        return results

def deduplicate_results(results: List[Dict]) -> List[Dict]:
    """Remove duplicate results based on ma_tbmt (tender code)"""
    seen_codes = set()
    deduplicated_results = []
    
    for result in results:
        ma_tbmt = result.get('ma_tbmt', '').strip()
        if ma_tbmt and ma_tbmt not in seen_codes:
            seen_codes.add(ma_tbmt)
            deduplicated_results.append(result)
        elif not ma_tbmt:
            # Keep results without ma_tbmt but they won't be deduplicated
            deduplicated_results.append(result)
    
    return deduplicated_results

def clean_and_validate_results(results: List[Dict]) -> List[Dict]:
    """Clean and validate a list of tender results"""
    cleaned_results = []
    
    for result in results:
        if validate_tender_item(result):
            # Clean the result
            cleaned_result = {}
            
            # Clean and normalize text fields
            for field in ['ma_tbmt', 'noi_dung', 'ben_moi_thau', 'chu_dau_tu']:
                if field in result:
                    cleaned_result[field] = re.sub(r'\s+', ' ', str(result[field])).strip()
            
            # Copy other fields as-is
            for field in ['thoi_diem_dong_thau', 'thoi_gian_sua_tbmt', 'source_keyword']:
                if field in result:
                    cleaned_result[field] = result[field]
            
            # Ensure required fields exist
            cleaned_result.setdefault('ben_moi_thau', 'N/A')
            cleaned_result.setdefault('chu_dau_tu', 'N/A')
            cleaned_result.setdefault('thoi_diem_dong_thau', 'N/A')
            cleaned_result.setdefault('thoi_gian_sua_tbmt', 'N/A')
            cleaned_result.setdefault('source_keyword', 'Unknown')
            
            cleaned_results.append(cleaned_result)
        else:
            print(f"Skipping invalid tender item: {result}")
    
    return cleaned_results

def extract_tender_info(soup: BeautifulSoup) -> List[Dict]:
    """Extract tender information from the page"""
    tenders = []
    
    # Try table extraction first
    for tr in soup.select("table tr"):
        tds = tr.find_all("td")
        if not tds or len(tds) < 3:
            continue
        
        tender = {}
        
        # Extract tender code (ma_tbmt) and content from the combined text
        links = tds[0].find_all("a", href=True)
        for a in links:
            txt = clean_text(a.get_text())
            
            # Check if this text contains a tender code pattern followed by content
            code_match = re.match(r"^(IB\d{9,}-\d{2})\s+(.+)", txt)
            if code_match:
                tender["ma_tbmt"] = code_match.group(1)
                tender["noi_dung"] = code_match.group(2)
                break
            elif len(txt) > 10 and not tender.get("noi_dung"):
                # Fallback: if no code pattern found, use entire text as content
                tender["noi_dung"] = txt
        
        # Extract organization (ben_moi_thau) from column 2
        if len(tds) > 1:
            org_text = clean_text(tds[1].get_text())
            if org_text:
                tender["ben_moi_thau"] = org_text
                tender["chu_dau_tu"] = org_text  # Use same value for chu_dau_tu
        
        # Extract dates from column 3 or 4
        for i in range(2, len(tds)):
            date_text = clean_text(tds[i].get_text())
            # Look for date patterns
            date_match = re.search(r'(\d{1,2}/\d{1,2}/\d{4})', date_text)
            if date_match and "thoi_diem_dong_thau" not in tender:
                tender["thoi_diem_dong_thau"] = date_match.group(1)
            # Look for time patterns
            time_match = re.search(r'(\d{1,2}:\d{2})', date_text)
            if time_match and "thoi_gian_sua_tbmt" not in tender:
                tender["thoi_gian_sua_tbmt"] = f"{date_match.group(1) if date_match else ''} {time_match.group(1)}".strip()
        
        # Only add if we have at least tender code and content
        if tender.get("ma_tbmt") and tender.get("noi_dung"):
            # Fill missing fields with default values
            tender.setdefault("ben_moi_thau", "N/A")
            tender.setdefault("chu_dau_tu", tender.get("ben_moi_thau", "N/A"))
            tender.setdefault("thoi_diem_dong_thau", "N/A")
            tender.setdefault("thoi_gian_sua_tbmt", "N/A")
            tenders.append(tender)
    
    # If no table results, try card/div extraction
    if not tenders:
        for item in soup.select(".list-package-item, .package-item, .tender-item, .result-item"):
            tender = {}
            
            # Extract tender code
            code_elem = item.select_one(".package-code, .tender-code, a[href*='tbmt']")
            if code_elem:
                code_text = clean_text(code_elem.get_text())
                if re.match(r"^IB\d{9,}-\d{2}$", code_text):
                    tender["ma_tbmt"] = code_text
            
            # Extract title/content
            title_elem = item.select_one(".package-name, .tender-name, h3, h4")
            if title_elem:
                tender["noi_dung"] = clean_text(title_elem.get_text())
            
            # Extract organization
            org_elem = item.select_one(".organization, .company, .ben-moi-thau")
            if org_elem:
                org_text = clean_text(org_elem.get_text())
                tender["ben_moi_thau"] = org_text
                tender["chu_dau_tu"] = org_text
            
            # Extract dates
            date_elem = item.select_one(".date, .deadline, .closing-date")
            if date_elem:
                date_text = clean_text(date_elem.get_text())
                date_match = re.search(r'(\d{1,2}/\d{1,2}/\d{4})', date_text)
                if date_match:
                    tender["thoi_diem_dong_thau"] = date_match.group(1)
            
            if tender.get("ma_tbmt") and tender.get("noi_dung"):
                tender.setdefault("ben_moi_thau", "N/A")
                tender.setdefault("chu_dau_tu", tender.get("ben_moi_thau", "N/A"))
                tender.setdefault("thoi_diem_dong_thau", "N/A")
                tender.setdefault("thoi_gian_sua_tbmt", "N/A")
                tenders.append(tender)
    
    return tenders

def keyword_matches_in_content(keyword: str, tender: Dict) -> bool:
    """Check if keyword appears in tender content (case insensitive)"""
    search_fields = [
        tender.get('ma_tbmt', ''),
        tender.get('noi_dung', ''),
        tender.get('ben_moi_thau', ''),
        tender.get('chu_dau_tu', '')
    ]
    
    combined_text = ' '.join(search_fields).lower()
    keyword_lower = keyword.lower()
    
    return keyword_lower in combined_text

def search_tenders(keyword: str) -> List[Dict]:
    """Search for tenders by keyword - NOW USES NEW SCRAPER DATA"""
    try:
        print(f"🎯 Searching NEW SCRAPER data for keyword: '{keyword}'")
        
        # Always use new scraper data instead of accessing URLs
        if keyword.lower() in ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]:
            # Use all data from new scraper for Vietsovpetro keywords
            all_tenders = fetch_from_new_scraper("all")
        else:
            # Use keyword-filtered data for other searches
            all_tenders = fetch_from_new_scraper("keywords")
        
        # Count actual matches in content
        actual_matches = 0
        matched_codes = []
        for tender in all_tenders:
            if keyword_matches_in_content(keyword, tender):
                actual_matches += 1
                matched_codes.append(tender.get('ma_tbmt', 'N/A'))
            tender["source_keyword"] = f"{keyword} (new_scraper)"
            tender["source_url"] = "tender.vietsov.com.vn"
        
        # Enhanced logging - only show keywords with actual matches
        if actual_matches > 0:
            if actual_matches <= 3:
                print(f"✅ {keyword}: {actual_matches} -> {', '.join(matched_codes)}")
            else:
                print(f"✅ {keyword}: {actual_matches} -> {', '.join(matched_codes[:3])} ... +{actual_matches-3} more")
        # Note: No logging for 0 matches to keep logs clean
        
        return all_tenders
        
    except Exception as e:
        print(f"❌ Error searching new scraper data for keyword '{keyword}': {e}")
        return []

def load_results_from_file(filename: str = OUTPUT_JSON) -> List[Dict]:
    """Load results from JSON file - unified with load_results_from_json_file"""
    return load_results_from_json_file(filename)

def load_results_from_json_file(filename: str = OUTPUT_JSON) -> List[Dict]:
    """Load results from JSON file in vietsov scraper format and convert to backend format"""
    try:
        json_data = load_json_tender_data(filename)
        if not json_data:
            return []
        
        # Convert vietsov scraper format to backend format
        tenders = []
        for i, entry in enumerate(json_data, 1):
            # Use real ma_tbmt if available, otherwise generate ID
            ma_tbmt = entry.get("ma_tbmt", "").strip()
            if not ma_tbmt:
                ma_tbmt = f"JSON-{i:03d}"
                
            tender = {
                "ma_tbmt": ma_tbmt,                          # Use real tender code
                "noi_dung": entry.get("noi_dung", ""),
                "ben_moi_thau": "Liên doanh Việt-Nga Vietsovpetro",
                "chu_dau_tu": "Vietsovpetro",
                "thoi_diem_dong_thau": entry.get("ngay_dong_thau", "N/A"),
                "thoi_gian_sua_tbmt": entry.get("ngay_dang_tai", "N/A"),
                "source_keyword": f"JSON ({entry.get('source', 'Unknown')})",
                "source_url": entry.get("source_url", "Unknown")
            }
            tenders.append(tender)
        
        return tenders
        
    except Exception as e:
        print(f"Error loading results from JSON file '{filename}': {e}")
        return []

def convert_json_to_backend_format(json_entries: List[Dict]) -> List[Dict]:
    """Convert vietsov scraper JSON format to backend format for comparison"""
    backend_format = []
    for i, entry in enumerate(json_entries, 1):
        # Use real ma_tbmt if available, otherwise generate ID
        ma_tbmt = entry.get("ma_tbmt", "").strip()
        if not ma_tbmt:
            ma_tbmt = f"JSON-{i:03d}"
        
        backend_entry = {
            "ma_tbmt": ma_tbmt,                            # Use real tender code
            "noi_dung": entry.get("noi_dung", ""),
            "ben_moi_thau": "Liên doanh Việt-Nga Vietsovpetro", 
            "chu_dau_tu": "Vietsovpetro",
            "thoi_diem_dong_thau": entry.get("ngay_dong_thau", "N/A"),
            "thoi_gian_sua_tbmt": entry.get("ngay_dang_tai", "N/A"),
            "source_keyword": f"JSON ({entry.get('source', 'Unknown')})",
            "source_url": entry.get("source_url", "Unknown")
        }
        backend_format.append(backend_entry)
    return backend_format

def create_result_hash(tender: Dict) -> str:
    """Create a hash for a tender result to detect changes"""
    # Use key fields to create a unique identifier
    # Clean and normalize text to avoid false positives from whitespace differences
    ma_tbmt = re.sub(r'\s+', ' ', tender.get('ma_tbmt', '')).strip()
    noi_dung = re.sub(r'\s+', ' ', tender.get('noi_dung', '')).strip()
    ben_moi_thau = re.sub(r'\s+', ' ', tender.get('ben_moi_thau', '')).strip()
    
    key_fields = f"{ma_tbmt}|{noi_dung}|{ben_moi_thau}"
    return hashlib.md5(key_fields.encode('utf-8')).hexdigest()

def create_content_hash(tender: Dict) -> str:
    """Create a more detailed hash including all content for change detection"""
    # Include more fields for detailed comparison
    fields = {
        'ma_tbmt': re.sub(r'\s+', ' ', tender.get('ma_tbmt', '')).strip(),
        'noi_dung': re.sub(r'\s+', ' ', tender.get('noi_dung', '')).strip(),
        'ben_moi_thau': re.sub(r'\s+', ' ', tender.get('ben_moi_thau', '')).strip(),
        'chu_dau_tu': re.sub(r'\s+', ' ', tender.get('chu_dau_tu', '')).strip(),
        'thoi_diem_dong_thau': tender.get('thoi_diem_dong_thau', '').strip()
    }
    
    # Sort keys for consistent hashing
    content = '|'.join([f"{k}:{v}" for k, v in sorted(fields.items())])
    return hashlib.md5(content.encode('utf-8')).hexdigest()

def compare_results(new_results: List[Dict], old_results: List[Dict]) -> Dict:
    """Compare two sets of results and return detailed changes"""
    # Create both identity hashes (for tracking items) and content hashes (for detecting modifications)
    new_identity_hashes = {create_result_hash(r): r for r in new_results}
    old_identity_hashes = {create_result_hash(r): r for r in old_results}
    
    new_content_hashes = {create_result_hash(r): create_content_hash(r) for r in new_results}
    old_content_hashes = {create_result_hash(r): create_content_hash(r) for r in old_results}
    
    added = []
    removed = []
    modified = []
    unchanged = []
    
    # Find new results (items that exist in new but not in old)
    for hash_id, result in new_identity_hashes.items():
        if hash_id not in old_identity_hashes:
            added.append(result)
        elif hash_id in old_identity_hashes:
            # Item exists in both, check if content changed
            if new_content_hashes[hash_id] != old_content_hashes[hash_id]:
                modified.append({
                    'new': result,
                    'old': old_identity_hashes[hash_id],
                    'changes': _detect_field_changes(result, old_identity_hashes[hash_id])
                })
            else:
                unchanged.append(result)
    
    # Find removed results (items that exist in old but not in new)
    for hash_id, result in old_identity_hashes.items():
        if hash_id not in new_identity_hashes:
            removed.append(result)
    
    changes = {
        "added": added,
        "removed": removed,
        "modified": modified,
        "unchanged": unchanged,
        "total_new": len(new_results),
        "total_old": len(old_results),
        "has_changes": len(added) > 0 or len(removed) > 0 or len(modified) > 0,
        "summary": {
            "added_count": len(added),
            "removed_count": len(removed),
            "modified_count": len(modified),
            "unchanged_count": len(unchanged)
        }
    }
    
    return changes

def _detect_field_changes(new_item: Dict, old_item: Dict) -> Dict:
    """Detect which specific fields changed between two items"""
    changes = {}
    
    # Compare key fields
    key_fields = ['ma_tbmt', 'noi_dung', 'ben_moi_thau', 'chu_dau_tu', 'thoi_diem_dong_thau']
    
    for field in key_fields:
        old_value = re.sub(r'\s+', ' ', old_item.get(field, '')).strip()
        new_value = re.sub(r'\s+', ' ', new_item.get(field, '')).strip()
        
        if old_value != new_value:
            changes[field] = {
                'old': old_value,
                'new': new_value
            }
    
    return changes

async def monitor_results():
    """Background task to monitor for changes with randomized intervals (9-18 minutes)"""
    global previous_results, change_alerts, last_check_time
    
    # Log weekend status and scraping frequency decision
    if is_weekend():
        log_with_timestamp(f"🌙 WEEKEND DETECTED: Today is {datetime.now().strftime('%A')} - scraping ONCE per day (24 hours)")
    else:
        log_with_timestamp(f"📅 WEEKDAY DETECTED: Today is {datetime.now().strftime('%A')} - scraping every 8-12 minutes (randomized)")

    log_with_timestamp(f"🔄 Monitoring loop started! Will check every 9-18 minutes (randomized, base: {MONITORING_INTERVAL} seconds)")
    
    while monitoring_active:
        try:
            log_with_timestamp("🔄 Running automatic content update check with NEW SCRAPER...")
            
            # Anti-detection: Check if scraping is allowed based on time (8AM-8PM Vietnam time)
            if not is_scraping_allowed():
                log_with_timestamp("⏸️ Skipping scraping due to time restrictions (anti-detection)")
                # Wait for the next check with appropriate interval
                random_interval = get_monitoring_interval()
                if is_weekend():
                    next_check_time = datetime.now() + timedelta(seconds=random_interval)
                    log_with_timestamp(f"🌙 Weekend mode: Next monitoring check in {random_interval//3600}h {(random_interval%3600)//60}m at {next_check_time.strftime('%H:%M:%S')}")
                else:
                    next_check_time = datetime.now() + timedelta(seconds=random_interval)
                    log_with_timestamp(f"⏰ Next monitoring check in {random_interval//60}m {random_interval%60}s at {next_check_time.strftime('%H:%M:%S')}")
                await asyncio.sleep(random_interval)
                continue  # Skip to next iteration
            
            # Step 1: Run new scraper to get fresh data
            import subprocess
            import sys
            
            try:
                print("Auto-running new vietsov scraper...")
                # Set environment variable to suppress verbose output
                env = os.environ.copy()
                env['SCRAPER_MONITORING_MODE'] = 'true'
                
                result = subprocess.run(
                    [sys.executable, "tender_scraper_new.py"],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',  # Force UTF-8 encoding for Vietnamese text
                    errors='replace',  # Replace problematic characters instead of failing
                    env=env,  # Pass monitoring mode flag
                    timeout=30  # Shorter timeout for monitoring
                )
                
                if result.returncode == 0:
                    log_with_timestamp("✅ New scraper executed successfully during monitoring")
                    # Get fresh data from new scraper
                    all_json_data = fetch_from_new_scraper("keywords")  # Use keywords for monitoring
                else:
                    # Don't print the actual error message to avoid encoding issues
                    print(f"New scraper failed during monitoring (encoding issue avoided)")
                    all_json_data = fetch_from_new_scraper("keywords")  # Use cached data
                    
            except subprocess.TimeoutExpired:
                print("⚠️ New scraper timed out during monitoring, using cached data")
                all_json_data = fetch_from_new_scraper("keywords")
            except Exception as e:
                print(f"⚠️ Error running new scraper during monitoring: {e}")
                all_json_data = fetch_from_new_scraper("keywords")
            
            # Save data from new scraper (monitoring approach)
            if all_json_data:
                success_json = save_json_tender_data(all_json_data, OUTPUT_JSON)
                if success_json:
                    print(f"Automatically saved {len(all_json_data)} tender entries to {OUTPUT_JSON}")
                    # Skip printing Vietnamese content during monitoring to avoid encoding issues
                    print(f"  Monitoring: {len(all_json_data)} entries processed successfully")
                else:
                    print("Failed to save combined tender data to JSON file")
            else:
                print("⚠️ No data from new scraper this monitoring round")
            
            # Step 2: Get structured results - use JSON data if available, fallback to search
            current_results = []
            
            # Use fresh data from new scraper (already in backend format)
            if all_json_data:
                current_results = all_json_data.copy()  # Already in backend format from fetch_from_new_scraper
                log_with_timestamp(f"✅ Using fresh JSON data with {len(current_results)} entries (all items included, duplicates allowed with VSP)")
            else:
                # Fallback: try to load cached data
                current_results = fetch_from_new_scraper("keywords")
                log_with_timestamp(f"✅ Using cached scraper data with {len(current_results)} entries for comparison")
            
            # Clean and validate results
            current_results = clean_and_validate_results(current_results)
            
            # Step 3: Update filter keywords tracking with current count
            current_count = len(current_results)
            badge_info = get_filter_keywords_badge_info()
            is_badge_shown = badge_info["badge_should_show"]
            
            # Update tracking data
            tracking_data = update_filter_keywords_tracking(current_count, is_badge_shown)
            
            print(f"📊 Filter Keywords Tracking Update:")
            print(f"  - Current count: {current_count}")
            print(f"  - Yesterday baseline: {badge_info['yesterday_baseline']}")
            print(f"  - New items: {badge_info['new_items_count']}")
            print(f"  - Badge shown: {is_badge_shown}")
            
            # Step 4: Save latest results to JSON for API consistency with baseline info
            latest_data = {
                "results": current_results,
                "total": current_count,
                "last_updated": datetime.now().isoformat(),
                "source": "live_url_monitoring",
                "keywords": monitoring_keywords,
                "baseline_info": badge_info
            }
            save_json_data(latest_data, LATEST_RESULTS_FILE)
            
            # Step 5: Compare with previous results
            if previous_results:
                changes = compare_results(current_results, previous_results)
                
                if changes["has_changes"]:
                    # Record the change alert
                    alert = {
                        "timestamp": datetime.now().isoformat(),
                        "changes": changes,
                        "alert_type": "results_changed"
                    }
                    change_alerts.append(alert)
                    
                    # Keep only last 50 alerts
                    change_alerts = change_alerts[-50:]
                    
                    print("Changes detected:")
                    if changes["added"]:
                        print("Added tenders:")
                        for item in changes["added"]:
                            print(f"- {item.get('ma_tbmt', 'N/A')}: {item.get('noi_dung', 'N/A')} (From: {item.get('source_keyword', 'N/A')})")
                    if changes["removed"]:
                        print("Removed tenders:")
                        for item in changes["removed"]:
                            print(f"- {item.get('ma_tbmt', 'N/A')}: {item.get('noi_dung', 'N/A')} (From: {item.get('source_keyword', 'N/A')})")
                else:
                    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] No changes detected.")
            else:
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Monitoring initialized. No previous results to compare.")
            
            # Step 6: Save comparison data persistently
            previous_results = current_results.copy()
            last_check_time = datetime.now().isoformat()
            
            comparison_data = {
                "previous_results": previous_results,
                "last_check_time": last_check_time,
                "change_alerts": change_alerts[-10:]  # Save last 10 alerts
            }
            save_json_data(comparison_data, COMPARISON_DATA_FILE)
            
        except Exception as e:
            print(f"❌ Monitoring error: {e}")
            print(f"🔄 Continuing monitoring despite error...")
            import traceback
            traceback.print_exc()
            
            error_alert = {
                "timestamp": datetime.now().isoformat(),
                "error": str(e),
                "alert_type": "monitoring_error"
            }
            change_alerts.append(error_alert)
            change_alerts = change_alerts[-50:]
            
            # Add a small delay after error to prevent rapid error loops
            await asyncio.sleep(5)
        
        # Wait for the next check with appropriate interval
        random_interval = get_monitoring_interval()
        if is_weekend():
            next_check_time = datetime.now() + timedelta(seconds=random_interval)
            log_with_timestamp(f"🌙 Weekend mode: Next check scheduled in {random_interval//3600}h {(random_interval%3600)//60}m at {next_check_time.strftime('%H:%M:%S')}")
        else:
            next_check_time = datetime.now() + timedelta(seconds=random_interval)
            log_with_timestamp(f"⏰ Next check scheduled in {random_interval//60}m {random_interval%60}s at {next_check_time.strftime('%H:%M:%S')}")
        await asyncio.sleep(random_interval)

async def start_monitoring_async():
    """Start the monitoring background task (async version)"""
    global monitoring_active, monitoring_task
    
    if monitoring_active:
        return {"status": "already_running"}
    
    try:
        monitoring_active = True
        monitoring_task = asyncio.create_task(monitor_results())
        if is_weekend():
            print(f"🚀 Created monitoring task with weekend scheduling (once per day)")
            return {"status": "started", "interval": "once per day (weekend)"}
        else:
            print(f"🚀 Created monitoring task with randomized 8-12 minute intervals")
            return {"status": "started", "interval": "8-12 minutes (randomized)"}
    except Exception as e:
        print(f"❌ Failed to start monitoring: {e}")
        monitoring_active = False
        return {"status": "failed", "error": str(e)}

def start_monitoring():
    """Start the monitoring background task (sync wrapper)"""
    global monitoring_active, monitoring_task
    
    if monitoring_active:
        return {"status": "already_running"}
    
    try:
        monitoring_active = True
        monitoring_task = asyncio.create_task(monitor_results())
        interval_desc = "once per day (weekend)" if is_weekend() else "8-12 minutes (randomized)"
        return {"status": "started", "interval": interval_desc}
    except Exception as e:
        print(f"❌ Failed to start monitoring: {e}")
        monitoring_active = False
        return {"status": "failed", "error": str(e)}

def stop_monitoring():
    """Stop the monitoring background task"""
    global monitoring_active, monitoring_task
    
    if not monitoring_active:
        return {"status": "not_running"}
    
    monitoring_active = False
    if monitoring_task:
        monitoring_task.cancel()
    
    return {"status": "stopped"}

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Tender Search API - Enhanced with Multi-URL Support + New Vietsov Scraper",
        "version": "3.0.0",
        "primary_source": "tender.vietsov.com.vn (Production Vietsov Scraper)",
        "endpoints": {
            "/search": "Search for tenders by keyword",
            "/api/latest-results": "Get latest search results (NOW USES NEW SCRAPER as primary)",
            "/api/vietsov-tender": "Get data from NEW vietsov tender scraper (primary source)",
            "/api/run-vietsov-scraper": "Manually trigger the NEW vietsov tender scraper",
            "/api/file-results": "Get results from legacy text file format",
            "/api/json-results": "Get results from JSON file (legacy format)",
            "/api/results-by-source": "Get results organized by source for tab display",
            "/api/source/{source_name}": "Get results from specific source only",
            "/api/config": "Get configuration",
            "/api/user-ip": "Get user IP",
            "/api/monitoring/start": "Start monitoring",
            "/api/monitoring/stop": "Stop monitoring", 
            "/api/monitoring/status": "Get monitoring status",
            "/api/monitoring/alerts": "Get change alerts",
            "/api/extract-json": "Manually trigger NEW scraper (tender.vietsov.com.vn)",
            "/api/date-range": "Get current scraper information and Vietnam date",
            "/api/generate-urls": "Get scraper status (no longer generates URLs)",
            "/api/data-sync-status": "Check synchronization status between data sources",
            "/api/force-sync": "Force synchronization of all data sources",
            "/api/filter-keywords-tracking": "Get current filter keywords tracking data",
            "/api/filter-keywords-tracking/reset": "Reset filter keywords baseline for new day",
            "/api/filter-keywords-tracking/set-baseline": "Manually set the baseline count"
        },
        "improvements": {
            "new_scraper": "Uses tender.vietsov.com.vn with advanced text node parsing technique",
            "dynamic_daily_filtering": "VSP tab automatically shows only today's tenders",
            "authentic_data": "Real VT-/DV- tender codes from official source", 
            "vietnamese_datetime": "Proper SA/CH (AM/PM) handling",
            "keyword_filtering": "Accent-insensitive Vietnamese keyword matching",
            "no_url_dependency": "No longer dependent on external URL availability"
        },
        "new_scraper_info": {
            "primary_source": "tender.vietsov.com.vn",
            "scraper_file": "tender_scraper_new.py",
            "method": "text_node_parsing (production vietsov scraper)",
            "vietnam_timezone": "UTC+7",
            "auto_daily_updates": True,
            "data_files": ["vsp_data/vsp_tenders_all.json", "vsp_data/vsp_tenders_today.json", "vsp_data/vsp_tenders_keywords.json"],
            "scraper_type": "production_vietsov_scraper"
        }
    }

@app.get("/search")
async def search(keyword: str = Query(..., description="Search keyword")):
    """Search for tenders by keyword"""
    if not keyword:
        raise HTTPException(status_code=400, detail="Keyword is required")
    
    results = search_tenders(keyword)
    
    return {
        "keyword": keyword,
        "total": len(results),
        "results": results,
        "search_time": datetime.now().isoformat()
    }

@app.get("/api/latest-results")
async def get_latest_results(keywords: Optional[str] = Query(None, description="Comma-separated keywords"), force_fresh: bool = Query(False, description="Force fresh data from URL")):
    """Get latest search results for multiple keywords"""
    # Default keywords if none provided
    if not keywords:
        search_keywords = monitoring_keywords
    else:
        search_keywords = [k.strip() for k in keywords.split(",")]
    
    all_results = []
    data_source = "unknown"
    
    # Priority 1: Use new vietsov scraper data if available and recent
    if not force_fresh:
        # Check for new scraper data first
        vietsov_data_file = "data/latest_results.json"
        if os.path.exists(vietsov_data_file):
            try:
                with open(vietsov_data_file, "r", encoding="utf-8") as f:
                    vietsov_data = json.load(f)
                
                if vietsov_data.get("results") and vietsov_data.get("last_updated"):
                    last_updated = datetime.fromisoformat(vietsov_data["last_updated"])
                    time_diff = (datetime.now() - last_updated).total_seconds()
                    
                    if time_diff < 300:  # Less than 5 minutes old
                        # For filter keywords, use vsp_data/vsp_tenders_keywords.json instead
                        vietsovpetro_keywords = ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]
                        has_vietsovpetro_search = any(k.lower() in vietsovpetro_keywords for k in search_keywords)
                        
                        if has_vietsovpetro_search:
                            log_with_timestamp("🔍 Using Filter Keywords from vsp_data/vsp_tenders_keywords.json (vietsov_scraper) instead of latest_results")
                            all_results = fetch_from_new_scraper("keywords")
                            data_source = f"vsp_keywords_vietsov_file (fresh {int(time_diff)}s ago)"
                        else:
                            all_results = vietsov_data["results"]
                            data_source = f"vietsov_primary_scraper (fresh {int(time_diff)}s ago)"
                        print(f"🎯 Using NEW vietsov scraper data ({int(time_diff)}s old)")
                    else:
                        print(f"⚠️ Vietsov scraper data stale ({int(time_diff)}s), checking fallback")
            except Exception as e:
                print(f"Error reading vietsov scraper data: {e}")
        
        # Fallback: Use cached monitoring data if vietsov scraper unavailable
        if not all_results:
            latest_data = load_json_data(LATEST_RESULTS_FILE)
            if latest_data.get("results") and latest_data.get("last_updated"):
                try:
                    last_updated = datetime.fromisoformat(latest_data["last_updated"])
                    time_diff = (datetime.now() - last_updated).total_seconds()
                    
                    if time_diff < 30:  # Less than 30 seconds old for seamless auto-sync
                        all_results = latest_data["results"]
                        data_source = f"cached_monitoring_fallback (auto-sync fresh {int(time_diff)}s ago)"
                        print(f"📊 Using fallback cached monitoring data for auto-sync ({int(time_diff)}s old)")
                    else:
                        print(f"⚠️ Cached data stale ({int(time_diff)}s), fetching fresh data for auto-sync")
                except Exception as e:
                    print(f"Error parsing cached data timestamp: {e}")
    
    # Priority 2: Fetch fresh data from URL if no recent cached data or forced
    if not all_results or force_fresh:
        print("🔄 Fetching fresh data from URL...")
        
        # Anti-detection: Check if fresh scraping is allowed (8AM-8PM Vietnam time)
        if force_fresh and not is_scraping_allowed():
            print("⏸️ Fresh scraping blocked due to time restrictions (8AM-8PM only)")
            # Return cached data if available, otherwise empty results
            if all_results:
                log_with_timestamp("📁 Returning cached data instead")
            else:
                print("⚠️ No cached data available, returning empty results")
                return {
                    "results": [],
                    "total": 0,
                    "search_time": datetime.now().isoformat(),
                    "keywords": search_keywords,
                    "data_source": "blocked_by_time_restriction",
                    "is_fresh": False,
                    "force_fresh": force_fresh,
                    "message": "Scraping not allowed outside 8AM-8PM Vietnam time"
                }
        
        vietsovpetro_keywords = ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]
        has_vietsovpetro_search = any(k.lower() in vietsovpetro_keywords for k in search_keywords)
        
        if has_vietsovpetro_search:
            # For Filter Keywords: Use vsp_data/vsp_tenders_keywords.json from vietsov scraper
            log_with_timestamp("🔍 Loading Filter Keywords from vsp_data/vsp_tenders_keywords.json (vietsov_scraper)")
            combined_json_data = fetch_from_new_scraper("keywords")
            if combined_json_data:
                # Data is already converted to backend format in fetch_from_new_scraper
                all_results.extend(combined_json_data)
                
                data_source = f"vsp_keywords_vietsov_file ({len(combined_json_data)} records from vsp_data/vsp_tenders_keywords.json)"
                print(f"📊 Filter Keywords: {len(combined_json_data)} items from vsp_data/vsp_tenders_keywords.json")
            else:
                # Fallback to search_tenders for specific keywords (still no VSP)
                for keyword in search_keywords:
                    if keyword.lower() in vietsovpetro_keywords:
                        # Skip VSP keywords (VSP handled in separate tab)
                        continue
                    keyword_results = search_tenders(keyword)
                    all_results.extend(keyword_results)  # Remove [:3] limit - get all matching results
                data_source = "filter_keywords_fallback (VSP handled separately)"
            
            # Add other keywords if requested (non-VSP keywords only)
            for keyword in search_keywords:
                if keyword.lower() not in vietsovpetro_keywords:
                    keyword_results = search_tenders(keyword)
                    all_results.extend(keyword_results)  # Remove [:3] limit - get all matching results
        else:
            # Non-Vietsovpetro keywords
            for keyword in search_keywords:
                keyword_results = search_tenders(keyword)
                all_results.extend(keyword_results)  # Remove [:3] limit - get all matching results
            data_source = "fresh_url_scraping"
        
        # Clean and validate fresh results
        all_results = clean_and_validate_results(all_results)
        
        # Deduplicate results by ma_tbmt (tender code) to prevent duplicates from multiple keyword searches
        original_count = len(all_results)
        all_results = deduplicate_results(all_results)
        print(f"🔍 Deduplication: {original_count} → {len(all_results)} unique results after removing duplicates")
        
        # Show keyword match summary - only keywords with matches
        print(f"\n📊 KEYWORD MATCH SUMMARY:")
        keyword_summary = []
        total_matches = 0
        for keyword in search_keywords:
            actual_matches = 0
            for result in all_results:
                if keyword_matches_in_content(keyword, result):
                    actual_matches += 1
            if actual_matches > 0:  # Only include keywords with matches
                keyword_summary.append(f"{keyword}: {actual_matches}")
                total_matches += actual_matches
        
        if keyword_summary:
            print(f"   {' | '.join(keyword_summary)}")
            print(f"   Total content matches: {total_matches} (across {len(all_results)} unique tenders)")
        else:
            print(f"   No specific keyword matches found in content (showing all {len(all_results)} available results)")
        
        # Save fresh data for future requests
        fresh_data = {
            "results": all_results,
            "total": len(all_results),
            "last_updated": datetime.now().isoformat(),
            "source": "api_fresh_fetch",
            "keywords": search_keywords
        }
        save_json_data(fresh_data, LATEST_RESULTS_FILE)
    
    # Priority 3: Fallback to JSON file results if URL scraping fails
    if not all_results:
        print("⚠️ Fresh data failed, falling back to JSON file results")
        file_results = load_results_from_file(OUTPUT_JSON)
        if file_results:
            all_results = file_results
            data_source = "json_file_fallback"
    
    # Ensure results are sorted by Ngày đăng tải descending for Filter Keywords
    all_results = _sort_results_by_posted_date_desc(all_results)
    
    # Get filter keywords baseline information for badge logic
    current_count = len(all_results)
    baseline_info = get_filter_keywords_badge_info()
    
    # Update filter keywords tracking with current count
    is_badge_shown = baseline_info["badge_should_show"]
    update_filter_keywords_tracking(current_count, is_badge_shown)
    
    print(f"🔍 API Latest Results - Filter Keywords Tracking:")
    print(f"  - Current count: {current_count}")
    print(f"  - Yesterday baseline: {baseline_info['yesterday_baseline']}")
    print(f"  - New items count: {baseline_info['new_items_count']}")
    print(f"  - Badge should show: {is_badge_shown}")
    
    return {
        "results": all_results,
        "total": len(all_results),
        "search_time": datetime.now().isoformat(),
        "keywords": search_keywords,
        "data_source": data_source,
        "is_fresh": "fresh" in data_source or force_fresh,
        "force_fresh": force_fresh,
        "baseline_info": baseline_info
    }

@app.get("/api/file-results")
async def get_file_results():
    """Get results from JSON file (unified endpoint)"""
    file_results = load_results_from_file()
    
    return {
        "results": file_results,
        "total": len(file_results),
        "source": OUTPUT_JSON,
        "load_time": datetime.now().isoformat()
    }

@app.get("/api/json-results")
async def get_json_results():
    """Get results from the JSON file created using vietsov scraper"""
    json_results = load_results_from_json_file()
    
    # Also get raw JSON data in original format
    raw_json_data = load_json_tender_data(OUTPUT_JSON)
    
    return {
        "results": json_results,  # Converted to backend format
        "raw_json": raw_json_data,  # Original vietsov scraper format
        "total": len(json_results),
        "raw_total": len(raw_json_data),
        "source": OUTPUT_JSON,
        "load_time": datetime.now().isoformat(),
        "format_note": "results are converted to backend format, raw_json is original vietsov scraper format"
    }

@app.get("/api/results-by-source")
async def get_results_by_source():
    """Get results organized by source for tab display in frontend"""
    try:
        sources_data = {}
        # Removed: current_urls = get_vietsovpetro_urls() - no longer using old URLs
        
        # Get data from new scraper sources only
        new_scraper_sources = {
            "vietsovpetro_direct": "today",
            "filter_keywords": "keywords"
        }
        
        for source_name, data_type in new_scraper_sources.items():
            try:
                # Get data from new scraper
                json_data = fetch_from_new_scraper(data_type)
                backend_format = json_data.copy() if json_data else []
                
                # Load from individual file if available
                source_file = OUTPUT_FILES.get(source_name, f"data/vietsovpetro_tbmt_{source_name}.json")
                file_data = load_json_tender_data(source_file) if os.path.exists(source_file) else []
                file_backend_format = convert_json_to_backend_format(file_data) if file_data else []
                
                sources_data[source_name] = {
                    "name": source_name.replace('_', ' ').title(),
                    "live_results": backend_format,
                    "file_results": file_backend_format,
                    "live_count": len(backend_format),
                    "file_count": len(file_backend_format),
                    "raw_json": json_data,
                    "file_raw_json": file_data,
                    "source_file": source_file,
                    "last_checked": datetime.now().isoformat()
                }
                
            except Exception as e:
                sources_data[source_name] = {
                    "name": source_name.replace('_', ' ').title(),
                    "live_results": [],
                    "file_results": [],
                    "live_count": 0,
                    "file_count": 0,
                    "raw_json": [],
                    "file_raw_json": [],
                    "error": str(e),
                    "source_file": OUTPUT_FILES.get(source_name, "N/A"),
                    "last_checked": datetime.now().isoformat()
                }
        
        return {
            "sources": sources_data,
            "total_sources": len(sources_data),
            "available_tabs": [
                {"key": "vietsovpetro_direct", "label": "Vietsovpetro Direct", "icon": "fas fa-industry"}
            ],
            "last_updated": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "sources": {},
            "error": str(e),
            "total_sources": 0,
            "available_tabs": []
        }

@app.get("/api/source/{source_name}")
async def get_source_results(source_name: str):
    """Get results from a specific source only - NOW USES NEW SCRAPER ONLY"""
    try:
        # Define valid sources for new scraper system
        valid_sources = {
            "vietsovpetro_direct": "VSP Daily (Today's Tenders)",
            "filter_keywords": "Filter Keywords" 
        }
        
        if source_name not in valid_sources:
            return {
                "error": f"Source '{source_name}' no longer supported",
                "valid_sources": list(valid_sources.keys()),
                "message": "System now uses new scraper from tender.vietsov.com.vn only"
            }
        
        # For vietsovpetro_direct, use TODAY's data with dynamic date filtering
        if source_name == "vietsovpetro_direct":
            # Use dynamic today filtering - automatically shows only current day's tenders
            today_data = fetch_from_new_scraper("today")
            backend_format = today_data.copy() if today_data else []
            json_data = today_data.copy() if today_data else []
            
            vietnam_today = get_vietnam_current_date()
            today_display = vietnam_today.strftime("%d/%m/%Y")
            log_with_timestamp(f"📁 VSP tab using DYNAMIC TODAY's data ({today_display}): {len(today_data)} items")
            
        elif source_name == "filter_keywords":
            # Use keyword-filtered data
            keyword_data = fetch_from_new_scraper("keywords")
            backend_format = keyword_data.copy() if keyword_data else []
            json_data = keyword_data.copy() if keyword_data else []
            print(f"🔍 Filter keywords using data: {len(keyword_data)} items")
        
        # No file data needed - all from new scraper
        file_backend_format = backend_format.copy()
        file_data = json_data.copy()
        
        return {
            "source": source_name,
            "source_label": valid_sources[source_name],
            "live_results": backend_format,
            "file_results": file_backend_format,
            "live_count": len(backend_format),
            "file_count": len(file_backend_format),
            "raw_json": json_data,
            "file_raw_json": file_data,
            "source_file": "new_scraper_data",
            "last_checked": datetime.now().isoformat(),
            "scraper_info": {
                "primary_source": "tender.vietsov.com.vn",
                "method": "text_node_parsing",
                "vietnam_date": vietnam_today.strftime("%d/%m/%Y") if source_name == "vietsovpetro_direct" else "N/A",
                "filter_type": "posting_date_only" if source_name == "vietsovpetro_direct" else "keywords"
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        return {
            "source": source_name,
            "error": str(e),
            "live_results": [],
            "file_results": [],
            "live_count": 0,
            "file_count": 0
    }

@app.get("/api/config")
async def get_config():
    """Get configuration (for compatibility with frontend)"""
    return {
        "keywords": monitoring_keywords,
        "monitoring": {
            "enabled": monitoring_active,
            "interval": MONITORING_INTERVAL,
            "last_check": last_check_time,
            "total_alerts": len(change_alerts)
        }
    }

@app.get("/api/keyword-match-summary")
async def get_keyword_match_summary():
    """Get keyword match counts for frontend display"""
    try:
        # Get latest results from cache or scraper
        all_results = []
        
        # Try to get cached results first
        if os.path.exists(LATEST_RESULTS_FILE):
            try:
                with open(LATEST_RESULTS_FILE, "r", encoding="utf-8") as f:
                    cached_data = json.load(f)
                    all_results = cached_data.get("results", [])
            except Exception as e:
                print(f"Error loading cached results: {e}")
        
        # Fallback to fresh data if no cache
        if not all_results:
            all_results = fetch_from_new_scraper("keywords")
        
        # Calculate match counts for each keyword
        keyword_matches = {}
        for keyword in monitoring_keywords:
            match_count = 0
            matched_codes = []
            
            for result in all_results:
                if keyword_matches_in_content(keyword, result):
                    match_count += 1
                    matched_codes.append(result.get('ma_tbmt', 'N/A'))
            
            if match_count > 0:  # Only include keywords with matches
                keyword_matches[keyword] = {
                    "count": match_count,
                    "matches": matched_codes[:5]  # Limit to first 5 for performance
                }
        
        return {
            "keyword_matches": keyword_matches,
            "total_results": len(all_results),
            "last_updated": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "error": str(e),
            "keyword_matches": {},
            "total_results": 0,
            "last_updated": datetime.now().isoformat()
        }

@app.post("/api/config")
async def update_config(config_data: dict):
    """Update configuration (placeholder for frontend compatibility)"""
    # In a real implementation, you would save this to a database or file
    keywords = config_data.get("keywords", [])
    
    return {
        "success": True,
        "message": f"Configuration updated with {len(keywords)} keywords",
        "keywords": keywords
    }

@app.get("/api/user-ip")
async def get_user_ip():
    """Get user IP (placeholder)"""
    return {"ip": "127.0.0.1"}

@app.get("/api/date-range")
async def get_current_date_range():
    """Get current scraper information - NO LONGER USES URLs"""
    vietnam_today = get_vietnam_current_date()
    today_display = vietnam_today.strftime("%d/%m/%Y")
    
    return {
        "scraper_info": {
            "primary_source": "tender.vietsov.com.vn",
            "scraper_method": "text_node_parsing (production vietsov scraper)",
            "current_vietnam_date": today_display,
            "timezone": "UTC+7 (Vietnam)",
            "auto_daily_filtering": True
        },
        "data_sources": {
            "vietsovpetro_direct": {
                "description": "Today's tenders only (dynamic filtering)",
                "filter_criteria": "thoi_gian_sua_tbmht = today",
                "updates": "Automatic daily"
            },
            "filter_keywords": {
                "description": "Keyword-matched tenders",
                "source_file": "vsp_data/vsp_tenders_keywords.json",
                "scraper": "production_vietsov_scraper",
                "keywords": ["Kình Ngư Trắng Nam", "TNHA", "telecom", "CCTV", "báo cháy"]
            }
        },
        "deprecated": {
            "old_urls": "dauthau.asia URLs no longer used",
            "migration": "Completed - now uses tender.vietsov.com.vn scraper"
        },
        "last_generated": datetime.now().isoformat()
    }

@app.get("/api/status")
async def get_status():
    """Get system status"""
    return {
        "monitoring_active": monitoring_active,
        "keywords": monitoring_keywords,
        "last_check": last_check_time,
        "total_alerts": len(change_alerts),
        "latest_results": len(previous_results)
    }

@app.post("/api/monitoring/start")
async def start_monitoring_endpoint():
    """Start the monitoring system"""
    result = await start_monitoring_async()
    return {
        "success": result["status"] in ["started", "already_running"],
        "message": "Monitoring started successfully" if result["status"] == "started" else f"Status: {result['status']}",
        **result
    }

@app.post("/api/monitoring/test")
async def test_monitoring_once():
    """Run monitoring check once for testing"""
    try:
        print("🧪 Running single monitoring test...")
        
        # Test the data fetching
        all_json_data = fetch_json_ab_style(exclude_sources=["vietsovpetro_direct"])
        
        if all_json_data:
            print(f"✅ Test successful: Found {len(all_json_data)} items")
            return {
                "success": True,
                "message": f"Test successful: Found {len(all_json_data)} items",
                "sample_data": all_json_data[:3],  # First 3 items
                "total": len(all_json_data)
            }
        else:
            return {
                "success": False,
                "message": "Test failed: No data returned",
                "total": 0
            }
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "message": f"Test failed with error: {str(e)}",
            "total": 0
    }

@app.post("/api/monitoring/stop")
async def stop_monitoring_endpoint():
    """Stop the monitoring system"""
    result = stop_monitoring()
    return {
        "success": True,
        "message": "Monitoring stopped successfully" if result["status"] == "stopped" else "Monitoring not running",
        **result
    }

@app.get("/api/monitoring/status")
async def get_monitoring_status():
    """Get detailed monitoring status"""
    return {
        "monitoring_active": monitoring_active,
        "keywords": monitoring_keywords,
        "last_check": last_check_time,
        "total_results": len(previous_results),
        "total_alerts": len(change_alerts),
        "recent_alerts": change_alerts[-5:] if change_alerts else [],
        "next_check": f"in {get_monitoring_interval()} seconds" if monitoring_active else "not scheduled"
    }

@app.get("/api/monitoring/alerts")
async def get_change_alerts():
    """Get all change alerts"""
    return {
        "alerts": change_alerts,
        "total": len(change_alerts),
        "has_unread": any(alert.get("read", False) == False for alert in change_alerts)
    }

@app.post("/api/monitoring/clear-alerts")
async def clear_alerts():
    """Clear all change alerts"""
    global change_alerts
    change_alerts = []
    return {"success": True, "message": "All alerts cleared"}

# Removed extract_titles_manual - using JSON extraction only

@app.post("/api/extract-json")
async def extract_json_manual():
    """Manually trigger vietsov scraper to refresh data"""
    try:
        # Extract JSON data from all configured URLs (including vietsovpetro_direct for manual extraction)
        all_json_data = fetch_json_ab_style()  # Fetch JSON data from all sources
        if not all_json_data:
            return {
                "success": False,
                "message": "No JSON data found from any URL. The websites might require login or use JavaScript.",
                "total": 0,
                "data": [],
                "sources": {}
            }
        
        # Save combined results to main JSON file
        json_success = save_json_tender_data(all_json_data, OUTPUT_JSON)
        
        # Save individual results from new scraper instead of URLs
        individual_results = {}
        new_scraper_sources = {
            "vietsovpetro_direct": "today",
            "filter_keywords": "keywords",
            "all_data": "all"
        }
        
        for source_name, data_type in new_scraper_sources.items():
            try:
                source_json_data = fetch_from_new_scraper(data_type)
                json_output_file = f"data/new_scraper_{source_name}.json"
                if source_json_data:
                    individual_success = save_json_tender_data(source_json_data, json_output_file)
                    individual_results[source_name] = {
                        "entries": len(source_json_data),
                        "file": json_output_file,
                        "saved": individual_success,
                        "sample": source_json_data[:3],
                        "source": "tender.vietsov.com.vn"
                    }
                else:
                    individual_results[source_name] = {
                        "entries": 0,
                        "file": json_output_file,
                        "saved": False,
                        "message": "No data from new scraper"
                    }
            except Exception as e:
                individual_results[source_name] = {
                    "entries": 0,
                    "file": "N/A",
                    "saved": False,
                    "error": str(e)
                }
        
        # Convert to backend format for compatibility and update cache
        backend_format_results = convert_json_to_backend_format(all_json_data)
        
        # Update latest results cache
        fresh_data = {
            "results": backend_format_results,
            "total": len(backend_format_results),
            "last_updated": datetime.now().isoformat(),
            "source": "manual_json_extraction_multi_url",
            "keywords": monitoring_keywords,
            "source": "tender.vietsov.com.vn (new_scraper)"
        }
        cache_success = save_json_data(fresh_data, LATEST_RESULTS_FILE)
        
        return {
            "success": json_success and cache_success,
            "message": f"Successfully extracted {len(all_json_data)} entries from NEW SCRAPER" if json_success and cache_success else "Partial success - check logs",
            "total_json": len(all_json_data),
            "total_backend_format": len(backend_format_results),
            "json_data": all_json_data[:10],  # Show first 10 JSON entries
            "backend_format_sample": backend_format_results[:3],  # Show first 3 converted entries
            "individual_sources": individual_results,
            "combined_filename": OUTPUT_JSON,
            "extract_time": datetime.now().isoformat(),
            "json_saved": json_success,
            "cache_updated": cache_success,
            "sources_processed": 1,
            "scraper_used": "tender_scraper_new.py"
        }
    
    except Exception as e:
        return {
            "success": False, 
            "message": f"Error during JSON extraction: {str(e)}",
            "total_json": 0,
            "total_backend_format": 0,
            "json_data": [],
            "sources": {}
        }

@app.get("/api/data-sync-status")
async def get_data_sync_status():
    """Get status of data synchronization between different sources"""
    try:
        # Check JSON file data
        file_results = load_results_from_file(OUTPUT_JSON)
        file_count = len(file_results)
        file_exists = os.path.exists(OUTPUT_JSON)
        file_mtime = os.path.getmtime(OUTPUT_JSON) if file_exists else 0
        
        # Check cached JSON data
        cached_data = load_json_data(LATEST_RESULTS_FILE)
        cached_count = len(cached_data.get("results", []))
        cached_updated = cached_data.get("last_updated", "Never")
        
        # Check comparison data
        comparison_data = load_json_data(COMPARISON_DATA_FILE)
        comparison_count = len(comparison_data.get("previous_results", []))
        comparison_updated = comparison_data.get("last_check_time", "Never")
        
        # Get fresh URL data for comparison
        fresh_results = search_tenders("Liên doanh Việt-Nga Vietsovpetro")
        fresh_count = len(fresh_results)
        
        # Calculate sync status
        sources_match = (file_count == cached_count == fresh_count)
        time_diff_cached = 0
        time_diff_comparison = 0
        
        try:
            if cached_updated != "Never":
                cached_time = datetime.fromisoformat(cached_updated)
                time_diff_cached = (datetime.now() - cached_time).total_seconds()
            
            if comparison_updated != "Never":
                comparison_time = datetime.fromisoformat(comparison_updated)
                time_diff_comparison = (datetime.now() - comparison_time).total_seconds()
        except Exception:
            pass
        
        return {
            "sync_status": "synchronized" if sources_match else "out_of_sync",
            "sources": {
                "file_results": {
                    "count": file_count,
                    "exists": file_exists,
                    "last_modified": datetime.fromtimestamp(file_mtime).isoformat() if file_mtime else "Never",
                    "filename": OUTPUT_JSON
                },
                "cached_results": {
                    "count": cached_count,
                    "last_updated": cached_updated,
                    "age_seconds": int(time_diff_cached),
                    "filename": LATEST_RESULTS_FILE
                },
                "comparison_data": {
                    "count": comparison_count,
                    "last_updated": comparison_updated,
                    "age_seconds": int(time_diff_comparison),
                    "filename": COMPARISON_DATA_FILE
                },
                "live_url": {
                    "count": fresh_count,
                    "last_checked": datetime.now().isoformat()
                }
            },
            "recommendations": {
                "needs_sync": not sources_match,
                "cache_stale": time_diff_cached > 300,  # 5 minutes
                "comparison_stale": time_diff_comparison > 300
            }
        }
    
    except Exception as e:
        return {
            "sync_status": "error",
            "error": str(e),
            "sources": {},
            "recommendations": {}
        }

@app.get("/api/generate-urls")
async def generate_urls_endpoint():
    """Deprecated: No longer generates URLs since migration to tender.vietsov.com.vn"""
    return {
        "success": False,
        "message": "URL generation deprecated - system now uses tender.vietsov.com.vn scraper",
        "deprecated": True,
        "migration_info": {
            "old_system": "dauthau.asia URLs",
            "new_system": "tender.vietsov.com.vn scraper",
            "replacement_endpoint": "/api/run-vietsov-scraper"
        },
        "status": "deprecated",
        "generated_at": datetime.now().isoformat()
    }

@app.get("/api/filter-keywords-tracking")
async def get_filter_keywords_tracking():
    """Get current filter keywords tracking data"""
    try:
        tracking_data = load_filter_keywords_tracking()
        badge_info = get_filter_keywords_badge_info()
        
        return {
            "success": True,
            "tracking_data": tracking_data,
            "badge_info": badge_info,
            "message": "Filter keywords tracking data retrieved successfully"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "tracking_data": None,
            "badge_info": None
        }

@app.post("/api/filter-keywords-tracking/reset")
async def reset_filter_keywords_baseline():
    """Reset filter keywords tracking baseline for new day"""
    try:
        old_data = load_filter_keywords_tracking()
        new_data = reset_filter_keywords_tracking_for_new_day(old_data)
        
        return {
            "success": True,
            "message": "Filter keywords baseline reset successfully",
            "old_baseline": old_data.get("yesterday_baseline", 0),
            "new_baseline": new_data.get("yesterday_baseline", 0),
            "reset_date": new_data.get("date"),
            "tracking_data": new_data
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to reset baseline: {e}"
        }

@app.post("/api/filter-keywords-tracking/set-baseline")
async def set_filter_keywords_baseline(baseline_count: int = Query(..., description="Baseline count to set")):
    """Manually set the baseline count for filter keywords"""
    try:
        tracking_data = load_filter_keywords_tracking()
        tracking_data["yesterday_baseline"] = baseline_count
        tracking_data["baseline_set_time"] = datetime.now().isoformat()
        tracking_data["last_updated"] = datetime.now().isoformat()
        
        # Recalculate badge info
        current_count = tracking_data["number_of_filter_keywords_items"]
        new_items = max(0, current_count - baseline_count)
        tracking_data["number_of_displayed_badge_today"] = new_items
        
        save_filter_keywords_tracking(tracking_data)
        
        return {
            "success": True,
            "message": f"Baseline set to {baseline_count}",
            "baseline_count": baseline_count,
            "current_count": current_count,
            "new_items_count": new_items,
            "tracking_data": tracking_data
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to set baseline: {e}"
        }

@app.post("/api/force-sync")
async def force_data_sync():
    """Force synchronization of all data sources"""
    try:
        results = {
            "steps": [],
            "success": True,
            "errors": []
        }
        
        # Step 1: Run new scraper to get fresh data  
        try:
            import subprocess
            import sys
            
            # Run the new scraper
            print("🔄 Running new vietsov scraper for fresh data...")
            result = subprocess.run(
                [sys.executable, "tender_scraper_new.py"],
                capture_output=True,
                text=True,
                encoding='utf-8',  # Force UTF-8 encoding for Vietnamese text
                errors='replace',  # Replace problematic characters instead of failing
                timeout=60
            )
            
            if result.returncode == 0:
                log_with_timestamp("✅ New scraper executed successfully for force sync")
                # Load fresh data from new scraper
                json_data = fetch_from_new_scraper("all")
                structured_results = json_data.copy() if json_data else []
                structured_results = clean_and_validate_results(structured_results)
                results["steps"].append(f"✅ Extracted {len(json_data)} entries from NEW SCRAPER (tender.vietsov.com.vn)")
            else:
                results["errors"].append(f"New scraper failed: {result.stderr}")
                results["success"] = False
                return results
                
        except Exception as e:
            results["errors"].append(f"Failed to run new scraper: {e}")
            results["success"] = False
            return results
        
        # Step 2: Save to JSON file
        try:
            if save_json_tender_data(json_data, OUTPUT_JSON):
                results["steps"].append(f"✅ Saved {len(json_data)} entries to {OUTPUT_JSON}")
            else:
                results["errors"].append("Failed to save JSON data to file")
                results["success"] = False
        except Exception as e:
            results["errors"].append(f"Error saving to JSON file: {e}")
            results["success"] = False
        
        # Step 3: Update cached results
        try:
            fresh_data = {
                "results": structured_results,
                "total": len(structured_results),
                "last_updated": datetime.now().isoformat(),
                "source": "force_sync",
                "keywords": monitoring_keywords
            }
            if save_json_data(fresh_data, LATEST_RESULTS_FILE):
                results["steps"].append(f"✅ Updated cached results with {len(structured_results)} items")
            else:
                results["errors"].append("Failed to update cached results")
                results["success"] = False
        except Exception as e:
            results["errors"].append(f"Error updating cache: {e}")
            results["success"] = False
        
        # Step 4: Update comparison data
        try:
            global previous_results
            previous_results = structured_results.copy()
            
            comparison_data = {
                "previous_results": previous_results,
                "last_check_time": datetime.now().isoformat(),
                "change_alerts": change_alerts[-10:] if change_alerts else []
            }
            if save_json_data(comparison_data, COMPARISON_DATA_FILE):
                results["steps"].append(f"✅ Updated comparison data with {len(previous_results)} items")
            else:
                results["errors"].append("Failed to update comparison data")
                results["success"] = False
        except Exception as e:
            results["errors"].append(f"Error updating comparison data: {e}")
            results["success"] = False
        
        results["sync_time"] = datetime.now().isoformat()
        results["total_results"] = len(structured_results)
        
        return results
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "steps": [],
            "errors": [str(e)]
        }

@app.get("/api/vietsov-tender")
async def get_vietsov_tender_data():
    """Get data from the new vietsov tender scraper (primary data source)"""
    try:
        # Load data from new scraper's latest_results.json
        latest_results_file = "data/latest_results.json"
        
        if os.path.exists(latest_results_file):
            with open(latest_results_file, "r", encoding="utf-8") as f:
                latest_data = json.load(f)
            
            return {
                "status": "success",
                "data": latest_data,
                "source": "tender.vietsov.com.vn",
                "method": "new_scraper",
                "last_updated": latest_data.get("last_updated"),
                "total_records": latest_data.get("total", 0)
            }
        else:
            return {
                "status": "no_data",
                "message": "No data available from new scraper yet",
                "suggestion": "Run tender_scraper_new.py to generate data"
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading vietsov tender data: {str(e)}")

@app.get("/api/vsp-daily-test")
async def test_vsp_daily_filtering():
    """Test endpoint to verify dynamic date filtering for VSP daily tab"""
    try:
        vietnam_today = get_vietnam_current_date()
        today_display = vietnam_today.strftime("%d/%m/%Y")
        
        # Load all tenders first to compare
        all_tenders_file = "vsp_data/vsp_tenders_all.json"
        all_count = 0
        sample_all = []
        
        if os.path.exists(all_tenders_file):
            with open(all_tenders_file, "r", encoding="utf-8") as f:
                all_data = json.load(f)
                all_count = len(all_data)
                sample_all = all_data[:2]
        
        # Get today's filtered data - run it step by step for debugging
        print(f"🔍 Debug: Loading data for filtering test...")
        today_data = fetch_from_new_scraper("today")
        print(f"🔍 Debug: Loaded {len(today_data)} items from fetch_from_new_scraper")
        
        # Show a sample of what we got
        if today_data:
            sample_item = today_data[0]
            posting_field = sample_item.get("thoi_gian_sua_tbmt", sample_item.get("thoi_gian_sua_tbmht", "NOT_FOUND"))
            print(f"🔍 Debug: Sample posting date field: {posting_field}")
            print(f"🔍 Debug: Sample fields: {list(sample_item.keys())}")
        
        # Analyze the filtering results - now only based on posting date
        analysis = {
            "posted_today": 0,
            "posted_other_days": 0
        }
        
        for tender in today_data:
            posting_date = tender.get("thoi_gian_sua_tbmt", "")
            
            if today_display in posting_date:
                analysis["posted_today"] += 1
            else:
                analysis["posted_other_days"] += 1
        
        return {
            "status": "success",
            "vietnam_current_date": today_display,
            "total_all_tenders": all_count,
            "filtered_count": len(today_data),
            "filtering_analysis": analysis,
            "sample_filtered": today_data[:2] if today_data else [],
            "sample_all_original": sample_all,
            "filtering_active": True,
            "description": f"VSP Daily tab filtering test for {today_display}"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error testing VSP daily filtering: {str(e)}")

@app.post("/api/run-vietsov-scraper")
async def run_vietsov_scraper():
    """Manually trigger the new vietsov tender scraper"""
    try:
        import subprocess
        import sys
        
        # Run the new scraper
        result = subprocess.run(
            [sys.executable, "tender_scraper_new.py"],
            capture_output=True,
            text=True,
            encoding='utf-8',  # Force UTF-8 encoding for Vietnamese text
            errors='replace',  # Replace problematic characters instead of failing
            timeout=60  # 60 second timeout
        )
        
        if result.returncode == 0:
            return {
                "status": "success",
                "message": "Vietsov scraper executed successfully",
                "output": result.stdout,
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "status": "error",
                "message": "Scraper execution failed",
                "error": result.stderr,
                "output": result.stdout,
                "return_code": result.returncode
            }
            
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "message": "Scraper execution timed out after 60 seconds"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running scraper: {str(e)}")

def main():
    """Main function to run the server"""
    print("🚀 Starting Tender Search API Server")
    print("📍 Server running at: http://localhost:8200")
    print("📍 Network access at: http://172.16.16.76:8200")
    print("📍 API docs at: http://172.16.16.76:8200/docs")
    print("📍 Extension users should use: http://172.16.16.76:8200")
    print("=" * 50)
    
    uvicorn.run(
        "backend:app",
        host="0.0.0.0",
        port=8200,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    main()
