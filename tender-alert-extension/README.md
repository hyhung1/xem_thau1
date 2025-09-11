# Enhanced Tender Alert Monitor Extension

## Overview
This Chrome extension monitors the "Filter Results" count from your tender monitoring system and alerts you whenever the count changes. It tracks changes throughout the day (morning, afternoon, evening) and maintains a history of all changes.

## Key Features

### 🔔 Real-Time Count Monitoring
- Checks the filter results count every minute
- Compares current count with previous count
- Alerts when count increases or decreases

### 📊 Smart Change Detection
- **Intraday Tracking**: Monitors morning (6 AM-12 PM), afternoon (12 PM-6 PM), and evening (6 PM-12 AM) counts separately
- **Daily Comparison**: Compares today's count with yesterday's final count
- **Historical Tracking**: Maintains a history of all count changes

### 🎯 Alert Types
1. **Count Change Alert**: When the total number changes (e.g., 15 → 16 results)
2. **Period Change Alert**: When morning count differs from afternoon count
3. **Daily Change Alert**: When today's count differs from yesterday's

### 📈 Visual Dashboard
- Current count display with change indicator
- Today's breakdown by time period
- Recent changes list
- Historical chart view
- Complete alert history

## Installation

1. **Download the Extension**
   - Download the `tender-alert-extension` folder to your computer

2. **Open Chrome Extensions**
   - Open Chrome browser
   - Navigate to `chrome://extensions/`
   - Enable "Developer mode" (toggle in top right)

3. **Load the Extension**
   - Click "Load unpacked"
   - Select the `tender-alert-extension` folder
   - The extension will appear in your extensions list

4. **Configure Server URL**
   - Click the extension icon in Chrome toolbar
   - Go to Settings tab
   - Enter your backend server URL (default: `http://172.16.16.76:8200`)
   - Save settings

## Usage

### Main Dashboard
- **Current Count**: Shows the current number of filter results
- **Change Indicator**: Shows increase/decrease from previous count
- **Status**: Shows connection status to backend server

### Tabs

#### Overview Tab
- Today's change count
- Last check time
- Period breakdown (morning/afternoon/evening)
- Recent changes list

#### History Tab
- Visual chart of count changes
- Filter by: All time, Today, Yesterday, Last 7 days
- Detailed history list

#### Alerts Tab
- Complete list of all change alerts
- Shows timestamp, previous count, new count, and change amount
- Clear all alerts option

#### Settings Tab
- Server URL configuration
- Notification preferences
- Sound alerts toggle
- Check interval setting

## Alert Examples

### Example 1: Morning to Afternoon Change
```
🕐 Afternoon Count Update
Morning: 15 results → Afternoon: 16 results
```

### Example 2: Count Increase
```
📈 Filter Results Increased!
Count changed from 15 to 18 (+3)
Last checked: 5 minutes ago
```

### Example 3: Daily Change
```
📅 Daily Count Change
Yesterday: 16 results → Today: 20 results
```

## How It Works

1. **Continuous Monitoring**: The extension checks the backend API every minute
2. **Smart Comparison**: Compares current count with:
   - Previous check count
   - Morning/afternoon/evening counts
   - Yesterday's final count
3. **Persistent Storage**: Maintains history even when browser restarts
4. **Desktop Notifications**: Shows browser notifications for changes (configurable)

## Configuration Options

### Server URL
- Default: `http://172.16.16.76:8200`
- Change this to match your backend server address

### Notifications
- **Desktop Notifications**: Enable/disable browser notifications
- **Sound Alerts**: Play sound when count changes
- **Alert on Decrease**: Get notified when count decreases
- **Alert on Increase**: Get notified when count increases

### Check Interval
- Options: 1, 5, 10, 15, or 30 minutes
- Default: 1 minute (Chrome minimum for extensions)

## Troubleshooting

### Connection Error
- Verify the backend server is running
- Check the server URL in settings
- Ensure you're on the same network as the server

### No Notifications
- Check Chrome notification settings
- Ensure notifications are enabled in extension settings
- Try clicking "Check Now" to manually trigger a check

### History Not Showing
- Wait for at least two checks to build history
- Use "Check Now" button to force immediate checks

## Technical Details

### API Endpoints Used
- `/api/latest-results`: Get current filter results and count

### Storage
- Uses Chrome's local storage API
- Stores up to 100 history entries
- Keeps last 50 change events
- Maintains 7 days of daily history

### Performance
- Minimal resource usage
- Checks run in background service worker
- Popup updates every 10 seconds when open

## Privacy & Security
- All data stored locally in browser
- No external data transmission except to configured server
- No personal information collected

## Support
For issues or questions, please check:
1. Backend server is running (`python backend.py`)
2. Server URL is correctly configured
3. Chrome has necessary permissions

## Version History
- **v2.0.0**: Enhanced count monitoring with period tracking and history
- **v1.0.0**: Basic tender monitoring

## License
This extension is provided as-is for internal use with the tender monitoring system.
