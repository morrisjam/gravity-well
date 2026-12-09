"""Run a cinematic script on the desktop's GPU (desk_render.sh ships and calls this).

Turns on Cycles' OptiX devices (CUDA as a fallback), makes every Cycles render use the GPU,
then runs the target script as if Blender had been given it directly:

  blender -b --factory-startup --python desk_gpu_boot.py -- <script.py> [script args...]
"""

import runpy
import sys

import bpy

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


@bpy.app.handlers.persistent
def _gpu(scene, *_args):
    if scene.render.engine == "CYCLES":
        scene.cycles.device = "GPU"


bpy.app.handlers.render_pre.append(_gpu)
bpy.app.handlers.frame_change_pre.append(_gpu)

args = sys.argv[sys.argv.index("--") + 1:]
script = args[0]
sys.argv = [sys.argv[0], "--", *args[1:]]
runpy.run_path(script, run_name="__main__")
