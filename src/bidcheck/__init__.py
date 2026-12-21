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
from .ted import parse_ted_notice

__version__ = "0.5.0"
__all__ = [
    "CompanyProfile", "Qualification", "analyse_awards", "assess",
    "extract_offline", "load_awards", "load_profile", "parse_ted_notice",
    "render_demo",
    "render_board_pack", "build_profile", "search_tenders",
    "__version__",
]
