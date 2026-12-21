"""PaperScout 工具集：arXiv 检索 / Semantic Scholar 检索 / 相关性打分 / 报告写出。"""
from .arxiv_search import ArxivSearchTool, search_arxiv
from .semantic_scholar import SemanticScholarTool, search_semantic_scholar
from .relevance import RelevanceTool, score_papers
from .report_writer import ReportWriteTool, build_markdown, make_report_path

__all__ = [
    "ArxivSearchTool", "search_arxiv", "SemanticScholarTool", "search_semantic_scholar",
    "RelevanceTool", "score_papers", "ReportWriteTool", "build_markdown", "make_report_path",
]
