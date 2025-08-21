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

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """Start monitoring automatically when server starts"""
    print("🚀 Server starting up...")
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
    key_fields = f"{tender.get('ma_tbmt', '')}{tender.get('noi_dung', '')}{tender.get('ben_moi_thau', '')}"
    return hashlib.md5(key_fields.encode('utf-8')).hexdigest()

def compare_results(new_results: List[Dict], old_results: List[Dict]) -> Dict:
    """Compare two sets of results and return changes"""
    new_hashes = {create_result_hash(r): r for r in new_results}
    old_hashes = {create_result_hash(r): r for r in old_results}
    
    added = []
    removed = []
    
    # Find new results
    for hash_id, result in new_hashes.items():
        if hash_id not in old_hashes:
            added.append(result)
    
    # Find removed results
    for hash_id, result in old_hashes.items():
        if hash_id not in new_hashes:
            removed.append(result)
    
    changes = {
        "added": added,
        "removed": removed,
        "total_new": len(new_results),
        "total_old": len(old_results),
        "has_changes": len(added) > 0 or len(removed) > 0
    }
    
    return changes

async def monitor_results():
    """Background task to monitor for changes at a fixed interval"""
    global previous_results, change_alerts, last_check_time
    
    while monitoring_active:
        try:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Running automatic content update check and ab.py-style extraction...")
            
            # Automatically extract and save tender titles using ab.py method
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
            
            # Get fresh results from web search (for API compatibility)
            current_results = []
            for keyword in monitoring_keywords:
                keyword_results = search_tenders(keyword)
                current_results.extend(keyword_results[:5])  # Take top 5 per keyword
            
            # Compare with previous results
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
            
            # Update previous results
            previous_results = current_results.copy()
            last_check_time = datetime.now().isoformat()
            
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
        "message": "Tender Search API",
        "version": "1.0.0",
        "endpoints": {
            "/search": "Search for tenders by keyword",
            "/api/latest-results": "Get latest search results",
            "/api/file-results": "Get results from txt file",
            "/api/config": "Get configuration",
            "/api/user-ip": "Get user IP",
            "/api/monitoring/start": "Start monitoring",
            "/api/monitoring/stop": "Stop monitoring", 
            "/api/monitoring/status": "Get monitoring status",
            "/api/monitoring/alerts": "Get change alerts",
            "/api/extract-titles": "Manually extract tender titles (ab.py style)"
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
async def get_latest_results(keywords: Optional[str] = Query(None, description="Comma-separated keywords")):
    """Get latest search results for multiple keywords"""
    # Default keywords if none provided
    if not keywords:
        search_keywords = ["Liên doanh Việt-Nga Vietsovpetro"]
    else:
        search_keywords = [k.strip() for k in keywords.split(",")]
    
    all_results = []
    
    # First, try to load results from txt file (from ab.py) - this is fast
    file_results = load_results_from_file()
    if file_results:
        # If we have file results for Vietsovpetro keywords, use them and skip slow web scraping
        vietsovpetro_keywords = ["vietsovpetro", "liên doanh việt-nga", "liên doanh việt-nga vietsovpetro"]
        has_vietsovpetro_search = any(k.lower() in vietsovpetro_keywords for k in search_keywords)
        
        if has_vietsovpetro_search:
            # Use file results for fast response
            all_results.extend(file_results)
            
            # Only search online for non-Vietsovpetro keywords
            for keyword in search_keywords:
                if keyword.lower() not in vietsovpetro_keywords:
                    keyword_results = search_tenders(keyword)
                    all_results.extend(keyword_results[:2])
        else:
            # No Vietsovpetro keywords, do normal search
            for keyword in search_keywords:
                keyword_results = search_tenders(keyword)
                all_results.extend(keyword_results[:2])
    else:
        # No file results, do normal web search for all keywords
        for keyword in search_keywords:
            keyword_results = search_tenders(keyword) 
            all_results.extend(keyword_results[:2])
    
    return {
        "results": all_results,
        "total": len(all_results),
        "search_time": datetime.now().isoformat(),
        "keywords": search_keywords,
        "file_results_count": len(file_results),
        "source": "file (fast)" if file_results and len(all_results) == len(file_results) else "mixed sources"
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
    """Manually trigger ab.py-style title extraction"""
    try:
        titles = fetch_titles_ab_style(VIETSOVPETRO_URL)
        if not titles:
            return {
                "success": False,
                "message": "No titles found. The website might require login or use JavaScript.",
                "total": 0,
                "titles": []
            }
        
        success = save_titles_to_file(titles)
        
        return {
            "success": success,
            "message": f"Successfully extracted and saved {len(titles)} titles to {OUTPUT_TXT}" if success else "Extracted titles but failed to save to file",
            "total": len(titles),
            "titles": titles[:10],  # Show first 10 titles
            "filename": OUTPUT_TXT,
            "extract_time": datetime.now().isoformat()
        }
    
    except Exception as e:
        return {
            "success": False, 
            "message": f"Error during extraction: {str(e)}",
            "total": 0,
            "titles": []
        }

def main():
    """Main function to run the server"""
    print("🚀 Starting Tender Search API Server")
    print("📍 Server running at: http://localhost:8000")
    print("📍 API docs at: http://localhost:8000/docs")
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
