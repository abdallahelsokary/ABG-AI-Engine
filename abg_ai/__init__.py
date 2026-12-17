"""ABG AI Engine - hybrid (rule-based + ML) arterial blood gas decision-support prototype.

RESEARCH / EDUCATIONAL USE ONLY. Not a validated medical device.
"""

__version__ = "0.2.0"
__author__ = "Abdallah Elsokary"

from .schemas import ABGInput, AnalysisResult, Classification, HybridResult  # noqa: E402
from .engine import analyze  # noqa: E402
from .hybrid_engine import HybridEngine  # noqa: E402

__all__ = [
    "ABGInput",
    "AnalysisResult",
    "Classification",
    "HybridResult",
    "HybridEngine",
    "analyze",
    "__version__",
]
