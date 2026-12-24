"""The king's move for this problem. The rules of the check are in problem.json."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", ".."))
from aichess.checker import check  # noqa: E402

check(here)
