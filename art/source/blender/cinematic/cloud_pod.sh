#!/usr/bin/env bash
# Pod-side half of cloud_render.sh, copied to /root/gw/cloud_pod.sh and run over ssh; the job's
# working copy lives in /root/gw (local disk). With a network volume (GW_VOL=/workspace/gw), the
# volume keeps what jobs share: Blender, a mirror of the synced files, and the GPU kernel cache.
#
#   setup <blender url> <tarball sha256> <build hash> [kernel cache tag]
#       Blender (from the volume's blender/<hash>.tar.zst when it has this build; else downloaded,
#       checked against the official sha256 and the build hash, and published there), the X and EGL libraries
#       it links, the kernel cache for this GPU, then a GPU probe: a 64x64 Cycles render on OptiX
#       (CUDA as a fallback), which fails the job if Cycles finds no GPU, so a job never falls
#       back to the CPU; and a 64x64 EEVEE render, since scene builds open a GPU (EGL) context too.
#   snapshot
#       Copies the volume's mirror (just rsynced from homebox) to the job's own /root/gw/repo and
#       /root/gw/gw-cine-assets. cloud_render.sh holds a homebox lock across its rsync and this
#       copy, so parallel jobs never read a half-synced mirror.
#   run <job> <script, repo-relative> [script args...] [::: [script args...]]...
#       Starts the job detached, as desk_render.sh does on the desktop: desk_gpu_boot.py runs the
#       script with Cycles on the GPU and --out /root/gw/jobs/<job>/out (with several runs
#       separated by ":::", run k gets --out .../out/run<k>, one after another, one log). The
#       log goes to jobs/<job>/blender.log and the exit code to jobs/<job>/exit_code, so a dropped
#       ssh connection doesn't stop the render. GW_BLENDER_ARGS adds Blender options.
#   kcache-save
#       Publishes this pod's kernel cache to the volume if the job compiled anything new.
#
# The kernel cache: Blender 5.2 ships no sm_89 cubins, so on an RTX 4090 / L40S / RTX 6000 Ada the
# driver JIT-compiles Cycles' CUDA kernels and OptiX compiles its modules before the first frame
# (75-150 s). Both caches (and the GL shader cache EEVEE uses) are pointed at /root/gw/kcache,
# and stored on the volume as kcache/sm<arch>-<driver>-<blender build>-<tag>.tar, so a different
# GPU architecture, driver or Blender never loads another's kernels. The tag is the script's name:
# OptiX builds different modules for different scenes (the Vigil's motion blur, for one), and its
# cache is one database file, so two scripts sharing a key would overwrite each other's kernels.
set -euo pipefail
G=/root/gw
V=${GW_VOL:-}
step=$1
shift
mkdir -p "$G/kcache/nv" "$G/kcache/optix" "$G/kcache/gl"
export CUDA_CACHE_PATH=$G/kcache/nv CUDA_CACHE_MAXSIZE=4294967296
export OPTIX_CACHE_PATH=$G/kcache/optix OPTIX_CACHE_MAXSIZE=4294967296
export __GL_SHADER_DISK_CACHE_PATH=$G/kcache/gl __GL_SHADER_DISK_CACHE_SIZE=1073741824 __GL_SHADER_DISK_CACHE_SKIP_CLEANUP=1
# OptiX and the driver also look in their default places; point those at the same cache.
for d in /var/tmp/OptixCache_root:optix /root/.nv/ComputeCache:nv /root/.cache/nvidia/GLCache:gl; do
  if [ ! -e "${d%:*}" ]; then mkdir -p "$(dirname "${d%:*}")"; ln -s "$G/kcache/${d#*:}" "${d%:*}"; fi
done
kkey() { nvidia-smi --query-gpu=compute_cap,driver_version --format=csv,noheader | head -1 |
  awk -F', ' -v b="$(cat "$G/blender_hash" 2>/dev/null)" -v t="$(cat "$G/kcache_tag" 2>/dev/null)" \
    '{gsub(/\./, "", $1); print "sm" $1 "-" $2 "-" b (t == "" ? "" : "-" t)}'; }
kstate() { find "$G/kcache" -type f -printf '%P %s\n' | sort | md5sum | cut -c1-32; }

case $step in
setup)
  url=$1 sha=$2 hash=$3
  echo "$hash" >"$G/blender_hash"
  printf '%s' "${4:-}" | tr -cd 'A-Za-z0-9_.-' >"$G/kcache_tag"
  t0=$(date +%s)
  env1() { tr '\0' '\n' </proc/1/environ | sed -n "s/^$1=//p"; }   # the container's env (ssh sessions don't get it)
  echo "$(nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader); $(env1 RUNPOD_CPU_COUNT) vCPU ($(sed -n 's/^model name\s*: //p' /proc/cpuinfo | head -1)); $(env1 RUNPOD_MEM_GB) GB RAM; $(env1 RUNPOD_DC_ID)${V:+; volume}"
  (apt-get update -qq && apt-get install -y -qq --no-install-recommends \
     libx11-6 libxrender1 libxfixes3 libxi6 libxkbcommon0 libxext6 libxxf86vm1 libsm6 libgl1 libegl1) >"$G/apt.log" 2>&1 &
  apt=$!
  how=download
  bz="$V/blender/$hash.tar.zst"   # one file: the volume keeps no symlinks or owners
  if [ -n "$V" ] && [ -f "$bz" ]; then
    rm -rf "$G/blender"
    mkdir -p "$G/blender"
    if zstd -dcq "$bz" | tar -xf - -C "$G/blender"; then how=volume; fi
    t1=$(date +%s)
  fi
  if [ "$how" = download ]; then
    curl -fsSL --retry 3 -o "$G/blender.tar.xz" "$url"
    t1=$(date +%s)
    echo "$sha  $G/blender.tar.xz" | sha256sum -c --quiet
    rm -rf "$G/blender"
    mkdir -p "$G/blender"
    tar -xJf "$G/blender.tar.xz" -C "$G/blender" --strip-components=1
    rm "$G/blender.tar.xz"
  fi
  t2=$(date +%s)
  wait "$apt" || { cat "$G/apt.log"; exit 1; }
  "$G/blender/blender" --version | grep -q "hash: $hash" || { "$G/blender/blender" --version; echo "wrong Blender build" >&2; exit 1; }
  if [ "$how" = download ] && [ -n "$V" ]; then   # publish this build for later pods (last one wins; same bytes)
    mkdir -p "$V/blender"
    find "$V/blender" -maxdepth 1 -name '.*.tmp' -mmin +60 -delete 2>/dev/null || true
    tmp="$V/blender/.$hash.$$.tmp"
    if tar -C "$G/blender" -cf - . | zstd -q -T0 -3 -o "$tmp"; then mv -f "$tmp" "$bz"; how="download (published to the volume in $(($(date +%s) - t2))s)"; else rm -f "$tmp"; fi
  fi
  t2b=$(date +%s)
  kc="none"
  if [ -n "$V" ] && [ -f "$V/kcache/$(kkey).tar" ]; then
    tar -xf "$V/kcache/$(kkey).tar" -C "$G/kcache" && kc="$(kkey) ($(du -sm "$G/kcache" | cut -f1) MB)"
  fi
  t3=$(date +%s)
  cat >"$G/gpu_probe.py" <<'PY'
import time
import bpy
prefs = bpy.context.preferences.addons["cycles"].preferences
found = {}
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
    except TypeError:
        continue
    found[kind] = [d.name for d in prefs.devices if d.type == kind]
print("GW_PROBE devices", found, flush=True)
kind = next((k for k in ("OPTIX", "CUDA") if found.get(k)), None)
if kind is None:
    raise SystemExit("GW_PROBE no OptiX or CUDA device: refusing to render on the CPU")
prefs.compute_device_type = kind
for d in prefs.devices:
    d.use = d.type != "CPU"
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "GPU"
sc.cycles.samples = 16
sc.render.resolution_x = sc.render.resolution_y = 64
sc.render.filepath = "/root/gw/probe.png"
t = time.time()
bpy.ops.render.render(write_still=True)
print(f"GW_PROBE ok {kind} {[d.name for d in prefs.devices if d.use]} render {time.time() - t:.1f}s", flush=True)
sc.render.engine = "BLENDER_EEVEE"
sc.render.filepath = "/root/gw/probe_eevee.png"
t = time.time()
bpy.ops.render.render(write_still=True)
print(f"GW_PROBE ok EEVEE render {time.time() - t:.1f}s", flush=True)
PY
  "$G/blender/blender" -b --factory-startup --python-exit-code 3 --python "$G/gpu_probe.py" 2>&1 | grep -E "GW_PROBE|Error|error|Couldn't" || true
  test -s "$G/probe.png" && test -s "$G/probe_eevee.png" || { echo "GPU probe failed" >&2; exit 1; }
  kstate >"$G/kcache.state"   # after the probe, so only the job's own new kernels count as new
  t4=$(date +%s)
  echo "GW_SETUP blender from $how $((t1 - t0))s, unpack $((t2 - t1))s; kernel cache $kc $((t3 - t2b))s; probe $((t4 - t3))s"
  ;;
snapshot)
  t0=$(date +%s)
  rm -rf "$G/repo" "$G/gw-cine-assets"
  cp -a "$V/mirror/repo" "$G/repo"
  if [ -d "$V/mirror/gw-cine-assets" ]; then cp -a "$V/mirror/gw-cine-assets" "$G/gw-cine-assets"; fi
  echo "GW_SNAPSHOT $(du -sm "$G/repo" "$G/gw-cine-assets" 2>/dev/null | awk '{s += $1} END {print s}') MB copied from the volume in $(($(date +%s) - t0))s"
  ;;
kcache-save)
  key=$(kkey)
  if [ -z "$V" ]; then exit 0; fi
  if [ -f "$V/kcache/$key.tar" ] && [ "$(kstate)" = "$(cat "$G/kcache.state")" ]; then
    echo "GW_KCACHE $key unchanged"
    exit 0
  fi
  mkdir -p "$V/kcache"
  tmp="$V/kcache/.$key.tar.$$"
  tar -cf "$tmp" -C "$G/kcache" . && mv -f "$tmp" "$V/kcache/$key.tar"
  # keep the 12 newest keys (old drivers and Blender builds age out)
  ls -t "$V"/kcache/*.tar 2>/dev/null | tail -n +13 | xargs -r rm -f
  echo "GW_KCACHE $key saved ($(du -m "$V/kcache/$key.tar" | cut -f1) MB)"
  ;;
run)
  job=$1
  shift
  J=$G/jobs/$job
  rm -rf "$J"
  mkdir -p "$J/out"
  # nproc shows the whole host (96-128 threads); the pod gets RUNPOD_CPU_COUNT of them.
  cpus=$(tr '\0' '\n' </proc/1/environ | sed -n 's/^RUNPOD_CPU_COUNT=//p')
  read -ra extra <<<"${GW_BLENDER_ARGS:-}"
  script=$1
  shift
  runs=() cur=()
  for a in "$@" :::; do
    if [ "$a" = ::: ]; then runs+=("$(printf '%q ' "${cur[@]}")"); cur=(); else cur+=("$a"); fi
  done
  {
    echo "cd $G/repo"
    k=0
    for r in "${runs[@]}"; do
      k=$((k + 1))
      out=$J/out
      [ "${#runs[@]}" -gt 1 ] && out=$J/out/run$k
      echo "echo 'GW_RUN $k/${#runs[@]}: $(printf '%s' "$r" | tr -d "'")'"
      printf '%q ' "$G/blender/blender" -b --factory-startup -t "${cpus:-0}" --python-exit-code 1 "${extra[@]}" \
        --python "$G/repo/art/source/blender/cinematic/desk_gpu_boot.py" -- "$G/repo/$script" --out "$out"
      echo "$r || { echo \$? >$J/exit_code; exit; }"
    done
    echo "echo 0 >$J/exit_code"
  } >"$J/run.sh"
  setsid nohup bash "$J/run.sh" >"$J/blender.log" 2>&1 </dev/null &
  echo "$job started (${#runs[@]} run(s))"
  ;;
*)
  echo "unknown step $step" >&2
  exit 2
  ;;
esac
