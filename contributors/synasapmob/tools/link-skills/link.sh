#!/usr/bin/env bash
# link-skills: install skills into ~/.agents, from Hub William or from your computer
#
# Installs the skills of any contributor of Hub William, or a SKILL.md, a folder or a zip on your own computer, into ~/.agents/skills, and links the agents that do not read that folder.
#
# From Hub William. Everything is asked for with its @, the way the Skills page calls
# it: a skill is @owner/skill, and a contributor is @owner.
#   link.sh                                       every skill of Hub William, and the shared rules
#   link.sh @synasapmob/frontend-convention       one skill
#   link.sh @synasapmob/mock-data @alice/deploy   several, from any contributor
#   link.sh @alice                                every skill of one contributor
#   link.sh --list                                what Hub William has, and nothing is installed
# From your computer, which fetches nothing. PATH is a SKILL.md, a folder with
# skills in it (or a skill itself), or a zip of skills:
#   link.sh --path=~/skills/my-skill.md
#   link.sh --path=~/skills
#   link.sh --path=~/Downloads/skills.zip
# Run it from the site, or from a copy of this file:
#   curl -fsSL https://hub-william.site/tools/@synasapmob/link-skills/link.sh | bash -s -- @synasapmob/mock-data
#   bash link.sh --path=~/skills
#
# Every skill is told by its `name` in the front matter of its SKILL.md, which it is
# installed under, flat, as ~/.agents/skills/<name>: a skill without a name and a
# description is not a skill, and is refused. Two skills with one name cannot both be
# installed, so it stops, with nothing installed, when a command names two (@alice/deploy
# and @bob/deploy), or names one that is already installed from another contributor
# (remove that one first with unlink.sh <name>).
#
# It saves the shared rules as ~/.agents/AGENTS.md only when it installs every skill
# of Hub William, or a bundle that has them. Then it links the agents that do not read
# ~/.agents themselves (see the table below) to the installed copies. It never deletes
# your work: a skill that already exists is moved to ~/.agents/.backups first, and so
# is a rules file that is still an unedited copy of an earlier install, before the new
# one replaces it. A rules file you edited is left alone, with the new rules saved
# beside it.
#
# Undo it with unlink.sh, next to this file.
# HUB_WILLIAM_ORIGIN and AGENTS_HOME override the site and the target folder.

set -euo pipefail

ORIGIN="${HUB_WILLIAM_ORIGIN:-https://hub-william.site}"
AGENTS_HOME="${AGENTS_HOME:-$HOME/.agents}"
RULES_ADDRESS="skills/@synasapmob/rules/AGENTS.md"

die() {
  echo "link-skills: $*" >&2
  exit 1
}

note() {
  echo "link-skills: $*"
}

usage() {
  cat <<'EOF'
Usage: link.sh [SKILL...]          install from Hub William; no SKILL installs every skill
       link.sh --list              list the skills of Hub William
       link.sh --path=PATH         install from your computer

SKILL is @owner/skill (@synasapmob/mock-data), or @owner for all of one contributor's.
PATH is a SKILL.md, a folder of skills (or one skill), or a zip of skills.
EOF
}

# A word that is safe to be a folder name: no slash, and it does not begin with a
# dot or a dash.
valid_word() {
  case "$1" in
    "" | *[!A-Za-z0-9._-]* | [.-]*) return 1 ;;
  esac
}

path=""
list=0
requests=""
while [ $# -gt 0 ]; do
  case "$1" in
    --path)
      [ $# -ge 2 ] || die "--path needs a SKILL.md, a folder or a zip file"
      path="$2"
      shift 2
      ;;
    --path=*)
      path="${1#--path=}"
      shift
      ;;
    --list)
      list=1
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    -*)
      die "unknown option: $1 (see link.sh --help)"
      ;;
    *)
      requests="$requests$1"$'\n'
      shift
      ;;
  esac
done

[ -z "$path" ] || [ -z "$requests" ] || die "--path installs from your computer and takes no skill names"
[ "$list" -eq 0 ] || [ -z "$path$requests" ] || die "--list takes nothing else"

# --path=~/x reaches us with the tilde unexpanded.
case "$path" in
  "~") path="$HOME" ;;
  "~/"*) path="$HOME/${path#\~/}" ;;
esac

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

fetch() {
  command -v curl >/dev/null 2>&1 || die "curl is required"
  mkdir -p "$(dirname "$2")"
  curl -fsSL "$1" -o "$2" || die "could not download $1"
}

unpack() {
  command -v unzip >/dev/null 2>&1 || die "unzip is required"
  mkdir -p "$2"
  unzip -q "$1" -d "$2" || die "could not unpack $1"
}

# The value of a one-line key in the front matter of a file, without its quotes. A
# `>` or `|` block reads as its marker, which is still a value. Nothing when the key
# is not there.
front_value() {
  awk -v key="$2" '
    NR == 1 { if ($0 !~ /^---[ \t\r]*$/) exit; inside = 1; next }
    inside && $0 ~ /^---[ \t\r]*$/ { exit }
    inside && index($0, key ":") == 1 {
      value = substr($0, length(key) + 2)
      sub(/^[ \t]+/, "", value)
      sub(/[ \t\r]+$/, "", value)
      print value
      exit
    }
  ' "$1" | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'\$/\1/"
}

# The name of the skill whose SKILL.md is $1, called $2 in what it says. A skill is
# told by its name, so one without a name, or without a description, which an agent
# chooses it by, is refused.
skill_name() {
  local name description
  name="$(front_value "$1" name)"
  description="$(front_value "$1" description)"

  [ -n "$name" ] || die "$2 has no name in the front matter of its SKILL.md, so it cannot be told from another skill"
  valid_word "$name" || die "$2 is named \"$name\", and a name is letters, digits, dots, dashes and underscores"
  [ -n "$description" ] || die "$2 has no description in the front matter of its SKILL.md"

  printf '%s\n' "$name"
}

# What is to be installed, a line for each: name, where it comes from (a
# contributor, or "local"), and the folder it is in. For a skill of Hub William
# that folder is where its zip is unpacked, further down.
found="$work/found.tsv"
: >"$found"

# Add the skills in a folder: the folder itself if it is a skill, else the folders
# in it, and in those, that are.
add_skills_in() {
  local dir="$1" source="$2" candidate name

  if [ -f "$dir/SKILL.md" ]; then
    name="$(skill_name "$dir/SKILL.md" "$dir")"
    printf '%s\t%s\t%s\n' "$name" "$source" "$dir" >>"$found"
    return 0
  fi

  for candidate in "$dir"/*/ "$dir"/*/*/; do
    candidate="${candidate%/}"
    [ -f "$candidate/SKILL.md" ] || continue

    name="$(skill_name "$candidate/SKILL.md" "$candidate")"
    printf '%s\t%s\t%s\n' "$name" "$source" "$candidate" >>"$found"
  done
}

shipped_rules=""
hub=0

if [ "$list" -eq 1 ]; then
  fetch "$ORIGIN/catalog/skills.tsv" "$work/skills.tsv"
  awk -F'\t' '{ printf "%-36s %-10s %s\n", $1, $2, $3 }' "$work/skills.tsv"
  exit 0
elif [ -n "$path" ]; then
  if [ -f "$path" ]; then
    case "$path" in
      *.zip)
        unpack "$path" "$work/unpacked"
        source_dir="$work/unpacked"
        ;;
      *.md)
        mkdir -p "$work/file"
        cp "$path" "$work/file/SKILL.md"
        source_dir=""
        name="$(skill_name "$work/file/SKILL.md" "$path")"
        printf '%s\tlocal\t%s\n' "$name" "$work/file" >>"$found"
        ;;
      *) die "not a SKILL.md, a folder or a zip file: $path" ;;
    esac
  elif [ -d "$path" ]; then
    source_dir="$path"
  else
    die "not found: $path"
  fi

  if [ -n "${source_dir:-}" ]; then
    # A zip of the site has the skills of a contributor under contributors/<owner>/skills,
    # with the shared rules beside them.
    source_owner="local"
    for bundle in "$source_dir"/contributors/*/skills; do
      [ -d "$bundle" ] || continue
      source_owner="$(basename "$(dirname "$bundle")")"
      source_dir="$bundle"
      break
    done

    add_skills_in "$source_dir" "$source_owner"
    [ -f "$source_dir/rules/AGENTS.md" ] && shipped_rules="$source_dir/rules/AGENTS.md"
  fi
else
  hub=1
  fetch "$ORIGIN/catalog/skills.tsv" "$work/skills.tsv"

  selected="$work/selected.txt"
  : >"$selected"

  if [ -z "$requests" ]; then
    cut -f1 "$work/skills.tsv" >>"$selected"
  else
    while IFS= read -r request; do
      [ -n "$request" ] || continue

      # Everything has its @. The index (skills.tsv) names a skill the same way.
      case "$request" in
        @*/*)
          owner="${request#@}"
          owner="${owner%%/*}"
          skill="${request#*/}"
          valid_word "$owner" && valid_word "$skill" || die "\"$request\" is not a skill; ask for one as @owner/skill"
          matched="$(awk -F'\t' -v wanted="$request" '$1 == wanted { print $1 }' "$work/skills.tsv")"
          [ -n "$matched" ] || die "Hub William has no skill $request (see link.sh --list)"
          printf '%s\n' "$request" >>"$selected"
          ;;
        @*)
          owner="${request#@}"
          valid_word "$owner" || die "\"$request\" is not a contributor; ask for one as @owner"
          matched="$(awk -F'\t' -v prefix="@$owner/" 'index($1, prefix) == 1 { print $1 }' "$work/skills.tsv")"
          [ -n "$matched" ] || die "Hub William has no skills of @$owner (see link.sh --list)"
          printf '%s\n' "$matched" >>"$selected"
          ;;
        */*)
          if valid_word "${request%%/*}" && valid_word "${request#*/}"; then
            die "\"$request\" needs its @: ask for it as @$request"
          fi
          die "\"$request\" is not a skill; ask for one as @owner/skill"
          ;;
        *)
          die "\"$request\" is not asked for in full; ask for a skill as @owner/skill, or a contributor as @owner (see link.sh --list)"
          ;;
      esac
    done <<<"$requests"
  fi

  # Asked for twice, such as @alice and @alice/deploy, is installed once.
  awk '!seen[$0]++' "$selected" >"$selected.unique"

  while IFS= read -r full; do
    rest="${full#@}"
    printf '%s\t%s\t%s\n' "${rest#*/}" "${rest%%/*}" "$work/hub/${rest%%/*}/${rest#*/}" >>"$found"
  done <"$selected.unique"
fi

[ -s "$found" ] || die "no skills found in ${path:-Hub William}"

# Two skills with one name cannot both be installed, so a command that names two stops
# here, before anything is installed.
duplicate="$(cut -f1 "$found" | sort | uniq -d | head -n 1)"
if [ -n "$duplicate" ]; then
  who="$(awk -F'\t' -v wanted="$duplicate" '
    $1 == wanted { printf "%s%s", separator, ($2 == "local" ? $3 : "@" $2 "/" $1); separator = " and " }
  ' "$found")"
  die "cannot inject two skills named \"$duplicate\" at once ($who). Nothing was installed."
fi

# Nor can a name that is installed from one contributor be taken by another's. The
# same contributor's is an update, and what is from your computer replaces what is
# there, as it always has, with the old copy kept in .backups.
manifest="$AGENTS_HOME/.hub-william-skills"
if [ -f "$manifest" ]; then
  while IFS=$'\t' read -r name source _; do
    installed_from="$(awk -F'\t' -v wanted="$name" '$1 == wanted { print ($2 == "" ? "synasapmob" : $2); exit }' "$manifest")"

    [ -n "$installed_from" ] || continue
    [ "$installed_from" != "$source" ] || continue
    [ "$installed_from" != "local" ] && [ "$source" != "local" ] || continue

    die "cannot inject \"$name\" from @$source: a skill with that name is already installed from @$installed_from, and two skills cannot have one name. Remove it first with unlink.sh $name. Nothing was installed."
  done <"$found"
fi

# Everything is fetched before anything is installed, so a failed download leaves
# your skills as they were.
if [ "$hub" -eq 1 ]; then
  while IFS=$'\t' read -r name owner dir; do
    fetch "$ORIGIN/skills/@$owner/$name.zip" "$work/downloads/$owner-$name.zip"
    unpack "$work/downloads/$owner-$name.zip" "$work/hub/$owner"

    [ -f "$dir/SKILL.md" ] || die "@$owner/$name is not a skill: its zip has no $name/SKILL.md"
    [ "$(skill_name "$dir/SKILL.md" "@$owner/$name")" = "$name" ] || die "@$owner/$name is named differently inside; it was not installed"
  done <"$found"

  if [ -z "$requests" ]; then
    fetch "$ORIGIN/$RULES_ADDRESS" "$work/rules/AGENTS.md"
    shipped_rules="$work/rules/AGENTS.md"
  fi
fi

# Copying through a symlink would write into whatever it points at.
skills_home="$AGENTS_HOME/skills"
if [ -L "$skills_home" ]; then
  die "$skills_home is a symlink to $(readlink "$skills_home"); remove the link, or set AGENTS_HOME to another folder"
fi
mkdir -p "$skills_home"

stamp="$(date +%Y%m%d-%H%M%S)"
installed=""
: >"$work/installed.tsv"
while IFS=$'\t' read -r name source dir; do
  target="$skills_home/$name"

  # What is installed is the skill without its preview folder, which is for the
  # Hub William page and not for an agent (a zip from the site never has it; a
  # folder you copied from the repository does). The copy is also what is
  # compared with an install that is already there.
  rm -rf -- "$work/stage"
  mkdir -p "$work/stage"
  cp -R "$dir" "$work/stage/$name"
  rm -rf -- "$work/stage/$name/preview"

  printf '%s\t%s\n' "$name" "$source" >>"$work/installed.tsv"
  installed="$installed$name"$'\n'

  if [ -e "$target" ] || [ -L "$target" ]; then
    if [ ! -L "$target" ] && diff -r "$work/stage/$name" "$target" >/dev/null 2>&1; then
      continue
    fi

    # Outside skills/, or an agent would load the backup as a second copy.
    mkdir -p "$AGENTS_HOME/.backups/$stamp"
    mv "$target" "$AGENTS_HOME/.backups/$stamp/$name"
    note "moved your existing $name to $AGENTS_HOME/.backups/$stamp/$name"
  fi

  cp -R "$work/stage/$name" "$target"
done <"$found"

# unlink.sh reads this list to remove only what was installed here, and it is how a
# name that is taken is told from a contributor's own update: a line is the name and
# where it was installed from. A line with no source was installed by an earlier
# link.sh, which only had the skills of synasapmob.
{
  [ -f "$manifest" ] && awk -F'\t' 'NR == FNR { skip[$1] = 1; next } !($1 in skip)' "$work/installed.tsv" "$manifest"
  cat "$work/installed.tsv"
} | sort -u >"$manifest.tmp"
mv "$manifest.tmp" "$manifest"

# A single shared file is more likely to be yours than a skill, so it is replaced
# only while it is still an unedited copy of what this script installed. That is
# known from the hash of the last copy installed, kept in rules_record, or from
# LEGACY_RULES_SHA256, the one copy that shipped before the record existed. A file
# you edited, or a symlink, is kept.
LEGACY_RULES_SHA256="6b3e7fe58f2cddee9e3eb7d2776d695e2e42974f2a99243a27ba1b3041e1a661"
rules="$AGENTS_HOME/AGENTS.md"
rules_record="$AGENTS_HOME/.hub-william-rules"
rules_beside="$AGENTS_HOME/AGENTS.hub-william.md"

# The hash of a file, or nothing when this machine has no sha256 tool.
sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | cut -d' ' -f1
  fi
}

unedited_rules() {
  local current known
  current="$(sha256_of "$1")"
  [ -n "$current" ] || return 1
  known="$(cat "$rules_record" 2>/dev/null || true)"
  [ "$current" = "$LEGACY_RULES_SHA256" ] || [ "$current" = "$known" ]
}

if [ -f "$shipped_rules" ]; then
  if [ ! -e "$rules" ] && [ ! -L "$rules" ]; then
    cp "$shipped_rules" "$rules"
    sha256_of "$rules" >"$rules_record"
    note "saved the shared rules as $rules"
  elif cmp -s "$shipped_rules" "$rules"; then
    [ -L "$rules" ] || sha256_of "$rules" >"$rules_record"
  elif [ ! -L "$rules" ] && unedited_rules "$rules"; then
    mkdir -p "$AGENTS_HOME/.backups/$stamp"
    mv "$rules" "$AGENTS_HOME/.backups/$stamp/AGENTS.md"
    cp "$shipped_rules" "$rules"
    sha256_of "$rules" >"$rules_record"
    note "updated $rules; the previous copy is in $AGENTS_HOME/.backups/$stamp/AGENTS.md"
  else
    cp "$shipped_rules" "$rules_beside"
    note "kept your $rules; the Hub William rules are in $rules_beside"
  fi

  # The copy saved beside your file is redundant once AGENTS.md holds the same rules.
  if [ -f "$rules_beside" ] && cmp -s "$shipped_rules" "$rules" && cmp -s "$shipped_rules" "$rules_beside"; then
    rm -f -- "$rules_beside"
  fi
fi

# Create a link only where nothing exists yet, or where it already points here.
link_to() {
  local path="$1" target="$2"

  if [ -L "$path" ] && [ "$(readlink "$path")" = "$target" ]; then
    return 0
  fi

  if [ -e "$path" ] || [ -L "$path" ]; then
    note "left $path as it is"
    return 0
  fi

  mkdir -p "$(dirname "$path")"
  ln -s "$target" "$path"
}

# Which agents use their own config and which use the shared ~/.agents:
#
#   own config   Claude Code and agy; they never read ~/.agents, so they are linked
#   ~/.agents    DSH, and OpenCode for skills (its rules were not checked)
#   mixed        Codex: skills from ~/.agents, rules from ~/.codex/AGENTS.md
#
# Each agent was run against a home where only ~/.agents held the skills and the
# rules (October 2026; check again when an agent updates):
#
#   agent        skills from ~/.agents/skills   rules from ~/.agents/AGENTS.md
#   Claude Code  no                             no
#   Codex        yes                            no
#   DSH          yes                            yes
#   OpenCode     yes                            not checked
#   agy          no                             no
#
# So a link is made only where an agent does not read ~/.agents itself:
#   Claude Code  skills  ~/.claude/skills/<name>          rules  ~/.claude/CLAUDE.md
#   Codex        none                                     rules  ~/.codex/AGENTS.md
#   agy          skills  ~/.gemini/config/skills/<name>   rules  ~/.gemini/AGENTS.md
#
# agy keeps its global skills and rules under ~/.gemini; its only .agents/skills is
# the one inside a project, so ~/.agents/skills is invisible to it. Without these
# links it lists only its built-in skills and has no rules.

# Skills: "<agent folder>:<its skills folder>".
for entry in ".claude:skills" ".gemini:config/skills"; do
  agent="$HOME/${entry%%:*}"
  [ -d "$agent" ] || continue

  printf '%s' "$installed" | while IFS= read -r name; do
    link_to "$agent/${entry#*:}/$name" "$skills_home/$name"
  done
done

if [ -f "$rules" ]; then
  for file in "$HOME/.claude/CLAUDE.md" "$HOME/.codex/AGENTS.md" "$HOME/.gemini/AGENTS.md"; do
    [ -d "$(dirname "$file")" ] || continue
    link_to "$file" "$rules"
  done

  claude_rules="$HOME/.claude/CLAUDE.md"
  if [ -f "$claude_rules" ] && [ "$(readlink "$claude_rules" 2>/dev/null || true)" != "$rules" ]; then
    note "to load the shared rules in Claude Code, add this line to $claude_rules:  @$rules"
  fi
fi

count="$(printf '%s' "$installed" | wc -l | tr -d ' ')"
note "installed $count skills into $skills_home"
