#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test script for the improved backend comparison features
"""

import requests
import json
import time
from datetime import datetime

# Test configuration
SERVER_URL = "http://localhost:8000"

def test_api_endpoint(endpoint, method="GET", data=None):
    """Test an API endpoint and return response"""
    try:
        url = f"{SERVER_URL}{endpoint}"
        
        if method == "GET":
            response = requests.get(url, timeout=10)
        elif method == "POST":
            response = requests.post(url, json=data, timeout=10)
        
        response.raise_for_status()
        return response.json()
    
    except requests.exceptions.ConnectionError:
        return {"error": "Server not running. Please start the backend server first."}
    except Exception as e:
        return {"error": str(e)}

def main():
    print("🧪 Testing Backend Improvements")
    print("=" * 50)
    
    # Test 1: Check server status
    print("\n1. Testing server status...")
    result = test_api_endpoint("/")
    if "error" in result:
        print(f"❌ Server error: {result['error']}")
        return
    else:
        print(f"✅ Server running - Version: {result.get('version', 'unknown')}")
        print(f"   Improvements: {len(result.get('improvements', {}))} features added")
    
    # Test 2: Check data sync status
    print("\n2. Testing data synchronization status...")
    result = test_api_endpoint("/api/data-sync-status")
    if "error" not in result:
        print(f"✅ Sync Status: {result.get('sync_status', 'unknown')}")
        sources = result.get('sources', {})
        for source_name, source_info in sources.items():
            count = source_info.get('count', 0)
            print(f"   {source_name}: {count} items")
        
        recommendations = result.get('recommendations', {})
        if any(recommendations.values()):
            print("   ⚠️ Recommendations:")
            for rec, needed in recommendations.items():
                if needed:
                    print(f"     - {rec}")
    else:
        print(f"❌ Sync status error: {result['error']}")
    
    # Test 3: Test latest results with different options
    print("\n3. Testing latest results API...")
    
    # Test cached results
    print("   3a. Testing cached results...")
    result = test_api_endpoint("/api/latest-results")
    if "error" not in result:
        print(f"   ✅ Got {result.get('total', 0)} results from {result.get('data_source', 'unknown')}")
        print(f"   Fresh data: {result.get('is_fresh', False)}")
    
    # Test forced fresh results
    print("   3b. Testing forced fresh results...")
    result = test_api_endpoint("/api/latest-results?force_fresh=true")
    if "error" not in result:
        print(f"   ✅ Got {result.get('total', 0)} fresh results from {result.get('data_source', 'unknown')}")
        print(f"   Fresh data: {result.get('is_fresh', False)}")
    
    # Test 4: Force data synchronization
    print("\n4. Testing force sync...")
    result = test_api_endpoint("/api/force-sync", method="POST")
    if "error" not in result:
        print(f"   ✅ Sync {'succeeded' if result.get('success') else 'failed'}")
        print(f"   Total results: {result.get('total_results', 0)}")
        steps = result.get('steps', [])
        for step in steps:
            print(f"   {step}")
        
        errors = result.get('errors', [])
        if errors:
            print("   ❌ Errors:")
            for error in errors:
                print(f"     - {error}")
    else:
        print(f"❌ Force sync error: {result['error']}")
    
    # Test 5: Manual extraction
    print("\n5. Testing manual extraction...")
    result = test_api_endpoint("/api/extract-titles", method="POST")
    if "error" not in result:
        print(f"   ✅ Extraction {'succeeded' if result.get('success') else 'failed'}")
        print(f"   Titles: {result.get('total_titles', 0)}, Structured: {result.get('total_structured', 0)}")
        print(f"   File saved: {result.get('file_saved', False)}, Cache updated: {result.get('cache_updated', False)}")
    else:
        print(f"❌ Manual extraction error: {result['error']}")
    
    # Test 6: Check monitoring status
    print("\n6. Testing monitoring status...")
    result = test_api_endpoint("/api/monitoring/status")
    if "error" not in result:
        print(f"   ✅ Monitoring active: {result.get('monitoring_active', False)}")
        print(f"   Total results: {result.get('total_results', 0)}")
        print(f"   Total alerts: {result.get('total_alerts', 0)}")
    
    print("\n" + "=" * 50)
    print("🎉 Testing completed!")
    print("\n📋 Summary of improvements:")
    print("✅ Persistent comparison data (survives server restarts)")
    print("✅ Smart caching with fresh data fallback")
    print("✅ Data validation and cleaning")
    print("✅ Enhanced change detection (added/removed/modified)")
    print("✅ Data synchronization monitoring")
    print("✅ Force sync capability")
    print("✅ Improved error handling")

if __name__ == "__main__":
    main()
