# -*- coding: utf-8 -*-
"""
Backend API for tender search from dauthau.asia
Provides search functionality for Vietsovpetro and other companies
"""

import re
import os
import time
import asyncio
from datetime import datetime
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
    start_monitoring()
    print("✅ Monitoring system started automatically")

@app.on_event("shutdown")
async def shutdown_event():
    """Stop monitoring when server shuts down"""
    print("🛑 Server shutting down...")
    if monitoring_active:
        print("🔄 Stopping monitoring system...")
        stop_monitoring()
        print("✅ Monitoring system stopped")

# Base URL for search  
BASE_URL = "https://dauthau.asia/thongbao/moithau/"

# Vietsovpetro specific URL from ab.py (for exact match)
VIETSOVPETRO_URL = ("https://dauthau.asia/thongbao/moithau/?q=Li%C3%AAn+doanh+Vi%E1%BB%87t-Nga+Vietsovpetro"
       "&type_search=1&type_info=1&type_info3=1&ketqua_luachon_tochuc_dgts=0&sfrom=21%2F08%2F2025&sto=21%2F08%2F2025"
       "&is_advance=0&is_province=0&is_kqlcnt=0&type_choose_id=0&type_choose_id=0&search_idprovincekq=1&search_idprovince_khtt=1"
       "&goods_2=0&searchkind=0&type_view_open=0&sl_nhathau=0&sl_nhathau_cgtt=0&search_idprovince=1&type_org=1&goods=0&cat=0"
       "&keyword_id_province=0&search_keyword_id_province=1&oda=0&khlcnt=0&search_rq_province=-1&search_rq_province=1&rq_form_value=0&searching=1")

# Output file for tender titles (same as ab.py)
OUTPUT_TXT = "vietsovpetro_tbmt1.txt"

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
monitoring_keywords = ["Liên doanh Việt-Nga Vietsovpetro"]
MONITORING_INTERVAL = 30  # Check every 5 minutes (300 seconds)

# Persistent storage files
COMPARISON_DATA_FILE = "comparison_data.json"
LATEST_RESULTS_FILE = "latest_results.json"

def clean_text(s: str) -> str:
    """Clean and normalize text"""
    s = re.sub(r"\s+", " ", s or "").strip()
    return s

def extract_titles_from_table(soup: BeautifulSoup) -> List[str]:
    """Strategy 1: Extract tender titles from table format (same as ab.py)"""
    titles = []
    for tr in soup.select("table tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        # First column usually contains tender code (IB...) + tender title (longer anchor)
        links = tds[0].find_all("a", href=True)
        if not links:
            continue

        # Get anchor with longest text that's not the IB... code
        best = ""
        for a in links:
            txt = clean_text(a.get_text())
            if not txt:
                continue
            if re.match(r"^IB\d{9,}-\d{2}$", txt):  # filter tender codes
                continue
            if len(txt) > len(best):
                best = txt

        if best and len(best) >= 10:
            titles.append(best)

    return titles

def extract_titles_from_cards(soup: BeautifulSoup) -> List[str]:
    """Strategy 2: Extract from card/div format if not table (same as ab.py)"""
    titles = []
    # Common selectors for card-style layouts
    candidates = soup.select(
        ".list-package-item a, .package-name a, .pkg-name a, .title a, h3 a"
    )
    for a in candidates:
        txt = clean_text(a.get_text())
        if not txt:
            continue
        if re.match(r"^IB\d{9,}-\d{2}$", txt):
            continue
        # Filter out non-title links
        if len(txt) >= 10:
            titles.append(txt)
    return titles

def dedup_keep_order(items: List[str]) -> List[str]:
    """Remove duplicates while preserving order (same as ab.py)"""
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out

def fetch_titles_ab_style(url: str) -> List[str]:
    """Fetch tender titles using ab.py extraction method"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        titles = extract_titles_from_table(soup)
        if not titles:
            titles = extract_titles_from_cards(soup)

        titles = [clean_text(t) for t in titles]
        titles = [t for t in titles if t]          # remove empty
        titles = dedup_keep_order(titles)

        return titles
    except Exception as e:
        print(f"Error fetching titles: {e}")
        return []

def save_titles_to_file(titles: List[str], filename: str = OUTPUT_TXT) -> bool:
    """Save titles to txt file in ab.py format"""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            for title in titles:
                f.write(title + "\n")
        return True
    except Exception as e:
        print(f"Error saving titles to file: {e}")
        return False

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
        
        # Extract tender code (ma_tbmt)
        links = tds[0].find_all("a", href=True)
        for a in links:
            txt = clean_text(a.get_text())
            if re.match(r"^IB\d{9,}-\d{2}$", txt):
                tender["ma_tbmt"] = txt
                break
        
        # Extract tender title/content
        for a in links:
            txt = clean_text(a.get_text())
            if txt and not re.match(r"^IB\d{9,}-\d{2}$", txt) and len(txt) > 10:
                tender["noi_dung"] = txt
                break
        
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
    """Search for tenders by keyword"""
    try:
        # Use specific Vietsovpetro URL for exact matches
        if keyword.lower() in ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]:
            resp = requests.get(VIETSOVPETRO_URL, headers=HEADERS, timeout=30)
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
        
        return tenders
        
    except requests.RequestException as e:
        print(f"Request error for keyword '{keyword}': {e}")
        return []
    except Exception as e:
        print(f"Error searching for keyword '{keyword}': {e}")
        return []

def load_results_from_file(filename: str = OUTPUT_TXT) -> List[Dict]:
    """Load results from the txt file created by ab.py"""
    try:
        if not os.path.exists(filename):
            return []
        
        tenders = []
        with open(filename, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                
                tender = {}
                
                # Extract tender code (IB pattern) from the beginning
                code_match = re.match(r"^(IB\d{9,}-\d{2})\s+(.+)", line)
                if code_match:
                    tender["ma_tbmt"] = code_match.group(1)
                    content = code_match.group(2)
                else:
                    tender["ma_tbmt"] = f"ITEM-{line_num:03d}"
                    content = line
                
                # Use the content as description
                tender["noi_dung"] = content
                
                # Default values for missing fields
                tender["ben_moi_thau"] = "Liên doanh Việt-Nga Vietsovpetro"
                tender["chu_dau_tu"] = "Vietsovpetro" 
                tender["thoi_diem_dong_thau"] = "N/A"
                tender["thoi_gian_sua_tbmt"] = datetime.now().strftime("%d/%m/%Y %H:%M")
                tender["source_keyword"] = "Liên doanh Việt-Nga Vietsovpetro"
                
                tenders.append(tender)
        
        return tenders
        
    except Exception as e:
        print(f"Error loading results from file '{filename}': {e}")
        return []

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
    
    while monitoring_active:
        try:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Running automatic content update check and ab.py-style extraction...")
            
            # Step 1: Extract fresh data from URL and save to file
            titles = fetch_titles_ab_style(VIETSOVPETRO_URL)
            if titles:
                success = save_titles_to_file(titles)
                if success:
                    print(f"✅ Automatically saved {len(titles)} tender titles to {OUTPUT_TXT}")
                    # Print first few titles for monitoring
                    for i, title in enumerate(titles[:3], 1):
                        print(f"  {i:02d}. {title[:100]}{'...' if len(title) > 100 else ''}")
                else:
                    print("❌ Failed to save titles to file")
            else:
                print("⚠️ No titles extracted this round")
            
            # Step 2: Get structured results from fresh URL data (not from file)
            current_results = []
            for keyword in monitoring_keywords:
                keyword_results = search_tenders(keyword)
                current_results.extend(keyword_results[:10])  # Take top 10 per keyword
            
            # Clean and validate results
            current_results = clean_and_validate_results(current_results)
            
            # Step 3: Save latest results to JSON for API consistency
            latest_data = {
                "results": current_results,
                "total": len(current_results),
                "last_updated": datetime.now().isoformat(),
                "source": "live_url_monitoring",
                "keywords": monitoring_keywords
            }
            save_json_data(latest_data, LATEST_RESULTS_FILE)
            
            # Step 4: Compare with previous results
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
            
            # Step 5: Save comparison data persistently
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
            error_alert = {
                "timestamp": datetime.now().isoformat(),
                "error": str(e),
                "alert_type": "monitoring_error"
            }
            change_alerts.append(error_alert)
            change_alerts = change_alerts[-50:]
        
        # Wait for the next check
        await asyncio.sleep(MONITORING_INTERVAL)

def start_monitoring():
    """Start the monitoring background task"""
    global monitoring_active, monitoring_task
    
    if monitoring_active:
        return {"status": "already_running"}
    
    monitoring_active = True
    monitoring_task = asyncio.create_task(monitor_results())
    
    return {"status": "started", "interval": f"{MONITORING_INTERVAL} seconds"}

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
        "message": "Tender Search API - Enhanced with Data Sync",
        "version": "1.1.0",
        "endpoints": {
            "/search": "Search for tenders by keyword",
            "/api/latest-results": "Get latest search results (with smart caching)",
            "/api/file-results": "Get results from txt file",
            "/api/config": "Get configuration",
            "/api/user-ip": "Get user IP",
            "/api/monitoring/start": "Start monitoring",
            "/api/monitoring/stop": "Stop monitoring", 
            "/api/monitoring/status": "Get monitoring status",
            "/api/monitoring/alerts": "Get change alerts",
            "/api/extract-titles": "Manually extract tender titles (ab.py style)",
            "/api/data-sync-status": "Check synchronization status between data sources",
            "/api/force-sync": "Force synchronization of all data sources"
        },
        "improvements": {
            "persistent_comparison": "Comparison data survives server restarts",
            "smart_caching": "API serves fresh data with fallback to cached",
            "data_sync_monitoring": "Track consistency between file, cache, and live data",
            "force_refresh": "Option to bypass cache and get live data"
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
        search_keywords = ["Liên doanh Việt-Nga Vietsovpetro"]
    else:
        search_keywords = [k.strip() for k in keywords.split(",")]
    
    all_results = []
    data_source = "unknown"
    
    # Priority 1: Use fresh monitoring data if available and recent (within last 5 minutes)
    if not force_fresh:
        latest_data = load_json_data(LATEST_RESULTS_FILE)
        if latest_data.get("results") and latest_data.get("last_updated"):
            try:
                last_updated = datetime.fromisoformat(latest_data["last_updated"])
                time_diff = (datetime.now() - last_updated).total_seconds()
                
                if time_diff < 300:  # Less than 5 minutes old
                    all_results = latest_data["results"]
                    data_source = f"cached_monitoring (fresh {int(time_diff)}s ago)"
                    print(f"📊 Using fresh cached monitoring data ({int(time_diff)}s old)")
                else:
                    print(f"⚠️ Cached data too old ({int(time_diff)}s), fetching fresh data")
            except Exception as e:
                print(f"Error parsing cached data timestamp: {e}")
    
    # Priority 2: Fetch fresh data from URL if no recent cached data or forced
    if not all_results or force_fresh:
        print("🔄 Fetching fresh data from URL...")
        
        vietsovpetro_keywords = ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]
        has_vietsovpetro_search = any(k.lower() in vietsovpetro_keywords for k in search_keywords)
        
        if has_vietsovpetro_search:
            # For Vietsovpetro, get fresh data from URL
            keyword_results = search_tenders("Liên doanh Việt-Nga Vietsovpetro")
            all_results.extend(keyword_results)
            data_source = "fresh_url_scraping"
            
            # Add other keywords if requested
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
    
    # Priority 3: Fallback to file results if URL scraping fails
    if not all_results:
        print("⚠️ Fresh data failed, falling back to file results")
        file_results = load_results_from_file()
        if file_results:
            all_results = file_results
            data_source = "file_fallback"
    
    return {
        "results": all_results,
        "total": len(all_results),
        "search_time": datetime.now().isoformat(),
        "keywords": search_keywords,
        "data_source": data_source,
        "is_fresh": "fresh" in data_source or force_fresh,
        "force_fresh": force_fresh
    }

@app.get("/api/file-results")
async def get_file_results():
    """Get results from the txt file created by ab.py"""
    file_results = load_results_from_file()
    
    return {
        "results": file_results,
        "total": len(file_results),
        "source": OUTPUT_TXT,
        "load_time": datetime.now().isoformat()
    }

@app.get("/api/config")
async def get_config():
    """Get configuration (for compatibility with frontend)"""
    return {
        "keywords": ["Liên doanh Việt-Nga Vietsovpetro"],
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
    result = start_monitoring()
    return {
        "success": True,
        "message": "Monitoring started successfully" if result["status"] == "started" else "Monitoring already running",
        **result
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

@app.post("/api/extract-titles")
async def extract_titles_manual():
    """Manually trigger ab.py-style title extraction and update cached data"""
    try:
        titles = fetch_titles_ab_style(VIETSOVPETRO_URL)
        if not titles:
            return {
                "success": False,
                "message": "No titles found. The website might require login or use JavaScript.",
                "total": 0,
                "titles": []
            }
        
        # Save to txt file
        file_success = save_titles_to_file(titles)
        
        # Also get structured data and update cache
        structured_results = search_tenders("Liên doanh Việt-Nga Vietsovpetro")
        
        # Update latest results cache
        fresh_data = {
            "results": structured_results,
            "total": len(structured_results),
            "last_updated": datetime.now().isoformat(),
            "source": "manual_extraction",
            "keywords": ["Liên doanh Việt-Nga Vietsovpetro"]
        }
        cache_success = save_json_data(fresh_data, LATEST_RESULTS_FILE)
        
        return {
            "success": file_success and cache_success,
            "message": f"Successfully extracted {len(titles)} titles and {len(structured_results)} structured results" if file_success and cache_success else "Partial success - check logs",
            "total_titles": len(titles),
            "total_structured": len(structured_results),
            "titles": titles[:10],  # Show first 10 titles
            "structured_sample": structured_results[:3],  # Show first 3 structured results
            "filename": OUTPUT_TXT,
            "extract_time": datetime.now().isoformat(),
            "file_saved": file_success,
            "cache_updated": cache_success
        }
    
    except Exception as e:
        return {
            "success": False, 
            "message": f"Error during extraction: {str(e)}",
            "total_titles": 0,
            "total_structured": 0,
            "titles": []
        }

@app.get("/api/data-sync-status")
async def get_data_sync_status():
    """Get status of data synchronization between different sources"""
    try:
        # Check file data
        file_results = load_results_from_file()
        file_count = len(file_results)
        file_exists = os.path.exists(OUTPUT_TXT)
        file_mtime = os.path.getmtime(OUTPUT_TXT) if file_exists else 0
        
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
                    "filename": OUTPUT_TXT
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

@app.post("/api/force-sync")
async def force_data_sync():
    """Force synchronization of all data sources"""
    try:
        results = {
            "steps": [],
            "success": True,
            "errors": []
        }
        
        # Step 1: Extract fresh data from URL
        try:
            titles = fetch_titles_ab_style(VIETSOVPETRO_URL)
            structured_results = search_tenders("Liên doanh Việt-Nga Vietsovpetro")
            results["steps"].append(f"✅ Extracted {len(titles)} titles and {len(structured_results)} structured results from URL")
        except Exception as e:
            results["errors"].append(f"Failed to extract from URL: {e}")
            results["success"] = False
            return results
        
        # Step 2: Save to txt file
        try:
            if save_titles_to_file(titles):
                results["steps"].append(f"✅ Saved {len(titles)} titles to {OUTPUT_TXT}")
            else:
                results["errors"].append("Failed to save titles to file")
                results["success"] = False
        except Exception as e:
            results["errors"].append(f"Error saving to file: {e}")
            results["success"] = False
        
        # Step 3: Update cached results
        try:
            fresh_data = {
                "results": structured_results,
                "total": len(structured_results),
                "last_updated": datetime.now().isoformat(),
                "source": "force_sync",
                "keywords": ["Liên doanh Việt-Nga Vietsovpetro"]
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
    print("📍 Server running at: http://localhost:8000")
    print("📍 Network access at: http://172.16.16.76:8000")
    print("📍 API docs at: http://172.16.16.76:8000/docs")
    print("📍 Extension users should use: http://172.16.16.76:8000")
    print("=" * 50)
    
    uvicorn.run(
        "backend:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    main()
