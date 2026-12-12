#!/usr/bin/env bash
# unlink-skills: remove the skills that link.sh installed
#
# Removes the links that link.sh made for Claude Code, Codex and agy, then moves the
# installed skills to ~/.agents/.backups so nothing is lost. Your own skills and
# ~/.agents/AGENTS.md are left alone.
#
# With no names it removes every skill link.sh installed. With names, only those:
# for one that has to give way to another contributor's skill of the same name, as
# `deploy` or `@alice/deploy`, which are the same here. The shared rules and their
# links are left as they are then.
#
# Run it from the site, or from your own copy with `bash unlink.sh`:
#   curl -fsSL https://hub-william.site/tools/@synasapmob/link-skills/unlink.sh | bash
#   curl -fsSL https://hub-william.site/tools/@synasapmob/link-skills/unlink.sh | bash -s -- deploy
#
# AGENTS_HOME overrides the folder that link.sh installed into.

set -euo pipefail

AGENTS_HOME="${AGENTS_HOME:-$HOME/.agents}"
skills_home="$AGENTS_HOME/skills"
manifest="$AGENTS_HOME/.hub-william-skills"
rules="$AGENTS_HOME/AGENTS.md"

if [ ! -f "$manifest" ]; then
  echo "unlink-skills: nothing to remove ($manifest not found)"
  exit 0
fi

# Moving skills out of a symlinked folder would take them out of its target.
if [ -L "$skills_home" ]; then
  echo "unlink-skills: $skills_home is a symlink to $(readlink "$skills_home"); not touching it" >&2
  exit 1
fi

remove_link() {
  local path="$1" target="$2"

  if [ -L "$path" ] && [ "$(readlink "$path")" = "$target" ]; then
    rm "$path"
  fi
}

# The names that were asked for, with the owner left off, between spaces.
asked=" "
for argument in "$@"; do
  asked="$asked${argument##*/} "
done

kept="$(mktemp)"
trap 'rm -f "$kept"' EXIT

stamp="$(date +%Y%m%d-%H%M%S)"
removed=" "
while IFS=$'\t' read -r name source _; do
  [ -n "$name" ] || continue

  # What was not asked for stays, as it was.
  if [ $# -gt 0 ]; then
    case "$asked" in
      *" $name "*) ;;
      *)
        printf '%s\t%s\n' "$name" "$source" >>"$kept"
        continue
        ;;
    esac
  fi

  removed="$removed$name "
  remove_link "$HOME/.claude/skills/$name" "$skills_home/$name"
  remove_link "$HOME/.gemini/config/skills/$name" "$skills_home/$name"

  if [ -d "$skills_home/$name" ] && [ ! -L "$skills_home/$name" ]; then
    mkdir -p "$AGENTS_HOME/.backups/$stamp"
    mv "$skills_home/$name" "$AGENTS_HOME/.backups/$stamp/$name"
    echo "unlink-skills: moved $name to $AGENTS_HOME/.backups/$stamp/$name"
  fi
done <"$manifest"

for argument in "$@"; do
  case "$removed" in
    *" ${argument##*/} "*) ;;
    *) echo "unlink-skills: $argument was not installed by link.sh" ;;
  esac
done

if [ $# -gt 0 ]; then
  if [ -s "$kept" ]; then
    sort -u "$kept" >"$manifest"
  else
    rm "$manifest"
  fi

  echo "unlink-skills: done; the shared rules were left in place"
  exit 0
fi

remove_link "$HOME/.claude/CLAUDE.md" "$rules"
remove_link "$HOME/.codex/AGENTS.md" "$rules"
remove_link "$HOME/.gemini/AGENTS.md" "$rules"

rm "$manifest"
echo "unlink-skills: done; $rules was left in place"
