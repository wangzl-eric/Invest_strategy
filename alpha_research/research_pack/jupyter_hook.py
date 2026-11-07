"""Jupyter post-save hook: keep a research pack's report in step with its notebook.

Enabled by ``config/jupyter/jupyter_server_config.py`` when Jupyter starts with
``JUPYTER_CONFIG_PATH=config/jupyter`` (``make lab``). On every save of a research-pack
notebook it runs ``research_pack sync``: the exploration cells tagged ``report`` go into
the report's post-hoc addendum, and an edit to the replay section is recorded and logged.
A failure is logged and never blocks the save.
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger("research_pack")


def post_save(
    model: Any = None, os_path: str = "", contents_manager: Any = None, **_: Any
) -> None:
    if not os_path.endswith(".ipynb") or (model or {}).get("type") != "notebook":
        return
    try:
        import json

        with open(os_path) as fh:
            if "research_pack" not in json.load(fh).get("metadata", {}):
                return
        from alpha_research.research_pack.sync import sync

        out = sync(os_path)
        msg = f"research_pack sync: addendum {'updated' if out['addendum'] else 'none'}"
        if out["replay_edited_cells"]:
            msg += f"; replay cells {out['replay_edited_cells']} edited — {out['next']}"
        (contents_manager.log if contents_manager is not None else log).info(msg)
    except Exception as exc:  # noqa: BLE001 — a hook must never break a save
        (contents_manager.log if contents_manager is not None else log).warning(
            "research_pack sync failed: %s", exc
        )


__all__ = ["post_save"]
