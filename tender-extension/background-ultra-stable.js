// Ultra-Stable Tender Alert Monitor - Background Service Worker
// This version has maximum stability and comprehensive error handling

// Configuration
const SERVER_URL = 'http://172.16.16.76:8200';
const CHECK_INTERVAL_MINUTES = 2; // Increased to 2 minutes to reduce load
const ALARM_NAME = 'tender-check';

// State variables
let lastResultsCount = 0;
let isFirstRun = true;
let isChecking = false; // Prevent concurrent checks

console.log('🔔 Ultra-Stable Tender Monitor starting...');

// Wrap all Chrome API calls with error handling
function safeApiCall(apiCall, fallback = null) {
  try {
    return apiCall();
  } catch (error) {
    console.error('Chrome API error:', error);
    return fallback;
  }
}

// Safe async API call wrapper
async function safeAsyncApiCall(apiCall, fallback = null) {
  try {
    return await apiCall();
  } catch (error) {
    console.error('Chrome async API error:', error);
    return fallback;
  }
}

// Ultra-safe badge setting
function setBadge(text, color) {
  safeApiCall(() => {
    if (chrome.action && chrome.action.setBadgeText) {
      chrome.action.setBadgeText({text: String(text || '')});
    }
  });
  
  safeApiCall(() => {
    if (chrome.action && chrome.action.setBadgeBackgroundColor) {
      chrome.action.setBadgeBackgroundColor({color: color || '#4285f4'});
    }
  });
}

// Ultra-safe storage
async function safeStorage(data) {
  return await safeAsyncApiCall(async () => {
    if (chrome.storage && chrome.storage.local) {
      await chrome.storage.local.set(data);
      return true;
    }
    return false;
  }, false);
}

// Ultra-safe notification
function safeNotification(title, message, notificationId = null) {
  safeApiCall(() => {
    if (chrome.notifications && chrome.notifications.create) {
      const options = {
        type: 'basic',
        title: String(title || 'Tender Monitor'),
        message: String(message || 'Notification')
      };
      
      if (notificationId) {
        chrome.notifications.create(notificationId, options);
      } else {
        chrome.notifications.create(options);
      }
    }
  });
}

// Ultra-safe network request
async function safeNetworkRequest(url, timeoutMs = 15000) {
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      reject(new Error('Network timeout'));
    }, timeoutMs);

    fetch(url)
      .then(response => {
        clearTimeout(timeout);
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        return response.json();
      })
      .then(data => resolve(data))
      .catch(error => {
        clearTimeout(timeout);
        reject(error);
      });
  });
}

// Main checking function with maximum safety
async function checkForNewTenders() {
  // Prevent concurrent checks
  if (isChecking) {
    console.log('Already checking, skipping this round');
    return;
  }
  
  isChecking = true;
  console.log('🔍 Checking for new tenders...');
  
  try {
    // Network request with timeout
    const data = await safeNetworkRequest(`${SERVER_URL}/api/latest-results`, 15000);
    
    if (!data) {
      throw new Error('No data received from server');
    }
    
    const currentCount = Math.max(0, parseInt(data.total) || 0);
    console.log(`📊 Received ${currentCount} tenders from server`);
    
    // Check for new tenders
    const hasNewTenders = !isFirstRun && currentCount > lastResultsCount;
    
    if (hasNewTenders) {
      const newCount = currentCount - lastResultsCount;
      console.log(`🆕 ${newCount} new tenders detected!`);
      
      safeNotification(
        `🔔 New Tenders Found! (${newCount})`,
        `Total: ${currentCount} tenders available`,
        'new-tenders'
      );
    } else if (isFirstRun) {
      console.log('✅ First run completed');
    } else {
      console.log('📋 No new tenders found');
    }
    
    // Update state
    lastResultsCount = currentCount;
    isFirstRun = false;
    
    // Update UI
    setBadge(currentCount > 0 ? currentCount : '', '#34a853');
    
    // Save to storage
    await safeStorage({
      'latestResults': Array.isArray(data.results) ? data.results : [],
      'lastUpdate': new Date().toLocaleString(),
      'totalCount': currentCount,
      'serverStatus': 'connected',
      'lastError': null,
      'lastSuccessTime': Date.now()
    });
    
    console.log('✅ Check completed successfully');
    
  } catch (error) {
    console.error('❌ Error during tender check:', error);
    handleError(error);
  } finally {
    isChecking = false;
  }
}

// Ultra-safe error handling
function handleError(error) {
  try {
    const errorMessage = error.message || 'Unknown error';
    console.error('🚨 Handling error:', errorMessage);
    
    // Update badge to show error
    setBadge('!', '#ea4335');
    
    // Save error to storage
    safeStorage({
      'serverStatus': 'error',
      'lastError': errorMessage,
      'lastUpdate': new Date().toLocaleString(),
      'lastErrorTime': Date.now()
    });
    
    // Show error notification only once every 30 minutes
    safeAsyncApiCall(async () => {
      const stored = await chrome.storage.local.get(['lastErrorNotificationTime']);
      const now = Date.now();
      const thirtyMinutes = 30 * 60 * 1000;
      
      if (!stored.lastErrorNotificationTime || (now - stored.lastErrorNotificationTime) > thirtyMinutes) {
        safeNotification(
          '⚠️ Tender Monitor Error',
          `Connection issue: ${errorMessage.substring(0, 50)}...`,
          'error'
        );
        
        await safeStorage({'lastErrorNotificationTime': now});
      }
    });
    
  } catch (handlerError) {
    console.error('🔥 Error in error handler:', handlerError);
  }
}

// Initialize extension with maximum safety
safeApiCall(() => {
  if (chrome.runtime && chrome.runtime.onInstalled) {
    chrome.runtime.onInstalled.addListener((details) => {
      console.log('🚀 Extension installed/updated:', details.reason);
      
      // Set up alarm
      safeApiCall(() => {
        if (chrome.alarms) {
          chrome.alarms.create(ALARM_NAME, {
            delayInMinutes: 0.2, // Start after 12 seconds
            periodInMinutes: CHECK_INTERVAL_MINUTES
          });
        }
      });
      
      // Initialize UI
      setBadge('', '#4285f4');
      
      // Welcome notification
      safeNotification(
        '🔔 Tender Monitor Started',
        `Checking every ${CHECK_INTERVAL_MINUTES} minutes`,
        'welcome'
      );
      
      // Initial check after 5 seconds
      setTimeout(() => {
        checkForNewTenders();
      }, 5000);
    });
  }
});

// Handle startup
safeApiCall(() => {
  if (chrome.runtime && chrome.runtime.onStartup) {
    chrome.runtime.onStartup.addListener(() => {
      console.log('🔄 Extension started on browser startup');
    });
  }
});

// Handle alarms
safeApiCall(() => {
  if (chrome.alarms && chrome.alarms.onAlarm) {
    chrome.alarms.onAlarm.addListener((alarm) => {
      if (alarm && alarm.name === ALARM_NAME) {
        console.log('⏰ Alarm triggered');
        checkForNewTenders();
      }
    });
  }
});

// Handle notification clicks
safeApiCall(() => {
  if (chrome.notifications && chrome.notifications.onClicked) {
    chrome.notifications.onClicked.addListener((notificationId) => {
      safeApiCall(() => {
        if (chrome.tabs && chrome.tabs.create) {
          chrome.tabs.create({url: `${SERVER_URL}/api/latest-results`});
        }
        if (chrome.notifications && chrome.notifications.clear) {
          chrome.notifications.clear(notificationId);
        }
      });
    });
  }
});

// Handle messages from popup
safeApiCall(() => {
  if (chrome.runtime && chrome.runtime.onMessage) {
    chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
      try {
        if (request && request.action === 'checkNow') {
          console.log('📱 Manual check requested from popup');
          checkForNewTenders()
            .then(() => sendResponse({status: 'success'}))
            .catch(error => sendResponse({status: 'error', error: error.message}));
          return true; // Keep message channel open
        } else if (request && request.action === 'clearBadge') {
          setBadge('', '#4285f4');
          sendResponse({status: 'cleared'});
        } else if (request && request.action === 'getStatus') {
          sendResponse({
            status: 'active',
            isChecking: isChecking,
            lastCount: lastResultsCount,
            serverUrl: SERVER_URL
          });
        }
      } catch (error) {
        console.error('🚨 Message handler error:', error);
        sendResponse({status: 'error', error: error.message});
      }
    });
  }
});

// Global error handler
if (typeof window !== 'undefined') {
  window.addEventListener('error', (event) => {
    console.error('🔥 Global error:', event.error);
  });
  
  window.addEventListener('unhandledrejection', (event) => {
    console.error('🔥 Unhandled promise rejection:', event.reason);
  });
}

console.log('✅ Ultra-Stable Tender Monitor loaded successfully');

// Health check - run a test after 10 seconds
setTimeout(() => {
  console.log('🏥 Running health check...');
  safeApiCall(() => {
    if (chrome.storage && chrome.storage.local) {
      chrome.storage.local.set({'healthCheck': Date.now()});
      console.log('✅ Health check passed');
    } else {
      console.error('❌ Health check failed - Chrome APIs not available');
    }
  });
}, 10000);
