// Simplified Tender Monitor - Popup Script

const DEFAULT_SERVER_URL = 'http://172.16.16.76:8200';
let currentServerUrl = DEFAULT_SERVER_URL;

// Simplified popup - no user-controlled seen state needed

// Initialize popup
document.addEventListener('DOMContentLoaded', async () => {
  setupEventListeners();
  await loadSettings();
  await loadData();
  
  // Auto-refresh every 30 seconds
  setInterval(loadData, 30000);
});

function setupEventListeners() {
  // Tab navigation
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const tabName = e.target.dataset.tab;
      switchTab(tabName);
    });
  });
  
  // Refresh button
  document.getElementById('refresh-btn').addEventListener('click', async () => {
    const btn = document.getElementById('refresh-btn');
    btn.classList.add('spinning');
    
    await chrome.runtime.sendMessage({action: 'checkNow'});
    await loadData();
    
    setTimeout(() => btn.classList.remove('spinning'), 1000);
  });
  
  // Dashboard button
  document.getElementById('dashboard-btn').addEventListener('click', () => {
    // Open the full dashboard in a new tab on port 1600
    const dashboardUrl = currentServerUrl.replace(':8200', ':1600');
    chrome.tabs.create({ url: dashboardUrl });
  });
  
  // Settings button
  document.getElementById('settings-btn').addEventListener('click', () => {
    const modal = document.getElementById('settings-modal');
    modal.style.display = modal.style.display === 'none' ? 'block' : 'none';
  });
  
  // Save settings
  document.getElementById('save-settings').addEventListener('click', saveSettings);
  
  // Close settings
  document.getElementById('close-settings').addEventListener('click', () => {
    document.getElementById('settings-modal').style.display = 'none';
  });
  
  // Quick link buttons
  document.querySelectorAll('.link-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const path = e.target.dataset.path;
      // Use port 1600 for dashboard, keep 8200 for API endpoints
      let url = currentServerUrl;
      if (path === '/' || !path.startsWith('/api')) {
        url = url.replace(':8200', ':1600');
      }
      chrome.tabs.create({ url: url + path });
      document.getElementById('settings-modal').style.display = 'none';
    });
  });
}

async function loadSettings() {
  try {
    const settings = await chrome.storage.local.get(['serverUrl', 'notificationsEnabled']);
    currentServerUrl = settings.serverUrl || DEFAULT_SERVER_URL;
    document.getElementById('server-url').value = currentServerUrl;
    document.getElementById('notifications-enabled').checked = settings.notificationsEnabled !== false;
  } catch (error) {
    console.error('Error loading settings:', error);
  }
}

async function saveSettings() {
  try {
    const serverUrl = document.getElementById('server-url').value || DEFAULT_SERVER_URL;
    const notificationsEnabled = document.getElementById('notifications-enabled').checked;
    
    await chrome.storage.local.set({
      serverUrl,
      notificationsEnabled
    });
    
    currentServerUrl = serverUrl;
    document.getElementById('settings-modal').style.display = 'none';
    
    // Reload data with new settings
    await loadData();
    
  } catch (error) {
    console.error('Error saving settings:', error);
  }
}

// Server-controlled badge counting - no popup interaction needed

async function loadData() {
  try {
    // Update connection status
    updateConnectionStatus('connecting');
    
    // Load VSP Daily data
    loadVSPDaily();
    
    // Load Filter Results data
    await loadFilterResults();
    
  } catch (error) {
    console.error('Error loading data:', error);
    updateConnectionStatus('error');
  }
}

async function loadVSPDaily() {
  try {
    // Fetch VSP daily data from the specific endpoint
    const response = await fetch(`${currentServerUrl}/api/source/vietsovpetro_direct`);
    
    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }
    
    const data = await response.json();
    const results = data.live_results || data.file_results || [];
    
    // Update VSP count and last update
    document.getElementById('vsp-count').textContent = `${results.length} results`;
    document.getElementById('vsp-update').textContent = formatTime(new Date());
    
    // Display VSP results
    displayVSPResults(results);
    updateConnectionStatus('connected');
    
  } catch (error) {
    console.error('Error loading VSP daily:', error);
    document.getElementById('vsp-count').textContent = 'Error';
    document.getElementById('vsp-results').innerHTML = `
      <div class="error-message">
        Failed to load VSP daily results<br>
        <small>${error.message}</small>
      </div>
    `;
    updateConnectionStatus('error');
  }
}

async function loadFilterResults() {
  try {
    // Fetch Filter Results (combined data excluding VSP)
    const response = await fetch(`${currentServerUrl}/api/latest-results`);
    
    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }
    
    const data = await response.json();
    const results = data.results || [];
    const total = data.total || 0;
    const baselineInfo = data.baseline_info || {};
    const newItemsCount = baselineInfo.new_items_count || 0;
    
    // Update Filter Results count and last update
    document.getElementById('filter-count').textContent = `${total} results`;
    document.getElementById('filter-update').textContent = formatTime(new Date());
    
    // Show server-based change indicator
    if (newItemsCount > 0) {
      const indicator = document.getElementById('change-indicator');
      indicator.textContent = `+${newItemsCount} new`;
      indicator.style.display = 'inline-block';
      indicator.className = 'change-indicator new';
      indicator.title = `${newItemsCount} new items since baseline (${baselineInfo.baseline_count || 0})`;
    } else {
      const indicator = document.getElementById('change-indicator');
      indicator.style.display = 'none';
    }
    
    // Display Filter Results with server-based new marking
    displayFilterResults(results, newItemsCount);
    
    updateConnectionStatus('connected');
    
  } catch (error) {
    console.error('Error loading filter results:', error);
    document.getElementById('filter-count').textContent = 'Error';
    document.getElementById('filter-results').innerHTML = `
      <div class="error-message">
        Failed to load filter results<br>
        <small>${error.message}</small>
      </div>
    `;
    updateConnectionStatus('error');
  }
}

function displayVSPResults(results) {
  const container = document.getElementById('vsp-results');
  
  if (!results || results.length === 0) {
    container.innerHTML = '<div class="empty-state">No VSP daily results found</div>';
    return;
  }
  
  let html = '';
  results.slice(0, 10).forEach(result => {
    html += createResultItem(result);
  });
  
  if (results.length > 10) {
    html += `<div class="more-results">... and ${results.length - 10} more results</div>`;
  }
  
  container.innerHTML = html;
}

function displayFilterResults(results, newItemsCount = 0) {
  const container = document.getElementById('filter-results');
  
  if (!results || results.length === 0) {
    container.innerHTML = '<div class="empty-state">No filter results found</div>';
    return;
  }
  
  let html = '';
  results.slice(0, 10).forEach((result, index) => {
    // Mark items as new based on server calculation
    const isNew = index < newItemsCount;
    html += createResultItem(result, isNew);
  });
  
  if (results.length > 10) {
    const additionalNew = Math.max(0, newItemsCount - 10);
    if (additionalNew > 0) {
      html += `<div class="more-results">... and ${results.length - 10} more results (${additionalNew} more new)</div>`;
    } else {
      html += `<div class="more-results">... and ${results.length - 10} more results</div>`;
    }
  }
  
  container.innerHTML = html;
}

function createResultItem(result, isNew = false) {
  return `
    <div class="result-item ${isNew ? 'new-item' : ''}">
      ${isNew ? '<span class="new-badge">NEW</span>' : ''}
      <div class="result-code">${escapeHtml(result.ma_tbmt || 'N/A')}</div>
      <div class="result-content">${escapeHtml(result.noi_dung || 'No description')}</div>
      <div class="result-meta">
        <span class="meta-item">📅 ${escapeHtml(result.thoi_gian_sua_tbmt || result.ngay_dang_tai || 'N/A')}</span>
        ${result.thoi_diem_dong_thau && result.thoi_diem_dong_thau !== 'N/A' ? 
          `<span class="meta-item">⏰ ${escapeHtml(result.thoi_diem_dong_thau)}</span>` : ''}
      </div>
    </div>
  `;
}

function switchTab(tabName) {
  // Update tab buttons
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.tab === tabName);
  });
  
  // Update tab panes
  document.querySelectorAll('.tab-pane').forEach(pane => {
    pane.classList.toggle('active', pane.id === `${tabName}-tab`);
  });
}

function updateConnectionStatus(status) {
  const statusDot = document.getElementById('status-dot');
  const statusLabel = document.getElementById('status-label');
  
  switch(status) {
    case 'connected':
      statusDot.className = 'status-dot connected';
      statusLabel.textContent = 'Connected';
      break;
    case 'error':
      statusDot.className = 'status-dot error';
      statusLabel.textContent = 'Error';
      break;
    default:
      statusDot.className = 'status-dot connecting';
      statusLabel.textContent = 'Connecting...';
  }
}

function formatTime(date) {
  return date.toLocaleTimeString('en-US', { 
    hour: '2-digit', 
    minute: '2-digit' 
  });
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

console.log('Simplified Tender Monitor loaded');