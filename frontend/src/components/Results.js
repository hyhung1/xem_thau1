import React, { useState, useEffect, useCallback, useRef } from 'react';

const Results = ({ searchKeywords }) => {
  const [results, setResults] = useState([]);
  const [vietsovpetroDirectResults, setVietsovpetroDirectResults] = useState([]);
  const [activeTab, setActiveTab] = useState('combined');
  const [loading, setLoading] = useState(false);
  const [vietsovpetroLoading, setVietsovpetroLoading] = useState(false);
  const [message, setMessage] = useState('');
  const [lastAlertCheck, setLastAlertCheck] = useState(0);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [silentSyncing, setSilentSyncing] = useState(false);
  
  // Use refs to avoid dependency issues in useEffect
  const resultsRef = useRef(results);
  const vspResultsRef = useRef(vietsovpetroDirectResults);
  
  // Keep refs updated
  useEffect(() => {
    resultsRef.current = results;
    vspResultsRef.current = vietsovpetroDirectResults;
  }, [results, vietsovpetroDirectResults]);

  const showMessage = (text, type = 'info', silent = false) => {
    // Silent mode for automatic updates - no user interruption
    if (silent) {
      console.log(`Silent: ${text}`);
      return;
    }
    
    setMessage({ text, type });
    setTimeout(() => setMessage(''), 4000); // Shorter timeout for smoother UX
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

  const performSearch = useCallback(async (silent = false) => {
    if (!searchKeywords || searchKeywords.length === 0) {
      if (!silent) showMessage('Please add keywords first', 'warning');
      return;
    }

    // Only show loading for explicit user actions, not silent updates
    if (!silent) {
      setLoading(true);
      showMessage('Searching...', 'info');
    }
    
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
      
      // Silent updates don't show messages
      if (!silent) {
        if (newResults.length > 0) {
          showMessage(`Found ${newResults.length} results`, 'success');
        } else {
          showMessage('No results found', 'info');
        }
      }
      
    } catch (error) {
      console.error('Search error:', error);
      setResults([]);
      if (!silent) showMessage('Search failed. Please try again.', 'error');
    } finally {
      if (!silent) setLoading(false);
    }
  }, [searchKeywords]);

  const fetchVietsovpetroDirectResults = useCallback(async (silent = false) => {
    // Only show loading for explicit user actions, not silent updates
    if (!silent) setVietsovpetroLoading(true);
    
    try {
      const response = await fetch('/api/source/vietsovpetro_direct');
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      const newResults = data.live_results || [];
      
      setVietsovpetroDirectResults(newResults);
      setLastUpdated(new Date());
      
      // Silent mode only logs to console
      if (silent) {
        console.log(`Silent fetch: ${newResults.length} VSP results`);
      } else {
        console.log(`Fetched ${newResults.length} Vietsovpetro Direct results`);
      }
      
    } catch (error) {
      console.error('Vietsovpetro Direct fetch error:', error);
      setVietsovpetroDirectResults([]);
    } finally {
      if (!silent) setVietsovpetroLoading(false);
    }
  }, []);

  // Removed complex callback chains that were causing loops
  // Auto-sync is now handled directly in the useEffect interval

  // Smooth initial load - no disruptive loading states
  useEffect(() => {
    if (searchKeywords && searchKeywords.length > 0) {
      console.log('🔄 Smooth initial load with keywords:', searchKeywords);
      
      // Load both tabs silently in background
      const silentInitialLoad = async () => {
        try {
          // Use same keywords as the main search for consistent results
          const keywordsParam = searchKeywords.join(',');
          const [filterResponse, vspResponse] = await Promise.all([
            fetch(`/api/latest-results?keywords=${encodeURIComponent(keywordsParam)}`),
            fetch('/api/source/vietsovpetro_direct')
          ]);
          
          if (filterResponse.ok) {
            const filterData = await filterResponse.json();
            setResults(filterData.results || []);
          }
          
          if (vspResponse.ok) {
            const vspData = await vspResponse.json();
            setVietsovpetroDirectResults(vspData.live_results || []);
          }
          
          setLastUpdated(new Date());
        } catch (error) {
          console.warn('Initial silent load failed, falling back to visible load');
          // Fallback to original method if silent fails
          performSearch();
          fetchVietsovpetroDirectResults();
        }
      };
      
      silentInitialLoad();
    }
  }, [searchKeywords]);

  // Silent background synchronization with smooth updates
  useEffect(() => {
    if (!searchKeywords || searchKeywords.length === 0) return;

    // Store current data snapshots for comparison using refs
    let lastFilterHash = JSON.stringify(resultsRef.current.map(r => r.ma_tbmt).sort());
    let lastVspHash = JSON.stringify(vspResultsRef.current.map(r => r.ma_tbmt).sort());

    // Silent check every 2 minutes - efficient monitoring aligned with backend  
    const silentSyncInterval = setInterval(async () => {
      // Skip if user is actively viewing (avoid interrupting UX)
      if (loading || vietsovpetroLoading) return;

      try {
        // Subtle indicator (very brief, non-disruptive)
        setSilentSyncing(true);
        
        // Silent fetch - no loading states shown
        // Use same keywords as the main search to avoid getting ALL monitoring keywords
        const keywordsParam = searchKeywords.join(',');
        const [filterResponse, vspResponse] = await Promise.all([
          fetch(`/api/latest-results?keywords=${encodeURIComponent(keywordsParam)}`),
          fetch('/api/source/vietsovpetro_direct')
        ]);
        
        if (filterResponse.ok && vspResponse.ok) {
          const filterData = await filterResponse.json();
          const vspData = await vspResponse.json();
          
          const newFilterResults = filterData.results || [];
          const newVspResults = vspData.live_results || [];
          
          // Calculate data hashes for comparison
          const newFilterHash = JSON.stringify(newFilterResults.map(r => r.ma_tbmt).sort());
          const newVspHash = JSON.stringify(newVspResults.map(r => r.ma_tbmt).sort());
          
          // Silent update only if data actually changed
          let hasChanges = false;
          
          if (newFilterHash !== lastFilterHash) {
            setResults(newFilterResults);
            lastFilterHash = newFilterHash;
            hasChanges = true;
          }
          
          if (newVspHash !== lastVspHash) {
            setVietsovpetroDirectResults(newVspResults);
            lastVspHash = newVspHash;
            hasChanges = true;
          }
          
          // Always update timestamp to show when last check occurred
          setLastUpdated(new Date());
          
          // Log changes if any occurred
          if (hasChanges) {
            console.log(`✨ Silent update: Filter(${newFilterResults.length}) VSP(${newVspResults.length})`);
          } else {
            console.log(`🔄 Silent check completed: No changes detected`);
          }
        }
      } catch (error) {
        // Silent error handling - no user interruption
        console.warn('Silent sync check failed:', error.message);
      } finally {
        // Clear subtle indicator quickly
        setTimeout(() => setSilentSyncing(false), 300);
      }
    }, 120000); // 2 minutes

    return () => {
      clearInterval(silentSyncInterval);
    };
  }, [searchKeywords, loading, vietsovpetroLoading]); // Include loading states for skip logic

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
            transform: 'translateY(-50%)',
            display: 'flex',
            alignItems: 'center',
            gap: '8px'
          }}>
            <strong>Last checked:</strong> {formatLastUpdated(lastUpdated)}
            {silentSyncing && (
              <div style={{
                width: '8px',
                height: '8px',
                backgroundColor: '#28a745',
                borderRadius: '50%',
                opacity: 0.7,
                animation: 'pulse 1s ease-in-out infinite'
              }}></div>
            )}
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