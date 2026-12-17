"""國立青嵐大學 教務資訊系統（gunicorn app:app）。"""

import auth  # noqa: F401  登入、框架頁
import views_crs  # noqa: F401
import views_pub  # noqa: F401
import views_reg  # noqa: F401
import views_stu  # noqa: F401
import views_sys  # noqa: F401
import views_tch  # noqa: F401
from core import app

__all__ = ["app"]
