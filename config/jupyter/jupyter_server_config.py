# Research pack (WP-2.8, DX14 item 8): on every save of a research-pack notebook, refresh
# the report's exploration addendum (cells tagged "report") and record replay edits.
# Loaded only when Jupyter starts with JUPYTER_CONFIG_PATH=config/jupyter (`make lab`),
# so the user's own ~/.jupyter config is untouched.
import os
import sys

_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _root not in sys.path:
    sys.path.insert(0, _root)

from alpha_research.research_pack.jupyter_hook import post_save  # noqa: E402

c = get_config()  # noqa: F821 — injected by Jupyter
c.FileContentsManager.post_save_hook = post_save
c.ServerApp.root_dir = _root
# Reports (report.md) open rendered, as Markdown Preview, not as source text: the defaults
# come from config/jupyter/lab-settings/overrides.json (the owner's own settings are untouched).
c.LabApp.app_settings_dir = os.path.join(_root, "config", "jupyter", "lab-settings")
