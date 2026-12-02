"""Retail ABC-XYZ inventory segmentation library."""

from .analyzer import (
    AbcXyzConfig,
    SkuInput,
    SkuResult,
    analyze_csv,
    analyze_skus,
    summarize_matrix,
)

__version__ = "0.1.0"

__all__ = [
    "AbcXyzConfig",
    "SkuInput",
    "SkuResult",
    "analyze_csv",
    "analyze_skus",
    "summarize_matrix",
    "__version__",
]
