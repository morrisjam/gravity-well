"""Carillon. Chased bronze on the bell, clear of both lids and the orbit."""
from math import pi, sin

from gw_armour import armour_layers, panel, ridge


def socket(on_skin, almond_point):
    # Follow the existing socket's raised arris, including the extra metal
    # above the eye. Keep the original almond opening in full.
    for sign in (-1, 1):
        def arc(x, z, depth):
            t = max(0, (z-1)/.1365)
            return on_skin(x, z, depth + .017 + .016*t**1.5)

        path = []
        for k in range(17):
            phi = pi*k/16
            x, z = almond_point(sign*phi, 1.16, 1.30)
            path.append((x, z, .002 + .006*sin(phi)))
        ridge("close_bezel", arc, path, "trim", "body", .011)
        # Stepped, swept temple guards ending at the old pewter straps.
        def cheek(x, z, depth):
            return on_skin(sign*x, z, depth)
        ridge("canthus", cheek, [(.187, 1, .003), (.244, 1.029, .021),
              (.278, 1.078, .011), (.289, 1.14, .001)], "armor_dark", "body", .019)
        ridge("close_tear", cheek, [(.19, .988, .002), (.234, .955, .011),
              (.254, .902, .008), (.252, .863, .001)], "steel_dark", "body", .012)
        panel("close_stone", cheek, [(.214, 1.013), (.239, 1.043), (.258, 1.025),
              (.235, 1.002)], "trim", "body", .023)
        for j in range(3):
            x = .057 + j*.047
            z = 1.142 - .014*j - .007*j*j
            ridge("close_ray", cheek, [(x, z, .002), (x+.017, z+.014, .007),
                  (x+.028, 1.164, .001)], "armor_dark", "body", .011)


def gallery(on_skin):
    # Gothic hoods on the upper register. Leave the crowned crest a
    # clear central field, with the two nearest arches framing it.
    for angle in (-112.5, -87.5, -62.5, -37.5, 37.5, 62.5, 87.5, 112.5):
        def wall(x, z, depth):
            return on_skin(x, z, depth, angle)
        ridge("close_niche", wall, [(0, 1.253, .003), (0, 1.287, .038),
              (0, 1.409, .038), (0, 1.475, .001)], "steel_dark", "body", .01)
        for sign in (-1, 1):
            ridge("close_arch", wall, [(sign*.044, 1.257, .002),
                  (sign*.047, 1.411, .008), (sign*.033, 1.45, .008),
                  (0, 1.492, .002)], "armor_dark", "body", .013)
        panel("close_lancet", wall, [(0, 1.441), (.012, 1.39), (0, 1.319),
              (-.012, 1.39)], "trim", "body", .014)

    for sign in (-1, 1):
        def surround(x, z, depth):
            return on_skin(sign*x, z, depth)
        ridge("close_heraldry", surround, [(.003, 1.26, .002), (.075, 1.306, .009),
              (.104, 1.388, .012), (.097, 1.467, .009), (.053, 1.509, .001)],
              "armor_dark", "body", .012)
    panel("close_charge", on_skin, [(0, 1.38), (.013, 1.364), (0, 1.348),
          (-.013, 1.364)], "eye", "body", .023)


def flutes(on_skin):
    for angle in (-112.5, -87.5, -62.5, -37.5, -12.5, 12.5, 37.5, 62.5, 87.5, 112.5):
        def wall(x, z, depth):
            return on_skin(x, z, depth, angle)
        ridge("close_flute", wall, [(0, .399, .001), (0, .471, .024),
              (0, .574, .033), (0, .682, .044), (0, .769, .003)],
              "steel_dark", "body", .009)
        ridge("close_drop", wall, [(0, .48, .001), (0, .614, .015),
              (0, .685, .022), (0, .75, .001)], "armor_dark", "body", .014)
        panel("close_lozenge", wall, [(0, .707), (.009, .683), (0, .651),
              (-.009, .683)], "trim", "body", .018)


def build_game_armour(on_skin, almond_point):
    with armour_layers():
        socket(on_skin, almond_point)
        gallery(on_skin)
        flutes(on_skin)
