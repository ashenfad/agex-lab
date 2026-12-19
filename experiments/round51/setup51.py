import sys
from pathlib import Path

from grade import CASES, PARENTS, prepare

if __name__ == "__main__":
    for case in CASES:
        for model in PARENTS:
            print(
                model,
                case,
                prepare(Path(sys.argv[1]), Path(sys.argv[2]), model, case),
                flush=True,
            )
