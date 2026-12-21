"""评估实验模块：用例集与量化指标。"""
from .cases import CASES
from .evaluate import run_evaluation

__all__ = ["CASES", "run_evaluation"]
