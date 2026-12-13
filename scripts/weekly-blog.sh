#!/usr/bin/env bash
# Weekly blog run: Claude drafts in a throwaway worktree, this script checks the
# result and opens a pull request. It never merges. See docs/weekly-blog.md.
#   scripts/weekly-blog.sh            full run
#   scripts/weekly-blog.sh --dry-run  stop before pushing anything
set -euo pipefail

DRY_RUN=false
[ "${1:-}" = "--dry-run" ] && DRY_RUN=true

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE="$REPO/.agent-state/weekly-blog"
TREE="$STATE/tree"
BRANCH="blog/weekly-$(date -u +%F)"
BODY="$TREE/.agent-state/weekly-blog/pr-body.md"
ISSUE_TITLE="Weekly blog run failed"
mkdir -p "$STATE"
cd "$REPO"

log() { echo "[$(date -u +%FT%TZ)] $*"; }

exec 9>"$STATE/lock"
flock -n 9 || { log "Another run is in progress."; exit 0; }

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

# One batch at a time: unreviewed drafts piled up when a daily job did not wait.
open=$(gh pr list --state open --json headRefName --jq '[.[] | select(.headRefName | startswith("blog/weekly-"))] | length')
if [ "$open" -gt 0 ]; then
  log "An earlier weekly pull request is still open. Skipping this week."
  exit 0
fi

git fetch -q origin main
git worktree remove --force "$TREE" 2>/dev/null || true
git worktree prune
git worktree add -q --detach "$TREE" origin/main
cd "$TREE"
mkdir -p "$(dirname "$BODY")"
npm ci --silent --no-audit --no-fund

log "Drafting."
# dontAsk refuses every tool not listed here. Only this checkout's project settings
# are loaded, so broader permissions saved on this computer do not apply.
timeout 90m claude -p "$(cat scripts/prompts/weekly-blog-prompt.md)" \
  --permission-mode dontAsk --setting-sources project --strict-mcp-config \
  --no-session-persistence \
  --allowedTools \
    "Read(./**)" "Glob" "Grep" "WebSearch" "WebFetch" \
    "Edit(src/content/blog/**)" \
    "Edit(.agent-state/weekly-blog/**)" \
    "Bash(python3 .claude/skills/blog-research/scripts/discover_topics.py *)" \
    "Bash(node scripts/check-humanizer.mjs *)" \
    "Bash(node scripts/check-duplicate-posts.mjs *)" \
    "Bash(git log *)" "Bash(git diff *)" "Bash(git status *)" \
    "Bash(npm run build)" \
  </dev/null 9>&-

git restore public/llms-full.txt
changes=$(git status --porcelain --untracked-files=all)
if [ -z "$changes" ]; then
  log "No changes proposed this week."
  [ -f "$BODY" ] && cat "$BODY"
  exit 0
fi

log "Checking the draft."
if grep -vE '^( M|\?\?) src/content/blog/[a-z0-9-]+\.md$' <<<"$changes"; then
  log "The draft touched something other than blog posts, listed above."; exit 1
fi
[ "$(grep -c . <<<"$changes")" -le 6 ] || { log "More than six files changed."; exit 1; }
[ "$(grep -c '^??' <<<"$changes" || true)" -le 1 ] || { log "More than one new post."; exit 1; }
[ -s "$BODY" ] || { log "The pull request text is missing."; exit 1; }

mapfile -t posts < <(cut -c4- <<<"$changes")
node scripts/check-humanizer.mjs "${posts[@]}"
python3 .claude/skills/blog-research/scripts/discover_topics.py --verify-links "${posts[@]}" --min-blog-links 3
npx astro check
npm test
npm run build

git switch -q -C "$BRANCH"
git add src/content/blog public/llms-full.txt
git commit -q -m "content(blog): weekly refresh $(date -u +%F)" \
  -m "Drafted by the weekly blog job for the owner to review." \
  -m "Co-Authored-By: Claude <noreply@anthropic.com>"
node scripts/check-duplicate-posts.mjs --base origin/main

if $DRY_RUN; then
  log "Dry run: nothing pushed. Draft follows."
  cat "$BODY"; git show --stat HEAD
  exit 0
fi

git push -q -u origin "$BRANCH"
printf '\n---\nDrafted by the weekly blog job. **Not merged: needs your review.**\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n' >>"$BODY"
url=$(gh pr create --base main --head "$BRANCH" --title "Blog: weekly refresh $(date -u +%F)" --body-file "$BODY")
# The safety gate only counts a review that was asked for explicitly.
gh pr comment "$url" --body "@codex review"
log "Opened $url"
