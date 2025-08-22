# Simple Caching Implementation

This document explains the caching system implemented for frequently requested data in the COVID-19 Analytics Platform.

## What is Caching?

Caching stores the results of expensive operations (like database queries) in memory so that repeated requests can be served much faster. Instead of querying the database every time, we can return cached results.

## How Our Caching Works

### 1. Simple Time-Based Cache (`app/simple_cache.py`)

We use a simple in-memory cache that stores data with a Time-To-Live (TTL):

```python
from app.simple_cache import cache_with_ttl, CacheConfig

@cache_with_ttl(ttl=900)  # Cache for 15 minutes
def my_expensive_function():
    # This will only run once every 15 minutes
    return expensive_database_query()
```

### 2. Cache Configuration

Different types of data have different cache durations:

- **Realtime data**: 5 minutes (300 seconds)
- **Medium frequency**: 15 minutes (900 seconds)  
- **Slow changing**: 1 hour (3600 seconds)
- **Stable data**: 6 hours (21600 seconds)

### 3. Cached API Endpoints

The following endpoints now use caching:

| Endpoint | Cache Duration | Reason |
|----------|---------------|---------|
| `/global-summary` | 15 minutes | Medium frequency updates |
| `/country/{country}` | 15 minutes | Medium frequency updates |
| `/eda/enhanced` | 1 hour | Complex analysis, slow changing |
| `/eda/full` | 1 hour | Expensive computation |
| `/eda/structure` | 6 hours | Dataset structure rarely changes |
| `/eda/gaps` | 1 hour | Data gap analysis is expensive |
| `/eda/automated` | 1 hour | Automated analysis is expensive |
| `/forecast/countries` | 6 hours | Country list rarely changes |

## Cache Management Endpoints

### Check Cache Status
```bash
GET /cache/stats
```
Returns information about cache entries, hit rates, and configuration.

### Clear Cache
```bash
POST /cache/clear
```
Clears all cached data to force fresh retrieval.

### Check Cache Health
```bash
GET /cache/health
```
Provides recommendations and health status of the cache.

## How to Test Caching

### 1. Run the Test Script
```bash
python test_caching.py
```

### 2. Test API Caching
1. Start the server: `uvicorn app.api:app --reload`
2. Make a request: `curl http://localhost:8000/global-summary`
3. Look for cache messages in the console:
   - `❌ Cache MISS` = Data fetched from database
   - `✅ Cache HIT` = Data served from cache

### 3. Monitor Cache Performance
```bash
# Check cache statistics
curl http://localhost:8000/cache/stats

# Check cache health
curl http://localhost:8000/cache/health

# Clear cache if needed
curl -X POST http://localhost:8000/cache/clear
```

## Benefits

1. **Faster Response Times**: Cached data returns instantly
2. **Reduced Database Load**: Fewer queries to Snowflake
3. **Better User Experience**: Dashboard loads faster
4. **Cost Savings**: Fewer expensive database operations

## Cache Behavior Examples

### First Request (Cache Miss)
```
User requests /global-summary
→ Cache is empty
→ Query Snowflake database (slow)
→ Store result in cache
→ Return data to user
```

### Subsequent Requests (Cache Hit)
```
User requests /global-summary
→ Data found in cache
→ Return cached data immediately (fast)
→ No database query needed
```

### After TTL Expires
```
User requests /global-summary (after 15 minutes)
→ Cached data expired
→ Query Snowflake database again
→ Update cache with fresh data
→ Return new data to user
```

## Beginner-Friendly Features

1. **Simple Implementation**: Uses basic Python dictionaries and timestamps
2. **No External Dependencies**: No Redis or complex caching systems
3. **Clear Logging**: Shows cache hits and misses in console
4. **Easy Configuration**: Simple TTL values in seconds
5. **Management Endpoints**: Easy to monitor and control

## File Structure

```
app/
├── simple_cache.py          # Core caching functionality
├── api.py                   # API endpoints with caching decorators
└── ...

test_caching.py              # Test script to verify caching works
CACHING_README.md            # This documentation
```

## Next Steps for Improvement

As you become more advanced, you could:

1. Add Redis for persistent caching
2. Implement cache warming strategies
3. Add more sophisticated hit/miss ratio tracking
4. Implement cache invalidation strategies
5. Add distributed caching for multiple servers

## Troubleshooting

### Cache Not Working?
1. Check console for cache hit/miss messages
2. Verify TTL values are appropriate
3. Use `/cache/stats` to see cache status
4. Clear cache with `/cache/clear` and try again

### Memory Usage Too High?
1. Reduce TTL values
2. Clear cache more frequently
3. Monitor with `/cache/health`

This simple caching implementation provides a solid foundation for improving API performance while being easy to understand and maintain!
