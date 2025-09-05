import React, { useState, useEffect, useCallback } from 'react';

const Results = ({ searchKeywords }) => {
  const [results, setResults] = useState([]);
  const [vietsovpetroDirectResults, setVietsovpetroDirectResults] = useState([]);
  const [activeTab, setActiveTab] = useState('combined');
  const [loading, setLoading] = useState(false);
  const [vietsovpetroLoading, setVietsovpetroLoading] = useState(false);
  const [message, setMessage] = useState('');
  const [lastAlertCheck, setLastAlertCheck] = useState(0);
  const [lastUpdated, setLastUpdated] = useState(null);

  const showMessage = (text, type = 'info') => {
    setMessage({ text, type });
    setTimeout(() => setMessage(''), 5000);
  };

  const formatLastUpdated = (date) => {
    if (!date) return 'Never';
    
    // Format: DD/MM/YYYY HH:MM:SS AM/PM
    const day = date.getDate().toString().padStart(2, '0');
    const month = (date.getMonth() + 1).toString().padStart(2, '0');
    const year = date.getFullYear();
    
    let hours = date.getHours();
    const ampm = hours >= 12 ? 'PM' : 'AM';
    hours = hours % 12;
    hours = hours ? hours : 12; // 0 should be 12
    const formattedHours = hours.toString().padStart(2, '0');
    
    const minutes = date.getMinutes().toString().padStart(2, '0');
    const seconds = date.getSeconds().toString().padStart(2, '0');
    
    return `${day}/${month}/${year} ${formattedHours}:${minutes}:${seconds} ${ampm}`;
  };

  const performSearch = useCallback(async () => {
    if (!searchKeywords || searchKeywords.length === 0) {
      showMessage('Please add keywords first', 'warning');
      return;
    }

    setLoading(true);
    showMessage('Searching...', 'info');
    
    try {
      const keywordsParam = searchKeywords.join(',');
      const response = await fetch(`/api/latest-results?keywords=${encodeURIComponent(keywordsParam)}`);
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      const newResults = data.results || [];
      
      setResults(newResults);
      setLastUpdated(new Date());
      
      if (newResults.length > 0) {
        showMessage(`Found ${newResults.length} results`, 'success');
      } else {
        showMessage('No results found', 'info');
      }
      
    } catch (error) {
      console.error('Search error:', error);
      setResults([]);
      showMessage('Search failed. Please try again.', 'error');
    } finally {
      setLoading(false);
    }
  }, [searchKeywords]);

  const fetchVietsovpetroDirectResults = useCallback(async () => {
    setVietsovpetroLoading(true);
    
    try {
      const response = await fetch('/api/source/vietsovpetro_direct');
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      const newResults = data.live_results || [];
      
      setVietsovpetroDirectResults(newResults);
      setLastUpdated(new Date());
      
      console.log(`Fetched ${newResults.length} Vietsovpetro Direct results`);
      
    } catch (error) {
      console.error('Vietsovpetro Direct fetch error:', error);
      setVietsovpetroDirectResults([]);
    } finally {
      setVietsovpetroLoading(false);
    }
  }, []);

  // Check for backend changes (minimal polling - only when necessary)
  const checkForBackendChanges = useCallback(async () => {
    try {
      const response = await fetch('/api/monitoring/status');
      const data = await response.json();
      
      // Update timestamp every time we check (shows system is actively monitoring)
      setLastUpdated(new Date());
      
      // Only proceed if monitoring is active and there are new alerts
      if (!data.monitoring_active || data.total_alerts <= lastAlertCheck) {
        console.log(`[${new Date().toLocaleTimeString()}] Checked for updates - no new changes`);
        return;
      }
      
      // Get only the latest alerts to minimize data transfer
      const alertsResponse = await fetch('/api/monitoring/alerts');
      const alertsData = await alertsResponse.json();
      
      const recentAlerts = alertsData.alerts || [];
      
      // Find new alerts since last check
      const newAlerts = recentAlerts.slice(lastAlertCheck);
      
      // Only refresh if there are actual result changes (not just monitoring errors)
      const resultChangeAlerts = newAlerts.filter(alert => 
        alert.alert_type === 'results_changed' && 
        alert.changes && 
        alert.changes.has_changes === true
      );
      
      if (resultChangeAlerts.length > 0 && searchKeywords && searchKeywords.length > 0) {
        // Calculate total changes
        const totalAdded = resultChangeAlerts.reduce((sum, alert) => 
          sum + (alert.changes?.added?.length || 0), 0
        );
        const totalRemoved = resultChangeAlerts.reduce((sum, alert) => 
          sum + (alert.changes?.removed?.length || 0), 0
        );
        
        console.log(`Backend detected ${totalAdded} new and ${totalRemoved} removed results, refreshing...`);
        
        if (totalAdded > 0 && totalRemoved > 0) {
          showMessage(`${totalAdded} new results added, ${totalRemoved} removed`, 'success');
        } else if (totalAdded > 0) {
          showMessage(`${totalAdded} new results found`, 'success');
        } else if (totalRemoved > 0) {
          showMessage(`${totalRemoved} results removed`, 'warning');
        }
        
        // Refresh results only when there are actual changes
        await performSearch();
        // Note: performSearch() already updates setLastUpdated, so no need to set it again here
      }
      
      setLastAlertCheck(data.total_alerts);
    } catch (error) {
      console.error('Error checking for backend changes:', error);
      // Still update timestamp even on error to show system is trying
      setLastUpdated(new Date());
    }
  }, [lastAlertCheck, searchKeywords, performSearch]);

  // Load initial results when component mounts with keywords
  useEffect(() => {
    if (searchKeywords && searchKeywords.length > 0) {
      performSearch();
      fetchVietsovpetroDirectResults();
    }
  }, [searchKeywords, performSearch, fetchVietsovpetroDirectResults]);

  // Set up minimal polling to check for backend changes
  useEffect(() => {
    if (!searchKeywords || searchKeywords.length === 0) return;

    // Check for changes every 15 seconds (more frequent monitoring)
    // This allows faster detection of backend changes
    const interval = setInterval(() => {
      checkForBackendChanges();
    }, 15000);

    return () => clearInterval(interval);
  }, [searchKeywords, checkForBackendChanges]);

  // No need to update timestamp display since we're showing absolute time

  const renderResultsList = (resultsList, isLoading, emptyMessage) => {
    if (isLoading) {
      return (
        <div className="loading">
          <i className="fas fa-spinner fa-spin"></i>
          Searching for tenders...
        </div>
      );
    }
    
    if (resultsList.length === 0) {
      return (
        <div className="empty-state">
          {emptyMessage}
        </div>
      );
    }
    
    return resultsList.map((result, index) => (
      <div key={index} className="result-item">
        <div className="result-main">
          <div className="result-layout">
            <div className="result-left-section">
              <div className="result-code">
                <strong>Mã TBMT:</strong> {result.ma_tbmt || 'N/A'}
              </div>
              <div className="result-content">
                <strong>Nội dung:</strong> {result.noi_dung || 'N/A'}
              </div>
            </div>
            <div className="result-dates-aligned">
              <div className="result-posted-date">
                <i className="fas fa-calendar-plus"></i>
                <span><strong>Ngày đăng tải:</strong> {result.thoi_gian_sua_tbmt || 'N/A'}</span>
              </div>
              <div className="result-closing-date">
                <i className="fas fa-calendar-times"></i>
                <span><strong>Ngày đóng thầu:</strong> {result.thoi_diem_dong_thau || 'N/A'}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    ));
  };

  return (
    <div className="card">
      <div className="card-header" style={{ marginTop: '-15px', position: 'relative' }}>
        <i className="fas fa-list"></i>
        <h2>Search Results</h2>
        {searchKeywords && searchKeywords.length > 0 && (
          <div style={{ 
            fontSize: '15px', 
            color: '#666', 
            position: 'absolute',
            right: '15px',
            top: '50%',
            transform: 'translateY(-50%)'
          }}>
            <strong>Last checked:</strong> {formatLastUpdated(lastUpdated)}
          </div>
        )}
      </div>
      
      {message && (
        <div className={`alert alert-${message.type}`} style={{ margin: '10px 15px' }}>
          {message.text}
        </div>
      )}

      {/* Tab Navigation */}
      <div className="results-tabs">
        <button 
          className={`tab-button ${activeTab === 'combined' ? 'active' : ''}`}
          onClick={() => setActiveTab('combined')}
        >
          <i className="fas fa-filter"></i>
          Filter Keywords ({results.length})
        </button>
        <button 
          className={`tab-button ${activeTab === 'vietsovpetro_direct' ? 'active' : ''}`}
          onClick={() => setActiveTab('vietsovpetro_direct')}
        >
          <i className="fas fa-industry"></i>
          VSP ({vietsovpetroDirectResults.length})
        </button>
      </div>

      {/* Tab Content */}
      <div className="user-list" style={{ marginTop: '10px' }}>
        {activeTab === 'combined' && renderResultsList(
          results, 
          loading,
          'No filter keyword results yet. Click the Search button to find tenders.'
        )}
        
        {activeTab === 'vietsovpetro_direct' && renderResultsList(
          vietsovpetroDirectResults,
          vietsovpetroLoading,
          'No VSP results yet. Data loads automatically with search.'
        )}
      </div>
    </div>
  );
};

export default Results;