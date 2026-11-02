"""The texts of the Window menu's items (pcg/presentation/window_names.py)."""
import helpers  # noqa: F401  (the path)
from pcg.presentation.window_names import window_item_texts

assert window_item_texts([]) == []
assert window_item_texts(["a", "b"]) == ["a", "b"]
assert window_item_texts(["a", "a", "b", "a"]) == ["a", "a (2)", "b", "a (3)"]
print("window names: ok")
print("ALL OK")
