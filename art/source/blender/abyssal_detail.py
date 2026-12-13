"""The Abyssal. Lensed ports, mantle strakes and fluted propulsion housings."""
from math import cos, sin, tau

import bpy

from gw_armour import armour_layers, on, panel, ridge
from gw_rig_common import Projector, Sec, UP, bone_loft, part_from_data, section_frame


def rim(name, centre, axis, profile, material, bone, count=12):
    """Turn a closed (distance along axis, radius) profile. Leave the bore open."""
    u, v = section_frame(axis, UP)
    verts, faces = [], []
    for i, (d, r) in enumerate(profile):
        for j in range(count):
            a = tau*j/count
            verts.append(centre + axis*d + (u*cos(a) + v*sin(a))*r)
            b, c = i*count, ((i+1) % len(profile))*count
            k = (j+1) % count
            faces.append((b+j, b+k, c+k, c+j))
    part_from_data(name, verts, faces, material, bone, smooth=False)


def optics(sign, layout, radius, on_head):
    for index, (s, h, r) in enumerate(layout):
        centre, normal = on_head(sign * radius, s, h)
        # All the seats follow the eyes bone, which moves over the shell.
        if index == 0:
            rim("lens_seat", centre, normal, [(.016, r+.011), (.031, r+.009),
                (.041, r+.001), (.037, r-.005), (.018, r-.001)], "undersuit", "eyes", 10)
            rim("close_iris", centre, normal, [(.038, r+.003), (.044, r-.001),
                (.044, r-.005), (.036, r-.005)], "trim", "eyes")
        else:
            rim("close_socket", centre, normal, [(.014, r+.009), (.03, r+.005),
                (.03, r-.001), (.017, r+.001)], "steel_dark", "eyes", 8)


def flank(sign):
    def surface(bone):
        host = bpy.data.objects[bone+"_plate"]
        return on(Projector(host, (sign*.6, 0, 1), (0, -1, 0), (0, 0, 1), (-sign, 0, 0)))

    # Reserve the broad central facet for the existing house mark. The
    # longitudinal ribs break at each mantle joint so the plates can slide.
    shell = surface("mantle_1")
    ridge("chine", shell, [(.121, -.104, .003), (.182, -.097, .027),
          (.33, -.098, .019), (.48, -.073, .002)], "armor_dark", "mantle_1", .01)
    ridge("close_strake", shell, [(.129, -.117, .001), (.202, -.106, .005),
          (.36, -.097, .002)], "steel", "mantle_1", .014)
    for i in range(3):
        s = .155 + .052*i
        ridge("close_vent", shell, [(s, -.157, .002), (s+.016, -.142, .011),
              (s+.041, -.123, .002)], "undersuit", "mantle_1", .006)
    panel("close_seal", shell, [(.302, .057), (.318, .066), (.335, .058),
          (.318, .05)], "glow", "mantle_1", .009)
    for bone, start, span, height in [("mantle_2", .556, .301, .1), ("mantle_3", .94, .221, .057)]:
        shell = surface(bone)
        for top in (-1, 1):
            h = top * height
            ridge("close_keel", shell, [(start, h, .002), (start+.044, .75*h, .015),
                  (start+span*.63, h*.47, .014), (start+span, .12*h, .001)],
                  "armor_dark", bone, .009, sides="undersuit")
        ridge("close_quill", shell, [(start+span*.33, 0, .001), (start+span*.47, 0, .007),
              (start+span*.73, 0, .001)], "trim", bone, .006)
    shell = surface("mantle_2")
    for i in range(3):
        s = .561 + .023*i
        ridge("close_louvre", shell, [(s, -.041, .001), (s+.016, -.012, .006),
              (s+.013, .024, .006), (s-.004, .043, .001)], "steel_dark", "mantle_2", .009)


def build_game_armour(layout, radius, on_head, jet_points):
    with armour_layers():
        for sign in (1, -1):
            optics(sign, layout, radius, on_head)
            flank(sign)
        for side in ("C", "L", "R"):
            a, b, r = jet_points(side)
            axis = (b-a).normalized()
            # Keep the side exits clear as the outer tentacles curl up.
            if side == "C":
                rim("close_cowl", b, axis, [(-.032, r*1.21), (-.014, r*1.34),
                    (-.004, r*1.32), (-.005, r*1.16)], "steel", "jet."+side)
            rim("close_seal", a.lerp(b, .595), axis, [(-.02, r*.94), (-.012, r*1.06),
                (.012, r*1.06), (.02, r*.94)], "undersuit", "jet."+side)
        for i in range(1, 7):
            bone_loft("close_collar", f"tentacle_{i}_1", [Sec(.07, .06, .06),
                      Sec(.11, .066, .066), Sec(.155, .059, .059)], "steel_dark",
                      segments=8, front_hint=UP, subsurf=0, cap=0, smooth=False)
