"""Re-export shared singleton embedding utilities."""
import sys
import shared.embedding_utils as _shared

sys.modules[__name__] = _shared
