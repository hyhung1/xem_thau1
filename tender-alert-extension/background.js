// Enhanced Debug Version - Temporary file to diagnose the issue
// This will log EVERYTHING to help find the problem

const DEFAULT_SERVER_URL = 'http://172.16.16.76:8200';
const CHECK_INTERVAL_MINUTES = 1;
const ALARM_NAME = 'tender-check';

// State tracking with debug info
let lastFilterResults = [];
let lastFilterCount = 0;
let seenResults = [];
let seenCount = null;
let checkNumber = 0; // Track check number for debugging

// Initialize
chrome.runtime.onInstalled.addListener(async (details) => {
  console.log('🚀 Debug Monitor installed', details);
  await loadSavedState();
  
  chrome.alarms.create(ALARM_NAME, {
    delayInMinutes: 0.1,
    periodInMinutes: CHECK_INTERVAL_MINUTES
  });
  
  chrome.action.setBadgeBackgroundColor({color: '#dc2626'});
  chrome.action.setBadgeText({text: ''});
  
  await checkForNewResults();
});

// Load saved state
async function loadSavedState() {
  try {
    const stored = await chrome.storage.local.get([
      'lastFilterResults',
      'lastFilterCount', 
      'seenResults',
      'seenCount'
    ]);
    
    if (stored.lastFilterResults) {
      lastFilterResults = stored.lastFilterResults;
    }
    if (stored.lastFilterCount !== undefined) {
      lastFilterCount = stored.lastFilterCount;
    }
    if (stored.seenResults) {
      seenResults = stored.seenResults;
    }
    if (stored.seenCount !== undefined && stored.seenCount !== null) {
      seenCount = stored.seenCount;
    }
    
    console.log(`📥 Loaded state: seenCount=${seenCount}, lastCount=${lastFilterCount}`);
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

// Create a content signature for comparison
function createContentSignature(results) {
  // Create a signature that ignores order but captures content
  const items = results.map(r => {
    // Use multiple fields to create a unique signature
    const id = r.ma_tbmt || '';
    const title = (r.noi_dung || '').substring(0, 50);
    const org = (r.ben_moi_thau || '').substring(0, 30);
    return `${id}|${title}|${org}`;
  }).sort(); // Sort to ignore order
  
  return items.join(';;');
}

// Main check function with extensive debugging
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
    const currentResults = data.results || [];
    const currentCount = data.total || 0;
    
    console.log(`📊 Data received:`);
    console.log(`  - Count: ${currentCount}`);
    console.log(`  - Data source: ${data.data_source}`);
    console.log(`  - Timestamp: ${data.search_time}`);
    
    // Log first 3 results for inspection
    console.log(`  - First 3 results:`);
    currentResults.slice(0, 3).forEach((r, i) => {
      console.log(`    ${i+1}. ID: ${r.ma_tbmt || 'NO_ID'} | Title: ${(r.noi_dung || '').substring(0, 40)}...`);
    });
    
    // Create content signatures
    const currentSignature = createContentSignature(currentResults);
    const seenSignature = createContentSignature(seenResults);
    
    console.log(`\n📝 Signatures:`);
    console.log(`  - Current length: ${currentSignature.length}`);
    console.log(`  - Seen length: ${seenSignature.length}`);
    console.log(`  - Signatures match: ${currentSignature === seenSignature}`);
    
    // State comparison
    console.log(`\n📈 State Comparison:`);
    console.log(`  - Seen count: ${seenCount}`);
    console.log(`  - Current count: ${currentCount}`);
    console.log(`  - Last count: ${lastFilterCount}`);
    console.log(`  - User has viewed: ${seenCount !== null}`);
    
    // Decision logic
    let hasUnseenResults = false;
    let reason = '';
    
    if (seenCount === null) {
      // Never viewed
      if (currentCount > 0) {
        hasUnseenResults = true;
        reason = 'User never viewed Filter Results';
      }
    } else {
      // User has viewed before
      if (currentCount !== seenCount) {
        hasUnseenResults = true;
        reason = `Count changed: ${seenCount} → ${currentCount}`;
      } else if (currentSignature !== seenSignature) {
        hasUnseenResults = true;
        reason = 'Content changed (different signature)';
        
        // Find what changed
        const currentIds = new Set(currentResults.map(r => r.ma_tbmt).filter(id => id));
        const seenIds = new Set(seenResults.map(r => r.ma_tbmt).filter(id => id));
        
        const newIds = [...currentIds].filter(id => !seenIds.has(id));
        const removedIds = [...seenIds].filter(id => !currentIds.has(id));
        
        if (newIds.length > 0) {
          console.log(`  🆕 New IDs: ${newIds.join(', ')}`);
        }
        if (removedIds.length > 0) {
          console.log(`  ❌ Removed IDs: ${removedIds.join(', ')}`);
        }
      } else {
        reason = 'No changes - signatures match';
      }
    }
    
    // Badge decision
    console.log(`\n🎯 Decision:`);
    console.log(`  - Has unseen: ${hasUnseenResults}`);
    console.log(`  - Reason: ${reason}`);
    
    if (hasUnseenResults) {
      const badgeNumber = Math.abs(currentCount - (seenCount || 0)) >= 2 ? '2' : '1';
      chrome.action.setBadgeText({text: badgeNumber});
      console.log(`  ✅ Badge SET to: ${badgeNumber}`);
    } else {
      console.log(`  ⭕ Badge NOT set (no changes)`);
    }
    
    // Save state
    lastFilterResults = currentResults.slice(0, 20);
    lastFilterCount = currentCount;
    
    await chrome.storage.local.set({
      lastFilterResults,
      lastFilterCount,
      lastUpdate: new Date().toISOString(),
      serverStatus: 'connected'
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

// Handle messages
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'checkNow') {
    checkForNewResults().then(() => {
      sendResponse({status: 'checked'});
    });
    return true;
  } else if (request.action === 'markFilterResultsSeen') {
    console.log(`\n${'*'.repeat(60)}`);
    console.log('👁️ USER VIEWED FILTER RESULTS TAB');
    console.log(`${'*'.repeat(60)}`);
    
    chrome.action.setBadgeText({text: ''});
    
    if (lastFilterCount !== null && lastFilterResults) {
      seenResults = JSON.parse(JSON.stringify(lastFilterResults));
      seenCount = lastFilterCount;
      
      const seenSignature = createContentSignature(seenResults);
      console.log(`📸 Snapshot taken:`);
      console.log(`  - Count: ${seenCount}`);
      console.log(`  - Items: ${seenResults.length}`);
      console.log(`  - Signature length: ${seenSignature.length}`);
      console.log(`  - First 3 IDs: ${seenResults.slice(0, 3).map(r => r.ma_tbmt || 'NO_ID').join(', ')}`);
      
      chrome.storage.local.set({
        seenResults,
        seenCount,
        seenTime: new Date().toISOString()
      }).then(() => {
        console.log('✅ Seen state saved');
        sendResponse({status: 'seen', count: seenCount});
      });
    }
    
    return true;
  }
});

console.log('🐛 Debug background script loaded');
