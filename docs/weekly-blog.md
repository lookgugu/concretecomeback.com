# The weekly blog job

Runs on the owner's computer every Monday at 14:00 UTC (9 AM in New York in winter,
10 AM in summer), two days before the weekly newsletter draft. It runs there because
the Search Console key is stored there.

`scripts/weekly-blog.sh` creates a throwaway checkout of `main` and has Claude draft one
or two refreshes and at most one new post, following `scripts/prompts/weekly-blog-prompt.md`.
The script then checks the result and opens a `blog/weekly-YYYY-MM-DD` pull request.

- **It never merges.** Claude cannot commit, push or run `gh`; only the script can, and
  it has no merge step.
- **It waits.** While an earlier weekly pull request is open, it skips the week.
- **It reports failure** by opening a "Weekly blog run failed" issue.
- **The safety check** runs before the Codex review finishes, so it fails at first.
  Re-run it once Codex has commented.

```bash
scripts/weekly-blog.sh --dry-run   # full draft and checks, nothing pushed
tail -50 logs/weekly-blog.log      # what happened last time
crontab -l | grep WEEKLY-BLOG      # the schedule; delete the line to switch it off
```
