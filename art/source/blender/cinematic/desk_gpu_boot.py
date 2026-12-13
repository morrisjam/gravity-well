"""Run a cinematic script on a GPU (desk_render.sh and cloud_render.sh ship and call this).

Turns on Cycles' OptiX devices (CUDA as a fallback), makes every Cycles render use the GPU,
then runs the target script as if Blender had been given it directly:

  blender -b --factory-startup --python desk_gpu_boot.py -- <script.py> [script args...]

Cycles persistent data (render.use_persistent_data: keep the synced scene and its BVH between
frames, re-syncing only what changed) is turned on for the scripts in PERSISTENT_DATA, which
were checked frame for frame against renders without it; other scripts keep their own setting.
`--persistent-data on|off` among the script args forces it either way (and is taken out before
the script sees its args).
"""

import runpy
import sys
from pathlib import Path

import bpy

# Proven safe with persistent data (consecutive frames match renders without it to within the
# run-to-run noise; see README.md, "Cloud GPU (RunPod)").
PERSISTENT_DATA = ("opening_vanguard.py", "opening_sight.py")

prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
    except TypeError:
        continue
    if any(device.type == kind for device in prefs.devices):
        break
for device in prefs.devices:
    device.use = device.type != "CPU"
print("GW_GPU", prefs.compute_device_type, [d.name for d in prefs.devices if d.use], flush=True)

args = sys.argv[sys.argv.index("--") + 1:]
script, script_args = args[0], args[1:]
persistent = True if Path(script).name in PERSISTENT_DATA else None   # None: the script's own
if "--persistent-data" in script_args:
    i = script_args.index("--persistent-data")
    value = script_args[i + 1] if i + 1 < len(script_args) else ""
    if value not in ("on", "off"):
        sys.exit(f"--persistent-data takes on or off, not {value!r}")
    persistent = value == "on"
    del script_args[i:i + 2]
print("GW_PERSISTENT_DATA", {True: "on", False: "off", None: "script's own"}[persistent], flush=True)


@bpy.app.handlers.persistent
def _gpu(scene, *_args):
    if scene.render.engine == "CYCLES":
        scene.cycles.device = "GPU"
        if persistent is not None and scene.render.use_persistent_data != persistent:
            scene.render.use_persistent_data = persistent


bpy.app.handlers.render_pre.append(_gpu)
bpy.app.handlers.frame_change_pre.append(_gpu)

sys.argv = [sys.argv[0], "--", *script_args]
runpy.run_path(script, run_name="__main__")
