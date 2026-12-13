#!/usr/bin/env bash
# Render a cinematic job on a RunPod cloud GPU (Secure Cloud only) and pull its output back to homebox.
#
#   cloud_render.sh <job> <local_out_dir> <script, repo-relative> [script args...] [::: [script args...]]...
#
# The cloud twin of desk_render.sh, with the same interface and job layout. Each job gets its own
# fresh pod, so jobs run side by side (split a long final into --frames ranges, one job each).
# Several runs separated by ":::" share one pod, one after another; run k writes to
# <local_out_dir>/run<k> (e.g. the same frames with and without an option, on the same hardware).
#   1. deploys a Secure Cloud pod (GW_CLOUD_GPU: GPU types tried in order) whose start command arms
#      cloud_pod_watchdog.sh: at the job's deadline the pod removes itself, even if homebox is gone.
#      With a network volume (cloud_runpod.sh volume-create), it first tries the volume's data
#      centre for GW_CLOUD_VOLUME_TRIES rounds, then falls back to any data centre, without it;
#   2. while the pod sets up (cloud_pod.sh setup: Blender 5.2.0, checked; the GPU kernel cache;
#      a GPU probe), syncs art/source/blender (no *.blend1 or __pycache__), the game's SFX,
#      anything in GW_CLOUD_SYNC (repo-relative paths separated by spaces) and the out-of-git
#      asset cache (../gw-cine-assets beside the repo), minus GW_CLOUD_EXCLUDE (exclude patterns):
#        - with the volume: rsync to the volume's mirror, so only changed files travel, then a
#          copy to the pod's local disk, both under a homebox lock (one job syncs at a time, and
#          no job copies a half-synced mirror);
#        - without: the whole pack, streamed over ssh;
#      either way to /root/gw/repo and /root/gw/gw-cine-assets, so scripts find the assets at
#      REPO.parent / "gw-cine-assets" as on homebox and the desktop;
#   3. runs the script there with Cycles on the GPU (desk_gpu_boot.py, as on the desktop), passing
#      --out /root/gw/jobs/<job>/out; its log streams to stdout and new output is pulled into
#      <local_out_dir> every GW_CLOUD_PULL_S seconds, then once more at the end;
#   4. saves the pod's GPU kernel cache to the volume if the job compiled new kernels;
#   5. terminates the pod on success, failure or interruption, and confirms it is gone.
# Render frames remotely; encode on homebox.
#
# Knobs (environment): GW_CLOUD_GPU (default "NVIDIA GeForce RTX 4090,NVIDIA L40S,NVIDIA RTX 6000
# Ada Generation"), GW_CLOUD_SPF (seconds a frame allowed for the deadline, default 60),
# GW_CLOUD_TTL_MIN (deadline in minutes; default 30 + frames x GW_CLOUD_SPF + 2 a run after the
# first, or 120 without --frames), GW_CLOUD_MAX_USD (refuse a job whose deadline could cost more,
# default 10), GW_CLOUD_MAX_PODS (refuse if the account already has this many pods, default 4),
# GW_CLOUD_VOLUME (off: never use the volume; <id>:<data centre>: this one; default: the one in
# ~/.config/runpod/gw_volume),
# GW_CLOUD_VOLUME_TRIES (rounds in the volume's data centre before falling back, default 4),
# GW_CLOUD_DC (pin a data centre; skips the volume unless it is the volume's), GW_CLOUD_BLENDER_ARGS
# (extra Blender options, e.g. --debug-cycles for Cycles' sync and render times), GW_CLOUD_WORK
# (homebox scratch, default ~/gwrev-render/cloud/work), GW_CLOUD_REPO (the checkout to sync,
# default the one this script is in).
# The RunPod key stays in ~/.config/runpod (see cloud_runpod.sh). `cloud_runpod.sh pods` lists pods.
set -euo pipefail
job=$1 local_out=$2 script=$3
shift 3
here=$(cd "$(dirname "$0")" && pwd)
repo=${GW_CLOUD_REPO:-$(git -C "$here" rev-parse --show-toplevel)}
# shellcheck source=cloud_runpod.sh
. "$here/cloud_runpod.sh"

gpus=${GW_CLOUD_GPU:-NVIDIA GeForce RTX 4090,NVIDIA L40S,NVIDIA RTX 6000 Ada Generation}
image=${GW_CLOUD_IMAGE:-runpod/base:2.1.1-ubuntu2404}
blender_url=https://download.blender.org/release/Blender5.2/blender-5.2.0-linux-x64.tar.xz
blender_sha=96f6c181a30f4950607839dc84d42a354b250d8a0231b098b59b7bc69c351c48   # download.blender.org's blender-5.2.0.sha256
blender_hash=fbe6228777e7                                                       # homebox's and the desktop's build
spf=${GW_CLOUD_SPF:-60} max_usd=${GW_CLOUD_MAX_USD:-10} max_pods=${GW_CLOUD_MAX_PODS:-4}
pull_every=${GW_CLOUD_PULL_S:-300} ssh_key=${GW_CLOUD_SSH_KEY:-$HOME/.ssh/id_ed25519}
G=/root/gw J=/root/gw/jobs/$job VM=/workspace VG=/workspace/gw
log() { echo "[cloud] $job: $*" >&2; }

work_root=${GW_CLOUD_WORK:-$HOME/gwrev-render/cloud/work}
mkdir -p "$work_root" "$local_out" /tmp/gwrev
work=$(mktemp -d "$work_root/$job.XXXXXX")

# The network volume ("<id> <data centre>"), unless it's off or the job is pinned elsewhere.
vol_id="" vol_dc=""
case ${GW_CLOUD_VOLUME:-} in
  off) ;;
  *:*) vol_id=${GW_CLOUD_VOLUME%%:*} vol_dc=${GW_CLOUD_VOLUME#*:} ;;
  *) if [ -f "$HOME/.config/runpod/gw_volume" ]; then read -r vol_id vol_dc <"$HOME/.config/runpod/gw_volume"; fi ;;
esac
if [ -n "$vol_id" ]; then
  if [ -n "${GW_CLOUD_DC:-}" ] && [ "$GW_CLOUD_DC" != "$vol_dc" ]; then vol_id="" vol_dc=""; fi
fi

# The pod's deadline: generous for the frames asked for, set at deploy, enforced on the pod.
frames=0 runs=1 prev=
for a in "$@"; do
  if [ "$prev" = --frames ]; then lo=${a%-*} hi=${a#*-}; frames=$((frames + hi - lo + 1)); fi
  if [ "$a" = ::: ]; then runs=$((runs + 1)); fi
  prev=$a
done
if [ -n "${GW_CLOUD_TTL_MIN:-}" ]; then ttl=$GW_CLOUD_TTL_MIN
elif [ "$frames" -gt 0 ]; then ttl=$((30 + (frames * spf + 59) / 60 + 2 * (runs - 1)))
else ttl=120; fi

pod="" ip="" port="" name="gw-$job-$(date +%s)" started=0 interrupted=0 use_vol=0
t_deploy=0 t_ssh=0 t_setup=0 t_sync=0 t_render=0 t_pull=0 rate=0
cleanup() {
  local rc=$? id t_end
  set +e
  for id in $(jobs -p); do kill "$id" 2>/dev/null; done   # only this shell's own live background jobs
  if [ -n "$pod" ] && [ "$rc" != 0 ] && [ "$interrupted" = 0 ] && [ "$started" = 1 ]; then
    log "failed (exit $rc); pulling what there is before terminating"
    timeout 180 rsync -a -e "ssh ${ssh_opts[*]} -p $port" "root@$ip:$J/out/" "$local_out/"
    timeout 30 ssh -n "${ssh_opts[@]}" -p "$port" "root@$ip" "tail -n 40 $J/blender.log; cat /gw_watchdog.log" >&2
  fi
  if [ -n "$pod" ]; then
    rp_terminate "$pod" || rc=1
    t_end=$(date +%s)
    log "pod alive $((t_end - t_deploy))s (to ssh ${t_ssh}s, setup ${t_setup}s, sync ${t_sync}s, render ${t_render}s, pull ${t_pull}s); about \$$(echo "($t_end - $t_deploy) * $rate / 3600" | bc -l | xargs printf %.3f) at \$$rate/h"
  fi
  # A deploy whose reply was lost may still have made a pod: sweep anything under this job's name.
  for id in $(rp_pods 2>/dev/null | awk -F'\t' -v n="$name" '$2 == n {print $1}'); do rp_terminate "$id"; done
  rm -rf "$work"
  exit "$rc"
}
trap cleanup EXIT
trap 'interrupted=1; log "interrupted"; exit 130' INT TERM HUP

[ -s "$here/cloud_pod_watchdog.sh" ] && [ -s "$here/cloud_pod.sh" ] || { log "missing cloud_pod_watchdog.sh or cloud_pod.sh beside this script"; exit 1; }
npods=$(rp_pods | grep -c . || true)
if [ "$npods" -ge "$max_pods" ]; then log "refusing: the account already has $npods pods (GW_CLOUD_MAX_PODS=$max_pods)"; exit 1; fi

# The pod's start command arms the watchdog before RunPod's own /start.sh (which sets up sshd).
# shellcheck disable=SC2016
start_cmd='bash -c '\''echo "$GW_WATCHDOG" | base64 -d >/gw_watchdog.sh; setsid nohup bash /gw_watchdog.sh >/gw_watchdog.log 2>&1 </dev/null & exec /start.sh'\'
make_spec() {  # make_spec <volume id|""> <data centre|"">: sets deadline (from now) and spec
  local env_json
  deadline=$(($(date +%s) + ttl * 60))
  env_json=$(jq -cn --arg pk "$(cat "$ssh_key.pub")" --arg wd "$(base64 -w0 "$here/cloud_pod_watchdog.sh")" --arg dl "$deadline" \
    '[{key: "PUBLIC_KEY", value: $pk}, {key: "GW_WATCHDOG", value: $wd}, {key: "GW_DEADLINE", value: $dl},
      {key: "NVIDIA_DRIVER_CAPABILITIES", value: "all"}]')   # "all" mounts libnvoptix, so OptiX (not just CUDA) works
  spec=$(jq -cn --arg img "$image" --arg cmd "$start_cmd" --argjson env "$env_json" --arg dc "$2" --arg vol "$1" --arg vm "$VM" \
    '{imageName: $img, dockerArgs: $cmd, env: $env, containerDiskInGb: 20, volumeInGb: 0, ports: "22/tcp",
      minVcpuCount: 4, minMemoryInGb: 16} + (if $dc == "" then {} else {dataCenterId: $dc} end)
      + (if $vol == "" then {} else {networkVolumeId: $vol, volumeMountPath: $vm} end)')
}
prices=$(rp_query 'query { gpuTypes { id securePrice } }' | jq -c '[.data.gpuTypes[] | {(.id): .securePrice}] | add')

IFS=, read -ra candidates <<<"$gpus"
deploy_round() {  # deploy_round <volume id|""> <data centre|"">: one pass down the GPU list
  local gpu price resp
  for gpu in "${candidates[@]}"; do
    price=$(jq -r --arg g "$gpu" '.[$g] // empty' <<<"$prices")
    [ -n "$price" ] || { log "unknown GPU type '$gpu'"; continue; }
    if [ "$(echo "$price * $ttl / 60 > $max_usd" | bc -l)" = 1 ]; then
      log "skipping $gpu: \$$price/h for up to ${ttl} min could pass GW_CLOUD_MAX_USD=$max_usd"; continue
    fi
    make_spec "$1" "$2"
    if resp=$(rp_deploy "$name" "$gpu" "$spec" 2>"$work/deploy.err") && [ "$(jq -r '.id // empty' <<<"$resp")" != "" ]; then
      pod=$(jq -r .id <<<"$resp") rate=$(jq -r .costPerHr <<<"$resp") t_deploy=$(date +%s)
      log "pod $pod: $(jq -r '"\(.machine.gpuDisplayName) in \(.machine.dataCenterId // .machine.location // "?")"' <<<"$resp"), \$$rate/h, deadline ${ttl} min${1:+, with the volume}"
      return 0
    fi
    pod=$(rp_pods 2>/dev/null | awk -F'\t' -v n="$name" '$2 == n {print $1; exit}')   # lost reply?
    if [ -n "$pod" ]; then t_deploy=$(date +%s) rate=$price; log "pod $pod (found by name)"; return 0; fi
    log "no $gpu${2:+ in $2} ($(tail -1 "$work/deploy.err" | cut -c1-100))"
  done
  return 1
}
if [ -n "$vol_id" ]; then
  for try in $(seq 1 "${GW_CLOUD_VOLUME_TRIES:-4}"); do
    if deploy_round "$vol_id" "$vol_dc"; then use_vol=1; break; fi
    sleep 30
  done
  [ "$use_vol" = 1 ] || log "no GPU in the volume's data centre ($vol_dc); falling back to the upload path"
fi
if [ -z "$pod" ]; then
  for try in $(seq 1 "${GW_CLOUD_DEPLOY_TRIES:-10}"); do
    deploy_round "" "${GW_CLOUD_DC:-}" && break
    sleep 30
  done
fi
[ -n "$pod" ] || { log "no Secure Cloud GPU available; nothing was started"; exit 1; }

ssh_opts=(-i "$ssh_key" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30
          -o ServerAliveCountMax=6 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$work/known_hosts" -o LogLevel=ERROR)
S() { ssh "${ssh_opts[@]}" -p "$port" "root@$ip" "$@"; }   # stdin goes to the pod
Sn() { ssh -n "${ssh_opts[@]}" -p "$port" "root@$ip" "$@"; }
log "waiting for ssh"
for i in $(seq 1 120); do
  ep=$(rp_ssh_endpoint "$(rp_pod "$pod" 2>/dev/null || echo null)")
  if [ -n "$ep" ]; then read -r ip port <<<"$ep"; Sn true 2>/dev/null && break; fi
  ip="" port=""
  sleep 5
done
[ -n "$ip" ] || { log "the pod never answered on ssh"; exit 1; }
t_ssh=$(($(date +%s) - t_deploy))
if ! Sn 'pgrep -f "[g]w_watchdog.sh" >/dev/null && cat /gw_watchdog.log'; then
  log "the start command didn't arm the watchdog; arming it over ssh"
  base64 -w0 "$here/cloud_pod_watchdog.sh" | S "base64 -d >/gw_watchdog.sh; while IFS= read -r -d '' kv; do case \$kv in RUNPOD_*) export \"\$kv\";; esac; done </proc/1/environ; GW_DEADLINE=$deadline setsid nohup bash /gw_watchdog.sh >/gw_watchdog.log 2>&1 </dev/null & sleep 1; cat /gw_watchdog.log"
fi
pod_env=GW_VOL=
if [ "$use_vol" = 1 ]; then pod_env=GW_VOL=$VG; fi

excl=(--exclude=__pycache__ --exclude='*.blend1')
for p in ${GW_CLOUD_EXCLUDE:-}; do excl+=(--exclude="$p"); done
# shellcheck disable=SC2206
paths=(art/source/blender apps/game-web/public/assets/audio/sfx ${GW_CLOUD_SYNC:-})
assets="$repo/../gw-cine-assets"
t_setup0=$(date +%s)
S "mkdir -p $G && cat >$G/cloud_pod.sh" <"$here/cloud_pod.sh"
Sn "$pod_env bash $G/cloud_pod.sh setup $(printf '%q ' "$blender_url" "$blender_sha" "$blender_hash" "$(basename "$script" .py)")" >"$work/setup.log" 2>&1 &
setup_pid=$!
if [ "$use_vol" = 1 ]; then
  # One job at a time rsyncs to the volume's mirror and copies it to its own disk: the first
  # sends what changed, the next ones find nothing to send.
  exec 6>/tmp/gwrev/cloud_volume.lock
  log "waiting for the volume lock"
  flock -w 1200 6 || { log "the volume lock was busy for 20 minutes"; exit 1; }
  t0=$(date +%s)
  Sn "mkdir -p $VG/mirror/repo $VG/mirror/gw-cine-assets"
  rs=(-a --no-owner --no-group -z --stats -e "ssh ${ssh_opts[*]} -p $port")
  (cd "$repo" && rsync "${rs[@]}" --delete -R "${excl[@]}" "${paths[@]}" "root@$ip:$VG/mirror/repo/") >"$work/rsync.log"
  if [ -d "$assets" ]; then rsync "${rs[@]}" "$assets/" "root@$ip:$VG/mirror/gw-cine-assets/" >>"$work/rsync.log"; fi
  Sn "$pod_env bash $G/cloud_pod.sh snapshot" >"$work/snapshot.log"
  flock -u 6
  t_sync=$(($(date +%s) - t0))
  sent=$(awk '/^Total bytes sent/ {gsub(",", "", $4); s += $4} END {printf "%.1f", s / 1e6}' "$work/rsync.log")
  files=$(awk '/^Number of regular files transferred/ {gsub(",", "", $NF); s += $NF} END {print s + 0}' "$work/rsync.log")
  total=$(awk '/^Total file size/ {gsub(",", "", $4); s += $4} END {printf "%.0f", s / 1e6}' "$work/rsync.log")
  log "synced in ${t_sync}s: sent ${sent} MB ($files changed files) of ${total} MB; $(cat "$work/snapshot.log")"
else
  log "packing"
  # shellcheck disable=SC2086
  tar -C "$repo" -cf - "${excl[@]}" "${paths[@]}" | zstd -q -T0 -1 -o "$work/sync.tar.zst"
  if [ -d "$assets" ]; then tar -C "$assets" -cf - . | zstd -q -T0 -1 -o "$work/assets.tar.zst"; fi
  mb=$(du -cm "$work"/*.tar.zst | tail -1 | cut -f1)
  log "syncing ${mb} MB"
  t0=$(date +%s)
  S "mkdir -p $G/repo && zstd -dq | tar -xf - -C $G/repo" <"$work/sync.tar.zst"
  if [ -f "$work/assets.tar.zst" ]; then S "mkdir -p $G/gw-cine-assets && zstd -dq | tar -xf - -C $G/gw-cine-assets" <"$work/assets.tar.zst"; fi
  t_sync=$(($(date +%s) - t0))
  log "synced in ${t_sync}s ($(echo "$mb / ($t_sync + 0.001)" | bc -l | xargs printf %.1f) MB/s)"
fi
log "waiting for setup"
wait "$setup_pid" || { cat "$work/setup.log" >&2; log "pod setup failed"; exit 1; }
t_setup=$(($(date +%s) - t_setup0))
sed 's/^/[pod] /' "$work/setup.log" >&2

log "rendering"
t0=$(date +%s)
Sn "$pod_env GW_BLENDER_ARGS=$(printf %q "${GW_CLOUD_BLENDER_ARGS:-}") bash $G/cloud_pod.sh run $(printf '%q ' "$job" "$script" "$@")" >&2
started=1
Sn "tail -n +1 -F $J/blender.log 2>/dev/null" &
tail_pid=$!
last_pull=$t0 fails=0
while :; do
  if code=$(Sn "cat $J/exit_code 2>/dev/null || true"); then fails=0; else fails=$((fails + 1)); code=""; fi
  [ -n "$code" ] && break
  if [ "$fails" -ge 20 ] && [ "$(rp_pod "$pod" 2>/dev/null)" = null ]; then log "the pod is gone"; exit 1; fi
  if [ "$(date +%s)" -ge $((deadline - 60)) ]; then log "deadline reached before the job finished"; exit 1; fi
  if [ $(($(date +%s) - last_pull)) -ge "$pull_every" ]; then
    rsync -a -e "ssh ${ssh_opts[*]} -p $port" "root@$ip:$J/out/" "$local_out/" || true
    last_pull=$(date +%s)
  fi
  sleep 15
done
t_render=$(($(date +%s) - t0))
sleep 3
kill "$tail_pid" 2>/dev/null || true
log "rendered in ${t_render}s (exit $code); pulling back"
t0=$(date +%s)
rsync -a -e "ssh ${ssh_opts[*]} -p $port" "root@$ip:$J/out/" "$local_out/"
t_pull=$(($(date +%s) - t0))
gpu_line=$(Sn "grep -m1 '^GW_GPU' $J/blender.log" || true)
case $gpu_line in
  *"[]"*|"") log "WARNING: no GPU in the job's log ($gpu_line): it may have rendered on the CPU" ;;
  *) log "$gpu_line" ;;
esac
[ "$code" = 0 ] || { log "the script failed (exit $code)"; exit "$code"; }
if [ "$use_vol" = 1 ]; then   # under the volume lock too: one writer at a time
  if flock -w 600 6; then log "$(Sn "$pod_env bash $G/cloud_pod.sh kcache-save" 2>&1 | tail -1)"; flock -u 6; fi
fi
log "done -> $local_out"
