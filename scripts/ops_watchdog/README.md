# Ops watchdog: scheduled runs that fail, do not start, or lose the Mac to sleep

2026-11-16. Local only (the owner's Mac). Written after the weekend of 2026-11-13 to 11-16, when the Claude usage
limit stopped the research autopilot, the weekly review, the weekly sync and the article intake, and nobody was told;
and one autopilot run lost most of its 4-hour cap because the Mac went to sleep.

## What runs where

| Piece | Where it lives | When | Needs Claude? |
|---|---|---|---|
| `watchdog.py check` | launchd `com.zelin.ops-watchdog`, script in `~/Library/Application Support/pa-ops-watchdog/` | every hour at :40 (a check missed in sleep runs on wake) | no |
| alert email | `send_outbox.sh` → `send_outbox.py`, run by the Morning Brief app's `launch.sh` | when the watchdog has an email queued, and at the start of every morning-brief launch | no |
| morning retry | Claude scheduled task `ops-morning-retry` | 08:20 (the app starts it ~08:30) | yes, one short session |
| keep awake during the autopilot | launchd `com.zelin.ops-keepawake` (`caffeinate -ims` for 4.5 h) | 00:57 and 12:57 | no |
| wake from sleep before runs | root LaunchDaemon `com.pa-ops.wake-schedule` (one-off `pmset schedule wake`) | **owner installs it with sudo**, see below | no |

### How the watchdog knows a run failed

The Claude desktop app keeps every scheduled run on disk:

- `~/Library/Application Support/Claude/claude-code-sessions/<account>/<org>/scheduled-tasks.json`: each task's id,
  cron, `enabled`, `lastRunAt`, and `recordedSkips` (for example `per_task_limit` = skipped because the previous run was
  still going).
- `.../<org>/local_<session>.json`, one per run: `scheduledTaskId`, `createdAt`, `lastActivityAt`, and on failure `error`
  and `errorAt` (e.g. "You're out of usage credits", "You've hit your 5-hour limit").

For each enabled task the watchdog lists the due times of the last 36 hours from the cron expression and matches runs
to them. It reports:

- **failed**: the run for that slot ended with an error;
- **missed**: no run started within the grace time (90 min for the autopilot, 3 h for the weekly tasks; the article
  intake only after 3 missed slots in a row, since its next run reads 7 days of mail anyway);
- **late**: the autopilot started more than 60 min after its due time (the Mac was asleep or the app was closed);
- **stalled**: a run still active after its cap (5 h autopilot).

A run with no error that has been quiet for 30 minutes counts as ended, the same way the app's Runs pane counts it.

Email rules: one email per new problem set, at most one every 3 hours (12 hours when every new problem repeats an error
already emailed, e.g. the article intake failing every 2 hours during an outage). Each email lists the new problems, the
ones already reported, any retry it queued, how to run a task by hand, whether the Claude app is running, the plan
usage the app last recorded, the power source and the sleep/wake events of the last 36 hours. Subject prefix `[PA ops]`
(no Gmail filter catches it, so it lands in the inbox). Between 07:15 and 08:15 the watchdog does not open the app
(the morning brief owns it then); the brief's own launch sends any queued email first.

### Retry

For the autopilot and the two weekly tasks, a failed or missed slot also goes into `retry_queue.json`, unless the task
has already run again since. The `ops-morning-retry` task reads it at 08:20 and calls "Run now" once for each entry
whose task has not run since it was queued. Its entries expire 3 hours after 08:20; the watchdog removes an entry as
soon as the task has started a new run. An autopilot retry at ~08:30 ends by 12:30 at the 4-hour cap, before the 13:00 run.

There is no one-click link in the email: Gmail removes `claude://` links, and the app has no deep link that starts a
scheduled task. The email says where the button is: Claude app > Code > Scheduled > the task > Run now.

The retry needs Claude, so during a usage outage it fails too (the watchdog then reports that).

## Install, update, remove

```bash
bash scripts/ops_watchdog/install.sh        # copies scripts to ~/Library/Application Support/pa-ops-watchdog, loads both agents
python3 "$HOME/Library/Application Support/pa-ops-watchdog/watchdog.py" status
python3 "$HOME/Library/Application Support/pa-ops-watchdog/watchdog.py" check --dry-run
```

`install.sh` writes `config.json` with the main checkout's path; `send_outbox.sh` reads it. **When the repo moves out of
iCloud Desktop, run `install.sh` again from the new checkout** (and update the paths in the Morning Brief `launch.sh`).

The hook in `~/Library/Application Support/morning-brief/launch.sh` (backup: `launch.sh.before-ops-watchdog-2026-11-16.bak`)
is the block under "Ops watchdog (2026-11-16)". It runs `send_outbox.sh` on every launch, and stops a launch that the
watchdog made only to send mail (`launch_mode` file, < 10 min old).

Test: `watchdog.py simulate` writes a fake failed autopilot run into `simulated_runs.json` (never into the app's files);
the next `check` emails it with a `[PA ops] TEST:` subject. Delete `simulated_runs.json` afterwards.

Remove: `launchctl bootout gui/$(id -u)/com.zelin.ops-watchdog`, the same for `com.zelin.ops-keepawake`, delete the two
plists in `~/Library/LaunchAgents`, delete the `launch.sh` block, and delete the `ops-morning-retry` task in the app.

## Sleep and wake

What the logs show for 2026-11-15: at 01:03 the Mac entered **Low Power Sleep on battery at 1%** and stayed asleep until
20:49, when it was plugged in. That is a flat battery, not idle sleep: the Claude app already holds a no-idle-sleep
assertion, and both of the app's keep-awake settings are on ("Keep computer awake while Claude works" and "on battery").
Nothing in software keeps a Mac running on an empty battery or with the lid closed (without an external display).
**So the first fix is the owner's: leave the Mac on the charger, lid open, during the 01:00 and 13:00 runs.**

Done without a password:

- the app's keep-awake settings: already on, nothing changed;
- `com.zelin.ops-keepawake`: `caffeinate -ims -t 16200` at 00:57 and 12:57 (idle and, on AC power, system sleep).

Needs the owner's password (Claude never runs sudo). `pmset` allows only **one** repeating wake, and the current one is
the weekdays 07:25 wake for the morning brief, so `pmset repeat wakeorpoweron MTWRFSU 00:55:00` would remove it. Use
one-off wakes kept up to date by a small root job instead (00:55, 07:25 and 12:55 every day, two days ahead):

```bash
sudo mkdir -p "/Library/Application Support/pa-ops-wake"
```
```bash
sudo install -o root -g wheel -m 755 "$HOME/Library/Application Support/pa-ops-watchdog/wake/schedule_wakes.sh" "/Library/Application Support/pa-ops-wake/schedule_wakes.sh"
```
```bash
sudo install -o root -g wheel -m 644 "$HOME/Library/Application Support/pa-ops-watchdog/wake/com.pa-ops.wake-schedule.plist" /Library/LaunchDaemons/com.pa-ops.wake-schedule.plist
```
```bash
sudo launchctl bootstrap system /Library/LaunchDaemons/com.pa-ops.wake-schedule.plist
```
```bash
pmset -g sched
```

The last command should list `wake at <date> 00:55:00`, `07:25:00` and `12:55:00` for the next two days, next to the
existing weekday 07:25 repeat. The script is copied into a root-owned folder so the root job never runs a file your user
can edit. To remove it: `sudo launchctl bootout system/com.pa-ops.wake-schedule`, then delete the plist and the folder.

A wake does not keep a closed-lid MacBook (no external display) awake; the lid still has to stay open.
