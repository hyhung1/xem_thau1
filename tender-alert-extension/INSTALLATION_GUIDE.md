# Installation Guide - Tender Alert Monitor Extension

## Prerequisites
1. Chrome browser (version 88 or later)
2. Backend server running at `http://172.16.16.76:8200` (or your configured URL)
3. Access to Chrome's extension management page

## Step-by-Step Installation

### Step 1: Prepare the Extension Files
1. Ensure you have the complete `tender-alert-extension` folder with these files:
   - `manifest.json`
   - `background.js`
   - `popup.html`
   - `popup.js`
   - `popup.css`
   - Icon files (can be generated using `generate_icons.html`)

### Step 2: Generate Icon Files
1. Open `generate_icons.html` in Chrome
2. Right-click on each icon preview
3. Save as:
   - `icon16.png` (16x16 pixels)
   - `icon48.png` (48x48 pixels)
   - `icon128.png` (128x128 pixels)
4. Place these files in the `tender-alert-extension` folder

### Step 3: Load the Extension in Chrome
1. Open Chrome browser
2. Navigate to `chrome://extensions/`
3. Enable **Developer mode** (toggle switch in top right corner)
4. Click **Load unpacked**
5. Select the `tender-alert-extension` folder
6. The extension will appear in your extensions list

### Step 4: Pin the Extension
1. Click the puzzle piece icon in Chrome toolbar
2. Find "Tender Alert Monitor - Enhanced"
3. Click the pin icon to keep it visible in toolbar

### Step 5: Configure the Extension
1. Click the extension icon in toolbar
2. Navigate to **Settings** tab
3. Configure:
   - **Server URL**: Enter your backend server URL (default: `http://172.16.16.76:8200`)
   - **Notifications**: Enable/disable desktop notifications
   - **Sound**: Enable/disable notification sounds
   - **Check Interval**: Set how often to check (default: 1 minute)
4. Click **Save Settings**

## Verification

### Check Extension is Working
1. Click the extension icon
2. Look for **"Connected"** status with green dot
3. Current count should display a number
4. Check the Overview tab for recent data

### Test Notifications
1. Wait for the count to change naturally, OR
2. Click the **Refresh** button (🔄) to force a check
3. When count changes, you should see:
   - Desktop notification popup
   - Badge update on extension icon
   - Entry in Alerts tab

## Troubleshooting

### Issue: Connection Error
**Solution:**
- Verify backend server is running: `python backend.py`
- Check server URL in settings matches your backend
- Ensure you're on the same network as the server
- Try accessing `http://172.16.16.76:8200` in browser

### Issue: No Notifications
**Solution:**
1. Check Chrome notification settings:
   - Go to `chrome://settings/content/notifications`
   - Ensure notifications are allowed
2. Check extension settings:
   - Open extension popup
   - Go to Settings tab
   - Ensure "Desktop Notifications" is enabled
3. Check Windows/Mac notification settings:
   - Ensure Chrome is allowed to show notifications

### Issue: Extension Not Loading
**Solution:**
- Ensure all required files are present
- Check for errors in `chrome://extensions/`
- Click "Details" → "Errors" to see specific issues
- Try removing and re-adding the extension

### Issue: Icons Not Showing
**Solution:**
1. Generate icons using `generate_icons.html`
2. Ensure icon files are named correctly:
   - `icon16.png`
   - `icon48.png`
   - `icon128.png`
3. Reload the extension after adding icons

## Usage Tips

### Understanding Alerts
- **Green Arrow (↑)**: Count increased
- **Red Arrow (↓)**: Count decreased
- **NEW Badge**: Recent change detected
- **Number Badge**: Current total count

### Time Periods
- **Morning**: 6 AM - 12 PM
- **Afternoon**: 12 PM - 6 PM
- **Evening**: 6 PM - 12 AM

### History Features
- **Overview Tab**: See today's changes and period breakdown
- **History Tab**: View count trends over time
- **Alerts Tab**: See all change notifications
- **Settings Tab**: Configure alert preferences

## Advanced Configuration

### Custom Check Intervals
Edit `background.js` line 7:
```javascript
const CHECK_INTERVAL_MINUTES = 1; // Change to desired minutes
```

### Custom Server URL
Edit `background.js` line 5:
```javascript
const DEFAULT_SERVER_URL = 'http://your-server:port';
```

### Disable Specific Alerts
In Settings tab, toggle:
- Alert on Increase
- Alert on Decrease
- Desktop Notifications
- Sound Alerts

## Security Notes
- Extension only connects to configured server URL
- All data stored locally in browser
- No external data transmission
- No personal information collected

## Support
For additional help:
1. Check the README.md file
2. Verify backend server logs
3. Check Chrome Developer Console (F12 → Console tab)
4. Review extension errors in `chrome://extensions/`

## Uninstallation
1. Go to `chrome://extensions/`
2. Find "Tender Alert Monitor - Enhanced"
3. Click **Remove**
4. Confirm removal

## Updates
To update the extension:
1. Replace files in `tender-alert-extension` folder
2. Go to `chrome://extensions/`
3. Click **Update** or reload the extension
4. Check version number in extension details
