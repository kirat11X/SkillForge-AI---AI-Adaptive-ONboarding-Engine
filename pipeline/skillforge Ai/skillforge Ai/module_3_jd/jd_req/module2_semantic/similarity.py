"""Re-export shared similarity utilities."""
import sys
import shared.similarity as _shared

sys.modules[__name__] = _shared
