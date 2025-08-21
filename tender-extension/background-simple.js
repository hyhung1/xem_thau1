// Simplified Tender Alert Monitor - Background Service Worker
// This version is more stable and has better error handling

// Configuration
const SERVER_URL = 'http://172.16.16.76:8000';
const CHECK_INTERVAL_MINUTES = 1;
const ALARM_NAME = 'tender-check';

let lastResultsCount = 0;
let isFirstRun = true;

console.log('Tender Monitor background script starting...');

// Initialize extension when installed
chrome.runtime.onInstalled.addListener((details) => {
  console.log('Tender Monitor Extension installed');
  
  // Set up periodic alarm for checking tenders
  chrome.alarms.create(ALARM_NAME, {
    delayInMinutes: 0.1, // Start immediately
    periodInMinutes: CHECK_INTERVAL_MINUTES
  });
  
  // Initialize badge
  setBadge('', '#4285f4');
  
  // Show welcome notification
  showNotification('🔔 Tender Monitor Started', `Extension is monitoring for new tenders every ${CHECK_INTERVAL_MINUTES} minute(s)`);
});

// Handle startup
chrome.runtime.onStartup.addListener(() => {
  console.log('Tender Monitor Extension started');
});

// Listen for alarm (periodic check)
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) {
    checkForNewTenders();
  }
});

// Simplified function to check for new tenders
async function checkForNewTenders() {
  console.log('Checking for new tenders...');
  
  try {
    // Simple fetch with timeout
    const response = await Promise.race([
      fetch(`${SERVER_URL}/api/latest-results`),
      new Promise((_, reject) => 
        setTimeout(() => reject(new Error('Timeout')), 10000)
      )
    ]);
    
    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }
    
    const data = await response.json();
    console.log(`Received ${data.total || 0} tenders from server`);
    
    // Check if results have changed
    const currentCount = data.total || 0;
    const hasNewTenders = !isFirstRun && currentCount > lastResultsCount;
    
    if (hasNewTenders) {
      console.log('New tenders detected! Showing notification...');
      const newCount = currentCount - lastResultsCount;
      showNotification(
        `🔔 New Tenders Found! (${newCount})`, 
        `Total: ${currentCount} tenders available`
      );
    }
    
    // Update stored data
    lastResultsCount = currentCount;
    isFirstRun = false;
    
    // Update badge and storage
    setBadge(currentCount > 0 ? currentCount.toString() : '', '#4285f4');
    await saveToStorage({
      'latestResults': data.results || [],
      'lastUpdate': new Date().toLocaleString(),
      'totalCount': currentCount,
      'serverStatus': 'connected',
      'lastError': null
    });
    
  } catch (error) {
    console.error('Error checking tenders:', error);
    handleError(error);
  }
}

// Simplified error handling
function handleError(error) {
  try {
    setBadge('!', '#FF0000');
    saveToStorage({
      'serverStatus': 'error',
      'lastError': error.message || 'Connection failed',
      'lastUpdate': new Date().toLocaleString()
    });
  } catch (e) {
    console.error('Error in error handler:', e);
  }
}

// Safe badge setting
function setBadge(text, color) {
  try {
    chrome.action.setBadgeText({text: text});
    chrome.action.setBadgeBackgroundColor({color: color});
  } catch (e) {
    console.error('Error setting badge:', e);
  }
}

// Safe storage
async function saveToStorage(data) {
  try {
    await chrome.storage.local.set(data);
  } catch (e) {
    console.error('Error saving to storage:', e);
  }
}

// Safe notification
function showNotification(title, message) {
  try {
    chrome.notifications.create({
      type: 'basic',
      title: title,
      message: message
    });
  } catch (e) {
    console.error('Error showing notification:', e);
  }
}

// Handle notification clicks
chrome.notifications.onClicked.addListener((notificationId) => {
  try {
    chrome.tabs.create({url: `${SERVER_URL}/api/latest-results`});
    chrome.notifications.clear(notificationId);
  } catch (e) {
    console.error('Error handling notification click:', e);
  }
});

// Listen for messages from popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  try {
    if (request.action === 'checkNow') {
      checkForNewTenders().then(() => {
        sendResponse({status: 'checking'});
      }).catch((error) => {
        sendResponse({status: 'error', error: error.message});
      });
      return true; // Keep message channel open for async response
    } else if (request.action === 'clearBadge') {
      setBadge('', '#4285f4');
      sendResponse({status: 'cleared'});
    }
  } catch (e) {
    console.error('Error handling message:', e);
    sendResponse({status: 'error', error: e.message});
  }
});

console.log('Tender Monitor background script loaded');
