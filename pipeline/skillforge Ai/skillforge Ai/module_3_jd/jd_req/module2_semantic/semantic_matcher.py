"""Re-export shared semantic matcher & .npz skill store."""
import sys
import shared.semantic_matcher as _shared

sys.modules[__name__] = _shared
