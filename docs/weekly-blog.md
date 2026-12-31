# The blog job

Runs on the owner's computer once every 14 to 28 days, at a random interval. Cron calls the
script daily at 12:00 UTC and it exits unless a run is due; the next date is in
`.agent-state/weekly-blog/next-run`. (It was weekly until 2026-12-31, which is why the
script, branch and state names still say so.) It runs there because the Search
Console key, the OpenSEO connection and the `agy` login are there.

Each run writes **one new post from each writer**: Sam Torres, Jo Fairweather and Marcus
Webb. `scripts/weekly-blog.sh` works in a throwaway checkout of `main` and runs each step
separately, with its instructions in `scripts/prompts/weekly-blog/`:

1. **Topics.** Claude picks a real reader question for each writer, using OpenSEO, Search
   Console and what we already cover. Each topic records who is asking and the evidence.
2. **Write.** One separate run per writer, which reads that writer's exemplar posts first.
3. **`/humanizer`.** The script runs the skill on every draft and after every revision.
4. **Validate.** `agy`, using a Gemini model, checks voice, humanizer patterns, facts and
   reader intent. A failed post goes back for up to two revisions, then is left out.
5. **Check and open** one `blog/weekly-YYYY-MM-DD` pull request.

A writer whose topic or draft does not pass gets no post that run, and the pull request
says why. Lowering the bar to fill the slot is not an option.

- **It never merges.** Claude cannot commit, push or run `gh`; only the script can, and
  it has no merge step. `agy` runs read-only, and any file it changes is discarded.
- **It waits.** While an earlier weekly pull request is open, it skips that run and waits for
  the next random date.
- **It reports failure** by opening a "Weekly blog run failed" issue.
- **OpenSEO credits:** the first two runs used about 240 each. The topic step is told never to
  spend more than 500.
  Nothing enforces that, so check the balance now and then.
- **The safety check** runs before the Codex review finishes, so it fails at first.
  Re-run it once Codex has commented.

```bash
scripts/weekly-blog.sh --dry-run   # full run, nothing pushed
scripts/weekly-blog.sh --now       # full run without waiting for the next date
date -d @$(cat .agent-state/weekly-blog/next-run)   # when the next run is due
tail -50 logs/weekly-blog.log      # what happened last time
crontab -l | grep WEEKLY-BLOG      # the schedule; delete the line to switch it off
```
