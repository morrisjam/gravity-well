# Cinematic look-dev: "The Hollow returns"

`opening_hollow_lookdev.py` builds the end of the opening (beat 5 in `art/reference/cutscenes/opening/README.md`, target composition `keyframes/5_hollow_returns.png`). It renders the same shot two ways, so James can choose the opening's look:

- **A, cel:** the game's cel materials and ink outlines, lit for cinema, with bloom.
- **B, CG:** pre-rendered CG materials, volumetric mist, depth of field, motion blur, AgX, grain and a vignette.

Exploration only: nothing here is loaded by the game.

## What the script does

Every run rebuilds the scene from scratch, deterministically (seeded randomness, no simulation caches):

- **The Hollow.**
  - `duelist_model_v1.py` is executed without its final `main()` call, so the model, its 41-bone rig and the shared `gw_rig_common.py` machinery are used as they are.
  - Neither file, nor any `.blend`, is modified or re-saved.
  - This shot's own copy of the rig gets IK on the right arm, so the gripping claw stays planted on the lip while the body rises.
- **The Well.** New close-range geometry centred 0.25 m behind the Hollow:
  - a funnel of log-polar swirl bands whose spin slows as the Well settles;
  - a rounded dark-matter lip the claw can grip;
  - a glowing pool. Geometry nodes give it ripple rings from the breach, the grip and the crown, plus a meniscus that rides up round whatever part of the body pierces it.
- **Animation.**
  - Keyed poses are eased with the rig's monotone splines.
  - Each channel then samples the track a few frames late (shoulders lead; neck, skull, free arm and wings trail).
  - Everything runs through the rig's damped springs, and a slow breath is layered on at the top.
  - The skull's final pitch and yaw are solved so the sockets look straight down the lens, chin slightly down.
- **Dark matter.**
  - About 70 drips gather on the claws, elbows, jaw and wing hooks as they leave the pool. They hang, stretch, fall and vanish into the pool.
  - Four strands stretch from the forearm, the jaw and the left hand until they snap.
  - A shader mask keeps a wet sheath near the pool, with streaks that slide down the body more slowly than it rises.
- **Timeline** (24 fps; picture runs frames 1–240, then 24 frames of black):

  | Frame | Beat |
  |---|---|
  | 1–60 | The Well settles. |
  | 60–86 | A beat too long. |
  | 86 | The claw breaks the light. |
  | 126 | It grips the lip (bone creak). |
  | 146 | The crown breaks the surface. |
  | 198 | The rise ends; settle and breath. The wings ride up from folded tight into the cloak fold. |
  | 206 | The skull lifts toward the lens. |
  | 222 | The eyes flare (low hit and ember). |
  | 241 | Smash to black. |

- **Sound.** The bed is mixed from the game's own SFX only (`apps/game-web/public/assets/audio/sfx/`); nothing is generated:
  - faint `vortex_ambience_1` sinking to near-silence;
  - `hollow_bone_2` and `hollow_bone_1` slowed for the creak;
  - for the eyes: `dunk_slam_2` slowed and low-passed under a quiet low swell from `well_fall_2`, plus `hollow_ember_3`;
  - a hard cut to silence on the black.

## How to run it

Blender 5.2, from the repository root. Output goes to `/tmp/gwrev/opening/hollow_lookdev/` unless `--out` says otherwise.

```bash
BL=~/opt/blender-5.2.0-linux-x64/blender
S=art/source/blender/cinematic/opening_hollow_lookdev.py
$BL -b --factory-startup --python $S -- --look cel --stills                 # key-frame stills
$BL -b --factory-startup --python $S -- --look cel --frames 1-240           # the animation, cel
$BL -b --factory-startup --python $S -- --look cg --frames 1-240            # the animation, CG
$BL -b --factory-startup --python $S -- --look cg --cycles-stills           # Cycles stills (CPU)
$BL -b --factory-startup --python $S -- --look cel --check                  # interpenetration report
$BL -b --factory-startup --python $S -- --look cg --save-blend              # writes opening_hollow_lookdev.blend here
$BL -b --factory-startup --python $S -- --encode                            # sound bed + four MP4s
python3 $S --sheets                                                         # contact sheets + A/B still
```

Other options:
- `--res PCT`: preview scale.
- `--samples N`: EEVEE TAA samples, or Cycles samples with `--cycles-stills`.
- `--stills-frames 1,86,126`: override the key-frame list.
- `--pose-views`: posing views with the pool hidden.
- `--diag`: per-still heights of the head, wings and claws above the pool.

Outputs:
- `cel/frames/`, `cg/frames/`: PNG frames.
- `cg/cycles/`: the Cycles stills.
- `audio/hollow_returns_bed.wav`
- `hollow_returns_{A_cel,B_cg}_{review_1080p,share_720p}.mp4`
- `contact_{cel,cg}.png`, `compare_eyes_lit.png`
- `check.json`

## Render times (homebox: Ryzen 9 8845HS, Radeon 780M)

All at 1920×1080. Building the scene takes 60–100 s before the first frame; most of that is the stare solver and the wing aims.

| Pass | Settings | Time |
|---|---|---|
| A cel, EEVEE | 48 TAA samples, bloom | **5.7 s/frame** mean on its own (3.6 s early on, 9–12 s once the whole body is out of the pool). 9.2 s/frame in the final pass, which shared the GPU with the CG render. |
| B CG, EEVEE | 48 samples; volumetric mist, ray tracing, DOF, 4-step motion blur, grain | **13.5 s/frame** mean (10.5–18 s), about 54 min for 240 frames. The machine was shared with the Cycles stills, then the cel pass, throughout. Single CG stills on their own took 15–19 s at 64 samples. |
| B CG, Cycles stills | CPU, 64 samples, adaptive, OpenImageDenoise, 12 threads, sharing the machine with the EEVEE render | claw grip (f134) **158 s**; rising (f180) **190 s**; eyes lit (f228) **247 s** |
| Encode | Blender sequencer, H.264 + AAC | about 12 s per review MP4 (CRF 15, AAC 320k); about 7 s per share MP4 (720p, CRF 28, AAC 128k) |

A full Cycles animation isn't worth it on this CPU: at around 3–4 min per frame, it would take 12–16 hours.

## Known limitations

- **The model at close range.**
  - The game mesh is low-poly. The CG look adds render-time subdivision on the skull, jaw, claws, pauldron and body lofts; the rig and the checks are unaffected.
  - The claws are a row of rigid blades, so the grip is a palm-down hook over the crest, not fingers wrapping the edge.
  - The chest core and its halo are the model's own and still read as a small orange disc.
- **Interpenetration.** `--check` samples every other frame from the breach and counts only faces above the pool surface (below it nothing can be seen). What remains in `check.json`:
  - the claw roots sit inside the knuckle housing by design (at most 8 triangles);
  - the right wing's scapula grazes a pauldron spike for two frames (162–164) as the shoulder clears the surface;
  - one or two triangles of arm against the ribs on the last three frames.
  - None of these is visible at the shot's framing.
- **Light.**
  - EEVEE doesn't light the scene from emissive surfaces, so the vortex's glow is faked with area lights: the pool disc, wall fills and a bounce behind the camera.
  - The Cycles stills light the scene from the emission itself as well, so they come out a little warmer and brighter. Finals would rebalance the lights for one engine.
  - In EEVEE the big pool light's specular is turned down for the CG look: at full strength it greys out every rough surface above it.
- **Cel ink lines.** These are the game's inverted hulls, scaled each frame for about 4 px at 1080p. Parts nearer the camera (the gripping claw) draw slightly heavier lines.
- **Dark matter.**
  - Drips are keyed objects and strands are keyed curves, not a fluid simulation: there is no splash where drips fall back in.
  - The cling mask is world-space by design (it slides down as the body rises), so it can read as stripes on the claws.
- **The Well is a cinematic cheat.** The pool is about 2 m across and the Well is centred behind the Hollow so its core lights the silhouette; the in-game Well is far larger.
- **Sound.** The game's SFX are slowed and filtered only; there is no music. The cut to black is a hard audio cut, by intent.


## Rendering on the desktop GPU

Homebox's Blender has no GPU device for Cycles, so final renders go to the desktop's RTX 3070 (Blender 5.2, OptiX). `desk_render.sh` does the round trip:

```bash
art/source/blender/cinematic/desk_render.sh <job> <local_out_dir> <script, repo-relative> [script args...]
```

1. **Sync:** it ships `art/source/blender` and the game's SFX (plus `GW_DESK_SYNC` paths) to `C:/Users/jmorr/gw-render/repo`.
2. **Render:** it runs the script there through `desk_gpu_boot.py`, passing `--out` to a job folder. The boot turns on OptiX and forces every Cycles render onto the GPU. It also turns on Cycles persistent data for the scripts proven safe with it (see "Persistent data" under Cloud GPU).
3. **Pull back:** it copies that folder into `<local_out_dir>`.

All jobs queue on `/tmp/gwrev/desk_gpu.lock`, so only one uses the GPU at a time. Scripts should take `--out`, resolve their own paths from `__file__`, and leave encoding to homebox (Blender's bundled Python on the desktop has no PIL or ffmpeg).

**Measured on 2026-12-09:** Cycles at 1920×1080, 64 samples, denoised, takes about 19 s a frame (the first render adds about 70 s of kernel warm-up), against 158–247 s on homebox's CPU. Scene build and baking still run on the desktop's CPU first.

## Cloud GPU (RunPod)

`cloud_render.sh` is the cloud twin of `desk_render.sh`. It takes the same arguments, follows the same `--out` contract and runs through the same `desk_gpu_boot.py`. Each job gets its own fresh RunPod pod, so jobs run side by side, and a long final can be split into `--frames` ranges, one job each. Several runs separated by `:::` share one pod, one after another, and run k writes to `<local_out_dir>/run<k>`. That is useful for an A/B on the same hardware.

```bash
C=art/source/blender/cinematic
$C/cloud_render.sh vigil_1 /home/james/gwrev-render/vanguard/cloud/1 $C/opening_vanguard.py --flat --cycles-final --samples 128 --frames 1-124
$C/cloud_render.sh sight_ab /home/james/gwrev-render/sight/ab $C/opening_sight.py --cycles-final --frames 100-111 --persistent-data off ::: --cycles-final --frames 100-111 --persistent-data on
$C/cloud_runpod.sh pods       # every pod on the account: should be empty between jobs
$C/cloud_runpod.sh gpus       # Secure Cloud GPU types, $/h and stock
$C/cloud_runpod.sh stock      # per data centre with network storage: which job GPUs are in stock now
$C/cloud_runpod.sh balance    # balance and current spend per hour
$C/cloud_runpod.sh volumes    # network volumes (volume-create <dc> <GB>, volume-delete <id>)
$C/cloud_runpod.sh terminate gw   # terminate every pod named gw-* (cloud_render.sh's)
```

1. **Deploy:** it tries the GPU types in `GW_CLOUD_GPU` in order: RTX 4090, then L40S, then RTX 6000 Ada.
   - It first tries the network volume's data centre (EU-RO-1) for `GW_CLOUD_VOLUME_TRIES` rounds (default 4, about 2 minutes).
   - Then it falls back to any data centre, without the volume, for about 5 more minutes. Secure stock flickers between "Low" and none.
2. **Set up:** the pod runs `cloud_pod.sh setup`:
   - Blender 5.2.0 comes from the volume when it's there (4 s). Otherwise it is downloaded from download.blender.org, checked against the official sha256 and build hash `fbe6228777e7`, and published to the volume.
   - It installs the X and EGL libraries Blender links.
   - It restores the GPU kernel cache for this GPU, driver, Blender build and script.
   - It renders a 64 px Cycles frame and a 64 px EEVEE frame as a GPU probe.
3. **Sync:** this runs alongside setup. It sends the same files as the desktop sync (no `*.blend1`, no `__pycache__`) plus the whole `gw-cine-assets` cache.
   - **With the volume:** homebox rsyncs to the volume's mirror, so only changed files travel. The pod then copies the mirror to its own disk. Both steps run under a homebox lock, so one job writes at a time and no job copies a half-synced mirror.
   - **Without it:** homebox packs everything with zstd (about 317 MB) and streams it over ssh. `GW_CLOUD_EXCLUDE="pilot_bell.blend pilot_seer.blend pilot_abyssal.blend"` drops the pilots the Vigil doesn't need (176 MB left).
4. **Render:** it runs the script detached on the pod with the job's log streamed to stdout. New frames are pulled into `<local_out_dir>` every 5 minutes, then once more at the end. Encoding stays on homebox.
5. **Save and terminate:** if the job compiled new GPU kernels, it saves them to the volume (under the lock). Then it terminates the pod and confirms through the API that it's gone.

### Network volume

The volume `gw-cine` (id `kl5amqkg60`) holds 10 GB in EU-RO-1 and costs $0.70 a month ($0.07/GB). `~/.config/runpod/gw_volume` records it. The volume persists between jobs; pods don't. `GW_CLOUD_VOLUME=off` keeps a job off it. To remove it, run `cloud_runpod.sh volume-delete kl5amqkg60` and delete the config file.

- **Why EU-RO-1.** I took 12 stock samples over 11 minutes (2026-12-10, 23:42–23:53 UTC) across all 22 data centres with network storage:

  | Data centre | In stock (of 12 samples) |
  |---|---|
  | US-IL-1 | RTX 4090 10, RTX 6000 Ada 2 |
  | EU-RO-1 | RTX 4090 9 |
  | US-WA-1 | RTX 6000 Ada 10 (no 4090) |
  | EUR-IS-1 | RTX 4090 4, L40S 4 |
  | All others | 2 or fewer |

  EU-RO-1 has about as many 4090s as US-IL-1, and it supplied four of the Sight's six pods at once. Its hosts were also faster for this CPU-bound work: on a Ryzen 9 7950X the Sight ran at 7.3–8.8 s a frame, against 13.4–15.7 s on US-IL-1's EPYC 7B13. Its hosts vary, though; this test also got EPYC 7443 and 7352 hosts with 16 vCPU. It has no L40S or RTX 6000 Ada, so a job that can't get a 4090 there takes the upload path elsewhere.
- **Layout under `/workspace/gw`:**
  - `blender/<build>.tar.zst`: one file per build, because the volume can't hold owners (no `chown`, so rsync runs with `--no-owner --no-group`).
  - `mirror/repo` and `mirror/gw-cine-assets`: 337 MB.
  - `kcache/sm<arch>-<driver>-<blender build>-<script>.tar`: 12–23 MB each; the 12 newest are kept.
- **Why the kernel cache matters.** Blender 5.2 ships no sm_89 kernels, so Ada GPUs compile them on first use. That cost is the probe (15–20 s) and the Vigil's first frame (+75–115 s; motion blur needs its own OptiX modules).
  - The cache key includes the GPU architecture, driver, Blender build and script. A different GPU or driver never loads the wrong kernels.
  - The key includes the script because OptiX keeps its cache in one database file. Before the script was in the key, the Sight's save replaced the Vigil's.
- **The lock lives on homebox** (`/tmp/gwrev/cloud_volume.lock`). Jobs started anywhere else aren't serialized.

### Persistent data

`desk_gpu_boot.py` turns on Cycles persistent data (`render.use_persistent_data`) for the scripts in its `PERSISTENT_DATA` list: `opening_vanguard.py` and `opening_sight.py`. It applies on both the desktop and the cloud. Cycles then keeps the synced scene and its BVH between frames and re-syncs only what changed. Other scripts keep their own setting. Add `--persistent-data on` or `--persistent-data off` to a job's script args to force it either way; `GW_PERSISTENT_DATA` in the log says which applied.

| Consecutive frames | Hardware | Off | On | Saved |
|---|---|---|---|---|
| Vigil 381–389 (lift, plant, dust, falling grit, motion blur) | cloud RTX 4090, EPYC 7443, 16 vCPU | 19.2 s | 10.7 s | 44% |
| Sight 101–111 (tie, cut to the glow at 104, tie handover at 108) | cloud RTX 4090, EPYC 7352, 16 vCPU | 18.4 s | 10.8 s | 42% |
| Vigil 381–389 | desktop RTX 3070 | 32.8 s | 26.9 s | 18% |
| Sight 101–109 | desktop RTX 3070 | 36.7 s | 32.9 s | 10% |

The times are the mean per frame, excluding each run's first frame, which builds everything and costs the same either way. The gain is the Cycles scene sync that the 4090 spent most of its frame on. The desktop's slower GPU gains less.

**Safety check.** Each segment rendered off, on and off again on one pod (`:::` runs), and off and on on the desktop.
- **Sight:** on matches off at 69.5–70.3 dB on both machines, the same as off against off. The largest difference after an 8× downsample is 1/255. Consecutive frames here differ by 16–44 dB, so a stale tie, light link, kicker or handover would stand out.
- **Vigil:** it isn't reproducible from one Blender run to the next (see Gotchas), so on is judged against two off runs.
  - On vs off scored 39.5–46.4 dB on the cloud and 40.8–47.0 dB on the desktop. Off vs off scored 41.0–42.8 dB.
  - The largest downsampled difference was 15/255, against 16/255 between the two off runs.
  - The motion-blur edge energy agreed across all five runs to within 1%.
  - Every grit chunk and the dust are where the off renders have them. The differences are sub-pixel outlines, the same as between two off runs.

**Measured on 2026-12-10/11** (Vigil, `--cycles-final --samples 128`, Secure RTX 4090 at $0.89/h):

| | RTX 4090 pod | Desktop RTX 3070 |
|---|---|---|
| Eye close-up, frames 413–419 | 20.5–23.2 s/frame without persistent data (EUR-IS-2, 18 vCPU); 8.1–8.7 s with it (413–415, EU-RO-1, 16 vCPU) | 19.5–20.0 s |
| Final wide, frames 489–494 | 15.9–16.4 s/frame without (US-IL-1, 21 vCPU); 31–32 s on a second, contended US-IL-1 pod | 21.8–22.1 s |
| First frame of a job | 95–134 s without the kernel cache (compiling adds 75–115 s); 21 s with it | no extra (kernel cache persists) |
| Before the first frame, with the volume | Pod start to ssh 7–120 s; Blender 4 s; sync 12–16 s when nothing or a few files changed (the first sync took 71 s and sent 124 MB); copy to local disk 6–10 s; probe 5 s with the kernel cache (15–20 s without) | a few seconds |
| Before the first frame, without | Blender download 2–5 s, extract 15–43 s; upload 37–108 s (homebox uploads at 1.6–8 MB/s, shared by parallel jobs) | |

- **Overhead per job.** A 4-frame Vigil job with a warm volume kept its pod 98 s from deploy to terminate, $0.024. Without the volume, a job pays 5–8 minutes of pod time ($0.07–0.12) on top of its frames.
- **Match.** Frames match the desktop's: mean difference 0.2–0.5/255, PSNR 46–51 dB. That is no further apart than two 4090 pods' renders of the same frames (42–45 dB).
- **Why the 4090 isn't faster still.** This scene is CPU-bound. With `GW_CLOUD_BLENDER_ARGS=--debug-cycles`, a frame without persistent data is 12–15 s of Cycles data sync plus about 11 s on the GPU, then frame evaluation for motion blur and saving. Persistent data removes most of the sync. Pod CPUs vary about 2× from host to host.

Splitting the Vigil final (494 frames) across N RTX 4090 pods, with persistent data and the volume, at about 11 s a frame (8–16 s by shot and host) and 3 minutes of overhead per pod:

| N | Wall time | Cost |
|---|---|---|
| 1 | about 1.6 h (1.2–2.3 h) | about $1.40 ($1.00–2.00) |
| 2 | about 50 min | about $1.40 |
| 4 | about 25–30 min | about $1.50 |
| 8 | about 15–20 min | about $1.70 |

EU-RO-1 rarely has 8 4090s free, so pods beyond what it has take the upload path elsewhere: about 4–5 minutes more each, sharing homebox's upload.

**Safety**
- **Secure Cloud only.** `rp_deploy` forces `cloudType: SECURE`, so the art never goes to Community hosts. The network volume is Secure Cloud storage, mounted only by pods this script starts. Files travel over ssh.
- **The key stays on homebox.** The API key is read only from the header file `~/.config/runpod/auth_header` (`curl -H @file`). It never appears on a command line, in the environment or in the repo. Pods only ever see their own pod-scoped key, which RunPod injects.
- **Pods can't outlive their job.**
  - The homebox side terminates the pod on success, failure, Ctrl-C, TERM or HUP. It also sweeps any pod left under the job's name, in case a deploy reply was lost.
  - The pod's start command arms `cloud_pod_watchdog.sh` before sshd starts. At a deadline fixed at deploy time, the pod removes itself with `runpodctl` or the GraphQL API, even if homebox is gone. The deadline is 30 min plus 60 s per frame, plus 2 min per extra run; `GW_CLOUD_TTL_MIN` or `GW_CLOUD_SPF` change it. Tested: a pod with a 5-minute deadline removed itself 14 s after it.
  - A job that waits more than 20 minutes for the volume lock fails, and its pod is terminated.
- **Spend caps.**
  - A job is refused if its deadline times the GPU's price could exceed `GW_CLOUD_MAX_USD` (default $10).
  - A job is refused if the account already has `GW_CLOUD_MAX_PODS` pods (default 4).
  - The account's own spend limit is $80/h.
- **No CPU fallback.** Setup fails if Cycles finds no OptiX or CUDA device, and the job's `GW_GPU` line is checked afterwards.

**Gotchas**
- **The Vigil isn't reproducible across Blender runs.** `opening_vanguard.py` seeds each camera's handheld breath with `random.Random(hash(name) & 0xFFFF)`, and Blender's Python randomizes `hash()` for strings in every process.
  - Two builds put the same camera 2–11 mm apart. On frames 380–389 the image shifted by up to 0.3 px.
  - A final split into several jobs can therefore jump slightly at each split.
  - A stable seed such as `zlib.crc32(name.encode())` would fix it. Running Blender with `--python-use-system-env` and `PYTHONHASHSEED=0` would also pin it.
- Stock is thin. Deploys often fail with `SUPPLY_CONSTRAINT` even when `gpus` says "Low". The script retries and falls back down the list.
- `nproc` on a pod reports the whole host (96–128 threads). `cloud_pod.sh` passes Blender `-t` with the pod's own `RUNPOD_CPU_COUNT`.
- Scene builds open an EGL context, which needs `libegl1` and `NVIDIA_DRIVER_CAPABILITIES=all`. The image (`runpod/base:2.1.1-ubuntu2404`) has neither by default.
- Two renders of the same frames aren't bit-identical, so compare frames by PSNR, not by hash.
