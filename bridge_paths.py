"""Keep recipient pairing keys and journals across replacement bridge downloads."""
import os
from pathlib import Path

DATA = Path(os.environ.get('OPENRIG_BRIDGE_DATA') or Path(__file__).resolve().parent)
