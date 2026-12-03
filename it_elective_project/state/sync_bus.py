"""In-process real-time synchronization bus for cross-tab Reflex reactive updates."""

import datetime

_GLOBAL_SYNC_VERSION: int = 1
_LAST_SYNC_EVENT: str = "Synced with Supabase PostgREST"
_LAST_SYNC_TIMESTAMP: str = ""


def get_sync_state() -> tuple[int, str, str]:
    """Return the current global revision version, event summary, and timestamp."""
    ts = _LAST_SYNC_TIMESTAMP or datetime.datetime.now().strftime("%H:%M:%S")
    return _GLOBAL_SYNC_VERSION, _LAST_SYNC_EVENT, ts


def bump_sync_version(event_summary: str) -> int:
    """Increment the global sync revision counter when inventory or orders mutate."""
    global _GLOBAL_SYNC_VERSION, _LAST_SYNC_EVENT, _LAST_SYNC_TIMESTAMP
    _GLOBAL_SYNC_VERSION += 1
    _LAST_SYNC_EVENT = event_summary
    _LAST_SYNC_TIMESTAMP = datetime.datetime.now().strftime("%H:%M:%S")
    return _GLOBAL_SYNC_VERSION
