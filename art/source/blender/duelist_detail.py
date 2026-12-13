"""The Hollow. Split bone, heat cracks and the last surviving iron shoulder."""
import bpy

from gw_armour import armour_layers, on, panel, ridge
from gw_rig_common import Sec, bone_loft, front_projector, side_projector


def skull():
    dome = bpy.data.objects["skull"]
    face = front_projector(bpy.data.objects["face_mask"])
    jaw = bpy.data.objects["jaw"]
    for sign in (-1, 1):
        temple = on(side_projector(dome, sign))
        ridge("temporal_shelf", temple, [(-.104, 1.788, .001), (-.073, 1.794, .01),
              (-.022, 1.781, .018), (.029, 1.763, .016), (.087, 1.755, .002)],
              "trim", "head", .006)
        ridge("close_suture", temple, [(-.087, 1.801, .001), (-.049, 1.814, .003),
              (-.028, 1.807, .002), (.005, 1.823, .003), (.052, 1.825, .001)],
              "armor_dark", "head", .003)
        ridge("close_cheek", on(face, sign), [(.015, 1.728, .001), (.04, 1.722, .006),
              (.055, 1.729, .007), (.061, 1.742, .001)], "trim", "head", .005)
        ridge("close_mandible", on(side_projector(jaw, sign)), [
              (-.14, 1.595, .001), (-.115, 1.618, .008), (-.084, 1.641, .007),
              (-.056, 1.668, .001)], "trim", "jaw", .005)
    # A single fork, visible on the near temple. Keep it off the eye sockets.
    side = on(side_projector(dome, -1))
    fracture = [(-.072, 1.774, .001), (-.054, 1.797, .005), (-.028, 1.807, .003),
                (-.034, 1.827, .004), (-.004, 1.844, .001)]
    ridge("close_fracture", side, fracture, "undersuit", "head", .009)
    ridge("close_ember", side, [(-.057, 1.795, .0006), (-.054, 1.797, .002),
          (-.028, 1.807, .0007)], "glow", "head", .011)
    crown = on(front_projector(dome), -1)
    ridge("close_split", crown, [(.065, 1.799, .001), (.043, 1.811, .003),
          (.035, 1.83, .0025), (.012, 1.843, .0006)], "armor_dark", "head", .003)
    ridge("close_spur", side, [(-.032, 1.823, .002), (.004, 1.835, .002),
          (.018, 1.849, .0005)], "armor_dark", "head", .004)


def relic():
    cap = bpy.data.objects["pauldron.R"]
    front = on(front_projector(cap), -1)
    bone = "upper_arm.R"
    ridge("gorget", front, [(.146, 1.512, .004), (.171, 1.542, .017),
          (.212, 1.564, .015), (.259, 1.555, .012), (.298, 1.535, .002)],
          "armor_dark", bone, .012, sides="undersuit")
    ridge("close_torn_edge", front, [(.157, 1.524, .001), (.18, 1.544, .007),
          (.219, 1.56, .004), (.254, 1.551, .002)], "trim", bone, .017)
    ridge("close_rim", front, [(.149, 1.495, .002), (.182, 1.479, .009),
          (.217, 1.471, .008), (.267, 1.477, .006), (.29, 1.486, .001)],
          "trim", bone, .009, sides="undersuit")
    panel("close_shield", front, [(.187, 1.512), (.216, 1.54), (.263, 1.528),
          (.249, 1.487), (.215, 1.477)], "steel_dark", bone, .013, sides="armor_dark")
    for x, z in ((.182, 1.523), (.269, 1.526), (.218, 1.461)):
        panel("close_stud", front, [(x-.009, z), (x, z+.008), (x+.009, z),
              (x, z-.008)], "trim", bone, .011)
    outer = on(side_projector(cap, -1))
    for i in (-1, 0, 1):
        y = .022*i
        ridge("close_gouge", outer, [(y-.015, 1.572, .001), (y, 1.546, .006),
              (y+.018, 1.519, .004), (y+.032, 1.503, .001)], "undersuit", bone, .012)


def ribs(sign, side, front):
    skin = on(front, sign)
    # Tarnished links extend the collarbones to frame the core.
    ridge("wishbone", skin, [(.017, 1.412, .002), (.052, 1.435, .014),
          (.098, 1.45, .013), (.129, 1.477, .001)], "trim", "chest", .013)
    ridge("close_rib", skin, [(.055, 1.39, .001), (.082, 1.407, .008),
          (.109, 1.426, .01), (.129, 1.453, .001)], "armor", "chest", .009)
    ridge("close_char", skin, [(.018, 1.474, .001), (.036, 1.458, .004),
          (.025, 1.445, .003), (.038, 1.412, .001)], "armor_dark", "chest", .01)
    ridge("close_spark", skin, [(.026, 1.442, .001), (.038, 1.412, .003),
          (.02, 1.385, .001)], "glow", "chest", .012)
    arm = on(front_projector(bpy.data.objects["arm."+side]), sign)
    bone = "upper_arm."+side
    # Slanted bone splints point down the arm from the old wraps. The
    # exposed shoulder carries the long splint, the iron side a broken one.
    top = 1.39 if sign < 0 else 1.486
    ridge("close_splint", arm, [(.21 if sign < 0 else .169, top, .003),
          (.232, 1.364, .022), (.271, 1.294, .017), (.297, 1.21, .002)],
          "armor_dark", bone, .017, sides="undersuit")
    ridge("close_sliver", arm, [(.216, 1.374, .001), (.235, 1.345, .012),
          (.251, 1.317, .009), (.275, 1.266, .001)], "trim", bone, .023)
    ridge("close_sinew", arm, [(.246, 1.286, .002), (.241, 1.254, .012),
          (.257, 1.198, .011), (.282, 1.149, .001)], "armor_dark", bone, .01)
    if sign > 0:
        ridge("close_shoulder", arm, [(.166, 1.509, .002), (.209, 1.488, .012),
              (.25, 1.45, .007), (.259, 1.404, .001)], "trim", bone, .009)
    bone_loft("close_brace", "forearm."+side,
              [Sec(.21, .052, .053), Sec(.26, .061, .063), Sec(.32, .056, .058)],
              "trim", segments=10, cap=0, smooth=False, subsurf=0)


def build_game_armour():
    with armour_layers():
        skull()
        relic()
        chest = front_projector(bpy.data.objects["torso"])
        for sign, side in ((-1, "R"), (1, "L")):
            ribs(sign, side, chest)
