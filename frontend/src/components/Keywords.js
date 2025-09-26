import React, { useState, useCallback, useEffect } from 'react';

const Keywords = React.memo(({ config, onUpdateKeywords }) => {
  const [keywordInput, setKeywordInput] = useState('');
  const [message, setMessage] = useState('');
  const [keywordMatches, setKeywordMatches] = useState({});
  const [matchSummaryLoading, setMatchSummaryLoading] = useState(false);

  // Debug logging
  console.log('Keywords component - config:', config);
  console.log('Keywords component - keywords array:', config?.keywords);
  console.log('Keywords component - keywords length:', config?.keywords?.length);

  const showMessage = (text, type = 'success') => {
    const alertClass = type === 'success' ? 'alert-success' : 
                     type === 'danger' ? 'alert-danger' : 'alert-info';
    setMessage({ text, class: alertClass });
    setTimeout(() => setMessage(''), 5000);
  };

  const saveConfig = useCallback(async (newConfig) => {
    try {
      const response = await fetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newConfig)
      });
      
      const result = await response.json();
      if (response.ok && result.success) {
        showMessage(`✅ ${result.message}`, 'success');
        console.log('Keywords saved permanently:', result.keywords);
      } else {
        showMessage('Failed to save configuration: ' + (result.detail || 'Unknown error'), 'danger');
      }
    } catch (error) {
      showMessage('Failed to save configuration: ' + error.message, 'danger');
    }
  }, []);

  const addKeyword = useCallback(async () => {
    const keyword = keywordInput.trim();
    
    if (!keyword) {
      showMessage('Please enter a keyword', 'danger');
      return;
    }
    
    if (config.keywords.includes(keyword)) {
      showMessage('This keyword already exists', 'danger');
      return;
    }
    
    const newKeywords = [...config.keywords, keyword];
    const newConfig = { ...config, keywords: newKeywords };
    
    onUpdateKeywords(newKeywords);
    await saveConfig(newConfig);
    setKeywordInput('');
    showMessage(`Added keyword: "${keyword}"`, 'success');
  }, [keywordInput, config, onUpdateKeywords, saveConfig]);

  const removeKeyword = useCallback(async (index) => {
    const keyword = config.keywords[index];
    const newKeywords = config.keywords.filter((_, i) => i !== index);
    const newConfig = { ...config, keywords: newKeywords };
    
    // Show confirmation for keyword removal
    if (!window.confirm(`Are you sure you want to remove keyword "${keyword}"?\n\nThis will also delete related search results and monitoring data.`)) {
      return;
    }
    
    onUpdateKeywords(newKeywords);
    await saveConfig(newConfig);
    showMessage(`✅ Removed keyword "${keyword}" and cleaned up related data`, 'info');
  }, [config, onUpdateKeywords, saveConfig]);

  const handleKeyPress = useCallback((e) => {
    if (e.key === 'Enter') {
      addKeyword();
    }
  }, [addKeyword]);

  const fetchKeywordMatches = useCallback(async () => {
    if (!config.keywords || config.keywords.length === 0) return;
    
    setMatchSummaryLoading(true);
    try {
      const response = await fetch('/api/keyword-match-summary');
      const data = await response.json();
      
      if (response.ok && data.keyword_matches) {
        setKeywordMatches(data.keyword_matches);
        console.log('Keyword matches loaded:', data.keyword_matches);
      } else {
        console.warn('Failed to load keyword matches:', data.error);
        setKeywordMatches({});
      }
    } catch (error) {
      console.error('Error fetching keyword matches:', error);
      setKeywordMatches({});
    } finally {
      setMatchSummaryLoading(false);
    }
  }, [config.keywords]);

  // Fetch keyword matches when component mounts or keywords change
  useEffect(() => {
    if (config.keywords && config.keywords.length > 0) {
      fetchKeywordMatches();
      
      // Refresh keyword matches every 2 minutes
      const interval = setInterval(fetchKeywordMatches, 120000);
      return () => clearInterval(interval);
    }
  }, [fetchKeywordMatches]);

  return (
    <>
      <div className="card-header">
        <i className="fas fa-search"></i>
        <h2>Search Keywords</h2>
      </div>
      <div className="input-group">
        <input 
          type="text" 
          value={keywordInput}
          onChange={(e) => setKeywordInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Enter keyword"
        />
        <button className="btn btn-primary" onClick={addKeyword}>
          <i className="fas fa-plus"></i> Add
        </button>
      </div>
      {message && (
        <div className={`alert ${message.class}`}>
          {message.text}
        </div>
      )}
      <div className="keyword-grid">
        {config.keywords.length === 0 ? (
          <div className="empty-state">
            No keywords added yet.<br />Add your first keyword above.
          </div>
        ) : (
          // Sort keywords: those with matches first, then those without matches
          [...config.keywords]
            .sort((a, b) => {
              const matchDataA = keywordMatches[a];
              const matchDataB = keywordMatches[b];
              const hasMatchesA = matchDataA && matchDataA.count > 0;
              const hasMatchesB = matchDataB && matchDataB.count > 0;
              
              // If one has matches and other doesn't, prioritize the one with matches
              if (hasMatchesA && !hasMatchesB) return -1;
              if (!hasMatchesA && hasMatchesB) return 1;
              
              // If both have matches, sort by count (descending)
              if (hasMatchesA && hasMatchesB) {
                return matchDataB.count - matchDataA.count;
              }
              
              // If neither has matches, maintain original order
              return config.keywords.indexOf(a) - config.keywords.indexOf(b);
            })
            .map((keyword, index) => {
              const matchData = keywordMatches[keyword];
              const hasMatches = matchData && matchData.count > 0;
              const originalIndex = config.keywords.indexOf(keyword);
              
              return (
                <div key={originalIndex} className={`keyword-chip ${hasMatches ? 'has-matches' : ''}`}>
                  <span className="keyword-text">{keyword}</span>
                  {matchSummaryLoading ? (
                    <span className="keyword-count loading">
                      <i className="fas fa-spinner fa-spin"></i>
                    </span>
                  ) : hasMatches ? (
                    <span className="keyword-count" title={`Matches: ${matchData.matches.join(', ')}`}>
                      {matchData.count}
                    </span>
                  ) : (
                    <span className="keyword-count zero">0</span>
                  )}
                </div>
              );
            })
        )}
      </div>
    </>
  );
});

export default Keywords;