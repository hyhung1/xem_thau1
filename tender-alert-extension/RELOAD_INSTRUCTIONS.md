# CRITICAL: Extension Reload Instructions

## The Problem We Fixed
You had **TWO background scripts running simultaneously**:
1. The old `background.js` (cached by Chrome)
2. The new `debug-background.js` 

This caused the badge to reappear because the old script was still running with outdated logic.

## What We Changed
- Deleted the old `background.js`
- Renamed `debug-background.js` → `background.js` (keeping all fixes)
- Updated manifest to use single `background.js`

## ⚠️ IMPORTANT: Complete Reload Required

Chrome caches service workers, so you MUST do this:

### Step 1: Remove the Extension
1. Go to `chrome://extensions/`
2. Find "Tender Alert Monitor - Enhanced"
3. Click **Remove** button
4. Confirm removal

### Step 2: Clear Chrome's Service Worker Cache
1. Go to `chrome://settings/content/all`
2. Find and delete any entries for your extension
3. OR simply restart Chrome completely

### Step 3: Reinstall the Extension
1. Go to `chrome://extensions/`
2. Enable **Developer mode** (top right)
3. Click **Load unpacked**
4. Select the `tender-alert-extension` folder
5. The extension should load with version 2.0.0

### Step 4: Verify It's Working
1. Open the extension popup
2. Click "Filter Results" tab to mark as seen
3. Wait 2-3 minutes
4. The badge should NOT reappear unless there are actual new results

### Step 5: Check the Console (Optional)
1. Go to `chrome://extensions/`
2. Click "Service Worker" link under your extension
3. You should see debug logs with "CHECK #1", "CHECK #2", etc.
4. Look for "Badge NOT set (no changes)" when there are no new results

## Success Indicators
✅ Badge only appears when there are ACTUAL new results  
✅ Badge disappears when you click "Filter Results" tab  
✅ Badge stays gone until new results arrive  
✅ Console shows "Signatures match: true" when content hasn't changed

## If Problems Persist
The debug logging is still enabled, so you can:
1. Open Service Worker console
2. Take screenshots of any checks where badge incorrectly appears
3. Look for "Badge SET" messages when it shouldn't be setting

The issue should now be completely resolved!
