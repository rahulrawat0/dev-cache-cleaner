"""dev-cache-cleaner: find and safely delete regenerable dev caches."""

from .core import CACHE_DIRS, CacheEntry, delete_entries, human_size, scan

__version__ = "1.0.0"
__all__ = ["CACHE_DIRS", "CacheEntry", "delete_entries", "human_size", "scan"]
