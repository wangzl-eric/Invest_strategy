"""Tables kept in a price frame's ``attrs``, safe on pandas 2 and pandas 3 (TOOL-7, DX58).

The review loaders hang the opens frame (``attrs["open"]``) or the futures series
(``attrs["futures"]``) on the returns frame. pandas 3 deep-copies ``attrs`` onto every
derived object and compares them with ``==`` in ``concat``: each operation would copy a
whole price table, and comparing two copies of a table raises "truth value of a
DataFrame is ambiguous". The two containers here deep-copy to themselves, so derived
objects share one table and ``concat`` matches them by identity. Treat them as read-only.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping

import pandas as pd


class SharedFrame(pd.DataFrame):
    """A frame stored in ``attrs``. Anything derived from it is a plain DataFrame."""

    def __deepcopy__(self, memo: Any = None) -> "SharedFrame":
        return self


class SharedMapping(dict):
    """A mapping of tables (the futures series per root) stored in ``attrs``."""

    def __deepcopy__(self, memo: Any = None) -> "SharedMapping":
        return self


def shared_attrs(attrs: Mapping[str, Any]) -> Dict[str, Any]:
    """``attrs`` with its tables wrapped; every other value is passed through."""
    out = dict(attrs)
    for key, value in out.items():
        if isinstance(value, pd.DataFrame) and not isinstance(value, SharedFrame):
            out[key] = SharedFrame(value)
        elif key == "futures" and not isinstance(value, SharedMapping):
            out[key] = SharedMapping(value)
    return out


__all__ = ["SharedFrame", "SharedMapping", "shared_attrs"]
