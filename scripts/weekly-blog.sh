#!/usr/bin/env bash
# Blog run: one new post from each writer, opened as one pull request for the
# owner. It never merges. See docs/weekly-blog.md.
# Cron calls this daily; it only runs when the random 14 to 28 day wait is up.
#   scripts/weekly-blog.sh            full run, if one is due
#   scripts/weekly-blog.sh --now      full run now, due or not
#   scripts/weekly-blog.sh --dry-run  run now, stop before pushing anything
set -euo pipefail

DRY_RUN=false
NOW=false
case "${1:-}" in
  "") ;;
  --now) NOW=true ;;
  --dry-run) DRY_RUN=true ;;
  *) echo "Unknown option: $1" >&2; exit 2 ;;
esac

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASE="${WEEKLY_BLOG_BASE:-origin/main}"   # overridden only to rehearse an unmerged version
STATE="$REPO/.agent-state/weekly-blog"
# Outside the repo: nested inside it, the build picks up the parent checkout's tsconfig.
TREE="${XDG_CACHE_HOME:-$HOME/.cache}/concretecomeback-weekly-blog/tree"
WORK=".agent-state/weekly-blog"           # inside the worktree, gitignored
PROMPTS="scripts/prompts/weekly-blog"
BRANCH="blog/weekly-$(date -u +%F)"
WRITERS=("Sam Torres" "Jo Fairweather" "Marcus Webb")
MAX_REVISIONS=2
MIN_DAYS=14                               # the wait between runs is random within this range
MAX_DAYS=28
REVIEW_MODEL="gemini-4-neon-high"         # a different maker's model from the one that writes
ISSUE_TITLE="Weekly blog run failed"
mkdir -p "$STATE" "$(dirname "$TREE")"
cd "$REPO"

log() { echo "[$(date -u +%FT%TZ)] $*"; }

exec 9>"$STATE/lock"
flock -n 9 || { log "Another run is in progress."; exit 0; }

# --- Is a run due? The next date is drawn before the work starts, so a failure or an
# unreviewed pull request waits for the next slot instead of retrying every day.
NEXT_RUN="$STATE/next-run"                # seconds since 1970
draw_next_run() {
  local next=$(($(date +%s) + $(shuf -n1 -i "$((MIN_DAYS * 86400))-$((MAX_DAYS * 86400))")))
  echo "$next" >"$NEXT_RUN"
  log "Next run due $(date -u -d "@$next" +%FT%TZ)."
}
if ! $DRY_RUN; then
  if ! $NOW; then
    due=$(cat "$NEXT_RUN" 2>/dev/null || true)
    [[ "$due" =~ ^[0-9]+$ ]] || { draw_next_run; exit 0; }
    [ "$(date +%s)" -ge "$due" ] || exit 0
  fi
  draw_next_run
fi

cleanup() {
  local code=$?
  # gh cannot run from a directory that no longer exists.
  cd "$REPO"
  git worktree remove --force "$TREE" 2>/dev/null || true
  if [ "$code" -ne 0 ]; then
    log "Failed with exit code $code."
    # A job that stops silently looks like a blog nobody updates, so say so.
    if ! $DRY_RUN && [ "$(gh issue list --state open --search "in:title \"$ISSUE_TITLE\"" --json number --jq length || echo 0)" = 0 ]; then
      gh issue create --title "$ISSUE_TITLE" \
        --body "The run on $(date -u +%F) stopped before opening a pull request. Details are in \`logs/weekly-blog.log\` on the computer that runs it. Close this once it is fixed." || true
    fi
  fi
}
trap cleanup EXIT

# --- The AI steps. dontAsk refuses every tool not listed, and only this checkout's
# project settings load, so broader permissions saved on this computer do not apply.

DISCOVER=".claude/skills/blog-research/scripts/discover_topics.py"
READ_TOOLS=("Read(./**)" "Glob" "Grep" "WebSearch" "WebFetch" "Agent(web-fetch)"
  "Edit($WORK/**)" "Bash(python3 $DISCOVER *)")
WRITE_TOOLS=("${READ_TOOLS[@]}" "Edit(src/content/blog/**)" "Skill(humanizer)"
  "Bash(node scripts/check-humanizer.mjs *)")
OPENSEO_TOOLS=()
for tool in list_projects get_project_context get_search_opportunities \
  get_search_console_performance get_suggested_keywords research_keywords \
  get_keyword_metrics get_serp_results; do
  OPENSEO_TOOLS+=("mcp__claude_ai_OpenSEO__$tool")
done

ask_claude() { # minutes prompt [extra claude flags...]
  local minutes=$1 prompt=$2; shift 2
  timeout "${minutes}m" claude -p "$prompt" --permission-mode dontAsk \
    --setting-sources project --no-session-persistence "$@" </dev/null 9>&-
}

write_claude() { ask_claude "$1" "$2" --strict-mcp-config --allowedTools "${WRITE_TOOLS[@]}"; }

humanize() { # post writer
  write_claude 20 "/humanizer $1

Use file mode. The writing sample is $2: their section of docs/AUTHOR-VOICES.md and their
exemplar posts listed there. Keep their voice, and every fact, source and link. House rule:
no em or en dashes, even where an older sample has them. Finish only when
\`node scripts/check-humanizer.mjs $1\` reports nothing."
}

ask_agy() { # post brief; writes $WORK/review.json only if agy returned a usable verdict
  rm -f "${WORK:?}/review.json" "${WORK:?}/review-raw.json"
  timeout 20m agy -p "$(cat "$PROMPTS/review.md")

## Brief
Post: $1
$2" --model "$REVIEW_MODEL" --mode plan --sandbox --output-format json \
    --json-schema "$PROMPTS/review-schema.json" </dev/null 9>&- >"$WORK/review-raw.json" || return 1
  if [ -n "$(git status --porcelain)" ]; then
    log "The reviewer changed files; discarding that."; git reset -q --hard; git clean -fdq src
    return 1
  fi
  # agy exits 0 with a null verdict when it could not finish, which is not a rejection.
  jq -e '.structured_output | select(type == "object" and (.problems | type) == "array")' \
    "$WORK/review-raw.json" >"$WORK/review-new.json" || return 1
  mv "$WORK/review-new.json" "$WORK/review.json"
}

review() { # post brief; succeeds only on PASS
  ask_agy "$1" "$2" || { log "agy gave no verdict, asking once more"; ask_agy "$1" "$2"; } || return 1
  # Do not take the verdict on trust if one of its own checks failed.
  jq -e '.verdict == "PASS" and .voice and .human and .facts and .intent' "$WORK/review.json" >/dev/null
}

check_files() { # post; only the new post and up to two linking posts may change
  local changes
  changes=$(git status --porcelain --untracked-files=all)
  if grep -vxF "?? $1" <<<"$changes" | grep -vE '^ M src/content/blog/[a-z0-9-]+\.md$'; then
    log "Changed something it should not have, listed above."; return 1
  fi
  [ -f "$1" ] && [ "$(grep -c . <<<"$changes")" -le 3 ]
}

commit_post() {
  git add src/content/blog
  git diff --cached --quiet && return 0
  git commit -q "$@"
}

make_post() { # topic-json; leaves one commit on success
  local topic=$1 writer slug post brief round=0
  writer=$(jq -r .writer <<<"$topic"); slug=$(jq -r .slug <<<"$topic")
  post="src/content/blog/$slug.md"; brief=$(jq . <<<"$topic")
  rm -f "${WORK:?}/notes.md" "${WORK:?}/review.json" "${WORK:?}/review-raw.json"

  log "$writer: writing $slug"
  write_claude 40 "$(cat "$PROMPTS/write.md")

## Brief
$brief" || return 1
  check_files "$post" || return 1
  grep -qE "^author: \"?$writer\"?\$" "$post" || { log "Wrong byline."; return 1; }

  log "$writer: humanizer"
  humanize "$post" "$writer" || return 1
  check_files "$post" || return 1
  commit_post -m "content(blog): $slug ($writer)" || return 1

  until review "$post" "$brief"; do
    [ -s "$WORK/review.json" ] || { log "$writer: agy gave no verdict"; return 1; }
    log "$writer: agy sent it back: $(jq -c '{voice,human,facts,intent,problems}' "$WORK/review.json")"
    [ "$round" -lt "$MAX_REVISIONS" ] || return 1
    round=$((round + 1))
    log "$writer: revision $round"
    write_claude 25 "$(cat "$PROMPTS/revise.md")

## Brief
Post: $post
Writer: $writer
Problems: $(jq .problems "$WORK/review.json")" || return 1
    humanize "$post" "$writer" || return 1
    if git status --porcelain | grep -vxF " M $post"; then log "Revision touched other files."; return 1; fi
    commit_post --amend --no-edit || return 1
  done

  node scripts/check-humanizer.mjs "$post" || return 1
  python3 "$DISCOVER" --verify-links "$post" --min-blog-links 3 || return 1
  node scripts/check-duplicate-posts.mjs --base "$BASE" || return 1
  log "$writer: passed agy after $round revision(s)"
}

# --- The run.

# One batch at a time: unreviewed drafts piled up when a daily job did not wait.
open=$(gh pr list --state open --json headRefName --jq '[.[] | select(.headRefName | startswith("blog/weekly-"))] | length')
if [ "$open" -gt 0 ]; then
  log "An earlier weekly pull request is still open. Skipping this run."
  exit 0
fi

git fetch -q origin main
git worktree remove --force "$TREE" 2>/dev/null || true
git worktree prune
git worktree add -q --detach "$TREE" "$BASE"
cd "$TREE"
mkdir -p "$WORK"
npm ci --silent --no-audit --no-fund

log "Choosing topics."
ask_claude 40 "$(cat "$PROMPTS/topics.md")" --allowedTools "${READ_TOOLS[@]}" "${OPENSEO_TOOLS[@]}"
[ -z "$(git status --porcelain)" ] || { log "Topic research changed files."; exit 1; }
jq -e '(.topics | length) > 0 and all(.topics[];
    (.slug | test("^[a-z0-9-]+$")) and (.intent | length) > 20 and (.evidence | length) > 20)' \
  "$WORK/topics.json" >/dev/null

body="$STATE/pr-body.md"
echo "One new post from each writer, for you to review." >"$body"
done_count=0
for writer in "${WRITERS[@]}"; do
  printf '\n## %s\n\n' "$writer" >>"$body"
  topic=$(jq -c --arg w "$writer" '[.topics[] | select(.writer == $w)][0] // empty' "$WORK/topics.json")
  if [ -z "$topic" ]; then
    reason=$(jq -r --arg w "$writer" '[.skipped[]? | select(.writer == $w).reason][0] // "no reason given"' "$WORK/topics.json")
    log "$writer: no topic ($reason)"
    echo "**No post this run.** No suitable topic: $reason" >>"$body"
    continue
  fi
  slug=$(jq -r .slug <<<"$topic")
  before=$(git rev-parse HEAD)
  if [ -e "src/content/blog/$slug.md" ]; then
    echo "**No post this run.** The chosen address, \`$slug\`, is already used." >>"$body"
  elif make_post "$topic"; then
    done_count=$((done_count + 1))
    {
      jq -r '"**\(.title)** (`/blog/\(.slug)/`)\n\n- **Reader:** \(.intent)\n- **Main search:** \(.query)\n- **Evidence:** \(.evidence)"' <<<"$topic"
      jq -r '"- **Validated by agy:** voice, humanizer, facts and reader intent all passed.\(if .notes == "" then "" else "\n\n<details><summary>Reviewer notes</summary>\n\n" + .notes + "\n\n</details>" end)"' "$WORK/review.json"
      if [ -s "$WORK/notes.md" ]; then printf '\n<details><summary>Sources and things to check</summary>\n\n'; cat "$WORK/notes.md"; printf '\n\n</details>\n'; fi
    } >>"$body"
  else
    log "$writer: dropped"
    {
      echo "**No post this run.** The draft (\`$slug\`) did not pass the checks, so it was left out."
      if [ -s "$WORK/review.json" ]; then jq -r '.problems[] | "- " + .' "$WORK/review.json"; fi
    } >>"$body"
    git reset -q --hard "$before"; git clean -fdq src
  fi
done
[ "$done_count" -gt 0 ] || { log "No post passed."; exit 1; }
# Name the branch now, so a failure below does not lose the finished posts.
git switch -q -C "$BRANCH"
log "Posts saved on local branch $BRANCH."

npx astro check
npm test
npm run build
# Every deploy regenerates this file. Committing it would conflict with each parks
# update that merges while this pull request waits for review.
git restore public/llms-full.txt

if $DRY_RUN; then
  log "Dry run: nothing pushed. $done_count of ${#WRITERS[@]} posts passed."
  cat "$body"; git diff --stat "$BASE" HEAD
  exit 0
fi

git push -q -u origin "$BRANCH"
printf '\n---\nDrafted by the weekly blog job. **Not merged: needs your review.**\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n' >>"$body"
url=$(gh pr create --base main --head "$BRANCH" --title "Blog: $done_count new posts ($(date -u +%F))" --body-file "$body")
# The safety gate only counts a review that was asked for explicitly.
gh pr comment "$url" --body "@codex review"
log "Opened $url"
