#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILLS_DIR="$HOME/.gemini/config/skills"
PLUGIN_DIR="$HOME/.gemini/config/plugins/polya-math-diagram"
BACKUP_DIR="$HOME/.gemini/config/.backup_math_skills_$(date +%Y%m%d_%H%M%S)"
BACKED_UP=0

backup_and_link() {
  local src="$1"
  local dst="$2"
  mkdir -p "$(dirname "$dst")"
  if [ -L "$dst" ]; then
    rm -f "$dst"
  elif [ -e "$dst" ]; then
    mkdir -p "$BACKUP_DIR"
    mv "$dst" "$BACKUP_DIR/"
    BACKED_UP=1
  fi
  ln -s "$src" "$dst"
  echo "[OK] $dst -> $src"
}

backup_and_link "$REPO_DIR/_math_shared" "$SKILLS_DIR/_math_shared"
backup_and_link "$REPO_DIR/skills/math-worksheet-pipeline" "$SKILLS_DIR/math-worksheet-pipeline"
backup_and_link "$REPO_DIR/skills/math-interactive-courseware" "$SKILLS_DIR/math-interactive-courseware"
backup_and_link "$REPO_DIR/skills/math-problem-explainer" "$SKILLS_DIR/math-problem-explainer"

backup_and_link "$REPO_DIR/rules/AGENTS.md" "$PLUGIN_DIR/rules/AGENTS.md"
backup_and_link "$REPO_DIR/skills/math-exam-to-word" "$PLUGIN_DIR/skills/math-exam-to-word"
backup_and_link "$REPO_DIR/skills/polya-math-diagram" "$PLUGIN_DIR/skills/polya-math-diagram"

if [ "$BACKED_UP" -eq 1 ]; then
  echo "[INFO] Backed up previous non-symlink directories/files to: $BACKUP_DIR"
fi
echo "DONE: All math teaching skills are now linked to $REPO_DIR"
