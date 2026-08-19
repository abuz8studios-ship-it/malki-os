#!/usr/bin/env bash
# Malki OS — One-click dev launcher (Mac / Linux). Bismillah.
set -e
cd "$(dirname "$0")"

echo ""
echo "  ========================================"
echo "   MALKI OS — Booting"
echo "   Your sovereign mind. Your empire builder."
echo "  ========================================"
echo ""

if [ ! -d ".venv" ]; then
  echo "[1/4] Creating Python virtual environment..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "[2/4] Installing backend dependencies..."
pip install -q -r backend/requirements.txt

if [ ! -d "node_modules" ]; then
  echo "[3/4] Installing frontend dependencies..."
  npm install --silent
else
  echo "[3/4] Frontend deps already installed."
fi

echo "[4/4] Launching Malki OS..."
npm run dev
