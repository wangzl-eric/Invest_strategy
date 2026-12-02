#!/bin/bash
# Setup script for Portfolio Analyst daily automation scheduler

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/.." && pwd )"
PLIST_NAME="com.ibkr.pa_automation"
PLIST_FILE="$SCRIPT_DIR/${PLIST_NAME}.plist"
LAUNCHD_DIR="$HOME/Library/LaunchAgents"

echo "Setting up Portfolio Analyst automation scheduler..."

# Check if .env file exists
if [ ! -f "$PROJECT_ROOT/.env" ]; then
    echo "Warning: .env file not found. Creating from template..."
    if [ -f "$PROJECT_ROOT/.env.example" ]; then
        cp "$PROJECT_ROOT/.env.example" "$PROJECT_ROOT/.env"
        echo "Please edit .env and add your IBKR credentials"
    else
        echo "Error: .env.example not found. Please create .env manually."
        exit 1
    fi
fi

# Which conda: IBKR_CONDA, else the shell's own (docs/guides/python_env.md).
source "$SCRIPT_DIR/conda_env.sh"
CONDA_BIN="$(ibkr_conda)" || exit 1

# Fill the template into LaunchAgents; the file in the repo stays as it is.
mkdir -p "$LAUNCHD_DIR"
sed -e "s|__CONDA__|$CONDA_BIN|g" -e "s|__PROJECT_ROOT__|$PROJECT_ROOT|g" \
    "$PLIST_FILE" > "$LAUNCHD_DIR/${PLIST_NAME}.plist"

echo "✓ Plist uses conda: $CONDA_BIN"

# Load the service
if launchctl list | grep -q "$PLIST_NAME"; then
    echo "Unloading existing service..."
    launchctl unload "$LAUNCHD_DIR/${PLIST_NAME}.plist" 2>/dev/null || true
fi

echo "Loading service..."
launchctl load "$LAUNCHD_DIR/${PLIST_NAME}.plist"

echo ""
echo "✓ Portfolio Analyst scheduler installed successfully!"
echo ""
echo "Service will run daily at 9:00 AM"
echo ""
echo "To check status:"
echo "  launchctl list | grep $PLIST_NAME"
echo ""
echo "To view logs:"
echo "  tail -f $PROJECT_ROOT/pa_automation.log"
echo ""
echo "To uninstall:"
echo "  launchctl unload $LAUNCHD_DIR/${PLIST_NAME}.plist"
echo "  rm $LAUNCHD_DIR/${PLIST_NAME}.plist"
