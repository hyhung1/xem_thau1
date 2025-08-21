# 🔔 Tender Alert Monitor - Browser Extension

A Chrome/Edge extension that provides real-time notifications for new tenders from your Vietsovpetro monitoring system.

## ✨ Features

- 🔄 **Automatic Monitoring** - Checks for new tenders every minute
- 🔔 **Desktop Notifications** - Instant alerts when new tenders are found
- 📱 **Clean Interface** - Professional popup showing tender details
- 🌐 **Network Ready** - Designed for users at specific IP addresses
- ⚙️ **Configurable** - Customizable server URL and notification settings
- 🔒 **Secure** - Only connects to your internal server

## 🚀 Quick Start

1. **Install Extension:**
   - Copy `tender-extension` folder to user's computer
   - Open Chrome → `chrome://extensions/`
   - Enable "Developer mode"
   - Click "Load unpacked" → Select folder

2. **Configure:**
   - Click extension icon
   - Set server URL (e.g., `http://your-server:8000`)
   - Enable notifications
   - Save settings

3. **Use:**
   - Extension monitors automatically
   - Desktop notifications for new tenders
   - Click icon to view all tenders

## 📋 Requirements

- Chrome, Edge, or any Chromium-based browser
- Access to your tender monitoring server
- Notification permissions (browser will ask)

## 🔧 Files Structure

```
tender-extension/
├── manifest.json          # Extension configuration
├── background.js          # Background monitoring service
├── popup.html            # User interface
├── popup.js              # Interface logic
├── popup.css             # Styling
├── icons/                # Extension icons (optional)
├── README.md             # This file
└── INSTALLATION_GUIDE.md # Detailed setup guide
```

## 🎯 Target Users

This extension is specifically designed for users at:
- IP: 172.16.16.76
- IP: 172.16.16.149

But can be used by anyone with access to the tender monitoring server.

## 📖 Documentation

- [📋 Installation Guide](INSTALLATION_GUIDE.md) - Complete setup instructions
- [🔧 Troubleshooting](INSTALLATION_GUIDE.md#-troubleshooting) - Common issues and solutions

## 🔄 How It Works

1. **Background Service** runs continuously while browser is open
2. **Polls Server** every minute for latest tender results
3. **Detects Changes** by comparing with previous results
4. **Shows Notifications** when new tenders are found
5. **Updates Badge** with count of unread tenders
6. **Stores Data** locally for offline viewing

## 🎨 User Interface

### Popup Window:
- **Header** - Extension title and connection status
- **Status Bar** - Server connection indicator and controls
- **Results List** - Latest tenders with details
- **Settings Panel** - Configuration options
- **Footer** - Last update time and server link

### Notifications:
- Native browser notifications
- Shows tender count and latest tender info
- Click to view all or dismiss
- Respects user's notification settings

## ⚙️ Configuration

### Server URL:
- Default: `http://localhost:8000`
- Should match your backend server address
- Include protocol (http:// or https://)

### Notification Options:
- Enable/disable desktop notifications
- Optional sound notifications
- Persistent notifications until dismissed

## 🔒 Security & Privacy

- **Local Network Only** - Only connects to your internal server
- **No External Calls** - No internet connections required
- **No Data Collection** - No personal information stored or transmitted
- **Open Source** - All code is readable and auditable
- **Standard Permissions** - Only requests necessary browser permissions

## 🛠️ Development

### Testing:
1. Start your backend server
2. Load extension in developer mode
3. Check browser console for any errors
4. Test notifications and popup interface

### Customization:
- Modify `background.js` for different polling intervals
- Update `popup.css` for different styling
- Change `manifest.json` for different permissions

## 📞 Support

For installation help or technical issues, see the [Installation Guide](INSTALLATION_GUIDE.md) or contact your system administrator.

## 🔄 Version History

- **v1.0.0** - Initial release
  - Basic monitoring and notifications
  - Configurable server URL
  - Professional popup interface
  - Desktop notification support

---

**Made for Vietsovpetro Tender Monitoring System** 🏢
