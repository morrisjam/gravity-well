#!/usr/bin/env bash
# Pod-side safety net for cloud_render.sh: at the job's deadline, the pod removes itself.
#
# cloud_render.sh ships this base64-encoded in the pod's GW_WATCHDOG variable, and the pod's start
# command runs it in the background before RunPod's own /start.sh, so it holds even if homebox
# never connects or dies mid-job. GW_DEADLINE is an absolute time (epoch seconds) fixed at deploy
# time, so a container restart can't push it back. The pod removes itself with its own
# pod-scoped key (RUNPOD_API_KEY, which RunPod puts in every pod; James's key never leaves homebox).
deadline=${GW_DEADLINE:?GW_DEADLINE (epoch seconds) is required}
pod=${RUNPOD_POD_ID:?RUNPOD_POD_ID is required}
echo "[watchdog] pod $pod armed $(date -u +%FT%TZ); deadline $(date -u -d "@$deadline" +%FT%TZ)"
while [ "$(date +%s)" -lt "$deadline" ]; do sleep 15; done
echo "[watchdog] deadline passed $(date -u +%FT%TZ); removing pod $pod"
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  echo "[watchdog] attempt $attempt"
  runpodctl remove pod "$pod" && sleep 30          # runpodctl 1.x
  runpodctl pod delete "$pod" && sleep 30          # runpodctl 2.x
  # Plain GraphQL with the pod-scoped key; the header goes in on stdin, never on a command line.
  printf 'Authorization: Bearer %s\n' "${RUNPOD_API_KEY:-}" |
    curl -sS --max-time 30 -H @- -H 'Content-Type: application/json' https://api.runpod.io/graphql \
      --data-binary "{\"query\":\"mutation { podTerminate(input: {podId: \\\"$pod\\\"}) }\"}"
  echo
  sleep 30
done
