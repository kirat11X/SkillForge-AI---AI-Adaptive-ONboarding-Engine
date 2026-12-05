"""Re-export shared semantic pipeline."""
import sys
import shared.semantic_pipeline as _shared

sys.modules[__name__] = _shared
