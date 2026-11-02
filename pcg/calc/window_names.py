"""The texts of the Window menu's items (Qt-free)."""
from .. import strings as STR


def window_item_texts(names: list[str]) -> list[str]:
    """One text per window: its name, and when several windows have the same name a number after the second and
    later ones, so that they can be told apart."""
    seen: dict[str, int] = {}
    texts = []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        texts.append(name if seen[name] == 1 else STR.WINDOW_DUPLICATE.format(name=name, number=seen[name]))
    return texts
