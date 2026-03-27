#!/usr/bin/env bash
# TCG Stock Tracker - Prerequisites Check Script (macOS/Linux)
# This script checks for and optionally installs all required dependencies.

set -uo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

INSTALL_MODE="${1:-check}" # "check" or "install"

passed=0
failed=0
warnings=0

print_status() {
  local status="$1" name="$2" detail="$3"
  case "$status" in
    ok)    echo -e "  ${GREEN}✔${NC} $name — $detail"; passed=$((passed + 1)) ;;
    fail)  echo -e "  ${RED}✘${NC} $name — $detail"; failed=$((failed + 1)) ;;
    warn)  echo -e "  ${YELLOW}⚠${NC} $name — $detail"; warnings=$((warnings + 1)) ;;
  esac
}

echo ""
echo "═══════════════════════════════════════════════════"
echo "  TCG Stock Tracker — Prerequisites Check"
echo "═══════════════════════════════════════════════════"
echo ""

# ─── Detect OS ────────────────────────────────────────
OS="$(uname -s)"
case "$OS" in
  Darwin) OS_NAME="macOS" ;;
  Linux)  OS_NAME="Linux" ;;
  *)      echo -e "${RED}Unsupported OS: $OS${NC}"; exit 1 ;;
esac
echo "  Detected OS: $OS_NAME"
echo ""

# ─── 1. Package Manager (Homebrew) ───────────────────
echo "── Package Manager ──"
if command -v brew &>/dev/null; then
  BREW_VER="$(brew --version | head -n1)"
  print_status ok "Homebrew" "$BREW_VER"
else
  if [ "$INSTALL_MODE" = "install" ]; then
    echo "  Installing Homebrew..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    print_status ok "Homebrew" "installed"
  else
    print_status fail "Homebrew" "not found. Run with 'install' argument or visit https://brew.sh"
  fi
fi
echo ""

# ─── 2. Docker & Docker Compose ─────────────────────
echo "── Docker ──"
if command -v docker &>/dev/null; then
  DOCKER_VER="$(docker --version)"
  print_status ok "Docker" "$DOCKER_VER"
else
  if [ "$INSTALL_MODE" = "install" ] && command -v brew &>/dev/null; then
    echo "  Installing Docker Desktop via Homebrew..."
    brew install --cask docker
    print_status warn "Docker" "installed — please launch Docker Desktop to start the daemon"
  else
    print_status fail "Docker" "not found. Install via: brew install --cask docker"
  fi
fi

if command -v docker &>/dev/null; then
  if docker compose version &>/dev/null; then
    COMPOSE_VER="$(docker compose version)"
    print_status ok "Docker Compose" "$COMPOSE_VER"
  elif command -v docker-compose &>/dev/null; then
    COMPOSE_VER="$(docker-compose --version)"
    print_status ok "Docker Compose (standalone)" "$COMPOSE_VER"
  else
    print_status fail "Docker Compose" "not found. Included with Docker Desktop — try restarting Docker."
  fi

  # Check if Docker daemon is running
  if docker info &>/dev/null 2>&1; then
    print_status ok "Docker Daemon" "running"
  else
    print_status warn "Docker Daemon" "not running — please start Docker Desktop"
  fi
fi
echo ""

# ─── 3. Node.js & npm ───────────────────────────────
echo "── Node.js & npm ──"
if command -v node &>/dev/null; then
  NODE_VER="$(node --version)"
  NODE_MAJOR="${NODE_VER#v}"
  NODE_MAJOR="${NODE_MAJOR%%.*}"
  if [ "$NODE_MAJOR" -ge 18 ]; then
    print_status ok "Node.js" "$NODE_VER (>= 18 ✓)"
  else
    print_status fail "Node.js" "$NODE_VER (requires >= 18)"
  fi
else
  if [ "$INSTALL_MODE" = "install" ] && command -v brew &>/dev/null; then
    echo "  Installing Node.js via Homebrew..."
    brew install node
    NODE_VER="$(node --version)"
    print_status ok "Node.js" "$NODE_VER (installed)"
  else
    print_status fail "Node.js" "not found. Install via: brew install node"
  fi
fi

if command -v npm &>/dev/null; then
  NPM_VER="$(npm --version)"
  print_status ok "npm" "v$NPM_VER"
else
  print_status fail "npm" "not found (should come with Node.js)"
fi
echo ""

# ─── 4. Python ───────────────────────────────────────
echo "── Python ──"
PYTHON_CMD=""
for cmd in python3 python; do
  if command -v "$cmd" &>/dev/null; then
    PYTHON_CMD="$cmd"
    break
  fi
done

if [ -n "$PYTHON_CMD" ]; then
  PY_VER="$($PYTHON_CMD --version 2>&1)"
  PY_VER_NUM="${PY_VER#Python }"
  PY_MAJOR="${PY_VER_NUM%%.*}"
  PY_MINOR="${PY_VER_NUM#*.}"
  PY_MINOR="${PY_MINOR%%.*}"
  if [ "$PY_MAJOR" -ge 3 ] && [ "$PY_MINOR" -ge 11 ]; then
    print_status ok "Python" "$PY_VER (>= 3.11 ✓)"
  else
    print_status fail "Python" "$PY_VER (requires >= 3.11)"
  fi
else
  if [ "$INSTALL_MODE" = "install" ] && command -v brew &>/dev/null; then
    echo "  Installing Python via Homebrew..."
    brew install python
    PY_VER="$(python3 --version 2>&1)"
    print_status ok "Python" "$PY_VER (installed)"
  else
    print_status fail "Python" "not found. Install via: brew install python"
  fi
fi
echo ""

# ─── 5. Git ──────────────────────────────────────────
echo "── Git ──"
if command -v git &>/dev/null; then
  GIT_VER="$(git --version)"
  print_status ok "Git" "$GIT_VER"
else
  if [ "$INSTALL_MODE" = "install" ] && command -v brew &>/dev/null; then
    echo "  Installing Git via Homebrew..."
    brew install git
    GIT_VER="$(git --version)"
    print_status ok "Git" "$GIT_VER (installed)"
  else
    print_status fail "Git" "not found. Install via: brew install git"
  fi
fi

# Check if we're in a git repo
if git rev-parse --is-inside-work-tree &>/dev/null 2>&1; then
  print_status ok "Git Repo" "initialized"
else
  if [ "$INSTALL_MODE" = "install" ]; then
    git init
    print_status ok "Git Repo" "initialized (just created)"
  else
    print_status warn "Git Repo" "not initialized — run 'git init'"
  fi
fi
echo ""

# ─── Summary ─────────────────────────────────────────
echo "═══════════════════════════════════════════════════"
echo -e "  Results: ${GREEN}$passed passed${NC}, ${RED}$failed failed${NC}, ${YELLOW}$warnings warnings${NC}"
echo "═══════════════════════════════════════════════════"
echo ""

if [ "$failed" -gt 0 ]; then
  echo "  Run with 'install' argument to auto-install missing tools:"
  echo "    ./scripts/check-prerequisites.sh install"
  echo ""
  exit 1
fi

exit 0
