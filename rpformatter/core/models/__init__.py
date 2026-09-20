"""
Domain models and persistent stores.

This folder hosts stateful components that read/write app data via QSettings.
"""

from rpformatter.core.models.tab_drafts_store import TabDraft, TabDraftsStore

__all__ = ["TabDraft", "TabDraftsStore"]

