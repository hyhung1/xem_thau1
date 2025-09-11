# Debug Mode - Finding the Badge Issue

## 🔧 Debug Version Activated

I've created a special debug version that will show us EXACTLY what's happening when the badge reappears.

## 📋 Steps to Debug

### 1. Load the Debug Version
1. Go to `chrome://extensions/`
2. Find "Tender Alert Monitor - Enhanced"
3. Click the refresh icon (🔄) to reload with debug mode
4. **Important**: Open Chrome DevTools for the Service Worker:
   - Click "Details" on the extension
   - Find "Service Worker" section
   - Click "Inspect"
   - This opens a console specifically for the background script

### 2. Reproduce the Issue
1. Wait for badge to appear
2. Click extension → Click "Filter Results" tab
3. Look for this in the console:
   ```
   ************************************************************
   👁️ USER VIEWED FILTER RESULTS TAB
   ************************************************************
   📸 Snapshot taken:
     - Count: 15
     - Items: 15
     - Signature length: 1234
   ```
4. Close the extension
5. Wait and watch the console

### 3. What to Look For

Every minute, you'll see a detailed check like this:

```
============================================================
🔍 CHECK #5 - 3:45:00 PM
============================================================
📊 Data received:
  - Count: 15
  - Data source: cached_monitoring (auto-sync fresh 12s ago)
  - First 3 results:
    1. ID: IB2500123456 | Title: Tender for equipment...
    2. ID: IB2500123457 | Title: Supply and installation...
    3. ID: NO_ID | Title: Service contract...

📝 Signatures:
  - Current length: 2345
  - Seen length: 2345
  - Signatures match: true

📈 State Comparison:
  - Seen count: 15
  - Current count: 15
  - User has viewed: true

🎯 Decision:
  - Has unseen: false
  - Reason: No changes - signatures match
  ⭕ Badge NOT set (no changes)
```

### 4. When Badge Incorrectly Appears

Look for patterns like:
- **Signatures match: false** (even though content is same)
- **Data source changes** between checks
- **NO_ID items** changing
- **Count differences**

## 🔍 What to Send Me

After reproducing the issue, copy these from the console:

1. **The snapshot when you clicked Filter Results:**
   ```
   👁️ USER VIEWED FILTER RESULTS TAB
   [Copy everything from this section]
   ```

2. **The check where badge reappeared:**
   ```
   🔍 CHECK #X
   [Copy the entire check that shows "Badge SET"]
   ```

3. **The check right before it:**
   ```
   🔍 CHECK #X-1
   [Copy this too for comparison]
   ```

## 📊 Key Things to Notice

1. **Data Source Changes**: Look if it switches between:
   - `cached_monitoring (auto-sync fresh Xs ago)`
   - `filter_keywords_only`
   - `fresh_url_scraping`

2. **NO_ID Results**: Some results might not have IDs:
   - These can cause false positives
   - Look for `ID: NO_ID` in the results

3. **Signature Differences**: The signature captures content
   - If signatures don't match when they should, we found the bug

## 🎯 Quick Test

1. Open Service Worker console
2. Type this to see current state:
   ```javascript
   console.log({seenCount, lastFilterCount, seenResults: seenResults.length});
   ```

3. After badge reappears incorrectly, type:
   ```javascript
   createContentSignature(seenResults) === createContentSignature(lastFilterResults)
   ```
   - Should return `true` if content is really the same

## 🔄 To Return to Normal Version

When done debugging:
1. Edit `manifest.json`
2. Change `"service_worker": "debug-background.js"` 
3. Back to `"service_worker": "background.js"`
4. Reload extension

---

The debug version will show us exactly why the badge thinks there are new results when there aren't!
