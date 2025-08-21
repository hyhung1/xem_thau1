import { useState, useEffect, useRef, useCallback } from 'react';

/**
 * Custom hook for efficient data fetching with change detection
 * Only updates state when data actually changes, providing smoother UX
 */
export const useDataFetcher = (url, options = {}) => {
  const {
    interval = 30000, // Default 30 seconds
    enabled = true,
    dependencies = [],
    compareKey = null, // Key to use for comparison (e.g., 'results')
    onDataChange = null // Callback when data changes
  } = options;

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  // Refs to hold current data for comparison
  const previousDataRef = useRef(null);
  const intervalRef = useRef(null);
  const isInitialLoad = useRef(true);

  const fetchData = useCallback(async (isAutoRefresh = false) => {
    if (!enabled || !url) return;

    try {
      if (!isAutoRefresh && isInitialLoad.current) {
        setLoading(true);
        setError(null);
      }

      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const newData = await response.json();
      
      // Extract comparison data
      const comparisonData = compareKey ? newData[compareKey] : newData;
      const previousData = compareKey ? previousDataRef.current?.[compareKey] : previousDataRef.current;

      // Only update if data has actually changed
      const hasChanged = JSON.stringify(comparisonData) !== JSON.stringify(previousData);
      
      if (hasChanged || isInitialLoad.current) {
        setData(newData);
        setLastUpdated(new Date().toISOString());
        
        if (onDataChange && !isInitialLoad.current) {
          onDataChange(newData, previousDataRef.current);
        }
        
        console.log(`[useDataFetcher] Data updated for ${url}`, {
          isInitialLoad: isInitialLoad.current,
          hasChanged,
          newDataLength: Array.isArray(comparisonData) ? comparisonData.length : 'N/A'
        });
      } else if (isAutoRefresh) {
        console.log(`[useDataFetcher] No changes detected for ${url}`);
      }

      previousDataRef.current = newData;
      isInitialLoad.current = false;
      setError(null);

    } catch (err) {
      console.error(`[useDataFetcher] Error fetching ${url}:`, err);
      if (!isAutoRefresh) {
        setError(err.message);
      }
    } finally {
      if (!isAutoRefresh || isInitialLoad.current) {
        setLoading(false);
      }
    }
  }, [url, enabled, compareKey, onDataChange]);

  // Setup polling
  useEffect(() => {
    if (!enabled || !url) return;

    // Initial fetch
    fetchData(false);

    // Setup interval for auto-refresh
    if (interval > 0) {
      intervalRef.current = setInterval(() => {
        fetchData(true);
      }, interval);
    }

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchData, interval, enabled, url, ...dependencies]);

  // Manual refresh function
  const refresh = useCallback(() => {
    fetchData(false);
  }, [fetchData]);

  return {
    data,
    loading,
    error,
    lastUpdated,
    refresh,
    hasData: data !== null
  };
};

/**
 * Hook for managing multiple data fetchers with staggered intervals
 * Helps prevent API traffic spikes
 */
export const useStaggeredFetchers = (fetchers = []) => {
  useEffect(() => {
    // Stagger the initial fetches to spread out API calls
    fetchers.forEach((fetcher, index) => {
      setTimeout(() => {
        if (fetcher.enabled && fetcher.fetch) {
          fetcher.fetch();
        }
      }, index * 1000); // 1 second apart
    });
  }, [fetchers]);

  return fetchers;
};
