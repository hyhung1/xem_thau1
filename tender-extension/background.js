// Tender Alert Monitor - Background Service Worker
// This runs continuously to monitor for new tenders

// Configuration - Update these to match your server
const SERVER_URL = 'http://172.16.16.76:8200';  // Server network IP address
const CHECK_INTERVAL_MINUTES = 1;  // Check every 1 minute (minimum for Chrome extensions)
const ALARM_NAME = 'tender-check';

let lastResultsHash = '';
let isFirstRun = true;

// Initialize extension when installed
chrome.runtime.onInstalled.addListener((details) => {
  console.log('Tender Monitor Extension installed');
  
  // Set up periodic alarm for checking tenders
  chrome.alarms.create(ALARM_NAME, {
    delayInMinutes: 0.1, // Start immediately (0.1 = 6 seconds)
    periodInMinutes: CHECK_INTERVAL_MINUTES
  });
  
  // Show welcome notification
  chrome.notifications.create('welcome', {
    type: 'basic',
    title: '🔔 Tender Monitor Started',
    message: `Extension is now monitoring for new tenders every ${CHECK_INTERVAL_MINUTES} minute(s)`
  });
  
  // Initialize badge
  chrome.action.setBadgeBackgroundColor({color: '#4285f4'});
});

// Handle startup
chrome.runtime.onStartup.addListener(() => {
  console.log('Tender Monitor Extension started');
  // Alarms persist across browser restarts, so no need to recreate
});

// Listen for alarm (periodic check)
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) {
    checkForNewTenders();
  }
});

// Main function to check for new tenders
async function checkForNewTenders() {
  console.log('Checking for new tenders...');
  
  try {
    // Fetch latest results from your backend
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 10000); // 10 second timeout
    
    const response = await fetch(`${SERVER_URL}/api/latest-results`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
      signal: controller.signal
    });
    
    clearTimeout(timeoutId);
    
    if (!response.ok) {
      throw new Error(`Server responded with ${response.status}: ${response.statusText}`);
    }
    
    const data = await response.json();
    console.log(`Received ${data.total} tenders from server`);
    
    // Create hash to detect changes (use first 3 results for comparison)
    const compareData = data.results.slice(0, 3).map(r => ({
      ma_tbmt: r.ma_tbmt,
      noi_dung: r.noi_dung
    }));
    const currentHash = JSON.stringify(compareData);
    
    // Check if results have changed
    const hasChanges = lastResultsHash && lastResultsHash !== currentHash && !isFirstRun;
    
    if (hasChanges) {
      console.log('New tenders detected! Showing notification...');
      showNotification(data.results, data.total);
    } else if (isFirstRun) {
      console.log('First run - storing initial results');
      isFirstRun = false;
    } else {
      console.log('No new tenders found');
    }
    
    // Update stored hash
    lastResultsHash = currentHash;
    
    // Update badge with total count
    const badgeText = data.total > 0 ? data.total.toString() : '';
    chrome.action.setBadgeText({text: badgeText});
    
    // Store results for popup display
    await chrome.storage.local.set({
      'latestResults': data.results,
      'lastUpdate': new Date().toLocaleString('en-US'),
      'totalCount': data.total,
      'serverStatus': 'connected',
      'lastError': null
    });
    
  } catch (error) {
    console.error('Error checking tenders:', error);
    
    try {
      // Update badge to show error
      chrome.action.setBadgeText({text: '!'});
      chrome.action.setBadgeBackgroundColor({color: '#FF0000'});
      
      // Store error information
      await chrome.storage.local.set({
        'serverStatus': 'error',
        'lastError': error.message || 'Unknown error',
        'lastUpdate': new Date().toLocaleString('en-US')
      });
      
      // Show error notification (only once every 10 minutes to avoid spam)
      const stored = await chrome.storage.local.get(['lastErrorNotification']);
      const now = Date.now();
      const tenMinutes = 10 * 60 * 1000;
      
      if (!stored.lastErrorNotification || (now - stored.lastErrorNotification) > tenMinutes) {
        chrome.notifications.create('error', {
          type: 'basic',
          title: '⚠️ Tender Monitor Connection Error',
          message: `Cannot connect to server: ${(error.message || 'Unknown error').substring(0, 100)}`
        });
        
        await chrome.storage.local.set({
          'lastErrorNotification': now
        });
      }
    } catch (storageError) {
      console.error('Error handling error:', storageError);
    }
  }
}

// Show notification for new tenders
function showNotification(results, totalCount) {
  if (!results || results.length === 0) return;
  
  const latest = results[0];
  const title = `🔔 New Tenders Found! (${totalCount})`;
  
  // Create message with latest tender info
  let message = `Latest: ${latest.ma_tbmt || 'N/A'}\n`;
  message += `${(latest.noi_dung || 'N/A').substring(0, 80)}`;
  if (latest.noi_dung && latest.noi_dung.length > 80) {
    message += '...';
  }
  
  chrome.notifications.create('new-tenders', {
    type: 'basic',
    title: title,
    message: message,
    buttons: [
      {title: '👀 View All'},
      {title: '✖️ Dismiss'}
    ],
    requireInteraction: true // Keep notification visible until user interacts
  });
  
  // Play notification sound (if user has enabled it)
  console.log('New tender notification shown');
}

// Handle notification clicks
chrome.notifications.onClicked.addListener((notificationId) => {
  if (notificationId === 'new-tenders') {
    // Open the extension popup or server page
    chrome.tabs.create({
      url: `${SERVER_URL}/api/latest-results`
    });
  }
  chrome.notifications.clear(notificationId);
});

// Handle notification button clicks
chrome.notifications.onButtonClicked.addListener((notificationId, buttonIndex) => {
  if (notificationId === 'new-tenders') {
    if (buttonIndex === 0) { // View All button
      chrome.tabs.create({
        url: `${SERVER_URL}/api/latest-results`
      });
    }
    // Both buttons dismiss the notification
    chrome.notifications.clear(notificationId);
  }
});

// Handle extension icon click (clear badge when popup is opened)
chrome.action.onClicked.addListener(() => {
  // This won't fire if popup is defined, but keeping for completeness
  chrome.action.setBadgeText({text: ''});
});

// Listen for messages from popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'checkNow') {
    // Manual check requested from popup
    checkForNewTenders().then(() => {
      sendResponse({status: 'checking'});
    });
    return true; // Keep message channel open for async response
  } else if (request.action === 'clearBadge') {
    // Clear badge when popup is viewed
    chrome.action.setBadgeText({text: ''});
    chrome.action.setBadgeBackgroundColor({color: '#4285f4'});
    sendResponse({status: 'cleared'});
  }
});

// Log extension lifecycle
console.log('Tender Monitor background script loaded');
