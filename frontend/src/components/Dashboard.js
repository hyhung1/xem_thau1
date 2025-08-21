import React, { useState, useEffect, useCallback } from 'react';
import UserInfo from './UserInfo';
import Keywords from './Keywords';
import Results from './Results';
import vectorLogo from '../assets/vector_logo.png';

const Dashboard = () => {
  const [userIP, setUserIP] = useState('');
  const [isLoading, setIsLoading] = useState(true);

  // Load config once without automatic refresh
  const [config, setConfig] = useState({ keywords: [] });

  const loadUserIP = useCallback(async () => {
    try {
      const response = await fetch('/api/user-ip');
      const data = await response.json();
      setUserIP(data.ip);
    } catch (error) {
      console.error('Error loading user IP:', error);
      setUserIP('Error loading IP');
    }
  }, []);

  const loadConfig = useCallback(async () => {
    try {
      const response = await fetch('/api/config');
      const data = await response.json();
      setConfig(data);
    } catch (error) {
      console.error('Error loading config:', error);
    }
  }, []);

  useEffect(() => {
    // Load essential data first
    const loadInitialData = async () => {
      setIsLoading(true);
      await loadUserIP();
      await loadConfig();
      // Small delay to ensure everything is rendered
      setTimeout(() => setIsLoading(false), 500);
    };
    
    loadInitialData();
  }, [loadUserIP, loadConfig]);

  const updateKeywords = useCallback((newKeywords) => {
    // Update config state immediately for responsive UI
    setConfig(prev => ({ ...prev, keywords: newKeywords }));
    console.log('Keywords updated:', newKeywords);
  }, []);

  if (isLoading) {
    return (
      <div>
        <div className="page-header">
          <div className="header-content">
            <img src={vectorLogo} alt="Logo" className="header-logo" />
            <div className="header-text">
              <h1><i className="fas fa-chart-line"></i> Bidding Dashboard</h1>
              <p>Real-time bidding alert system</p>
            </div>
          </div>
        </div>
        <div className="container">
          <div className="card" style={{ textAlign: 'center', padding: '60px' }}>
            <div style={{ fontSize: '18px', color: '#666' }}>
              <i className="fas fa-spinner fa-spin" style={{ fontSize: '24px', marginBottom: '15px' }}></i>
              <div>Loading Dashboard...</div>
              <div style={{ fontSize: '14px', marginTop: '10px', opacity: 0.7 }}>
                Initializing components and connecting to monitoring system...
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div className="header-content">
          <img src={vectorLogo} alt="Logo" className="header-logo" />
          <div className="header-text">
            <h1><i className="fas fa-chart-line"></i> Bidding Dashboard</h1>
            <p>Real-time bidding alert system</p>
          </div>
        </div>
      </div>

      <div className="container">
        <div className="three-column">
          {/* Left Column: User Info and Keywords */}
          <div className="left-column">
            <div className="card">
              <UserInfo userIP={userIP} />
              
              {/* Separator */}
              <hr style={{ margin: '15px 0', border: 'none', borderTop: '2px solid #f0f0f0' }} />
              
              <Keywords 
                config={config} 
                onUpdateKeywords={updateKeywords}
              />
            </div>

          </div>
          
          {/* Right Column: Results */}
          <div className="right-column">
            <Results searchKeywords={config.keywords} />
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;