# Simplified Tender Monitor Extension

## ✨ What's New
The extension has been simplified to focus on what matters most:
- **2 Tabs Only**: VSP Daily (default) and Filter Results
- **Smart Badge**: Shows "1" or "2" when new Filter Results are detected
- **Clean Interface**: Minimal, easy-to-use design

## 🚀 Quick Install

1. **Open Chrome Extensions**
   ```
   chrome://extensions/
   ```

2. **Enable Developer Mode** (top right toggle)

3. **Click "Load unpacked"** → Select `tender-alert-extension` folder

4. **Pin the Extension** (puzzle icon → find extension → click pin 📌)

## 📱 How to Use

### Main Interface
- **VSP Daily Tab** (Default): Shows Vietsovpetro daily results
- **Filter Results Tab**: Shows combined filter results from all sources

### Badge Notifications (Smart Tab-Specific Tracking)
The badge only appears for Filter Results you haven't seen yet:
- **No badge**: You've seen all current Filter Results
- **"1"**: 1 new result since you last viewed Filter Results tab
- **"2"**: 2 or more new results since you last viewed Filter Results tab

**How it works:**
- Badge appears when new Filter Results are detected
- **Clicking the Filter Results tab** marks results as "seen" and clears badge
- Just opening the extension (VSP Daily tab) does NOT clear the badge
- Badge won't reappear until newer Filter Results arrive
- This ensures you only get alerted for truly new Filter Results

### Understanding the Display

#### VSP Daily Tab
- Shows results specifically from Vietsovpetro daily search
- Updates automatically every minute
- Displays tender code, description, and dates

#### Filter Results Tab
- Shows combined results from multiple filter searches
- Highlights NEW results with green badge
- Shows change indicator (+1 new, +2 new, etc.)

### Dashboard Access
Click the **🌐 Dashboard** button in the footer to:
- Open the full web dashboard on **port 1600** in a new tab
- View complete results and monitoring status
- Access all frontend features

### Settings
Click the ⚙️ icon in the footer to:
- Configure server URL (default: `http://172.16.16.76:8200`)
- Enable/disable notifications
- Access quick links:
  - **Web Dashboard** (Port 1600) - Full frontend interface
  - **API Results** (Port 8200) - Raw API data view
  - **Monitor Status** (Port 8200) - API monitoring status

## 🔔 Notifications

You'll receive desktop notifications when:
- New Filter Results are detected
- Count increases or changes
- Example: "🔔 New Filter Results! 2 new results detected (Total: 18)"

## 🎯 Key Features

1. **Automatic Monitoring**: Checks every minute for changes
2. **Smart Detection**: Compares current results with previous to find new items
3. **Visual Indicators**: 
   - NEW badges on recent results
   - Color-coded connection status
   - Change count in Filter Results tab
4. **Persistent State**: Remembers last results even after browser restart

## 📊 Status Indicators

**Connection Status (bottom left):**
- 🟢 Green dot: Connected
- 🟡 Orange dot: Connecting
- 🔴 Red dot: Error

**Refresh Button:**
- Click 🔄 to manually check for updates
- Spins while checking

## 📡 Port Configuration

The system uses two different ports:
- **Port 8200**: Backend API server (for data fetching)
- **Port 1600**: Frontend web dashboard (for viewing)

The extension automatically:
- Uses port 8200 for all API calls and data fetching
- Opens port 1600 when you click the Dashboard button

## 🛠️ Troubleshooting

**No results showing:**
- Check backend server is running: `python backend.py`
- Verify server URL in settings (keep port 8200)
- Click refresh button

**Badge not updating:**
- Wait for automatic check (every minute)
- Click extension icon to open popup (clears badge)
- Check notifications are enabled

**Connection error:**
- Ensure you're on the same network as server
- Check server URL: `http://172.16.16.76:8200`
- Try accessing server directly in browser

## 💡 Tips

- **Quick Check**: Click refresh button for immediate update
- **Clear Badge**: Open popup to clear the badge number
- **View All Results**: Results are limited to 10 per tab for performance
- **Monitor Changes**: Filter Results tab shows "+X new" when changes detected

## 📋 Example Scenarios

### Scenario 1: New Results Appear
1. Filter Results had 15 items
2. New check finds 17 items
3. Badge shows "2"
4. Notification: "2 new results detected"
5. Open popup → Filter Results tab shows "+2 new"

### Scenario 2: Results Change But Same Count
1. Filter Results has 15 items
2. Content changes but still 15 items
3. Badge shows "1" (change detected)
4. First items in list marked as "NEW"

### Scenario 3: Smart Tab-Specific Badge Behavior
1. Morning: 15 results → Badge shows "2" (new results)
2. User opens extension (VSP Daily tab) → Badge STAYS visible
3. User clicks "Filter Results" tab → Badge clears, results marked as "seen"
4. User closes extension
5. Later check: Still 15 results → No badge (user saw these)
6. Afternoon: 17 results → Badge shows "2" (truly new)
7. User opens extension, clicks "Filter Results" → Badge clears
8. Badge only returns when Filter Results change from what user saw

### Scenario 4: VSP Daily Update
1. VSP Daily tab always shows current day's results
2. No badge for VSP changes (only Filter Results)
3. Updates automatically when opened

## 🔄 Updates
The extension checks for updates every minute automatically. No action needed!

---

**Version 2.0 Simplified** - Focus on what matters: VSP Daily and Filter Results
