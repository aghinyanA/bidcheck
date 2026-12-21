"""BidCheck: tender documents in, bid/no-bid qualification checklist out."""

from .awards import analyse_awards, load_awards
from .boardpack import render_board_pack
from .demo import render_demo
from .models import Qualification
from .offline import extract_offline
from .profile import CompanyProfile, load_profile
from .profile_builder import build_profile
from .scoring import assess
from .ted_search import search_tenders
from .feedback import load_register, record_feedback
from .ics import render_ics
from .ted import parse_ted_notice
from .weekly import render_weekly, sample_results

__version__ = "0.6.0"
__all__ = [
    "CompanyProfile", "Qualification", "analyse_awards", "assess",
    "extract_offline", "load_awards", "load_profile", "parse_ted_notice",
    "render_demo",
    "render_board_pack", "build_profile", "search_tenders",
    "load_register", "record_feedback", "render_ics",
    "render_weekly", "sample_results",
    "__version__",
]
