import sys
from pathlib import Path

# Allow running pytest from the Agri IoT project root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
