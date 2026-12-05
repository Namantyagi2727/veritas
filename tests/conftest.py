import sys
from pathlib import Path

# Make `import backend...` work when pytest runs from the repo root or from tests/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
