# -*- coding: utf-8 -*-
"""
Backend API for tender search from dauthau.asia
Provides search functionality for Vietsovpetro and other companies
"""

import re
import os
import time
import asyncio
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
    print("🚀 Server starting up...")
    
    # Load previous comparison data if exists
    global previous_results
    comparison_data = load_json_data(COMPARISON_DATA_FILE)
    if comparison_data.get("previous_results"):
        previous_results = comparison_data["previous_results"]
        print(f"📥 Loaded {len(previous_results)} previous results for comparison")
    else:
        print("📝 No previous comparison data found, starting fresh")
    
    print("🔄 Starting automatic monitoring system...")
    result = await start_monitoring_async()
    if result["status"] == "started":
        print("✅ Monitoring system started automatically")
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
BASE_URL = "https://dauthau.asia/thongbao/moithau/"

def get_current_date_for_url():
    """Get current date formatted for URL (DD%2FMM%2FYYYY)"""
    current_date = datetime.now()
    return current_date.strftime("%d%%2F%m%%2F%Y")

def generate_vietsovpetro_urls():
    """Generate URLs with dynamic end dates and fixed start dates"""
    current_date_encoded = get_current_date_for_url()
    
    base_params = f"&type_search=1&type_info=1&type_info3=1&ketqua_luachon_tochuc_dgts=0&is_advance=1&is_province=0&is_kqlcnt=0&q2=Li%C3%AAn+doanh+Vi%E1%BB%87t-Nga+Vietsovpetro&type_choose_id=0&type_choose_id=0&search_idprovincekq=1&search_idprovince_khtt=1&goods_2=0&searchkind=0&type_view_open=0&sl_nhathau=0&sl_nhathau_cgtt=0&search_idprovince=1&type_org=1&goods=0&cat=0&keyword_id_province=0&search_keyword_id_province=1&oda=0&khlcnt=0&search_rq_province=-1&search_rq_province=1&rq_form_value=0&searching=1"
    
    # Order matters for combined results - electronics_telecom first, then platform, then ip_phone
    return {
        "electronics_telecom": f"https://dauthau.asia/thongbao/moithau/?q=cctv%2Cradio%2Ctruy%E1%BB%81n+d%E1%BA%ABn%2Cfire%2Cb%C3%A1o+ch%C3%A1y&sfrom=18%2F08%2F2025&sto={current_date_encoded}{base_params}",
        "platform": f"https://dauthau.asia/thongbao/moithau/?q=K%C3%ACnh+Ng%C6%B0+Tr%E1%BA%AFng+Nam%2CThi%C3%AAn+Nga+H%E1%BA%A3i+%C3%82u%2CTNHA%2CKNTN%2CKNT&sfrom=11%2F09%2F2025&sto={current_date_encoded}{base_params}",
        "ip_phone": f"https://dauthau.asia/thongbao/moithau/?q=%C4%91i%E1%BB%87n+tho%E1%BA%A1i%2Cli%C3%AAn+l%E1%BA%A1c&sfrom=26%2F08%2F2025&sto={current_date_encoded}{base_params}",
        "vietsovpetro_direct": f"https://dauthau.asia/thongbao/moithau/?q=Li%C3%AAn+doanh+Vi%E1%BB%87t-Nga+Vietsovpetro&sfrom={current_date_encoded}&sto={current_date_encoded}{base_params}"
    }

def save_urls_to_file(urls: Dict[str, str], filename: str = None) -> bool:
    """Save generated URLs to a text file with timestamps"""
    try:
        if filename is None:
            filename = GENERATED_URLS_FILE
            
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        current_date_readable = get_current_date_for_url().replace('%2F', '/')
        
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"# Generated URLs for Tender Search\n")
            f.write(f"# Generated at: {current_time}\n")
            f.write(f"# Current end date: {current_date_readable}\n")
            f.write(f"# Total URLs: {len(urls)}\n")
            f.write("=" * 80 + "\n\n")
            
            for source_name, url in urls.items():
                f.write(f"# Source: {source_name.replace('_', ' ').title()}\n")
                f.write(f"{url}\n\n")
            
            f.write("=" * 80 + "\n")
            f.write(f"# End of file - Generated at {current_time}\n")
        
        print(f"✅ URLs saved to {filename}")
        return True
        
    except Exception as e:
        print(f"❌ Error saving URLs to {filename}: {e}")
        return False

# Dynamic URLs that auto-update end dates based on current date
def get_vietsovpetro_urls():
    """Get current URLs with up-to-date end dates"""
    urls = generate_vietsovpetro_urls()
    save_urls_to_file(urls)  # Save URLs to text file
    return urls

# Output files for tender data from multiple URLs - JSON format only
OUTPUT_FILES = {
    "platform": "data/platform_data.json",                   # Platform (formerly security/fire systems)
    "electronics_telecom": "data/telecom_data.json",         # Electronics/telecom  
    "ip_phone": "data/ip_phone_data.json",                   # IP Phone/telecom systems
    "vietsovpetro_direct": "data/vsp_daily_data.json",       # Direct Vietsovpetro search
    "combined": "data/combined_data.json"
}

# Additional output files
GENERATED_URLS_FILE = "data/generated_urls.txt"  # File to store generated URLs with timestamps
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
    "Liên doanh Việt-Nga Vietsovpetro",
    "Kình Ngư Trắng Nam", "KNT", "KNTN",
    "Thiên Nga Hải Âu", "TNHA", 
    "liên lạc", "telecom", "điện thoại",
    "CCTV", "Radio", "truyền dẫn",
    "fire", "báo cháy"
]
MONITORING_INTERVAL = 20  # Check every 20 seconds for better auto-sync

# Persistent storage files
COMPARISON_DATA_FILE = "data/comparison_data.json"
LATEST_RESULTS_FILE = "data/latest_results.json"
BASELINE_COUNT_FILE = "data/baseline_count.json"
FILTER_KEYWORDS_TRACKING_FILE = "data/filter_keywords_tracking.json"

def clean_text(s: str) -> str:
    """Clean and normalize text"""
    s = re.sub(r"\s+", " ", s or "").strip()
    return s

def load_baseline_data():
    """Load daily count history from file"""
    try:
        if os.path.exists(BASELINE_COUNT_FILE):
            with open(BASELINE_COUNT_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"⚠️ Error loading baseline data: {e}")
    
    # Default baseline data with daily history
    today = datetime.now().date().isoformat()
    yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
    
    return {
        "daily_counts": {
            yesterday: 15,  # Yesterday's count for testing (11/09)
            today: 0        # Today's count (will be updated)
        },
        "created_date": datetime.now().isoformat()
    }

def save_baseline_data(data):
    """Save baseline count data to file"""
    try:
        os.makedirs(os.path.dirname(BASELINE_COUNT_FILE), exist_ok=True)
        with open(BASELINE_COUNT_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"⚠️ Error saving baseline data: {e}")
        return False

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
    """Reset tracking data for a new day, preserving yesterday's count as baseline"""
    today = datetime.now().date().isoformat()
    yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
    
    # Get yesterday's final count from old data if available
    yesterday_count = 0
    if old_data:
        yesterday_count = old_data.get("number_of_filter_keywords_items", 0)
        
        # Store yesterday's data in historical data
        historical_data = old_data.get("historical_data", {})
        historical_data[old_data.get("date", yesterday)] = {
            "final_count": yesterday_count,
            "badge_count": old_data.get("number_of_displayed_badge_today", 0),
            "last_updated": old_data.get("last_updated")
        }
        
        # Keep only last 7 days of historical data
        dates_to_keep = []
        for i in range(7):
            date_to_keep = (datetime.now().date() - timedelta(days=i)).isoformat()
            dates_to_keep.append(date_to_keep)
        
        historical_data = {k: v for k, v in historical_data.items() if k in dates_to_keep}
    else:
        historical_data = {}
    
    new_data = {
        "date": today,
        "number_of_filter_keywords_items": 0,
        "yesterday_baseline": yesterday_count,
        "number_of_displayed_badge_today": 0,
        "baseline_set_time": datetime.now().isoformat(),
        "last_updated": datetime.now().isoformat(),
        "daily_updates": [],
        "reset_info": {
            "last_reset_date": today,
            "auto_reset_enabled": True,
            "reset_hour": 6
        },
        "historical_data": historical_data
    }
    
    # Save the new data
    save_filter_keywords_tracking(new_data)
    print(f"✅ Filter keywords tracking reset for {today}, yesterday baseline: {yesterday_count}")
    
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

def update_daily_count(current_count):
    """Update today's count in daily history"""
    baseline_data = load_baseline_data()
    today = datetime.now().date().isoformat()
    
    # Ensure daily_counts exists
    if "daily_counts" not in baseline_data:
        baseline_data["daily_counts"] = {}
    
    # Update today's count
    baseline_data["daily_counts"][today] = current_count
    
    # Clean old entries (keep only last 7 days)
    cutoff_date = datetime.now().date() - timedelta(days=7)
    baseline_data["daily_counts"] = {
        date: count for date, count in baseline_data["daily_counts"].items()
        if datetime.fromisoformat(date).date() >= cutoff_date
    }
    
    if save_baseline_data(baseline_data):
        print(f"📊 Updated today's count: {current_count} items")
        return True
    return False

def get_baseline_info(current_count):
    """Get previous day's count as baseline and calculate new items"""
    baseline_data = load_baseline_data()
    daily_counts = baseline_data.get("daily_counts", {})
    
    today = datetime.now().date().isoformat()
    yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
    
    # Use yesterday's count as baseline
    baseline_count = daily_counts.get(yesterday, 0)
    
    # If no yesterday data, use 0 (everything is new)
    if baseline_count == 0 and len(daily_counts) > 0:
        # Use the most recent available count
        sorted_dates = sorted(daily_counts.keys(), reverse=True)
        baseline_count = daily_counts.get(sorted_dates[0], 0)
    
    # Calculate new items
    new_items_count = max(0, current_count - baseline_count)
    
    return {
        "baseline_count": baseline_count,
        "baseline_date": yesterday,
        "new_items_count": new_items_count,
        "today_count": current_count,
        "daily_counts": daily_counts
    }

def normalize_space(s: str) -> str:
    """Normalize spaces like in ab3.py/ab33.py"""
    s = re.sub(r"\s+", " ", s, flags=re.UNICODE)
    # Remove leading decoration characters
    s = s.lstrip("_–-• ").strip()
    return s

# Pattern matching for tender codes (from ab3.py/ab33.py)
RE_IB = re.compile(r"^\(?\s*IB\d{10}(?:-\d+)?\s*\)?$", flags=re.I)
RE_DVN = re.compile(r"^\(?\s*DVN[-A-Z0-9/_.()]+?\s*\)?$", flags=re.I)

def is_code_line(s: str) -> bool:
    """Check if a line is a tender code (from ab3.py/ab33.py)"""
    return bool(RE_IB.match(s)) or bool(RE_DVN.match(s))

def find_tbmt_table(soup: BeautifulSoup):
    """Find table with TBMT headers like in ab3.py/ab33.py"""
    for table in soup.select("table"):
        ths = [th.get_text(strip=True).upper() for th in table.select("thead th")]
        if not ths:
            ths = [th.get_text(strip=True).upper() for th in table.select("tr th")]
        if {"GÓI THẦU", "NGÀY ĐĂNG TẢI", "ĐÓNG THẦU"} <= set(ths):
            idx = {name: ths.index(name) for name in ["GÓI THẦU", "NGÀY ĐĂNG TẢI", "ĐÓNG THẦU"]}
            return table, idx
    return None, None

def extract_ten_goi(td) -> str:
    """Extract tender package name from table cell (from ab3.py/ab33.py)"""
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

# regex nhận diện mã TBMT kiểu IB2500330944-02 (đuôi -02 có/không đều được) - từ ab33.py
RE_IB_ANYWHERE = re.compile(r"IB\d{10}(?:-\d+)?", flags=re.I)

def extract_ma_tbmt(td) -> str:
    """Trích mã TBMT (IB...) từ cột GÓI THẦU (ưu tiên text, fallback href/thẻ con) - từ ab33.py"""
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

def scrape_to_json_ab_style(url: str) -> List[Dict]:
    """Scrape tender data like ab3.py/ab33.py and return as JSON list"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        table, idx = find_tbmt_table(soup)
        if not table:
            print(f"No TBMT table found for URL: {url[:100]}...")
            return []

        rows = table.select("tbody tr")
        results = []
        for tr in rows:
            tds = tr.find_all("td")
            if len(tds) < max(idx.values()) + 1:
                continue

            # Extract ma_tbmt (tender code) like ab33.py
            ma_tbmt = extract_ma_tbmt(tds[idx["GÓI THẦU"]])
            ten_goi = extract_ten_goi(tds[idx["GÓI THẦU"]])
            ngay_dang = normalize_space(tds[idx["NGÀY ĐĂNG TẢI"]].get_text(" ", strip=True))
            dong_thau = normalize_space(tds[idx["ĐÓNG THẦU"]].get_text(" ", strip=True))

            if ten_goi or ma_tbmt:
                results.append({
                    "ma_tbmt": ma_tbmt,                  # NEW: Real tender code
                    "noi_dung": ten_goi,
                    "ngay_dang_tai": ngay_dang,
                    "ngay_dong_thau": dong_thau
                })

        return results
        
    except Exception as e:
        print(f"Error scraping from {url[:100]}...: {e}")
        return []

def save_json_tender_data(data: List[Dict], filename: str) -> bool:
    """Save tender data to JSON file in ab3.py/ab33.py format"""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"Error saving tender data to {filename}: {e}")
        return False

def load_json_tender_data(filename: str) -> List[Dict]:
    """Load tender data from JSON file in ab3.py/ab33.py format"""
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

def fetch_json_ab_style(url: str = None, exclude_sources: List[str] = None) -> List[Dict]:
    """Fetch tender data using ab3.py/ab33.py JSON extraction method from multiple URLs"""
    all_results = []
    exclude_sources = exclude_sources or []
    
    # If no specific URL provided, fetch from all configured URLs with current dates
    if url is None:
        urls_to_fetch = get_vietsovpetro_urls()  # Get URLs with current end dates
        # Exclude specified sources
        urls_to_fetch = {k: v for k, v in urls_to_fetch.items() if k not in exclude_sources}
        print(f"🗓️ Using dynamic end date: {get_current_date_for_url().replace('%2F', '/')}")
        if exclude_sources:
            print(f"🚫 Excluding sources: {exclude_sources}")
    else:
        # Single URL mode
        urls_to_fetch = {"single": url}
    
    for source_name, source_url in urls_to_fetch.items():
        try:
            print(f"JSON scraping from {source_name}: {source_url[:100]}...")
            results = scrape_to_json_ab_style(source_url)
            
            # Add source information to each result
            for result in results:
                result["source"] = source_name
                result["source_url"] = source_name
            
            all_results.extend(results)
            print(f"✅ Found {len(results)} JSON entries from {source_name}")
            
        except Exception as e:
            print(f"❌ Error fetching JSON data from {source_name}: {e}")
    
    return all_results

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

def search_tenders(keyword: str) -> List[Dict]:
    """Search for tenders by keyword, including from multiple configured URLs"""
    try:
        all_tenders = []
        
        # Use specific Vietsovpetro URLs for exact matches
        if keyword.lower() in ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]:
            # Fetch from all configured Vietsovpetro URLs with current dates
            current_urls = get_vietsovpetro_urls()
            for source_name, source_url in current_urls.items():
                try:
                    print(f"Searching {source_name} for Vietsovpetro tenders...")
                    resp = requests.get(source_url, headers=HEADERS, timeout=30)
                    resp.raise_for_status()
                    
                    # Parse HTML
                    soup = BeautifulSoup(resp.text, "lxml")
                    
                    # Extract tender information
                    tenders = extract_tender_info(soup)
                    
                    # Add source information to each tender
                    for tender in tenders:
                        tender["source_keyword"] = f"{keyword} ({source_name})"
                        tender["source_url"] = source_name
                    
                    all_tenders.extend(tenders)
                    print(f"✅ Found {len(tenders)} tenders from {source_name}")
                    
                except requests.RequestException as e:
                    print(f"❌ Request error from {source_name}: {e}")
                except Exception as e:
                    print(f"❌ Error processing {source_name}: {e}")
        else:
            # Build search URL with parameters for other keywords
            params = {
                "q": keyword,
                "type_search": "1",
                "type_info": "1",
                "type_info3": "1",
                "searching": "1"
            }
            resp = requests.get(BASE_URL, params=params, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            
            # Parse HTML
            soup = BeautifulSoup(resp.text, "lxml")
            
            # Extract tender information
            tenders = extract_tender_info(soup)
            
            # Add source keyword to each tender
            for tender in tenders:
                tender["source_keyword"] = keyword
                tender["source_url"] = "general_search"
            
            all_tenders.extend(tenders)
        
        return all_tenders
        
    except requests.RequestException as e:
        print(f"Request error for keyword '{keyword}': {e}")
        return []
    except Exception as e:
        print(f"Error searching for keyword '{keyword}': {e}")
        return []

def load_results_from_file(filename: str = OUTPUT_JSON) -> List[Dict]:
    """Load results from JSON file - unified with load_results_from_json_file"""
    return load_results_from_json_file(filename)

def load_results_from_json_file(filename: str = OUTPUT_JSON) -> List[Dict]:
    """Load results from JSON file in ab3.py/ab33.py format and convert to backend format"""
    try:
        json_data = load_json_tender_data(filename)
        if not json_data:
            return []
        
        # Convert ab3.py/ab33.py format to backend format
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
    """Convert ab3.py/ab33.py JSON format to backend format for comparison"""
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
    """Background task to monitor for changes at a fixed interval"""
    global previous_results, change_alerts, last_check_time
    
    print(f"🔄 Monitoring loop started! Will check every {MONITORING_INTERVAL} seconds")
    
    while monitoring_active:
        try:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Running automatic content update check with JSON extraction from multiple URLs...")
            
            # Step 1: Extract fresh JSON data using ab3.py/ab33.py logic (exclude vietsovpetro_direct for separate processing)
            all_json_data = fetch_json_ab_style(exclude_sources=["vietsovpetro_direct"])  # Fetch JSON data excluding VSP (VSP handled separately in its own tab)
            
            # Save JSON format (main approach)
            if all_json_data:
                success_json = save_json_tender_data(all_json_data, OUTPUT_JSON)
                if success_json:
                    print(f"✅ Automatically saved {len(all_json_data)} tender entries to {OUTPUT_JSON}")
                    # Print first few JSON entries for monitoring
                    for i, entry in enumerate(all_json_data[:5], 1):
                        print(f"  {i:02d}. {entry.get('noi_dung', 'N/A')[:100]}{'...' if len(entry.get('noi_dung', '')) > 100 else ''}")
                else:
                    print("❌ Failed to save combined tender data to JSON file")
                
                # Also save individual URL results to separate JSON files
                current_urls = get_vietsovpetro_urls()
                for source_name, source_url in current_urls.items():
                    try:
                        source_json_data = scrape_to_json_ab_style(source_url)
                        json_output_file = OUTPUT_FILES.get(source_name, f"data/vietsovpetro_tbmt_{source_name}.json")
                        if source_json_data:
                            save_json_tender_data(source_json_data, json_output_file)
                            print(f"✅ Saved {len(source_json_data)} JSON entries from {source_name} to {json_output_file}")
                    except Exception as e:
                        print(f"❌ Error saving {source_name} JSON results: {e}")
            else:
                print("⚠️ No JSON data extracted from any URL this round")
            
            # Step 2: Get structured results - use JSON data if available, fallback to search
            current_results = []
            
            # First try to use the fresh JSON data we just extracted (no filtering - separate tabs allowed)
            if all_json_data:
                current_results = convert_json_to_backend_format(all_json_data)
                
                # No deduplication - Filter Keywords and VSP are separate systems that can have overlapping items
                print(f"✅ Using fresh JSON data with {len(current_results)} entries (all items included, duplicates allowed with VSP)")
            else:
                # Fallback to structured search results
                for keyword in monitoring_keywords:
                    keyword_results = search_tenders(keyword)
                    current_results.extend(keyword_results[:10])  # Take top 10 per keyword
                print(f"✅ Using structured search data with {len(current_results)} entries for comparison")
            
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
        
        # Wait for the next check
        await asyncio.sleep(MONITORING_INTERVAL)

async def start_monitoring_async():
    """Start the monitoring background task (async version)"""
    global monitoring_active, monitoring_task
    
    if monitoring_active:
        return {"status": "already_running"}
    
    try:
        monitoring_active = True
        monitoring_task = asyncio.create_task(monitor_results())
        print(f"🚀 Created monitoring task with {MONITORING_INTERVAL}s interval")
        return {"status": "started", "interval": f"{MONITORING_INTERVAL} seconds"}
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
        return {"status": "started", "interval": f"{MONITORING_INTERVAL} seconds"}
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
        "message": "Tender Search API - Enhanced with Multi-URL Support",
        "version": "2.0.0",
        "endpoints": {
            "/search": "Search for tenders by keyword",
            "/api/latest-results": "Get latest search results (with smart caching)",
            "/api/file-results": "Get results from txt file (ab.py style)",
            "/api/json-results": "Get results from JSON file (ab3.py/ab33.py style)",
            "/api/results-by-source": "Get results organized by source for tab display",
            "/api/source/{source_name}": "Get results from specific source only",
            "/api/config": "Get configuration",
            "/api/user-ip": "Get user IP",
            "/api/monitoring/start": "Start monitoring",
            "/api/monitoring/stop": "Stop monitoring", 
            "/api/monitoring/status": "Get monitoring status",
            "/api/monitoring/alerts": "Get change alerts",
            "/api/extract-json": "Manually extract tender data (ab3.py/ab33.py JSON style)",
            "/api/date-range": "Get current dynamic date range used in URLs",
            "/api/generate-urls": "Generate and save current URLs to text file",
            "/api/data-sync-status": "Check synchronization status between data sources",
            "/api/force-sync": "Force synchronization of all data sources",
            "/api/filter-keywords-tracking": "Get current filter keywords tracking data",
            "/api/filter-keywords-tracking/reset": "Reset filter keywords baseline for new day",
            "/api/filter-keywords-tracking/set-baseline": "Manually set the baseline count"
        },
        "improvements": {
            "multi_url_support": "Fetch from multiple specialized URLs simultaneously",
            "persistent_comparison": "Comparison data survives server restarts", 
            "smart_caching": "API serves fresh data with fallback to cached",
            "data_sync_monitoring": "Track consistency between file, cache, and live data",
            "source_tracking": "Track which URL/source each result comes from",
            "force_refresh": "Option to bypass cache and get live data"
        },
        "multi_url_info": {
            "total_urls": len(get_vietsovpetro_urls()),
            "sources": list(get_vietsovpetro_urls().keys()),
            "output_files": OUTPUT_FILES,
            "current_end_date": get_current_date_for_url().replace('%2F', '/'),
            "auto_update": True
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
    
    # Priority 1: Use fresh monitoring data if available and recent (within last 30 seconds for auto-sync)
    if not force_fresh:
        latest_data = load_json_data(LATEST_RESULTS_FILE)
        if latest_data.get("results") and latest_data.get("last_updated"):
            try:
                last_updated = datetime.fromisoformat(latest_data["last_updated"])
                time_diff = (datetime.now() - last_updated).total_seconds()
                
                if time_diff < 30:  # Less than 30 seconds old for seamless auto-sync
                    all_results = latest_data["results"]
                    data_source = f"cached_monitoring (auto-sync fresh {int(time_diff)}s ago)"
                    print(f"📊 Using fresh cached monitoring data for auto-sync ({int(time_diff)}s old)")
                else:
                    print(f"⚠️ Cached data stale ({int(time_diff)}s), fetching fresh data for auto-sync")
            except Exception as e:
                print(f"Error parsing cached data timestamp: {e}")
    
    # Priority 2: Fetch fresh data from URL if no recent cached data or forced
    if not all_results or force_fresh:
        print("🔄 Fetching fresh data from URL...")
        
        vietsovpetro_keywords = ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]
        has_vietsovpetro_search = any(k.lower() in vietsovpetro_keywords for k in search_keywords)
        
        if has_vietsovpetro_search:
            # For Filter Keywords: ONLY get combined data (platform + electronics_telecom)
            # EXCLUDE vietsovpetro_direct (VSP is handled separately in its own tab)
            combined_json_data = fetch_json_ab_style(exclude_sources=["vietsovpetro_direct"])
            if combined_json_data:
                combined_results = convert_json_to_backend_format(combined_json_data)
                
                # No deduplication - Filter Keywords and VSP are separate tabs that can have overlapping items
                all_results.extend(combined_results)
                
                data_source = f"filter_keywords_only (platform + electronics_telecom + ip_phone, no deduplication)"
                print(f"📊 Filter Keywords: {len(combined_results)} items (all items included, duplicates allowed)")
            else:
                # Fallback to search_tenders for specific keywords (still no VSP)
                for keyword in search_keywords:
                    if keyword.lower() in vietsovpetro_keywords:
                        # Skip VSP keywords (VSP handled in separate tab)
                        continue
                    keyword_results = search_tenders(keyword)
                    all_results.extend(keyword_results[:3])
                data_source = "filter_keywords_fallback (VSP handled separately)"
            
            # Add other keywords if requested (non-VSP keywords only)
            for keyword in search_keywords:
                if keyword.lower() not in vietsovpetro_keywords:
                    keyword_results = search_tenders(keyword)
                    all_results.extend(keyword_results[:3])
        else:
            # Non-Vietsovpetro keywords
            for keyword in search_keywords:
                keyword_results = search_tenders(keyword)
                all_results.extend(keyword_results[:3])
            data_source = "fresh_url_scraping"
        
        # Clean and validate fresh results
        all_results = clean_and_validate_results(all_results)
        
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
    """Get results from the JSON file created using ab3.py/ab33.py logic"""
    json_results = load_results_from_json_file()
    
    # Also get raw JSON data in original format
    raw_json_data = load_json_tender_data(OUTPUT_JSON)
    
    return {
        "results": json_results,  # Converted to backend format
        "raw_json": raw_json_data,  # Original ab3.py/ab33.py format
        "total": len(json_results),
        "raw_total": len(raw_json_data),
        "source": OUTPUT_JSON,
        "load_time": datetime.now().isoformat(),
        "format_note": "results are converted to backend format, raw_json is original ab3.py/ab33.py format"
    }

@app.get("/api/results-by-source")
async def get_results_by_source():
    """Get results organized by source for tab display in frontend"""
    try:
        sources_data = {}
        current_urls = get_vietsovpetro_urls()
        
        # Get data from each source separately
        for source_name, source_url in current_urls.items():
            try:
                # Get JSON data from this specific source
                json_data = scrape_to_json_ab_style(source_url)
                
                # Convert to backend format
                backend_format = convert_json_to_backend_format(json_data) if json_data else []
                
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
                {"key": "electronics_telecom", "label": "Electronics & Telecom", "icon": "fas fa-broadcast-tower"},
                {"key": "platform", "label": "Platform", "icon": "fas fa-shield-alt"},
                {"key": "ip_phone", "label": "IP Phone & Telecom", "icon": "fas fa-phone"},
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
    """Get results from a specific source only"""
    try:
        current_urls = get_vietsovpetro_urls()
        
        if source_name not in current_urls:
            raise HTTPException(status_code=404, detail=f"Source '{source_name}' not found")
        
        source_url = current_urls[source_name]
        source_file = OUTPUT_FILES.get(source_name, f"data/vietsovpetro_tbmt_{source_name}.json")
        
        # For vietsovpetro_direct, use file data only - NO cross-contamination with Filter Keywords
        if source_name == "vietsovpetro_direct":
            # Use file data as primary source for vietsovpetro_direct
            file_data = load_json_tender_data(source_file) if os.path.exists(source_file) else []
            file_backend_format = convert_json_to_backend_format(file_data) if file_data else []
            
            # Use file data for live_results to ensure all items are displayed
            backend_format = file_backend_format.copy()
            json_data = file_data.copy()
            
            print(f"📁 VSP tab using separate data: {len(file_data)} items from {source_file}")
            # VSP data handled separately - duplicates with Filter Keywords are allowed
        else:
            # Get fresh data from this source for other sources
            json_data = scrape_to_json_ab_style(source_url)
            backend_format = convert_json_to_backend_format(json_data) if json_data else []
        
        # Also check file data
        file_data = load_json_tender_data(source_file) if os.path.exists(source_file) else []
        file_backend_format = convert_json_to_backend_format(file_data) if file_data else []
        
        return {
            "source": source_name,
            "source_label": source_name.replace('_', ' ').title(),
            "live_results": backend_format,
            "file_results": file_backend_format,
            "live_count": len(backend_format),
            "file_count": len(file_backend_format),
            "raw_json": json_data,
            "file_raw_json": file_data,
            "source_file": source_file,
            "last_checked": datetime.now().isoformat(),
            "url_info": {
                "start_date": current_urls[source_name].split("sfrom=")[1].split("&")[0].replace("%2F", "/"),
                "end_date": current_urls[source_name].split("sto=")[1].split("&")[0].replace("%2F", "/"),
                "query_terms": source_url.split("?q=")[1].split("&")[0]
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
    """Get current dynamic date range used in URLs"""
    current_end_date = get_current_date_for_url()
    current_end_readable = current_end_date.replace('%2F', '/')
    
    return {
        "date_range": {
            "electronics_telecom": {
                "start_date": "18/08/2025",  # Fixed start date  
                "end_date": current_end_readable,  # Dynamic end date
                "start_encoded": "18%2F08%2F2025",
                "end_encoded": current_end_date
            },
            "platform": {
                "start_date": "05/09/2025",  # Fixed start date
                "end_date": current_end_readable,  # Dynamic end date
                "start_encoded": "05%2F09%2F2025",
                "end_encoded": current_end_date
            },
            "ip_phone": {
                "start_date": "15/08/2025",  # Fixed start date
                "end_date": current_end_readable,  # Dynamic end date
                "start_encoded": "15%2F08%2F2025",
                "end_encoded": current_end_date
            },
            "vietsovpetro_direct": {
                "start_date": current_end_readable,  # Dynamic start date (current date)
                "end_date": current_end_readable,    # Dynamic end date (current date)
                "start_encoded": current_end_date, 
                "end_encoded": current_end_date
            }
        },
        "auto_update": True,
        "description": "Electronics/Telecom: from 18/08/2025, Platform: from 05/09/2025, IP Phone: from 15/08/2025, VSP: today only. End dates auto-update to current date.",
        "current_urls": get_vietsovpetro_urls(),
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
        "next_check": f"in {MONITORING_INTERVAL} seconds" if monitoring_active else "not scheduled"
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
    """Manually trigger ab3.py/ab33.py-style JSON extraction from multiple URLs"""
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
        
        # Also save individual results to separate JSON files
        individual_results = {}
        current_urls = get_vietsovpetro_urls()
        for source_name, source_url in current_urls.items():
            try:
                source_json_data = scrape_to_json_ab_style(source_url)
                json_output_file = OUTPUT_FILES.get(source_name, f"data/vietsovpetro_tbmt_{source_name}.json")
                if source_json_data:
                    individual_success = save_json_tender_data(source_json_data, json_output_file)
                    individual_results[source_name] = {
                        "entries": len(source_json_data),
                        "file": json_output_file,
                        "saved": individual_success,
                        "sample": source_json_data[:3]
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
            "urls": list(get_vietsovpetro_urls().keys())
        }
        cache_success = save_json_data(fresh_data, LATEST_RESULTS_FILE)
        
        return {
            "success": json_success and cache_success,
            "message": f"Successfully extracted {len(all_json_data)} JSON entries from {len(get_vietsovpetro_urls())} URLs" if json_success and cache_success else "Partial success - check logs",
            "total_json": len(all_json_data),
            "total_backend_format": len(backend_format_results),
            "json_data": all_json_data[:10],  # Show first 10 JSON entries
            "backend_format_sample": backend_format_results[:3],  # Show first 3 converted entries
            "individual_sources": individual_results,
            "combined_filename": OUTPUT_JSON,
            "extract_time": datetime.now().isoformat(),
            "json_saved": json_success,
            "cache_updated": cache_success,
            "urls_processed": len(get_vietsovpetro_urls())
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
    """Generate and save current URLs to text file"""
    try:
        # Generate fresh URLs
        urls = generate_vietsovpetro_urls()
        
        # Save to text file
        filename = GENERATED_URLS_FILE
        success = save_urls_to_file(urls, filename)
        
        return {
            "success": success,
            "message": f"URLs generated and saved to {filename}" if success else "Failed to save URLs",
            "urls": urls,
            "filename": filename,
            "current_date": get_current_date_for_url().replace('%2F', '/'),
            "total_urls": len(urls),
            "generated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "urls": {},
            "filename": "N/A"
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
        
        # Step 1: Extract fresh JSON data from multiple URLs
        try:
            json_data = fetch_json_ab_style()  # Fetch JSON from all URLs for sync
            # Clean and validate results like in get_latest_results
            structured_results = convert_json_to_backend_format(json_data) if json_data else []
            structured_results = clean_and_validate_results(structured_results)
            results["steps"].append(f"✅ Extracted {len(json_data)} JSON entries and {len(structured_results)} structured results from {len(get_vietsovpetro_urls())} URLs")
        except Exception as e:
            results["errors"].append(f"Failed to extract from URL: {e}")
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
