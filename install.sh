#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET="${1:-gemini}"
BACKED_UP=0
BACKUP_DIRS=()

usage() {
  cat <<'EOF'
Usage: ./install.sh [gemini|workbuddy|all]

Targets:
  gemini      Install links into ~/.gemini/config/ (default)
  workbuddy   Install all 6 skills into ~/.workbuddy/skills/
  all         Install into both ~/.gemini/config/ and ~/.workbuddy/skills/
EOF
}

backup_and_link() {
  local src="$1"
  local dst="$2"
  local backup_dir="$3"
  mkdir -p "$(dirname "$dst")"
  if [ -L "$dst" ]; then
    rm -f "$dst"
  elif [ -e "$dst" ]; then
    mkdir -p "$backup_dir"
    mv "$dst" "$backup_dir/"
    BACKED_UP=1
    BACKUP_DIRS+=("$backup_dir")
  fi
  ln -s "$src" "$dst"
  echo "[OK] $dst -> $src"
}

install_gemini() {
  local skills_dir="$HOME/.gemini/config/skills"
  local plugin_dir="$HOME/.gemini/config/plugins/polya-math-diagram"
  local backup_dir="$HOME/.gemini/config/.backup_math_skills_$(date +%Y%m%d_%H%M%S)"

  backup_and_link "$REPO_DIR/_math_shared" "$skills_dir/_math_shared" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-worksheet-pipeline" "$skills_dir/math-worksheet-pipeline" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-vector-figure" "$skills_dir/math-vector-figure" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-interactive-courseware" "$skills_dir/math-interactive-courseware" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-problem-explainer" "$skills_dir/math-problem-explainer" "$backup_dir"

  backup_and_link "$REPO_DIR/rules/AGENTS.md" "$plugin_dir/rules/AGENTS.md" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-exam-to-word" "$plugin_dir/skills/math-exam-to-word" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/polya-math-diagram" "$plugin_dir/skills/polya-math-diagram" "$backup_dir"
}

install_workbuddy() {
  local skills_dir="$HOME/.workbuddy/skills"
  local backup_dir="$HOME/.workbuddy/.backup_math_skills_$(date +%Y%m%d_%H%M%S)"

  backup_and_link "$REPO_DIR/skills/math-worksheet-pipeline" "$skills_dir/math-worksheet-pipeline" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-vector-figure" "$skills_dir/math-vector-figure" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-exam-to-word" "$skills_dir/math-exam-to-word" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/polya-math-diagram" "$skills_dir/polya-math-diagram" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-interactive-courseware" "$skills_dir/math-interactive-courseware" "$backup_dir"
  backup_and_link "$REPO_DIR/skills/math-problem-explainer" "$skills_dir/math-problem-explainer" "$backup_dir"
}

case "$TARGET" in
  gemini|--gemini)
    install_gemini
    ;;
  workbuddy|--workbuddy)
    install_workbuddy
    ;;
  all|--all)
    install_gemini
    install_workbuddy
    ;;
  -h|--help)
    usage
    exit 0
    ;;
  *)
    echo "Unknown target: $TARGET" >&2
    usage >&2
    exit 1
    ;;
esac

if [ "$BACKED_UP" -eq 1 ]; then
  echo "[INFO] Backed up previous non-symlink directories/files to: ${BACKUP_DIRS[*]}"
fi
echo "DONE: Math teaching skills ($TARGET) are now linked to $REPO_DIR"
