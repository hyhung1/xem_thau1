import React, { useState, useCallback } from 'react';

const UserInfo = React.memo(({ userIP }) => {
  const [message, setMessage] = useState('');
  const [isRegistering, setIsRegistering] = useState(false);

  const showMessage = (text, type = 'success') => {
    const alertClass = type === 'success' ? 'alert-success' : 
                     type === 'danger' ? 'alert-danger' : 'alert-info';
    setMessage({ text, class: alertClass });
    setTimeout(() => setMessage(''), 5000);
  };

  const registerForNotifications = useCallback(async () => {
    try {
      setIsRegistering(true);
      
      const response = await fetch('/api/register-notification', { method: 'POST' });
      const data = await response.json();
      
      if (data.success) {
        showMessage(`${data.ip} has been registered for noti`, 'success');
        setTimeout(() => {
          setIsRegistering(false);
        }, 3000);
      } else {
        showMessage('Failed to register for notifications', 'danger');
        setIsRegistering(false);
      }
    } catch (error) {
      showMessage('Failed to register for notifications', 'danger');
      setIsRegistering(false);
    }
  }, []);

  return (
    <>
      <div style={{ textAlign: 'center', margin: '-15px 0 10px 0' }}>
        <button 
          className="btn btn-success" 
          onClick={registerForNotifications}
          disabled={isRegistering}
        >
          {isRegistering ? (
            <>
              <i className="fas fa-spinner fa-spin"></i> 
              Registering...
            </>
          ) : (
            <>
              <i className="fas fa-bell"></i> Receive Notifications
            </>
          )}
        </button>
      </div>
      {message && (
        <div className={`alert ${message.class}`}>
          {message.text}
        </div>
      )}
    </>
  );
});

export default UserInfo;