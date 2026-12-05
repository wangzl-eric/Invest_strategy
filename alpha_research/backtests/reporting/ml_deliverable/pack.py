"""Packed number series for the page (G51c): each value rounded to a stated step, kept as an integer, gzipped.

At G55's size (104 ETFs, about 20 years, two labels, five books, six model outputs) the per-underlying view as float32
text made the page 30 MB against the 10,000 KB cap. Here each value is rounded to its field's step (:data:`KINDS`,
stated on the page; the statistics are still computed from the unrounded saved outputs) and kept as a whole number of
steps. A series is coded as its changes from one point to the next, or as its difference from an earlier series of the
same step when that packs smaller (a target weight against the weight held from the same close), or for a cumulative
contribution as its changes less the weight held times the change in log price (a contribution is weight times
return, so little is left); a series equal to an earlier one is kept once, also across runs (an underlying's price). Each number is a zigzag varint with 0 for a
blank, and one underlying's series from every run are gzipped together, so the page inflates an underlying only when
it is shown. The bytes go into the page as base-85 text (five characters for four bytes, where base64 needs 5⅓). The
``unpack*`` functions are the page script's decoders written in Python, for the tests.
"""

from __future__ import annotations

import gzip
import re
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd

VERSION = 1


@dataclass(frozen=True)
class Kind:
    """How one field is kept: ``per`` steps to one unit (the step is 1 / per), as a log or not, and whether a value
    that is not zero must stay away from zero (so rounding never hides a held position).
    """

    per: int
    log: bool = False
    keep: bool = False
    hover: str = ".4f"
    step: str = ""


KINDS: Dict[str, Kind] = {
    "price": Kind(10_000, log=True, hover=".4r", step="对数步长 0.0001（相对 0.01%）"),
    "contrib": Kind(10_000, hover=".2%", step="0.01% NAV"),
    "weight": Kind(10_000, keep=True, hover=".2%", step="0.01% NAV（不为零的仓位至少一步）"),
    "target_weight": Kind(10_000, keep=True, hover=".2%", step="0.01% NAV（不为零的至少一步）"),
    "trade": Kind(10_000, keep=True, hover=".2%", step="0.01% NAV（不为零的至少一步）"),
    "p_m1": Kind(1_000, hover=".3f", step="0.001"),
    "q": Kind(1_000, hover=".3f", step="0.001"),
    "size": Kind(1_000, hover=".3f", step="0.001"),
    "sigma": Kind(1_000, hover=".1%", step="0.1%"),
    "direction": Kind(1, hover=".0f", step="1"),
    "equity": Kind(100_000, log=True, hover=".3f", step="对数步长 0.00001（相对 0.001%）"),
    "count": Kind(1, hover=".0f", step="1"),
}
# a series is tried against an earlier one when they agree on at least this share of their points
MOSTLY = 0.5
# printable ASCII without the characters that need care inside an HTML script's double-quoted string, and without @
# so that packed text can never read as a stylesheet's @import (the lead's check refuses a page that loads from outside)
ALPHABET = "".join(c for c in map(chr, range(0x21, 0x7F)) if c not in "\"'\\<>&`@")[:85]
_DIGIT = np.frombuffer(ALPHABET.encode("ascii"), dtype=np.uint8)


def quantize(values, kind: Kind) -> np.ndarray:
    """Whole steps (floats, exact below 2**53); a blank or a value with no log stays NaN."""
    v = np.asarray(values, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.log(v) if kind.log else v
    x = np.where(np.isfinite(x), x, np.nan)
    q = np.round(x * kind.per)
    if kind.keep:
        q = np.where((q == 0) & (x != 0) & ~np.isnan(x), np.sign(x), q)
    return q


def restore(q: np.ndarray, kind: Kind) -> np.ndarray:
    x = np.asarray(q, dtype=float) / kind.per
    return np.exp(x) if kind.log else x


def b85(raw: bytes) -> str:
    """Four bytes as five base-85 digits (big-endian); a last group of r bytes keeps its first r + 1 digits."""
    r = len(raw) % 4
    v = np.frombuffer(raw + b"\0" * (-len(raw) % 4), dtype=">u4").astype(np.uint64)
    digits = np.empty((len(v), 5), dtype=np.uint8)
    for j in range(4, -1, -1):
        digits[:, j] = v % 85
        v //= 85
    text = _DIGIT[digits].reshape(-1)
    return (text[: len(text) - (4 - r)] if r else text).tobytes().decode("ascii")


def unb85(text: str) -> bytes:
    value = {c: k for k, c in enumerate(ALPHABET)}
    out = bytearray()
    for i in range(0, len(text), 5):
        group = text[i : i + 5]
        x = 0
        for c in group.ljust(5, ALPHABET[-1]):
            x = x * 85 + value[c]
        out += x.to_bytes(4, "big")[: len(group) - 1 if len(group) < 5 else 4]
    return bytes(out)


def packed(raw: bytes) -> str:
    """gzip, then base-85: what the page script's ``un`` reverses."""
    return b85(gzip.compress(raw, 9, mtime=0))


def unpacked(text: str) -> bytes:
    return gzip.decompress(unb85(text))


def _zigzag(d: np.ndarray) -> np.ndarray:
    d = d.astype(np.int64)
    return ((d << 1) ^ (d >> 63)).astype(np.uint64)


def _unzigzag(z: int) -> int:
    return (z >> 1) ^ -(z & 1)


def varints(e: np.ndarray) -> bytes:
    """Non-negative integers as LEB128 varints: seven bits a byte, the high bit saying another byte follows."""
    e = np.asarray(e, dtype=np.uint64)
    if not len(e):
        return b""
    nb = np.ones(len(e), dtype=np.int64)
    rest = e >> np.uint64(7)
    while rest.any():
        nb += rest > 0
        rest = rest >> np.uint64(7)
    out = np.zeros(int(nb.sum()), dtype=np.uint8)
    start = np.cumsum(nb) - nb
    for j in range(int(nb.max())):
        m = nb > j
        low = ((e[m] >> np.uint64(7 * j)) & np.uint64(0x7F)).astype(np.uint8)
        out[start[m] + j] = low | ((nb[m] > j + 1).astype(np.uint8) << 7)
    return out.tobytes()


def read_varints(raw: bytes) -> List[int]:
    out, x, shift = [], 0, 0
    for b in raw:
        x |= (b & 0x7F) << shift
        if b & 0x80:
            shift += 7
        else:
            out.append(x)
            x, shift = 0, 0
    return out


def codes(q: np.ndarray, ref: np.ndarray = None) -> np.ndarray:
    """0 for a blank, else zigzag(change since the last value) + 1, or zigzag(difference from ``ref``) + 1."""
    ok = ~np.isnan(q)
    vals = q[ok].astype(np.int64)
    d = (
        vals - ref[ok].astype(np.int64)
        if ref is not None
        else np.diff(vals, prepend=np.int64(0))
    )
    e = np.zeros(len(q), dtype=np.uint64)
    e[ok] = _zigzag(d) + np.uint64(1)
    return e


def predicted(
    weight: np.ndarray, price: np.ndarray, per: Tuple[int, int, int]
) -> np.ndarray:
    """A cumulative contribution's change at each point as the weight held from the point before times the change in
    log price, in whole steps: floor(W[t-1] * (L[t] - L[t-1]) * per_c / (per_w * per_p)). Integers only, so the page
    script gets the same numbers (every product stays below 2**53)."""
    per_c, per_w, per_p = per
    out = np.zeros(len(weight), dtype=np.int64)
    w, lp = weight.astype(np.int64), price.astype(np.int64)
    out[1:] = (w[:-1] * np.diff(lp) * per_c) // (per_w * per_p)
    return out


def _contribution_codes(q: np.ndarray, base: np.ndarray) -> np.ndarray:
    """zigzag(change - predicted change) + 1 (a contribution is never blank)."""
    return _zigzag(np.diff(q.astype(np.int64), prepend=np.int64(0)) - base) + np.uint64(
        1
    )


def _decode(at, m: int, ref: np.ndarray = None, base: np.ndarray = None) -> np.ndarray:
    q, prev = np.full(m, np.nan), 0
    for i in range(m):
        e = next(at)
        if not e:
            continue
        c = _unzigzag(e - 1)
        if ref is not None:
            q[i] = ref[i] + c
            continue
        prev += c + (int(base[i]) if base is not None else 0)
        q[i] = prev
    return q


def _gz(e: np.ndarray) -> int:
    return len(gzip.compress(varints(e), 6))


class Underlying:
    """One underlying's series from every run of the page, each series kept once, and per run the slots that point at
    them (-1: the book has no such field). A series is kept in one of three ways, whichever packs smaller: its changes
    (mode 0), its difference from an earlier series with the same step (mode 1), or, for a cumulative contribution,
    its changes less the weight held times the change in log price (mode 2)."""

    def __init__(self, kinds: Sequence[str]):
        self.kinds = list(kinds)
        self.series: List[
            Tuple[int, np.ndarray, int, tuple]
        ] = []  # (kind index, steps, mode, series it uses)
        self.index: Dict[tuple, int] = {}
        self.slots: List[List[int]] = []

    def run(self) -> None:
        self.slots.append([])

    def add(self, values, kind: str = "", basis: Tuple[int, int] = None) -> None:
        """``basis``: for a cumulative contribution, the slots (in this run) of the weight it comes from and of the
        underlying's price."""
        if values is None:
            self.slots[-1].append(-1)
            return
        k = self.kinds.index(kind)
        q = quantize(values, KINDS[kind])
        key = (k, len(q), q.tobytes())
        if key not in self.index:
            self.index[key] = len(self.series)
            uses = tuple(self.slots[-1][b] for b in basis) if basis else ()
            self.series.append((k, q) + self._mode(k, q, uses))
        self.slots[-1].append(self.index[key])

    def _per(self, k: int) -> int:
        return KINDS[self.kinds[k]].per

    def _same_step(self, k: int, s: int) -> bool:
        a, b = KINDS[self.kinds[k]], KINDS[self.kinds[s]]
        return (a.per, a.log) == (b.per, b.log)

    def _base(self, k: int, uses: tuple) -> np.ndarray:
        (kw, w, _, _), (kp, lp, _, _) = (self.series[u] for u in uses)
        return predicted(w, lp, (self._per(k), self._per(kw), self._per(kp)))

    def _mode(self, k: int, q: np.ndarray, uses: tuple) -> tuple:
        ok = ~np.isnan(q)
        tries = [(_gz(codes(q)), 0, ())]
        best, ref = MOSTLY, -1
        for s, (k_s, q_s, _, _) in enumerate(self.series):
            if (
                not self._same_step(k, k_s)
                or len(q_s) != len(q)
                or not ok.any()
                or np.isnan(q_s[ok]).any()
            ):
                continue
            share = float(np.mean(q[ok] == q_s[ok]))
            if share >= best:
                best, ref = share, s
        if ref >= 0:
            tries.append((_gz(codes(q, self.series[ref][1])), 1, (ref,)))
        if (
            uses
            and ok.all()
            and all(not np.isnan(self.series[u][1]).any() for u in uses)
        ):
            if all(len(self.series[u][1]) == len(q) for u in uses):
                tries.append(
                    (_gz(_contribution_codes(q, self._base(k, uses))), 2, uses)
                )
        _, mode, args = min(tries, key=lambda t: t[0])
        return mode, args

    def blob(self) -> str:
        head = [VERSION, len(self.slots)]
        for s in self.slots:
            head += [len(s)] + [i + 1 for i in s]
        head.append(len(self.series))
        parts = [np.asarray(head, dtype=np.uint64)]
        for k, q, mode, args in self.series:
            parts.append(np.asarray([len(q), k, mode, *args], dtype=np.uint64))
            if mode == 0:
                parts.append(codes(q))
            elif mode == 1:
                parts.append(codes(q, self.series[args[0]][1]))
            else:
                parts.append(_contribution_codes(q, self._base(k, args)))
        return packed(varints(np.concatenate(parts)))


def unpack(text: str, kinds: Sequence[str]) -> Tuple[List[List[int]], List[np.ndarray]]:
    """The page script's decoder in Python: (slots per run, series as values with NaN for a blank)."""
    at = iter(read_varints(unpacked(text)))
    version, runs = next(at), next(at)
    if version != VERSION:
        raise ValueError(f"packed series version {version}, expected {VERSION}")
    slots = []
    for _ in range(runs):
        slots.append([next(at) - 1 for _ in range(next(at))])
    steps: List[np.ndarray] = []
    kind_of: List[int] = []
    values = []
    for _ in range(next(at)):
        m, k, mode = next(at), next(at), next(at)
        if mode == 0:
            q = _decode(at, m)
        elif mode == 1:
            q = _decode(at, m, ref=steps[next(at)])
        else:
            w, lp = next(at), next(at)
            per = tuple(KINDS[kinds[j]].per for j in (k, kind_of[w], kind_of[lp]))
            q = _decode(at, m, base=predicted(steps[w], steps[lp], per))
        steps.append(q)
        kind_of.append(k)
        values.append(restore(q, KINDS[kinds[k]]))
    return slots, values


def series_blob(values, kind: str) -> str:
    """One series alone (an equity curve, a daily count): [version, length, codes]."""
    q = quantize(values, KINDS[kind])
    head = np.asarray([VERSION, len(q)], dtype=np.uint64)
    return packed(varints(np.concatenate([head, codes(q)])))


def unpack_series(text: str, kind: str) -> np.ndarray:
    at = iter(read_varints(unpacked(text)))
    if next(at) != VERSION:
        raise ValueError("packed series version")
    return restore(_decode(at, next(at)), KINDS[kind])


def heat_blob(z: np.ndarray) -> str:
    """Whole percents (int8, one row per day, one column per underlying), each day as its change from the day before
    (wrapping at 256, as the page adds them back into an Int8Array), day after day: a book that trades weekly gives
    four days of zeros and one day of changes a week, which gzip packs well."""
    z = np.asarray(z, dtype=np.int16)
    d = np.diff(z, axis=0, prepend=np.zeros((1, z.shape[1]), dtype=np.int16)).astype(
        np.int8
    )
    return packed(np.ascontiguousarray(d).tobytes())


def unpack_heat(text: str, columns: int) -> np.ndarray:
    d = (
        np.frombuffer(unpacked(text), dtype=np.int8)
        .reshape(-1, columns)
        .astype(np.int64)
    )
    return ((np.cumsum(d, axis=0) + 128) % 256 - 128).astype(np.int8)


_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def dates(days: Sequence[str]):
    """ISO dates as the first one and each next one's distance in days as one base-36 digit; the plain list when that
    would not give them back (a gap over 35 days, a date in another form)."""
    days = [str(d) for d in days]
    if len(days) < 2 or not all(_ISO.match(d) for d in days):
        return days
    gaps = np.diff(pd.DatetimeIndex(days).values).astype("timedelta64[D]").astype(int)
    if gaps.min() < 1 or gaps.max() > 35:
        return days
    out = {
        "first": days[0],
        "gaps": "".join(np.base_repr(int(g), 36).lower() for g in gaps),
    }
    return out if unpack_dates(out) == days else days


def unpack_dates(packed_dates) -> List[str]:
    if isinstance(packed_dates, list):
        return packed_dates
    steps = np.array([int(c, 36) for c in packed_dates["gaps"]], dtype="timedelta64[D]")
    first = np.datetime64(packed_dates["first"], "D")
    return [packed_dates["first"]] + [str(d) for d in first + np.cumsum(steps)]


__all__ = [
    "ALPHABET",
    "KINDS",
    "Kind",
    "Underlying",
    "b85",
    "dates",
    "heat_blob",
    "packed",
    "quantize",
    "restore",
    "series_blob",
    "unb85",
    "unpack",
    "unpack_dates",
    "unpack_heat",
    "unpack_series",
    "unpacked",
    "varints",
]
