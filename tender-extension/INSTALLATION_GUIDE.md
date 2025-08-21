# Tender Alert Monitor - Browser Extension Installation Guide

## 📋 Overview
This browser extension monitors your tender search system and provides instant notifications when new tenders are found. Users at IP addresses 172.16.16.76 and 172.16.16.149 can install this extension to receive real-time alerts without needing to visit the website.

## 🚀 Quick Installation (Development Mode)

### Step 1: Prepare the Extension
1. Copy the entire `tender-extension` folder to each user's computer
2. Make sure the folder contains all these files:
   ```
   tender-extension/
   ├── manifest.json
   ├── background.js
   ├── popup.html
   ├── popup.js
   ├── popup.css
   └── icons/ (optional - extension works without icons)
   ```

### Step 2: Install in Chrome/Edge
1. Open Chrome or Edge browser
2. Go to `chrome://extensions/` (or `edge://extensions/`)
3. Turn ON "Developer mode" (toggle in top-right corner)
4. Click "Load unpacked"
5. Select the `tender-extension` folder
6. Extension will appear in the toolbar with a puzzle piece icon

### Step 3: Configure Server URL
1. Click the extension icon in the toolbar
2. Click the ⚙️ Settings button
3. Enter your server URL (e.g., `http://your-server-ip:8000`)
4. Enable notifications if desired
5. Click "💾 Save"

## ✅ Verification
- Extension icon should appear in Chrome toolbar
- Click the icon to see the popup interface
- Status should show "Connected" with a green dot
- You should see tender results if any are available

## 🔔 How It Works

### For Users:
- Extension runs silently in the background
- Checks for new tenders every minute
- Shows desktop notifications when new tenders are found
- Red badge number shows count of unread tenders
- Click extension icon to see full list of tenders

### Notifications Look Like:
```
🔔 New Tenders Found! (3)
IB2024123456-01
Cung cap vat tu dien - thiet bi bao ve relay...
[👀 View All] [✖️ Dismiss]
```

## 🛠️ Configuration Options

### Server URL
- Default: `http://localhost:8000`
- Change to your actual server IP/domain
- Example: `http://192.168.1.100:8000`

### Notification Settings
- ✅ Enable desktop notifications (recommended)
- 🔊 Play notification sound (optional)

## 🔧 Troubleshooting

### Extension Not Working?
1. **Check server URL**: Make sure it matches your backend server
2. **Check permissions**: Extension needs notification permissions
3. **Check network**: Ensure user's computer can reach the server
4. **Reload extension**: Go to `chrome://extensions/`, find the extension, click reload

### No Notifications?
1. Click the extension icon
2. Check if "Enable desktop notifications" is checked
3. Browser may ask for notification permission - click "Allow"

### Connection Error?
1. Verify server is running on the specified URL
2. Check if firewall is blocking the connection
3. Try accessing the server URL directly in browser

### Server Shows Error?
- Red exclamation mark (!) in extension badge
- Click extension icon to see error details
- Usually means server is down or unreachable

## 📱 User Experience

### Daily Workflow:
1. User starts their computer and opens Chrome
2. Extension automatically starts monitoring
3. When new tenders are found:
   - Desktop notification appears
   - Extension badge shows count
   - User clicks notification or extension icon to view details

### Popup Interface:
- **Header**: Shows connection status and tender count
- **Status Bar**: Green dot = connected, Red dot = error
- **Tender List**: Shows latest tenders with codes and descriptions
- **Footer**: Shows last update time and server link

## 🔄 Updates

### Updating the Extension:
1. Replace files in the `tender-extension` folder
2. Go to `chrome://extensions/`
3. Find "Tender Alert Monitor"
4. Click the reload button (🔄)

### Auto-Updates (Future):
- For production deployment, publish to Chrome Web Store
- Extensions from Web Store update automatically

## 🌐 Production Deployment (Optional)

### Chrome Web Store Publication:
1. Create Chrome Developer account ($5 fee)
2. Package extension as ZIP file
3. Upload to Chrome Web Store
4. Users install with one click
5. Automatic updates for all users

### Benefits of Web Store:
- ✅ Professional appearance
- ✅ One-click installation
- ✅ Automatic updates
- ✅ User reviews and ratings
- ✅ Better security validation

## 📞 Support

### For IT Administrators:
- Extension requires no special permissions
- Works on any Chrome-based browser (Chrome, Edge, Brave)
- No additional software installation needed
- Can be deployed via Group Policy if needed

### For End Users:
- Extension is safe and only connects to your internal server
- No personal data is collected or transmitted
- Can be disabled/removed anytime through Chrome settings
- Works offline with cached data

## 🔒 Security Notes

- Extension only connects to your specified server
- No external internet connections required
- All data stays within your network
- Standard browser security applies
- Can be audited - all code is readable JavaScript

---

**Need Help?** Contact your IT administrator or the person who set up the tender monitoring system.
