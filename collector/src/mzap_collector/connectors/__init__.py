"""Automatické API konektory (Instagram Graph API, Google Search Console, Facebook Page)."""

from .facebook import FacebookPageCollector
from .gsc import GoogleSearchConsoleCollector
from .instagram import InstagramCollector

__all__ = ["InstagramCollector", "GoogleSearchConsoleCollector", "FacebookPageCollector"]
