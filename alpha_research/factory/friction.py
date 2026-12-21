# 2026-12-20: RF-TEAM G184 (owner decision DX163) — the friction a leveraged or inverse product must declare.
"""``friction:`` in a spec, one entry per leveraged or inverse product it trades.

    friction:
      UVXY: {daily_reset: in_price, fee: in_price, financing: in_price, spread_bps: 5}

``in_price``: the spec's returns come from the product's own traded prices, which already
carry that loss. A number is for returns built from the underlying index instead: percent a
year, taken off the book. The bid-ask spread is never in a closing price, so it is always a
number, basis points one way.
"""

from __future__ import annotations

from typing import Annotated, Any, Dict, Literal, Union

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

PercentAYear = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class Friction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    daily_reset: Union[Literal["in_price"], PercentAYear]
    fee: Union[Literal["in_price"], PercentAYear]
    financing: Union[Literal["in_price"], PercentAYear]
    spread_bps: float = Field(gt=0, allow_inf_nan=False)


def _upper(value: Any) -> Any:
    return (
        {str(k).upper(): v for k, v in value.items()}
        if isinstance(value, dict)
        else value
    )


#: the ``friction`` field of a signal, a condition and a pool manifest
FrictionMap = Annotated[Dict[str, Friction], BeforeValidator(_upper)]


def friction_spec(friction: Dict[str, Friction]) -> Dict[str, Any]:
    """The part that enters a spec hash, empty when nothing is declared."""
    if not friction:
        return {}
    return {"friction": {k: friction[k].model_dump() for k in sorted(friction)}}


__all__ = ["Friction", "FrictionMap", "friction_spec"]
