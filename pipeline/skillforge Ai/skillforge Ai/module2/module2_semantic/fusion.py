"""Re-export shared fusion logic."""
import sys
import shared.fusion as _shared

sys.modules[__name__] = _shared
