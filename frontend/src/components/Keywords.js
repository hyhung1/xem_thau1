import React, { useState, useCallback } from 'react';

const Keywords = React.memo(({ config, onUpdateKeywords }) => {
  const [keywordInput, setKeywordInput] = useState('');
  const [message, setMessage] = useState('');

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
      <div className="keyword-list">
        {config.keywords.length === 0 ? (
          <div className="empty-state">
            No keywords added yet.<br />Add your first keyword above.
          </div>
        ) : (
          config.keywords.map((keyword, index) => (
            <div key={index} className="keyword-item">
              <span className="keyword-text">{keyword}</span>
              <button 
                className="remove-btn" 
                onClick={() => removeKeyword(index)}
              >
                <i className="fas fa-trash"></i> Remove
              </button>
            </div>
          ))
        )}
      </div>
    </>
  );
});

export default Keywords;