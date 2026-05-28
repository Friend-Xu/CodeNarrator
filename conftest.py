import sys
from pathlib import Path

# Ensure project root is on sys.path for embedded Python
_project_root = Path(__file__).parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
