#!/usr/bin/env bash
# Render a cinematic job on the desktop's RTX 3070 and pull its output back to homebox.
#
#   desk_render.sh <job> <local_out_dir> <script, repo-relative> [script args...]
#
# Ships art/source/blender and the game's SFX (plus anything in GW_DESK_SYNC, repo-relative
# paths separated by spaces) to C:/Users/jmorr/gw-render/repo, and new files in the shared
# out-of-git asset cache (../gw-cine-assets beside the repo: CC0 HDRIs, textures, base meshes)
# to C:/Users/jmorr/gw-render/gw-cine-assets, so scripts find it at REPO.parent / "gw-cine-assets"
# on both machines; runs the script there with
# Cycles on the GPU (desk_gpu_boot.py), passing --out C:/Users/jmorr/gw-render/jobs/<job>/out,
# then copies that folder into <local_out_dir>. Jobs from all agents queue on one lock, so
# only one uses the GPU at a time. Render frames remotely; encode on homebox. The desktop's
# ssh shell is PowerShell, so commands go through a generated .cmd file.
set -euo pipefail
job=$1 local_out=$2 script=$3
shift 3
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
root=C:/Users/jmorr/gw-render
ssh_opts=(-o BatchMode=yes -o ConnectTimeout=15 -o LogLevel=ERROR)
work=$(mktemp -d /tmp/gwrev/desk_job.XXXXXX)
trap 'rm -rf "$work"' EXIT
mkdir -p "$local_out"

exec 9>/tmp/gwrev/desk_gpu.lock
echo "[desk] $job: waiting for the GPU lock" >&2
flock 9
echo "[desk] $job: syncing" >&2
# shellcheck disable=SC2086
tar -C "$repo" -cf "$work/sync.tar" --exclude=__pycache__ --exclude='*.blend1' \
  art/source/blender apps/game-web/public/assets/audio/sfx ${GW_DESK_SYNC:-}
assets="$repo/../gw-cine-assets" stamp=/tmp/gwrev/desk_assets.stamp
if [ -d "$assets" ]; then
  if [ -f "$stamp" ]; then newer=(--newer-mtime="$(date -r "$stamp" '+%Y-%m-%d %H:%M:%S')"); else newer=(); fi
  touch "$work/.now"
  tar -C "$assets" -cf "$work/assets.tar" "${newer[@]}" .
fi
cat > "$work/run.cmd" <<CMD
@echo off
cd /d "C:\\Program Files\\Blender Foundation\\Blender 5.2"
blender.exe -b --factory-startup --python $root/repo/art/source/blender/cinematic/desk_gpu_boot.py -- $root/repo/$script --out $root/jobs/$job/out $*
CMD
ssh "${ssh_opts[@]}" desktop "New-Item -ItemType Directory -Force -Path '$root/repo','$root/jobs' | Out-Null; Remove-Item -Recurse -Force '$root/jobs/$job' -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force -Path '$root/jobs/$job/out' | Out-Null"
scp -q "${ssh_opts[@]}" "$work/sync.tar" "$work/run.cmd" "desktop:gw-render/jobs/$job/"
ssh "${ssh_opts[@]}" desktop "tar -xf '$root/jobs/$job/sync.tar' -C '$root/repo'; Remove-Item '$root/jobs/$job/sync.tar'"
if [ -f "$work/assets.tar" ]; then
  scp -q "${ssh_opts[@]}" "$work/assets.tar" "desktop:gw-render/jobs/$job/"
  ssh "${ssh_opts[@]}" desktop "New-Item -ItemType Directory -Force -Path '$root/gw-cine-assets' | Out-Null; tar -xf '$root/jobs/$job/assets.tar' -C '$root/gw-cine-assets'; Remove-Item '$root/jobs/$job/assets.tar'"
  touch -r "$work/.now" "$stamp"
fi
echo "[desk] $job: rendering" >&2
start=$(date +%s)
ssh "${ssh_opts[@]}" desktop "cmd /c '$root/jobs/$job/run.cmd'"
echo "[desk] $job: rendered in $(( $(date +%s) - start ))s; pulling back" >&2
ssh "${ssh_opts[@]}" desktop "tar -cf '$root/jobs/$job/out.tar' -C '$root/jobs/$job/out' ."
scp -q "${ssh_opts[@]}" "desktop:gw-render/jobs/$job/out.tar" "$work/out.tar"
tar -xf "$work/out.tar" -C "$local_out"
echo "[desk] $job: done -> $local_out" >&2
