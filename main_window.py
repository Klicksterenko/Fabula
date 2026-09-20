"""
Legacy entrypoint shim.

UI implementation moved to `rpformatter/gui/window.py`.
"""

from rpformatter.gui.window import RPFormatterWindow as RPFormatter

__all__ = ["RPFormatter", "RPFormatterWindow"]

# Backward-compat: some callers may import `RPFormatterWindow` symbol.
RPFormatterWindow = RPFormatter

