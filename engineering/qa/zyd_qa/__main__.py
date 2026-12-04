"""Allow running QA-01 via `python -m zyd_qa`."""
import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
