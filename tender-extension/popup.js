// Tender Alert Monitor - Popup Script
// Handles the popup interface when users click the extension icon

// Configuration
const DEFAULT_SERVER_URL = 'http://172.16.16.76:8200';
let currentServerUrl = DEFAULT_SERVER_URL;

// DOM elements
let statusText, statusDot, statusLabel, resultsContainer, lastUpdateElement;
let refreshBtn, settingsBtn, settingsPanel, serverUrlInput;
let notificationsEnabled, soundEnabled, errorModal;

// Initialize popup when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
  initializeElements();
  setupEventListeners();
  loadSettings();
  loadResults();
  
  // Clear badge when popup is opened
  chrome.runtime.sendMessage({action: 'clearBadge'});
});

function initializeElements() {
  // Status elements
  statusText = document.getElementById('status-text');
  statusDot = document.getElementById('status-dot');
  statusLabel = document.getElementById('status-label');
  resultsContainer = document.getElementById('results-container');
  lastUpdateElement = document.getElementById('last-update');
  
  // Button elements
  refreshBtn = document.getElementById('refresh-btn');
  settingsBtn = document.getElementById('settings-btn');
  
  // Settings elements
  settingsPanel = document.getElementById('settings-panel');
  serverUrlInput = document.getElementById('server-url');
  notificationsEnabled = document.getElementById('notifications-enabled');
  soundEnabled = document.getElementById('sound-enabled');
  
  // Error modal
  errorModal = document.getElementById('error-modal');
}

function setupEventListeners() {
  // Refresh button
  refreshBtn.addEventListener('click', function() {
    refreshBtn.classList.add('spinning');
    chrome.runtime.sendMessage({action: 'checkNow'}, function(response) {
      setTimeout(() => {
        refreshBtn.classList.remove('spinning');
        loadResults();
      }, 1000);
    });
  });
  
  // Settings button
  settingsBtn.addEventListener('click', function() {
    const isVisible = settingsPanel.style.display !== 'none';
    settingsPanel.style.display = isVisible ? 'none' : 'block';
    settingsBtn.classList.toggle('active', !isVisible);
  });
  
  // Settings actions
  document.getElementById('save-settings').addEventListener('click', saveSettings);
  document.getElementById('cancel-settings').addEventListener('click', function() {
    settingsPanel.style.display = 'none';
    settingsBtn.classList.remove('active');
    loadSettings(); // Reset to saved values
  });
  
  // Footer actions
  document.getElementById('open-server-btn').addEventListener('click', function() {
    chrome.tabs.create({url: `${currentServerUrl}/api/latest-results`});
  });
  
  // Error modal actions
  document.getElementById('retry-btn').addEventListener('click', function() {
    errorModal.style.display = 'none';
    refreshBtn.click(); // Trigger refresh
  });
  
  document.getElementById('close-error-btn').addEventListener('click', function() {
    errorModal.style.display = 'none';
  });
}

async function loadSettings() {
  try {
    const settings = await chrome.storage.local.get([
      'serverUrl', 
      'notificationsEnabled', 
      'soundEnabled'
    ]);
    
    currentServerUrl = settings.serverUrl || DEFAULT_SERVER_URL;
    serverUrlInput.value = currentServerUrl;
    notificationsEnabled.checked = settings.notificationsEnabled !== false; // Default true
    soundEnabled.checked = settings.soundEnabled === true; // Default false
    
  } catch (error) {
    console.error('Error loading settings:', error);
  }
}

async function saveSettings() {
  try {
    const newServerUrl = serverUrlInput.value.trim() || DEFAULT_SERVER_URL;
    
    // Validate URL format
    try {
      new URL(newServerUrl);
    } catch {
      alert('Please enter a valid server URL (e.g., http://localhost:8000)');
      return;
    }
    
    currentServerUrl = newServerUrl;
    
    await chrome.storage.local.set({
      serverUrl: currentServerUrl,
      notificationsEnabled: notificationsEnabled.checked,
      soundEnabled: soundEnabled.checked
    });
    
    settingsPanel.style.display = 'none';
    settingsBtn.classList.remove('active');
    
    // Show success feedback
    showTemporaryMessage('Settings saved successfully!', 'success');
    
    // Refresh results with new settings
    setTimeout(loadResults, 500);
    
  } catch (error) {
    console.error('Error saving settings:', error);
    showTemporaryMessage('Error saving settings', 'error');
  }
}

async function loadResults() {
  try {
    // Get stored results from background script
    const stored = await chrome.storage.local.get([
      'latestResults', 
      'lastUpdate', 
      'totalCount', 
      'serverStatus',
      'lastError'
    ]);
    
    // Update status display
    updateStatus(stored);
    
    if (stored.latestResults && stored.latestResults.length > 0) {
      displayResults(stored.latestResults, stored.totalCount);
    } else if (stored.serverStatus === 'error') {
      showErrorState(stored.lastError);
    } else {
      showEmptyState();
    }
    
  } catch (error) {
    console.error('Error loading results:', error);
    showErrorState('Failed to load results from storage');
  }
}

function updateStatus(stored) {
  const isConnected = stored.serverStatus === 'connected';
  const hasError = stored.serverStatus === 'error';
  
  // Update connection status
  statusDot.className = `status-dot ${isConnected ? 'connected' : hasError ? 'error' : 'connecting'}`;
  statusLabel.textContent = isConnected ? 'Connected' : hasError ? 'Error' : 'Connecting...';
  
  // Update status text
  if (stored.totalCount > 0) {
    statusText.textContent = `Found ${stored.totalCount} tender${stored.totalCount !== 1 ? 's' : ''}`;
  } else if (hasError) {
    statusText.textContent = 'Connection failed';
  } else {
    statusText.textContent = 'No tenders found';
  }
  
  // Update last update time
  if (stored.lastUpdate) {
    lastUpdateElement.textContent = `Last updated: ${stored.lastUpdate}`;
  }
}

function displayResults(results, totalCount) {
  if (!results || results.length === 0) {
    showEmptyState();
    return;
  }
  
  let html = '';
  
  // Show up to 15 results in popup
  const displayResults = results.slice(0, 15);
  
  displayResults.forEach((result, index) => {
    const isNew = index < 3; // Mark first 3 as "new"
    html += `
      <div class="tender-item ${isNew ? 'new-item' : ''}">
        <div class="tender-header">
          <div class="tender-code">${escapeHtml(result.ma_tbmt || 'N/A')}</div>
          ${isNew ? '<span class="new-badge">MỚI</span>' : ''}
        </div>
        <div class="tender-content">
          ${escapeHtml(result.noi_dung || 'N/A')}
        </div>
        <div class="tender-meta">
          <div class="tender-org">
            <span class="meta-label">Bên mời thầu:</span>
            ${escapeHtml(result.ben_moi_thau || 'N/A')}
          </div>
          ${result.thoi_diem_dong_thau && result.thoi_diem_dong_thau !== 'N/A' ? `
            <div class="tender-deadline">
              <span class="meta-label">Hạn nộp:</span>
              ${escapeHtml(result.thoi_diem_dong_thau)}
            </div>
          ` : ''}
        </div>
      </div>
    `;
  });
  
  // Add "show more" message if there are more results
  if (results.length > 15) {
    html += `
      <div class="show-more">
        <div class="show-more-text">
          ... và ${results.length - 15} tender khác
        </div>
        <button class="show-more-btn" onclick="chrome.tabs.create({url: '${currentServerUrl}/api/latest-results'})">
          Xem tất cả
        </button>
      </div>
    `;
  }
  
  resultsContainer.innerHTML = html;
}

function showEmptyState() {
  resultsContainer.innerHTML = `
    <div class="empty-state">
      <div class="empty-icon">📋</div>
      <div class="empty-title">No tenders found</div>
      <div class="empty-subtitle">
        The monitoring system is running but hasn't found any new tenders yet.
      </div>
      <button class="empty-action-btn" onclick="document.getElementById('refresh-btn').click()">
        🔄 Check Again
      </button>
    </div>
  `;
}

function showErrorState(errorMessage) {
  resultsContainer.innerHTML = `
    <div class="error-state">
      <div class="error-icon">⚠️</div>
      <div class="error-title">Connection Error</div>
      <div class="error-subtitle">
        ${escapeHtml(errorMessage || 'Unable to connect to the tender monitoring server')}
      </div>
      <div class="error-actions">
        <button class="error-action-btn" onclick="document.getElementById('refresh-btn').click()">
          🔄 Retry
        </button>
        <button class="error-action-btn secondary" onclick="document.getElementById('settings-btn').click()">
          ⚙️ Settings
        </button>
      </div>
    </div>
  `;
}

function showTemporaryMessage(message, type = 'info') {
  const messageDiv = document.createElement('div');
  messageDiv.className = `temporary-message ${type}`;
  messageDiv.textContent = message;
  
  document.body.appendChild(messageDiv);
  
  // Animate in
  setTimeout(() => messageDiv.classList.add('show'), 100);
  
  // Remove after 3 seconds
  setTimeout(() => {
    messageDiv.classList.remove('show');
    setTimeout(() => document.body.removeChild(messageDiv), 300);
  }, 3000);
}

// Utility function to escape HTML
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// Auto-refresh every 30 seconds while popup is open
setInterval(loadResults, 30000);

console.log('Tender Monitor popup script loaded');
