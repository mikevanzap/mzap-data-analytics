"""Analytický engine: výpočet hodinových diferencí, heatmap, SEO příležitostí a korelací."""

from .aggregator import AnalyticsAggregator, compute_snapshot_deltas

__all__ = ["AnalyticsAggregator", "compute_snapshot_deltas"]
