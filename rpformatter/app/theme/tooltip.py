from __future__ import annotations

import html


def format_action_tooltip(title: str, shortcut: str, description: str = "") -> str:
    """HTML для setToolTip: заголовок, сочетание клавиш, пояснение."""
    title_e = html.escape(title)
    sc_e = html.escape(shortcut)
    desc_e = html.escape(description) if description else ""
    desc_block = (
        f"<p style='margin:10px 0 0 0;padding:0;color:#9ca3af;font-size:13px;"
        f"line-height:1.45'>{desc_e}</p>"
        if description
        else ""
    )
    return (
        "<html><head/><body style='margin:0;padding:2px 4px;color:#e5e7eb'>"
        f"<p style='margin:0 0 8px 0;padding:0;font-weight:600;font-size:16px;"
        f"line-height:1.25;color:#f5f5f5'>{title_e}</p>"
        "<p style='margin:0 0 8px 0;padding:0;color:#6b7280;font-size:11px;"
        "letter-spacing:0.35px'>Сочетание клавиш</p>"
        "<p style='margin:0;padding:12px 16px;background-color:#121212;border-radius:6px;"
        "border:1px solid #2c2c2c;font-family:Consolas,Cascadia Mono,monospace;"
        "font-size:14px;line-height:1.35;color:#d1d5db;font-weight:500'>"
        f"{sc_e}</p>"
        f"{desc_block}"
        "</body></html>"
    )
