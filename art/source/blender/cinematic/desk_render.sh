#!/usr/bin/env bash
# Render a cinematic job on the desktop's RTX 3070 and pull its output back to homebox.
#
#   desk_render.sh <job> <local_out_dir> <script, repo-relative> [script args...]
#
# Ships art/source/blender and the game's SFX (plus anything in GW_DESK_SYNC, repo-relative
# paths separated by spaces) to C:/Users/jmorr/gw-render/repo_<job>, and new files in the shared
# out-of-git asset cache (../gw-cine-assets beside the repo: CC0 HDRIs, textures, base meshes)
# to C:/Users/jmorr/gw-render/gw-cine-assets, so scripts find it at REPO.parent / "gw-cine-assets"
# on both machines; runs the script there with
# Cycles on the GPU (desk_gpu_boot.py), passing --out C:/Users/jmorr/gw-render/jobs/<job>/out,
# then copies that folder into <local_out_dir>. Render frames remotely; encode on homebox. The
# desktop's ssh shell is PowerShell, so commands go through a generated .cmd file.
#
# Two jobs run at once. Slot 1 takes everything, including Cycles finals and stills (any job
# whose arguments mention cycles or --samples), so only one of those holds the GPU at a time;
# slot 2 takes only EEVEE jobs, so previews don't wait behind a long final. Each job runs from
# its own copy of the scripts, so a second job's sync can't overwrite files the first has open.
set -euo pipefail
job=$1 local_out=$2 script=$3
shift 3
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
root=C:/Users/jmorr/gw-render
ssh_opts=(-o BatchMode=yes -o ConnectTimeout=15 -o LogLevel=ERROR)
work=$(mktemp -d /tmp/gwrev/desk_job.XXXXXX)
trap 'rm -rf "$work"' EXIT
mkdir -p "$local_out"

heavy=0
if printf '%s\n' "$@" | grep -qiE 'cycles|--samples'; then heavy=1; fi
exec 8>/tmp/gwrev/desk_gpu.lock 9>/tmp/gwrev/desk_gpu.2.lock
echo "[desk] $job: waiting for a GPU slot" >&2
if [ $heavy = 1 ]; then flock 8; slot=1
elif flock -n 9; then slot=2
elif flock -n 8; then slot=1
else flock 9; slot=2
fi
echo "[desk] $job: slot $slot; syncing" >&2
# shellcheck disable=SC2086
tar -C "$repo" -cf "$work/sync.tar" --exclude=__pycache__ --exclude='*.blend1' \
  art/source/blender apps/game-web/public/assets/audio/sfx ${GW_DESK_SYNC:-}
cat > "$work/run.cmd" <<CMD
@echo off
cd /d "C:\\Program Files\\Blender Foundation\\Blender 5.2"
blender.exe -b --factory-startup --python $root/repo_$job/art/source/blender/cinematic/desk_gpu_boot.py -- $root/repo_$job/$script --out $root/jobs/$job/out $*
CMD
ssh "${ssh_opts[@]}" desktop "New-Item -ItemType Directory -Force -Path '$root/jobs' | Out-Null; Remove-Item -Recurse -Force '$root/jobs/$job','$root/repo_$job' -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force -Path '$root/jobs/$job/out','$root/repo_$job' | Out-Null"
scp -q "${ssh_opts[@]}" "$work/sync.tar" "$work/run.cmd" "desktop:gw-render/jobs/$job/"
ssh "${ssh_opts[@]}" desktop "tar -xf '$root/jobs/$job/sync.tar' -C '$root/repo_$job'; Remove-Item '$root/jobs/$job/sync.tar'"
# The asset cache is shared by every job, so only one job ships new assets at a time.
assets="$repo/../gw-cine-assets" stamp=/tmp/gwrev/desk_assets.stamp
if [ -d "$assets" ]; then
  exec 7>/tmp/gwrev/desk_assets.lock
  flock 7
  if [ -f "$stamp" ]; then newer=(--newer-mtime="$(date -r "$stamp" '+%Y-%m-%d %H:%M:%S')"); else newer=(); fi
  touch "$work/.now"
  tar -C "$assets" -cf "$work/assets.tar" "${newer[@]}" .
  scp -q "${ssh_opts[@]}" "$work/assets.tar" "desktop:gw-render/jobs/$job/"
  ssh "${ssh_opts[@]}" desktop "New-Item -ItemType Directory -Force -Path '$root/gw-cine-assets' | Out-Null; tar -xf '$root/jobs/$job/assets.tar' -C '$root/gw-cine-assets'; Remove-Item '$root/jobs/$job/assets.tar'"
  touch -r "$work/.now" "$stamp"
  flock -u 7
fi
echo "[desk] $job: rendering" >&2
start=$(date +%s)
ssh "${ssh_opts[@]}" desktop "cmd /c '$root/jobs/$job/run.cmd'"
echo "[desk] $job: rendered in $(( $(date +%s) - start ))s; pulling back" >&2
ssh "${ssh_opts[@]}" desktop "tar -cf '$root/jobs/$job/out.tar' -C '$root/jobs/$job/out' .; Remove-Item -Recurse -Force '$root/repo_$job' -ErrorAction SilentlyContinue"
scp -q "${ssh_opts[@]}" "desktop:gw-render/jobs/$job/out.tar" "$work/out.tar"
tar -xf "$work/out.tar" -C "$local_out"
echo "[desk] $job: done -> $local_out" >&2
