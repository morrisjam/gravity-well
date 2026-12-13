"""Seer's swept chitin, layered around the existing lens and luminous vents."""
import bpy
from mathutils import Vector

from gw_armour import armour_layers, on, panel, ridge
from gw_rig_common import Sec, bone_loft, front_projector, side_projector


def mask(sign):
    def profile(name):
        return on(side_projector(bpy.data.objects[name], sign))

    skull = profile("cranium")
    ridge("temple", skull, [(-.099, 1.735, .004), (-.061, 1.753, .018),
          (-.011, 1.764, .023), (.045, 1.779, .019), (.108, 1.784, .002)],
          "armor_dark", "head", .009)
    ridge("close_lash", skull, [(-.095, 1.736, .001), (-.059, 1.752, .004),
          (.004, 1.768, .004), (.063, 1.781, .001)], "steel", "head", .012)
    ridge("close_zygomatic", skull, [(-.092, 1.701, .003), (-.062, 1.712, .014),
          (-.01, 1.722, .012), (.041, 1.738, .009), (.096, 1.763, .001)],
          "armor", "head", .014, sides="undersuit")
    for i in range(3):
        y = -.054 + .029*i
        z = 1.694 + .006*i
        ridge("close_gill", skull, [(y, z+.009, .001), (y+.009, z, .005),
              (y+.021, z-.006, .001)], "undersuit", "head", .011)
    ridge("close_mandible", profile("snout"), [(-.199, 1.653, .001), (-.149, 1.661, .004),
          (-.103, 1.672, .005), (-.067, 1.686, .001)], "armor", "head", .004)
    crest = profile("crest")
    ridge("diadem", crest, [(-.054, 1.79, .002), (.006, 1.819, .013),
          (.083, 1.849, .019), (.163, 1.883, .014), (.261, 1.918, .001)],
          "armor_dark", "head", .004)
    ridge("close_ocellus", crest, [(.018, 1.825, .001), (.081, 1.849, .009),
          (.152, 1.878, .001)], "glow", "head", .006)
    ridge("close_coronet", crest, [(.044, 1.813, .001), (.092, 1.825, .005),
          (.148, 1.866, .001)], "steel", "head", .005)


def shell(front, sign):
    face = on(front, sign)
    # Long, arched collar separates into three overlapping leaves on the flank.
    ridge("collar", face, [(.004, 1.433, .004), (.032, 1.46, .018),
          (.074, 1.477, .02), (.109, 1.488, .003)], "armor_dark", "chest", .011)
    ridge("close_torque", face, [(.012, 1.45, .001), (.04, 1.474, .006),
          (.071, 1.488, .006), (.103, 1.493, .001)], "steel", "chest", .015)
    leaves = [
        [(.107, 1.397, .001), (.118, 1.429, .009), (.119, 1.453, .01), (.115, 1.477, .001)],
        [(.092, 1.338, .001), (.108, 1.367, .011), (.118, 1.388, .007), (.12, 1.398, .001)],
        [(.057, 1.273, .001), (.081, 1.299, .011), (.11, 1.327, .012), (.131, 1.362, .001)],
    ]
    for i, edge in enumerate(leaves):
        ridge("close_scutum", face, edge, "armor" if i != 1 else "armor_dark",
              "chest", .008 if i == 1 else .014, sides="undersuit")
    ridge("close_sternum", face, [(.008, 1.28, .001), (.019, 1.353, .008),
          (.02, 1.405, .007), (.008, 1.435, .001)], "armor_dark", "chest", .007)


def arm(side, sign):
    bone = "upper_arm."+side
    joint = bpy.data.objects["pauldron."+side]
    cap = on(front_projector(joint), sign)
    ridge("close_clavicle", cap, [(.13, 1.521, .002), (.161, 1.512, .012),
          (.197, 1.491, .016), (.229, 1.481, .003)], "armor_dark", bone, .009)
    ridge("close_edge", cap, [(.147, 1.527, .001), (.178, 1.512, .005),
          (.214, 1.496, .001)], "steel", bone, .011)
    cheek = on(side_projector(joint, sign))
    panel("close_setting", cheek, [(-.027, 1.504), (0, 1.521), (.045, 1.51),
          (.006, 1.491)], "undersuit", bone, .009)
    panel("close_jewel", cheek, [(-.012, 1.505), (.003, 1.514), (.021, 1.507),
          (.002, 1.497)], "glow", bone, .012)
    for bone, a, r in [(bone, .68, .044), ("forearm."+side, .923, .035),
                       ("hand."+side, .36, .031)]:
        bone_loft("close_cuff", bone, [Sec(a, r*.92, r), Sec(a+.04, r, r*1.13),
                  Sec(a+.075, r*.94, r*1.05)], "armor_dark", segments=10,
                  subsurf=0, cap=0, smooth=False)
    for k in range(1, 4):
        bone_loft("close_talon", f"claw_{k}."+side, [Sec(-.04, .01, .01),
                  Sec(.06, .012, .013), Sec(.23, .009, .01)], "armor", segments=6,
                  subsurf=0, cap=0, smooth=False)


def build_game_armour():
    # Both profiles slope away from their loft axis. Cap the actual end
    # rings to remove a fine spike on the beak and the back of the skull.
    for name, n in (("snout", 12), ("cranium", 16)):
        mesh = bpy.data.objects[name].data
        verts = mesh.vertices
        for cap, ring in ((-2, verts[:n]), (-1, verts[-2-n:-2])):
            verts[cap].co = sum((v.co for v in ring), Vector()) / n
        mesh.update()
    with armour_layers():
        front = front_projector(bpy.data.objects["cuirass"])
        panel("close_keystone", on(front), [(0, 1.499), (.023, 1.483), (0, 1.43),
              (-.023, 1.483)], "armor_dark", "chest", .018, sides="steel")
        panel("close_gem", on(front), [(0, 1.492), (.01, 1.48), (0, 1.453),
              (-.01, 1.48)], "glow", "chest", .021)
        for side, sign in (("L", 1), ("R", -1)):
            mask(sign)
            shell(front, sign)
            arm(side, sign)
