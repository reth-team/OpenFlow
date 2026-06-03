import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flow_core import ProFlow
from Backend import user_backend
from pathlib import Path

BASE_DIR = Path(__file__).parent
html = (BASE_DIR / "Frontend" / "index.html").read_text(encoding="utf-8")

app = ProFlow()
app.start(html)
