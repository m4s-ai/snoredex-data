#!/bin/sh
# One sync round (#1799): pull each checkout fast-forward only and write what happened to a status file
# that the inbox reads (sync_status.py). It repairs nothing: a changed file may be somebody's work.
#
#     sh sync.sh STATUS_FILE SECONDS CHECKOUT...
#
# The file holds "seconds N", then one line per checkout, times in Unix seconds and "-" for none:
#     folder checked lastSuccess failingSince failures cause changedFiles
set -u
status=$1 seconds=$2
shift 2

cause_of_failure() {  # why the pull of $1 failed, with $2 changed files; Git's own message stays in the log
  folder=$(git -C "$1" rev-parse --absolute-git-dir) || { echo other; return; }
  if [ "$(git -C "$1" symbolic-ref --short -q HEAD)" != main ] \
    || ! git -C "$1" rev-parse -q --verify '@{upstream}' >/dev/null 2>&1; then
    echo branch
  elif [ -e "$folder/FETCH_HEAD" ] && [ ! -s "$folder/FETCH_HEAD" ]; then  # git empties it before it fetches
    echo fetch
  elif ! git -C "$1" merge-base --is-ancestor HEAD '@{upstream}'; then
    echo branch
  elif [ -e "$folder/index.lock" ]; then
    echo other
  elif [ "$2" != - ] && [ "$2" -gt 0 ]; then
    echo changed
  else
    echo other
  fi
}

round() {
  echo "seconds $seconds"
  for checkout in "$@"; do
    name=$(basename "$checkout")
    # what the last round knew, so that "since when" survives a restart; a damaged line counts as none
    before=$(grep -E "^$name [0-9]+ ([0-9]+|-) ([0-9]+|-) [0-9]+ [a-z-]+ ([0-9]+|-)\$" "$status" 2>/dev/null) || before="$name - - - 0 - -"
    read -r _ _ success since failures _ <<LINE
$before
LINE
    git -C "$checkout" pull --ff-only --quiet >&2
    pulled=$?
    now=$(date +%s)
    # no optional lock: looking must not write to the checkout
    if listed=$(git --no-optional-locks -C "$checkout" status --porcelain --untracked-files=all); then
      changed=$(printf '%s' "$listed" | grep -c '')
    else
      changed=-
    fi
    # a pull on another branch can succeed and still never bring main
    if [ "$pulled" = 0 ] && [ "$(git -C "$checkout" symbolic-ref --short -q HEAD)" = main ]; then
      success=$now since=- failures=0 cause=-
    else
      cause=$(cause_of_failure "$checkout" "$changed")
      failures=$((failures + 1))
      [ "$since" != - ] || since=$now
      echo "sync: pull failed for $checkout ($cause)" >&2
    fi
    echo "$name $now $success $since $failures $cause $changed"
  done
}

# collected first: a status folder that cannot be written must not stop the pulls. Then written beside the
# old file and renamed, so that the inbox never reads half a status.
lines=$(round "$@")
printf '%s\n' "$lines" > "$status.new" && mv "$status.new" "$status"
