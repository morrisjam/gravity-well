"""Vigil's game armour. Built in rest space by vanguard_model_v2.py --export-glb.

The larger shapes ride the base rig at every distance. Objects named close_*
only draw for the character camera. No extra bones, clips or effect sockets.
"""
import bpy
from mathutils import Vector

from gw_armour import armour_layers, band, on, panel
from gw_rig_common import Projector, Sec, bone_loft, front_projector, side_projector, sweep


def head_and_neck(head):
    helmet = bpy.data.objects['helmet']
    front = front_projector(helmet)
    z = head[2]
    # The dark visor gasket follows the original lens contour. Leave the
    # projecting lens and its eye socket intact inside the deeper brow.
    for side, sign in (('L', 1), ('R', -1)):
        face = on(front, sign, z)
        def mask(label, pts, mat, height, **kwargs):
            return panel(label+'.'+side, face, pts, mat, 'head', height, **kwargs)

        mask('visor', [(0.003, 0.006), (0.054, 0.024), (0.075, 0.026),
                       (0.066, -0.003), (0.044, -0.020), (0.021, -0.026), (0.004, -0.015)],
             'undersuit', 0.003, crown=0)
        mask('brow_guard', [(0.003, 0.001), (0.024, 0.006), (0.067, 0.024),
                            (0.077, 0.044), (0.040, 0.034), (0.009, 0.020)],
             'armor', 0.014, crown=0.003, sides='armor_dark')
        mask('jaw_guard', [(0.018, -0.040), (0.046, -0.025), (0.073, 0.0),
                           (0.067, -0.037), (0.046, -0.066), (0.018, -0.095)],
             'armor_dark', 0.008, crown=0.002, sides='undersuit')
        mask('close_cheek', [(0.026, -0.042), (0.050, -0.028), (0.066, -0.014),
                             (0.055, -0.042), (0.026, -0.079)],
             'steel_dark', 0.012, sides='undersuit')
        mask('close_temple', [(0.044, 0.042), (0.064, 0.077), (0.071, 0.052), (0.066, 0.038)],
             'armor_dark', 0.005)
        for i in range(3):
            x, y = 0.033 + i*0.008, -0.046 + i*0.006
            mask(f'close_vent_{i}', [(x, y), (x+0.004, y+0.003), (x+0.006, y-0.007), (x+0.002, y-0.010)],
                 'undersuit', 0.0145, crown=0)

        # Stepped circular pivot below the swept temple fins.
        def pivot(name, material, a, b, radius):
            band('close_'+name+'.'+side, 'head', material, (sign*a, 0.014, z-0.014),
                 (sign*b, 0.014, z-0.014), radius, radius, segments=12)
        pivot('aural_base', 'undersuit', 0.082, 0.104, 0.037)
        pivot('aural_ring', 'steel_dark', 0.103, 0.108, 0.030)
        pivot('aural_cap', 'armor_dark', 0.107, 0.111, 0.023)
        pivot('aural_pin', 'trim', 0.110, 0.113, 0.010)

    face = on(front, z=z)
    panel('diadem', face, [(0, 0.094), (0.016, 0.05), (0.012, 0.012),
                                (0, -0.008), (-0.012, 0.012), (-0.016, 0.05)],
          'armor_dark', 'head', 0.012, crown=0.003)
    panel('keystone', face, [(0, 0.065), (0.007, 0.034), (0, 0.012), (-0.007, 0.034)],
          'trim', 'head', 0.017, crown=0.002)
    panel('beak', face, [(0, 0.002), (0.017, -0.032), (0.016, -0.075), (0, -0.113),
                         (-0.016, -0.075), (-0.017, -0.032)],
          'armor', 'head', 0.008, crown=0.007, sides='undersuit')
    for i in range(3):
        h = 1.618 + 0.016*i
        band(f'close_neck_{i}', 'neck', 'steel_dark' if i == 0 else 'undersuit',
             (0, 0.011, h), (0, 0.011, h+0.011), 0.074-i*0.002, 0.070-i*0.001)
    band('gorget', 'chest', 'armor_dark', (0, 0.014, 1.580), (0, 0.014, 1.599), 0.127, 0.106)
    band('close_gorget_lip', 'chest', 'steel_dark', (0, 0.014, 1.597), (0, 0.014, 1.604), 0.122, 0.103)


def cuirass():
    torso = front_projector(bpy.data.objects['torso'])
    for side, sign in (('L', 1), ('R', -1)):
        neck = on(torso, sign)
        panel('clavicle.'+side, neck, [(0.012, 1.511), (0.112, 1.531), (0.181, 1.530),
                                     (0.142, 1.557), (0.095, 1.568), (0.038, 1.549)],
              'armor', 'chest', 0.016, sides='undersuit', crown=0.005)
        pec = on(front_projector(bpy.data.objects['pec_upper.'+side]), sign)
        panel('close_pectoral.'+side, pec, [(0.030, 1.478), (0.085, 1.496), (0.167, 1.511),
                                           (0.125, 1.493), (0.079, 1.481)],
              'armor_dark', 'chest', 0.003)
        panel('close_fillet.'+side, pec, [(0.048, 1.481), (0.087, 1.491), (0.131, 1.501),
                                         (0.087, 1.486)], 'trim', 'chest', 0.005)
    panel('heart', on(torso), [(0, 1.534), (0.022, 1.508), (0, 1.477), (-0.022, 1.508)],
          'undersuit', 'chest', 0.020, crown=0.004)
    panel('heart_inlay', on(torso), [(0, 1.526), (0.012, 1.507), (0, 1.486), (-0.012, 1.507)],
          'trim', 'chest', 0.025, crown=0.004)


def arms(side, sign):
    bone = 'upper_arm.'+side
    shoulder = bpy.data.objects['pauldron.'+side]
    front = on(front_projector(shoulder), sign)
    # A mantled cap above a separate lower lame. Both move with the arm,
    # leaving the back of the left shoulder free for the wing.
    panel('mantle.'+side, front, [(0.204, 1.549), (0.232, 1.580), (0.268, 1.591),
                                 (0.304, 1.580), (0.326, 1.550), (0.270, 1.558)],
          'armor_dark', bone, 0.011, crown=0.004, sides='undersuit')
    panel('close_mantle_lip.'+side, front, [(0.229, 1.562), (0.264, 1.579), (0.303, 1.565),
                                           (0.264, 1.569)],
          'steel_dark', bone, 0.017)
    # Tuck the large shoulder's outer corner inside its existing side
    # lames. The wing shoulder has a shorter, more curved front face.
    edge = 0.310 if sign > 0 else 0.318
    panel('lame.'+side, front, [(0.216, 1.539), (0.243, 1.531), (0.266, 1.526),
                               (0.294, 1.532), (edge, 1.539), (edge-0.006, 1.514),
                               (0.267, 1.502), (0.223, 1.514)],
          'armor', bone, 0.014, sides='undersuit', crown=0.004)
    # The left pauldron is smaller. Use its own outer face to place the
    # shield-shaped boss, staying clear of the back and the wing root.
    outside = on(side_projector(shoulder, sign))
    panel('close_shield.'+side, outside, [(-0.024, 1.552), (0.006, 1.576), (0.042, 1.556),
                                         (0.037, 1.537), (0.006, 1.518), (-0.022, 1.535)],
          'armor_dark', bone, 0.011, crown=0.003)
    panel('close_shield_inlay.'+side, outside, [(-0.011, 1.550), (0.006, 1.562),
                                              (0.024, 1.550), (0.006, 1.529)],
          'trim', bone, 0.016)
    if sign < 0:
        # The lance shoulder rolls forward, presenting its top to the
        # camera. Echo the wing's chevron, leaving a broad field of blue.
        top = on(Projector(shoulder, (0, 0, 2.5), (1, 0, 0), (0, 1, 0), (0, 0, -1)), sign)
        panel('close_cop', top, [(0.210, 0.021), (0.217, -0.023), (0.278, -0.049),
                                 (0.329, -0.008), (0.326, 0.035), (0.268, 0.076)],
              'armor', bone, 0.010, crown=0.005, sides='armor_dark', bevel=0.21)
        panel('close_cop_chevron', top, [(0.228, 0.018), (0.271, -0.020), (0.312, 0.016),
                                         (0.270, 0.003)],
              'armor_dark', bone, 0.016)
        panel('close_cop_pin', top, [(0.269, 0.011), (0.282, 0.020),
                                     (0.269, 0.045), (0.256, 0.020)],
              'trim', bone, 0.017)
    hand = 'hand.'+side
    # Four curled fingers with separate knuckle and middle phalanx plates.
    # The closed grasp moves with the existing hand joint in every clip.
    def glove(x, y, z):
        return Vector((sign*x, y, z))
    for i in range(4):
        y = -0.035 + i*0.025
        r = (0.012, 0.013, 0.012, 0.010)[i]
        h = (0, -0.005, -0.002, 0.008)[i]
        path = [glove(x, y, z+h) for x, z in [
            (0.535, 0.934), (0.555, 0.903), (0.556, 0.879), (0.544, 0.862),
            (0.509, 0.846), (0.484, 0.856), (0.476, 0.877), (0.477, 0.898)]]
        # Keep the narrow seams between the finger segments visible.
        for k, (first, last, mat) in enumerate(((0, 3, 'armor'), (3, 5, 'steel_dark'), (5, 7, 'armor_dark'))):
            section = path[first:last+1]
            if first:
                section[0] = section[0].lerp(section[1], 0.05)
            sweep(f'close_digit_{i}_{k}.'+side, section, [(r, r*0.96)]*len(section),
                  mat, hand, p=3, segments=8, cap=0.08, subsurf=0)
    # Metal-edged cuff, set into the gauntlet below the knuckles.
    bone_loft('close_cuff.'+side, 'forearm.'+side, [
        Sec(0.855, 0.073, 0.071, p=2.8), Sec(0.875, 0.080, 0.078, p=2.8),
        Sec(0.925, 0.078, 0.076, p=2.8), Sec(0.940, 0.071, 0.069, p=2.8),
    ], 'steel_dark', segments=20, cap=0, subsurf=0, smooth=False)


def wing(wing_axes, segment_length, curve):
    # Recessed hinge, aligned with the rounded mount behind the left ear.
    center = Vector((0.20, 0.175, 1.575))
    axis = Vector((-0.46, -0.88, 0.18)).normalized()
    for label, material, r, a, b in (
        ('seat', 'undersuit', 0.048, 0.031, 0.063),
        ('race', 'steel_dark', 0.041, 0.061, 0.070),
        ('cap', 'armor_dark', 0.034, 0.069, 0.075),
        ('pin', 'steel', 0.016, 0.074, 0.077),
    ):
        band('close_pivot_'+label, 'wing_root', material,
             center+axis*a, center+axis*b, r, r, segments=12 if label != 'pin' else 6)
    for index in range(3):
        origin, u, v, normal = wing_axes(index)
        bone = f'wing_{index+1}'
        length = segment_length(index)
        # Mirror the same chasing on the two faces. As the wing rolls over
        # in the greeting, both faces show the chevrons converging on its tip.
        for side in (1, -1):
            def surface(x, y, h):
                depth = index*0.03 - curve*(x-0.06)**2 + side*(0.014+h)
                return origin + u*x + v*y + normal*depth
            def line(label, points, material, depth):
                prefix = 'close_' if index > 0 else ''
                panel(f'{prefix}{bone}_{side}_{label}', surface, points, material, bone, depth, crown=0)
            # The spine already runs at u=.04 to .056. Let two flutes
            # run alongside it, ending short of the hinges.
            width = (0.19, 0.15, 0.114)[index]
            line('quill', [(0.074, 0.045), (width, length*0.32),
                           (0.075, length-0.046), (0.098, length*0.35)], 'armor_dark', 0.005)
            line('barb', [(0.027, 0.045), (0.022, length*0.64),
                          (-0.047, length*0.33)], 'armor_dark', 0.004)
            if index == 0:
                line('pin', [(0.134, 0.14), (0.160, 0.135), (0.103, 0.25)], 'trim', 0.008)


def build_game_armour(head, wing_axes, segment_length, wing_curve):
    with armour_layers():
        head_and_neck(head)
        cuirass()
        for side, sign in (('L', 1), ('R', -1)):
            arms(side, sign)
        wing(wing_axes, segment_length, wing_curve)
