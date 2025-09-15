# 📊 Filter Keywords Tracking System

## 🎯 Purpose

This system provides real-time baseline tracking for "Filter Keywords" items to enable accurate badge counting in the browser extension. The badge should only show when there are genuinely NEW items compared to yesterday's count.

## 📁 Files

### `filter_keywords_tracking.json`
Main tracking file that stores daily baseline and current count information.

**Structure:**
```json
{
  "date": "2025-09-15",                        // Current date
  "number_of_filter_keywords_items": 25,       // Current count of Filter Keywords items
  "yesterday_baseline": 22,                    // Yesterday's final count (baseline for comparison)  
  "number_of_displayed_badge_today": 3,        // Current badge number (new items = 25 - 22)
  "baseline_set_time": "2025-09-15T06:00:00",  // When baseline was set
  "last_updated": "2025-09-15T14:30:22",       // Last update timestamp
  "daily_updates": [
    {
      "time": "09:15:30",
      "count": 23,
      "badge_shown": true,
      "new_items": 1
    }
  ],
  "reset_info": {
    "last_reset_date": "2025-09-15",
    "auto_reset_enabled": true,
    "reset_hour": 6
  },
  "historical_data": {
    "2025-09-14": {
      "final_count": 22,
      "badge_count": 5,
      "last_updated": "2025-09-14T23:45:10"
    }
  }
}
```

## 🔄 How It Works

### 1. **Daily Reset (Automatic)**
- At 6 AM every day, the system automatically resets for the new day
- Yesterday's final count becomes today's baseline
- Current count resets to 0
- Badge count resets to 0

### 2. **Real-time Tracking**
- Every 20 seconds, the monitoring system:
  - Fetches current Filter Keywords count
  - Updates `number_of_filter_keywords_items`
  - Calculates `new_items_count = current_count - yesterday_baseline`
  - Updates badge accordingly

### 3. **Badge Logic**
```
If new_items_count > 0:
    Show badge with number = new_items_count
Else:
    Hide badge
```

### 4. **Example Scenario**
```
Yesterday (Sept 14): Final count was 22 items
Today (Sept 15):
- 09:00 AM: 22 items → Badge: Hidden (22-22=0)
- 11:30 AM: 24 items → Badge: "2" (24-22=2) 
- 02:15 PM: 25 items → Badge: "3" (25-22=3)
- 05:45 PM: 24 items → Badge: "2" (24-22=2)
```

## 🛠️ API Endpoints

### Get Tracking Data
```
GET /api/filter-keywords-tracking
```
Returns current tracking data and badge info.

### Reset for New Day
```
POST /api/filter-keywords-tracking/reset
```
Manually trigger a new day reset (normally automatic).

### Set Custom Baseline
```
POST /api/filter-keywords-tracking/set-baseline?baseline_count=20
```
Manually set the baseline count (useful for initial setup).

## 🔧 Integration with Backend

### In `monitor_results()` function:
```python
# Update tracking with current count
current_count = len(current_results)
badge_info = get_filter_keywords_badge_info()
is_badge_shown = badge_info["badge_should_show"]
update_filter_keywords_tracking(current_count, is_badge_shown)
```

### In `/api/latest-results` endpoint:
```python
# Include baseline info in response
baseline_info = get_filter_keywords_badge_info()
return {
    "results": all_results,
    "total": current_count,
    "baseline_info": baseline_info,  # Includes new_items_count, badge_should_show, etc.
    ...
}
```

## 🎮 Browser Extension Integration

### Background Script (background.js):
```javascript
// Extension uses server-provided badge info
const data = await fetch('/api/latest-results');
const baselineInfo = data.baseline_info;

if (baselineInfo.badge_should_show) {
    chrome.action.setBadgeText({text: baselineInfo.new_items_count.toString()});
} else {
    chrome.action.setBadgeText({text: ''});
}
```

## 🔍 Troubleshooting

### Badge Not Showing When Expected
1. Check `/api/filter-keywords-tracking` to see current counts
2. Verify `yesterday_baseline` is set correctly
3. Check if `new_items_count` > 0

### Badge Showing When It Shouldn't  
1. Check if baseline needs to be reset: `/api/filter-keywords-tracking/reset`
2. Manually set baseline: `/api/filter-keywords-tracking/set-baseline?baseline_count=X`

### Badge Keeps Reappearing (The Original Issue)
This system fixes the original problem by:
- Using server-side baseline comparison (not client-side content comparison)
- Focusing on count differences, not content changes
- Maintaining persistent daily baselines

## 📅 Daily Workflow

1. **Morning (6 AM)**: Auto-reset sets yesterday's count as today's baseline
2. **Throughout Day**: System tracks real-time count changes
3. **Badge Logic**: Only shows for NET NEW items since yesterday
4. **Evening**: Final count becomes tomorrow's baseline

## 🎯 Benefits

- ✅ **Eliminates False Positives**: Badge only shows for genuinely new items
- ✅ **Daily Context**: Compares against yesterday's count, not arbitrary baselines  
- ✅ **Real-time Updates**: Tracks changes every 20 seconds
- ✅ **Historical Tracking**: Keeps 7 days of history
- ✅ **Server-side Logic**: Browser extension just displays server decisions
- ✅ **Automatic Reset**: No manual intervention needed for daily resets

This system ensures the badge behaves predictably and only alerts users to genuinely new tender opportunities!
