"""Page modules for the PayTimeline UI."""

from .average import page as average_page
from .bonuses import page as bonuses_page
from .dashboard import page as dashboard_page
from .export import page as export_page
from .leaves import page as leaves_page
from .payroll_settings import page as payroll_settings_page
from .profile import page as profile_page
from .salary import page as salary_page
from .scenarios import page as scenarios_page

__all__ = [
    "average_page",
    "bonuses_page",
    "dashboard_page",
    "export_page",
    "leaves_page",
    "payroll_settings_page",
    "profile_page",
    "salary_page",
    "scenarios_page",
]
