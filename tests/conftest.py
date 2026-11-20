import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Must be set BEFORE app.py is imported.
os.environ["ADAPTIVE_QUIZ_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["CSRF_DISABLED"] = "1"
os.environ["ANTHROPIC_API_KEY"] = ""  # force the offline hint fallback
