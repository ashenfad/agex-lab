"""Export all three reminder conditions after reconciling the shared ledger."""

import sys
from pathlib import Path

from .round36_review import export
from .round37 import STUDY

if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]), STUDY)
