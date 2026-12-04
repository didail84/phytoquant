"""Point d'entrée de PhytoQuant : python main.py (ou python3 main.py sur Mac)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from phytoquant.ui.main_window import lancer  # noqa: E402

if __name__ == "__main__":
    sys.exit(lancer())
