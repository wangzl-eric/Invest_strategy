# IBKR Analytics - Makefile
# Usage: make <target>

.PHONY: help install test test-cov lint format clean serve-backend serve-frontend serve-all typecheck pre-commit brain-index brain-check brain-triage lab research home lineage tracker

# Default target
help:
	@echo "IBKR Analytics - Available Commands:"
	@echo ""
	@echo "  make install         Install dependencies"
	@echo "  make test           Run tests"
	@echo "  make test-cov       Run tests with coverage"
	@echo "  make lint           Run linters (flake8, black check)"
	@echo "  make format         Format code (black, isort)"
	@echo "  make typecheck      Run type checker (mypy)"
	@echo "  make clean          Clean cache files"
	@echo "  make serve-backend  Start backend server (port 8000)"
	@echo "  make serve-frontend Start frontend server (port 8050)"
	@echo "  make serve-all      Start both servers"
	@echo "  make pre-commit     Run pre-commit hooks"

# Install dependencies
install:
	@python -c "import sys; sys.exit(sys.version_info < (3, 12))" || { echo "requirements.txt holds the pins of the default Python 3.12 env; the Python 3.10 fallback env installs requirements-py310.txt"; exit 1; }
	pip install -r requirements.txt

# Run tests
test:
	python -m pytest tests/ -v

# Run tests with coverage
test-cov:
	python -m pytest tests/unit/ --cov=core --cov=dashboard.backend --cov=alpha_research.portfolio --cov=alpha_research.backtests --cov=alpha_research.execution --cov=alpha_research.review --cov=alpha_research.quant_data --cov-report=term-missing

# Run linters
lint:
	@echo "Running flake8..."
	flake8 core/ dashboard/ alpha_research/ --max-line-length=120 --ignore=E501,W503,E203
	@echo ""
	@echo "Running black check..."
	black --check core/ dashboard/ alpha_research/ --diff

# Format code
format:
	@echo "Running black..."
	black core/ dashboard/ alpha_research/
	@echo "Running isort..."
	isort core/ dashboard/ alpha_research/ --profile black

# Type checking
typecheck:
	mypy core/ dashboard/backend/ --ignore-missing-imports

# Clean cache files
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name ".coverage" -delete 2>/dev/null || true
	find . -type f -name "coverage.json" -delete 2>/dev/null || true

# Start backend server (run from repo root so absolute imports resolve)
serve-backend:
	python -m uvicorn dashboard.backend.main:app --reload --host 0.0.0.0 --port 8000

# Start frontend server (PYTHONPATH=. so `import dashboard...` resolves)
serve-frontend:
	PYTHONPATH=. python dashboard/frontend/app.py

# Start both servers (in background)
serve-all:
	@echo "Starting backend on port 8000..."
	python -m uvicorn dashboard.backend.main:app --reload --host 0.0.0.0 --port 8000 &
	@echo "Starting frontend on port 8050..."
	PYTHONPATH=. python dashboard/frontend/app.py &

# Run pre-commit hooks
research:  ## Research workspace: rebuild the index + browser, serve it on :8765, JupyterLab on :8888
	bash scripts/research.sh

home:  ## The owner's research home page (live) and the research browser on :8765
	PYTHONPATH=$(CURDIR) python -m alpha_research.research_pack home serve

lab:  ## JupyterLab with the research-pack save hook (report addendum on save)
	JUPYTER_CONFIG_PATH=$(CURDIR)/config/jupyter PYTHONPATH=$(CURDIR) jupyter lab --ServerApp.port=8888

pre-commit:
	pre-commit run --all-files

# --- Research second brain -------------------------------------------------
# Markdown is the source of truth; the SQLite index is derived and disposable.
brain-index:  ## Rebuild the derived index from markdown
	python3 -m alpha_research.kb_index.index --build

brain-check:  ## Assert index matches markdown + both integrity checkers
	python3 -m alpha_research.kb_index.index --check
	python3 scripts/check_ideas_integrity.py
	python3 scripts/check_brain_integrity.py --captures

brain-triage:  ## List captures awaiting triage
	python3 scripts/triage_inbox.py list

DIGESTS ?= $(HOME)/.claude/research-lead/team/digests

tracker:  ## Research tracker (G220): one chronological view of the frozen history and the entry files -> data/research_tracker/
	PYTHONPATH=. python -m alpha_research.research_tracker check
	PYTHONPATH=. python -m alpha_research.research_tracker render

lineage:  ## Model lineage (G146): check the registry and cards, then write the Obsidian vault (~/PA Investment/研究谱系)
	PYTHONPATH=. python -m alpha_research.lineage check
	PYTHONPATH=. python -m alpha_research.lineage export $(if $(VAULT),--vault "$(VAULT)",) --digests "$(DIGESTS)"
