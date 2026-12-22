"""Turn explore_cells.py (cells marked ``# %%``) into eda.ipynb and run it (G249)."""

import re
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
text = (HERE / "explore_cells.py").read_text()
parts = re.split(r"^# %%(?: \[markdown\])?\n", text, flags=re.M)
heads = re.findall(r"^# %%( \[markdown\])?\n", text, flags=re.M)
nb = nbformat.v4.new_notebook()
nb.cells.append(
    nbformat.v4.new_markdown_cell(
        parts[0].split('"""')[1].strip() if '"""' in parts[0] else ""
    )
)
for h, body in zip(heads, parts[1:]):
    if h:
        nb.cells.append(
            nbformat.v4.new_markdown_cell(
                "\n".join(
                    line[2:] if line.startswith("# ") else line.lstrip("#")
                    for line in body.strip().split("\n")
                )
            )
        )
    else:
        nb.cells.append(nbformat.v4.new_code_cell(body.strip()))
nb.cells.insert(
    1, nbformat.v4.new_code_cell(text.split("# %%")[0].split('"""')[2].strip())
)
NotebookClient(
    nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}
).execute()
nbformat.write(nb, HERE / "eda.ipynb")
print("wrote", HERE / "eda.ipynb", len(nb.cells), "cells")
sys.exit(0)
