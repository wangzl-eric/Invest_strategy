#!/bin/bash
# Root job (installed by the OWNER with sudo; see README): keep one-off wake events for 00:55, 07:25 and 12:55 on the
# next two days. pmset allows only one *repeating* wake, so the autopilot's 01:00 and 13:00 runs and the 07:30 brief
# each get a one-off `pmset schedule wake`, refreshed by this job twice a day. It never cancels any event.
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
existing=$(pmset -g sched)
now=$(date +%s)
for d in 0 1 2; do
  for t in 00:55:00 07:25:00 12:55:00; do
    day=$(date -v+${d}d +%m/%d/%y)
    when="$day $t"
    ts=$(date -j -f "%m/%d/%y %H:%M:%S" "$when" +%s) || continue
    [ "$ts" -gt $((now + 120)) ] || continue
    echo "$existing" | grep -q "$when" && continue
    pmset schedule wake "$when" pa-ops && echo "$(date '+%F %T') scheduled wake $when"
  done
done
exit 0
