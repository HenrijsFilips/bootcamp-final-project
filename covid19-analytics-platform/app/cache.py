# app/cache.py
"""
easy caching tools for beginners
helps remember stuff for a while so we dont have to calculate it again
"""

import time
import functools
from typing import Any, Dict, Optional, Callable


class SimpleCache:
    """
    remembers things in memory for a set amount of time
    great for saving web responses and slow calculations
    """
    
    def __init__(self):
        # place to keep our saved stuff
        # stores data with when we saved it and how long to keep it
        self._cache: Dict[str, Dict[str, Any]] = {}
        
    def get(self, key: str) -> Optional[Any]:
        """get saved data if we still have it and its not too old."""
        if key not in self._cache:
            return None
            
        cache_entry = self._cache[key]
        current_time = time.time()
        
        # see if our saved data is too old
        if current_time - cache_entry["timestamp"] > cache_entry["ttl"]:
            # throw away old data
            del self._cache[key]
            return None
            
        return cache_entry["data"]
    
    def set(self, key: str, data: Any, ttl: int = 300) -> None:
        """save data and remember it for some number of seconds."""
        self._cache[key] = {
            "data": data,
            "timestamp": time.time(),
            "ttl": ttl
        }
    
    def clear(self) -> None:
        """forget all saved data."""
        self._cache.clear()
    
    def delete(self, key: str) -> bool:
        """forget one specific saved thing."""
        if key in self._cache:
            del self._cache[key]
            return True
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """see how much stuff we have saved."""
        current_time = time.time()
        active_entries = 0
        expired_entries = 0
        
        for key, entry in self._cache.items():
            if current_time - entry["timestamp"] > entry["ttl"]:
                expired_entries += 1
            else:
                active_entries += 1
        
        return {
            "total_entries": len(self._cache),
            "active_entries": active_entries,
            "expired_entries": expired_entries,
            "cache_keys": list(self._cache.keys())
        }
    
    def cleanup_expired(self) -> int:
        """throw away old data and tell us how much we removed."""
        current_time = time.time()
        expired_keys = []
        
        for key, entry in self._cache.items():
            if current_time - entry["timestamp"] > entry["ttl"]:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self._cache[key]
            
        return len(expired_keys)


# one cache for the whole app
_global_cache = SimpleCache()


def cache_with_ttl(ttl: int = 300, key_func: Optional[Callable] = None):
    """
    magic wrapper that remembers function results for a while
    
    how to use:
        ttl: how many seconds to remember (default: 5 minutes)
        key_func: special way to make cache names if you want
    
    example:
        @cache_with_ttl(ttl=600)  # remember for 10 minutes
        def get_expensive_data(country):
            # slow stuff happens here
            return data
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # make a name for this cache entry
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                # make simple name from function and what we passed it
                args_str = "_".join(str(arg) for arg in args)
                kwargs_str = "_".join(f"{k}={v}" for k, v in sorted(kwargs.items()))
                cache_key = f"{func.__name__}_{args_str}_{kwargs_str}"
            
            # see if we already have this saved
            cached_result = _global_cache.get(cache_key)
            if cached_result is not None:
                print(f"✅ Cache HIT for {func.__name__} (key: {cache_key[:50]}...)")
                return cached_result
            
            # we dont have it saved so do the real work
            print(f"❌ Cache MISS for {func.__name__} (key: {cache_key[:50]}...)")
            result = func(*args, **kwargs)
            
            # save what we got for next time
            _global_cache.set(cache_key, result, ttl)
            
            return result
        return wrapper
    return decorator


def get_cache_instance() -> SimpleCache:
    """get the main cache so you can control it yourself."""
    return _global_cache


def cache_key_for_country_data(country: str, days_back: int = 365) -> str:
    """make a good name for saving country data."""
    return f"country_data_{country.lower().replace(' ', '_')}_{days_back}"


def cache_key_for_global_summary(top_n: int = 10) -> str:
    """make a good name for saving global summary data."""
    return f"global_summary_{top_n}"


# settings for how long to remember different kinds of data
class CacheConfig:
    """different memory times for different kinds of data."""
    
    # stuff that changes fast like live data
    REALTIME_TTL = 300
    
    # stuff that changes sometimes 
    MEDIUM_TTL = 900
    
    # stuff that barely changes
    SLOW_TTL = 3600
    
    # stuff that almost never changes
    STABLE_TTL = 21600
    
    # normal memory time if we dont specify
    DEFAULT_TTL = MEDIUM_TTL
