// Enhanced Debug Version - Temporary file to diagnose the issue
// This will log EVERYTHING to help find the problem

const DEFAULT_SERVER_URL = 'http://172.16.16.76:8200';
const CHECK_INTERVAL_MINUTES = 1;
const ALARM_NAME = 'tender-check';

// Simple state tracking for server-based counting
let checkNumber = 0; // Track check number for debugging

// Initialize
chrome.runtime.onInstalled.addListener(async (details) => {
  console.log('🚀 Debug Monitor installed', details);
  await loadSavedState();
  
  chrome.alarms.create(ALARM_NAME, {
    delayInMinutes: 0.1,
    periodInMinutes: CHECK_INTERVAL_MINUTES
  });
  
  chrome.action.setBadgeBackgroundColor({color: '#2563eb'});
  chrome.action.setBadgeText({text: ''});
  
  await checkForNewResults();
});

// Load saved state (minimal - server handles baseline tracking now)
async function loadSavedState() {
  try {
    const stored = await chrome.storage.local.get(['serverUrl']);
    console.log(`📥 Loaded settings, server: ${stored.serverUrl || DEFAULT_SERVER_URL}`);
  } catch (error) {
    console.error('Error loading state:', error);
  }
}

// Listen for alarm
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) {
    checkForNewResults();
  }
});

// Simple server-based badge counting - no complex signatures needed

// Main check function - simplified to use server-provided new items count
async function checkForNewResults() {
  checkNumber++;
  console.log(`\n${'='.repeat(60)}`);
  console.log(`🔍 CHECK #${checkNumber} - ${new Date().toLocaleTimeString()}`);
  console.log(`${'='.repeat(60)}`);
  
  try {
    const settings = await chrome.storage.local.get(['serverUrl', 'notificationsEnabled']);
    const serverUrl = settings.serverUrl || DEFAULT_SERVER_URL;
    
    // Fetch data
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    
    const response = await fetch(`${serverUrl}/api/latest-results`, {
      method: 'GET',
      headers: {'Content-Type': 'application/json'},
      signal: controller.signal
    });
    
    clearTimeout(timeoutId);
    
    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }
    
    const data = await response.json();
    const currentCount = data.total || 0;
    const baselineInfo = data.baseline_info || {};
    const newItemsCount = baselineInfo.new_items_count || 0;
    
    console.log(`📊 Server-Based Counting:`);
    console.log(`  - Current count: ${currentCount}`);
    console.log(`  - Baseline count: ${baselineInfo.baseline_count || 0}`);
    console.log(`  - New items: ${newItemsCount}`);
    console.log(`  - Data source: ${data.data_source}`);
    console.log(`  - Baseline updated: ${baselineInfo.baseline_was_updated || false}`);
    
    // Simple badge logic based on server calculation
    if (newItemsCount > 0) {
      const badgeText = newItemsCount > 99 ? '99+' : newItemsCount.toString();
      chrome.action.setBadgeText({text: badgeText});
      console.log(`  ✅ Badge SET to: ${badgeText} (server says ${newItemsCount} new items)`);
    } else {
      chrome.action.setBadgeText({text: ''});
      console.log(`  ⭕ Badge CLEARED (server says 0 new items)`);
    }
    
    // Save minimal state
    await chrome.storage.local.set({
      lastUpdate: new Date().toISOString(),
      serverStatus: 'connected',
      lastTotal: currentCount,
      lastBaseline: baselineInfo.baseline_count || 0
    });
    
  } catch (error) {
    console.error('❌ Error:', error);
    chrome.action.setBadgeText({text: ''});
    
    await chrome.storage.local.set({
      serverStatus: 'error',
      lastError: error.message
    });
  }
}

// Handle messages (simplified - no user "seen" controls needed)
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'checkNow') {
    checkForNewResults().then(() => {
      sendResponse({status: 'checked'});
    });
    return true;
  }
});

console.log('🐛 Debug background script loaded');
