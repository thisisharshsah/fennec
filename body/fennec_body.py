#!/usr/bin/env python3
"""
Fennec body, revision B1: the single source of the creature's mechanical design.

    python3 body/fennec_body.py        writes body/out/fennec_body.json

Everything else reads that JSON: body/check.py (collisions over the motion
range, tipping, servo torque, print bed fit), body/export.py (STEP files per
moving link and rendered views) and the Fusion script in body/fusion.

Frame, in mm, right handed: Y toward the viewer (the front), Z up, so +X is
the viewer's left (Fennec's own right). Origin on the desk under the pan axis.
"Left" and "right" in part names follow the app: ear_l is the ear on the
viewer's left, as FennecModelView draws it, so ear_l sits at +X.

Status of every number: published (from a datasheet or manual), estimated
(read off a drawing or photo, measure it), assumed (typical part, check the
one you buy) or nominal (our own design choice).
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')

P = dict(
    revision='B1 (first full body: screen face, board in the head, six servo joints)',
    # creature envelope
    head=dict(w=124.0, d=54.0, h=100.0, r=24.0, cap=8.0, wall=2.5, z0=100.0, front_y=44.1),
    torso=dict(w=66.0, y0=-10.0, y1=36.0, z0=26.0, z1=80.0, r=18.0, cap=6.0, wall=2.5, split_y=8.0),
    head_split_y=8.5,            # head front shell / back shell joint plane (front face of the chassis plate)
    # ST B-L475E-IOT01A, UM2153 Rev 5 figure 5 (published outline and holes), features estimated from figures 3 and 5
    board=dict(l=90.0, w=62.0, t=1.6, corner_r=3.0, hole_inset=3.5, hole_d=3.2, top_parts=10.4, bottom_parts=3.0,
               tof=(10.7, 4.5), mics=((80.2, 4.7), (80.2, 25.9)), mic_spacing=21.0, hts221=(17.5, 7.5),
               lps22hb=(70.9, 15.4), usb_otg_u=39.4, usb_stlink_u=73.2, btn_reset=(2.3, 33.5), btn_user=(2.3, 46.3),
               header_v=(6.87, 55.13), header_u=(28.0, 78.5)),
    board_u0_z=4.0,              # head-local height of the board's bottom edge (u = 0)
    board_top_y=-30.0,           # head-local y of the board's top surface (it faces forward)
    # 3.5 inch 480x320 SPI TFT (LCDwiki MSP3520 / MSP3526 class): assumed, check the module you buy
    display=dict(pcb=(98.0, 56.0, 1.6), glass=(85.0, 55.0, 2.4), active=(73.44, 48.96), z_center=54.0,
                 hole_inset=2.5, header_pins=14),
    visor=dict(w=98.0, h=56.5, t=2.0, r=6.0, z_center=54.75, visible=(94.0, 52.5, 12.0)),
    bezel=dict(w=104.0, h=61.5, r=16.0, depth=6.0, lip=2.0),
    tof_fov_deg=25.0,
    # TowerPro MG90S class micro servo: assumed nominal dimensions, measure one
    servo=dict(case=(22.8, 12.2, 22.7), boss_d=11.8, boss_h=4.0, spline_d=4.8, spline_h=3.3,
               tab_span=32.5, tab_t=2.5, tab_from_bottom=15.7, shaft_from_end=6.1, tab_hole_pitch=27.8,
               mass_g=13.4, stall_kgcm_4v8=1.8, stall_kgcm_6v=2.2),
    tilt_axis_z=124.7, ear_axis_z=180.0, joint_y=0.0, tail_axis=(-14.0, 52.0),
    limits=dict(pan=(-60.0, 60.0), tilt=(-20.0, 15.0), ear=(-45.0, 60.0), tail=(-40.0, 40.0)),
    pla_density=1.24, acrylic_density=1.19,
    bed=dict(bambu=(256.0, 256.0, 256.0)),
)

COLOURS = {
    'ivory': [250, 240, 220, 1.0], 'lilac': [168, 145, 217, 1.0], 'lilac_light': [204, 186, 250, 1.0],
    'lilac_glow': [204, 186, 250, 0.75], 'navy': [8, 12, 30, 1.0], 'smoke': [30, 34, 50, 0.55],
    'joint': [79, 69, 112, 1.0], 'cyan': [56, 217, 255, 1.0], 'pcb_green': [24, 92, 60, 1.0],
    'pcb_blue': [28, 64, 140, 1.0], 'proto': [200, 160, 90, 1.0], 'servo': [40, 60, 150, 1.0],
    'metal': [190, 190, 196, 1.0], 'black': [24, 24, 28, 1.0], 'white': [235, 235, 235, 1.0],
    'reserve': [255, 160, 60, 0.25], 'keepout': [230, 70, 70, 0.22],
}


# shape helpers
def box(o, s, op='add'):
    return dict(kind='box', origin=list(o), size=list(s), op=op)


def box2(a, b, op='add'):
    """Box from two opposite corners."""
    lo = [min(a[i], b[i]) for i in range(3)]
    hi = [max(a[i], b[i]) for i in range(3)]
    return box(lo, [hi[i] - lo[i] for i in range(3)], op)


def cyl(axis, center, span, d, op='add'):
    """Cylinder along axis. center: (x, y) for z, (y, z) for x, (x, z) for y."""
    return dict(kind='cyl', axis=axis, center=list(center), span=sorted(span), d=d, op=op)


def rbox(a, b, axis, r, cap=0.0, caps='both', op='add'):
    """Box from corners a, b with the edges parallel to `axis` rounded (r) and the
    edges of the end caps (faces normal to `axis`) filleted (cap)."""
    s = box2(a, b)
    return dict(kind='rbox', origin=s['origin'], size=s['size'], axis=axis, r=r, cap=cap, caps=caps, op=op)


def sphere(c, d, op='add'):
    return dict(kind='sphere', center=list(c), d=d, op=op)


def sweep_xz(y, pts, d, op='add'):
    """Round section of diameter d swept along a spline through pts (x, z) in the plane Y = y."""
    return dict(kind='sweep', plane='xz', at=y, points=[list(p) for p in pts], d=d, op=op)


def rot(shapes, axis, deg, about):
    for s in shapes:
        s['rot'] = dict(axis=axis, deg=deg, about=list(about))
    return shapes


def part(pid, name, link, group, colour, status, shapes, note='', mass_g=None, material=None,
         printed=False, allow=(), bed_note=''):
    p = dict(id=pid, name=name, link=link, group=group, colour=colour, status=status, note=note,
             shapes=shapes, allow=list(allow))
    if mass_g is not None:
        p['mass_g'] = mass_g
    if material:
        p['material'] = material
    if printed:
        p['printed'] = True
        p['bed_note'] = bed_note
    return p


AX = {'x': 0, 'y': 1, 'z': 2}


def servo_shapes(origin, h_dir, l_dir):
    """MG90S envelope. origin: top of the output boss on the shaft axis (where the spline starts).
    h_dir: direction the shaft points, e.g. '-x'. l_dir: direction from the shaft end of the case
    toward its far end, e.g. '-z'. Returns shapes for case, tabs, boss and spline."""
    sv = P['servo']
    L, W, H = sv['case']
    hs, ha = (1.0 if h_dir[0] == '+' else -1.0), h_dir[1]
    ls, la = (1.0 if l_dir[0] == '+' else -1.0), l_dir[1]
    wa = [a for a in 'xyz' if a not in (ha, la)][0]
    top = sv['boss_h'] + H                                    # boss top above the case bottom (26.7)

    def span(axis_sign, local_lo, local_hi, o):
        a, b = o + axis_sign * local_lo, o + axis_sign * local_hi
        return (min(a, b), max(a, b))

    def mk(h_lo, h_hi, l_lo, l_hi, w_lo, w_hi):
        lo, hi = [0.0] * 3, [0.0] * 3
        for axis, sign, a0, a1 in ((ha, hs, h_lo, h_hi), (la, ls, l_lo, l_hi), (wa, 1.0, w_lo, w_hi)):
            i = AX[axis]
            lo[i], hi[i] = span(sign, a0, a1, origin[i])
        return box2(lo, hi)

    e = sv['shaft_from_end']
    tab_over = (sv['tab_span'] - L) / 2.0
    tb = -top + sv['tab_from_bottom']
    shapes = [mk(-top, -sv['boss_h'], -e, L - e, -W / 2, W / 2),
              mk(tb, tb + sv['tab_t'], -e - tab_over, L - e + tab_over, -W / 2, W / 2)]

    def cyl_on_axis(h0, h1, d):
        i = AX[ha]
        a, b = origin[i] + hs * h0, origin[i] + hs * h1
        others = [origin[AX[c]] for c in 'xyz' if c != ha]
        return cyl(ha, others, (a, b), d)
    shapes.append(cyl_on_axis(-sv['boss_h'], 0.0, sv['boss_d']))
    shapes.append(cyl_on_axis(0.0, sv['spline_h'], sv['spline_d']))
    return shapes


def servo_tab_holes(origin, h_dir, l_dir):
    """Centres of the two tab screw holes (global), for mounts."""
    sv = P['servo']
    L = sv['case'][0]
    e = sv['shaft_from_end']
    mid_l = (L - 2 * e) / 2.0                         # case centre along l, from the shaft
    hs = 1.0 if h_dir[0] == '+' else -1.0
    ls = 1.0 if l_dir[0] == '+' else -1.0
    top = sv['boss_h'] + sv['case'][2]
    th = -top + sv['tab_from_bottom'] + sv['tab_t'] / 2.0
    out = []
    for dl in (mid_l - sv['tab_hole_pitch'] / 2.0, mid_l + sv['tab_hole_pitch'] / 2.0):
        c = list(origin)
        c[AX[h_dir[1]]] += hs * th
        c[AX[l_dir[1]]] += ls * dl
        out.append(c)
    return out


# the body
def build():
    H, T, B, D = P['head'], P['torso'], P['board'], P['display']
    parts, links = [], []
    hz0, hfy = H['z0'], H['front_y']
    hz1, hby = hz0 + H['h'], hfy - H['d']
    hx = H['w'] / 2.0
    w = H['wall']

    def hy(y_local):                       # head-local y (front face = 0, back negative) to global Y
        return hfy + y_local

    def bz(u):                             # board u (along its 90 mm length) to global Z
        return hz0 + P['board_u0_z'] + u

    def bx(v):                             # board v (along its 62 mm width) to global X; board centred, v = 0 at +X (viewer's left)
        return B['w'] / 2.0 - v

    tilt_z, ear_z, jy = P['tilt_axis_z'], P['ear_axis_z'], P['joint_y']
    lim = P['limits']
    links += [
        dict(id='body', name='Body (fixed)', parent=None),
        dict(id='neck', name='Neck (pan)', parent='body',
             joint=dict(axis='-z', origin=[0.0, 0.0, 0.0], limits=list(lim['pan']), firmware='pan', channel=2,
                        sign_note='positive pan turns the face to the viewer\'s left, as the app draws it')),
        dict(id='head', name='Head (tilt)', parent='neck',
             joint=dict(axis='x', origin=[0.0, jy, tilt_z], limits=list(lim['tilt']), firmware='tilt', channel=3,
                        sign_note='positive tilt lifts the face')),
        dict(id='ear_l', name='Ear left (viewer)', parent='head',
             joint=dict(axis='-x', origin=[hx, jy, ear_z], limits=list(lim['ear']), firmware='ear_l', channel=0,
                        sign_note='positive perks the ear forward')),
        dict(id='ear_r', name='Ear right (viewer)', parent='head',
             joint=dict(axis='-x', origin=[-hx, jy, ear_z], limits=list(lim['ear']), firmware='ear_r', channel=1,
                        sign_note='positive perks the ear forward')),
        dict(id='tail', name='Tail', parent='body',
             joint=dict(axis='y', origin=[P['tail_axis'][0], T['y0'], P['tail_axis'][1]], limits=list(lim['tail']),
                        firmware='tail', channel=4)),
    ]

    # ============================ HEAD ============================
    split = P['head_split_y']
    outer = rbox((-hx, hby, hz0), (hx, hfy, hz1), 'y', H['r'], H['cap'])
    inner = rbox((-hx + w, hby + w, hz0 + w), (hx - w, hfy - w, hz1 - w), 'y', H['r'] - w, H['cap'] - w, op='cut')
    vz = hz0 + P['visor']['z_center']
    bez = P['bezel']
    tof_x, tof_z = bx(B['tof'][1]), bz(B['tof'][0])
    tof_y0 = hy(P['board_top_y']) + 1.5                       # just in front of the sensor face
    # stepped ToF bore, every step outside the 25 degree cone
    half = math.tan(math.radians(P['tof_fov_deg'] / 2.0))
    cone_r = lambda y: 1.2 + (y - (hy(P['board_top_y']) + 1.0)) * half
    steps = [(tof_y0, hy(-20.0), 8.0, 12.0), (hy(-20.0), hy(-10.0), 11.0, 16.0), (hy(-10.0), hfy - w, 15.0, 17.6)]
    for y0, y1, di, do in steps:
        assert di / 2.0 > cone_r(y1) - 0.15, ('ToF bore step clips the cone', y1, di, cone_r(y1))
    mic_ys = hy(P['board_top_y']) + 4.0
    mic_xs = [bx(m[1]) for m in B['mics']]
    mic_z = bz(B['mics'][0][0])
    btn_user = (bx(B['btn_user'][1]), bz(B['btn_user'][0]))
    btn_reset = (bx(B['btn_reset'][1]), bz(B['btn_reset'][0]))
    usb_y = hy(P['board_top_y']) + 1.3

    head_common = [outer, inner]
    # bezel opening, ToF window, plunger holes, USB openings, mic holes, bottom openings
    front_cuts = [
        rbox((-bez['w'] / 2 - 0.2, hfy - bez['depth'] - 0.2, vz - bez['h'] / 2 - 0.2), (bez['w'] / 2 + 0.2, hfy + 1, vz + bez['h'] / 2 + 0.2),
             'y', bez['r'] + 0.2, op='cut'),
        cyl('y', (tof_x, tof_z), (hfy - w - 1, hfy + 1), steps[-1][2], op='cut'),
        cyl('y', (-tof_x, tof_z), (hfy - w - 1, hfy + 1), steps[-1][2], op='cut'),
        cyl('y', (tof_x, tof_z), (hfy - 0.6, hfy + 1), 18.6, op='cut'),
        cyl('y', (-tof_x, tof_z), (hfy - 0.6, hfy + 1), 18.6, op='cut'),
        cyl('y', btn_user, (hfy - w - 1, hfy + 1), 4.6, op='cut'),
        cyl('y', btn_reset, (hfy - w - 1, hfy + 1), 2.2, op='cut'),
    ]
    port_z = bz(B['usb_stlink_u'])
    port_y = usb_y + 3.0
    front_cuts.append(rbox((-hx - 1, port_y - 4.25, port_z - 1.75), (-hx + w + 1, port_y + 4.25, port_z + 1.75), 'x', 1.0, op='cut'))
    for dy_ in (-10.0, 10.0):
        front_cuts.append(cyl('x', (port_y + dy_, port_z), (-hx - 1, -hx + w + 1), 2.2, op='cut'))
    for mx in mic_xs:
        front_cuts.append(cyl('z', (mx, mic_ys), (hz1 - w - 1, hz1 + 1), 2.2, op='cut'))
    # yoke arm notches and the neck cable opening in the head floor
    arm_x = [(-22.8, -18.8), (14.6, 18.6)]
    floor_cuts = [box2((x0 - 0.6, -13.0, hz0 - 1), (x1 + 0.6, 14.5, hz0 + 10.5), 'cut') for x0, x1 in arm_x]
    floor_cuts.append(box2((-12.0, -8.0, hz0 - 1), (10.0, 5.0, hz0 + w + 0.6), 'cut'))
    vent_cuts = [box2((x, hy(-27.0), hz0 - 1), (x + 2.0, hy(-12.0), hz0 + w + 0.6), 'cut') for x in (-16.0, -11.0, -6.0, 5.0, 10.0)]

    # ToF tunnel tube, plunger guides and display carrier bosses belong to the front shell
    front_adds = []
    for y0, y1, di, do in steps:
        front_adds.append(cyl('y', (tof_x, tof_z), (y0, y1), do))
    for (gx, gz) in (btn_user, btn_reset):
        front_adds.append(cyl('y', (gx, gz), (hy(-12.0), hfy - w + 0.1), 8.0))
    car_y = (hy(-D['pcb'][2] - 6.7 - 2.5), hy(-D['pcb'][2] - 6.7))          # carrier bar behind the display PCB
    for sx in (-1, 1):
        for cz in (hz0 + D['z_center'] - 25.0, hz0 + D['z_center'] + 25.0):
            front_adds.append(box2((sx * (hx - w + 0.1), car_y[0] - 3.0, cz - 4.0), (sx * (hx - w - 4.5), car_y[0], cz + 4.0)))
    front_bores = []
    for i, (y0, y1, di, do) in enumerate(steps):
        front_bores.append(cyl('y', (tof_x, tof_z), (y0 - (0.5 if i == 0 else 0.0), y1 + 0.6), di, op='cut'))
    for (gx, gz), d in ((btn_user, 4.4), (btn_reset, 4.4)):
        front_bores.append(cyl('y', (gx, gz), (hy(-13.0), hfy - w + 0.2), d, op='cut'))
    for sx in (-1, 1):
        for cz in (hz0 + D['z_center'] - 25.0, hz0 + D['z_center'] + 25.0):
            front_bores.append(cyl('y', (sx * (hx - w - 2.3), cz), (car_y[0] - 4.0, car_y[0] + 0.5), 2.2, op='cut'))

    parts.append(part('head_front', 'Head front shell (face, ToF window, buttons, USB ports)', 'head', 'shell', 'ivory',
                      'nominal', head_common + front_adds + front_cuts + floor_cuts + vent_cuts + front_bores +
                      [box2((-hx - 5, split, hz0 - 5), (hx + 5, hfy + 5, hz1 + 5), 'keep')],
                      material='PLA or PETG, ivory', printed=True,
                      bed_note='face down; tree supports under the front fillet and the bezel opening top',
                      note='stepped ToF bore keeps the 25 degree cone clear; two mic holes on top; USB port on the viewer\'s right side'))

    for k, (dx_, nm) in enumerate(((tof_x, 'ToF window (nose)'), (-tof_x, 'vent'))):
        parts.append(part('dot_rim_%d' % k, 'Face dot rim: %s' % nm, 'head', 'shell', 'joint', 'nominal',
                          [cyl('y', (dx_, tof_z), (hfy - 0.6, hfy + 0.6), 18.4), cyl('y', (dx_, tof_z), (hfy - 1, hfy + 1), 15.0, op='cut')],
                          material='PLA, dark lilac', printed=True, bed_note='flat', allow=['head_front'],
                          note='glued into a shallow seat; the ToF needs the 15 mm opening clear'))
    # what the firmware will draw on the screen (render and Fusion only, no mass)
    fy = hy(-6.7 + D['glass'][2]) + 0.02
    ez = hz0 + D['z_center'] + 6.0
    for k, sx_ in enumerate((1.0, -1.0)):
        parts.append(part('screen_eye_%d' % k, 'Screen: eye (drawn by the firmware)', 'head', 'screen', 'cyan', 'nominal',
                          [rbox((sx_ * 22.0 - 7.0, fy, ez - 12.5), (sx_ * 22.0 + 7.0, fy + 0.25, ez + 12.5), 'y', 6.9)],
                          mass_g=0.0, allow=['display', 'display_active', 'visor']))
        parts.append(part('screen_cheek_%d' % k, 'Screen: cheek (cheek colour from the mood)', 'head', 'screen', 'lilac_light', 'nominal',
                          [rbox((sx_ * 31.0 - 5.0, fy, ez - 21.0), (sx_ * 31.0 + 5.0, fy + 0.25, ez - 17.0), 'y', 1.9)],
                          mass_g=0.0, allow=['display', 'display_active', 'visor']))
    smile = [(-9.0 + 18.0 * t / 10.0, ez - 17.0 - 4.5 * math.sin(math.pi * t / 10.0)) for t in range(11)]
    parts.append(part('screen_smile', 'Screen: smile', 'head', 'screen', 'cyan', 'nominal', [sweep_xz(fy + 0.12, smile, 2.2)],
                      mass_g=0.0, allow=['display', 'display_active', 'visor']))
    # chassis plate inside the back shell: carries the board, the three head servos and the PCA9685
    plate_y = (hy(-37.6), hy(-35.6))
    plate = rbox((-hx + w + 0.2, plate_y[0], hz0 + w + 0.2), (hx - w - 0.2, plate_y[1], hz1 - w - 0.2), 'y', H['r'] - w - 0.2)
    back_adds = [plate]
    back_cuts = []
    # arm notches through the plate bottom (the arms swing forward when the head tilts back)
    for x0, x1 in arm_x:
        back_cuts.append(box2((x0 - 0.8, plate_y[0] - 1, hz0), (x1 + 0.8, plate_y[1] + 1, hz0 + 16.0), 'cut'))
    back_cuts.append(cyl('y', (12.0, 150.0), (plate_y[0] - 1, plate_y[1] + 1), 10.0, op='cut'))        # I2C and power to the board
    back_cuts.append(cyl('y', (-30.0, 112.0), (plate_y[0] - 1, plate_y[1] + 1), 9.0, op='cut'))       # servo leads
    # board standoffs on the plate front face
    holes_uv = [(B['hole_inset'], B['hole_inset']), (B['l'] - B['hole_inset'], B['hole_inset']),
                (B['hole_inset'], B['w'] - B['hole_inset']), (B['l'] - B['hole_inset'], B['w'] - B['hole_inset'])]
    board_back = hy(P['board_top_y'] - B['t'])
    for u, v in holes_uv:
        back_adds.append(cyl('y', (bx(v), bz(u)), (plate_y[1] - 0.1, board_back), 6.0))
        back_cuts.append(cyl('y', (bx(v), bz(u)), (plate_y[1], board_back + 0.1), 2.5, op='cut'))

    # servos in the head: ears (shaft outward along X, case hanging down) and tilt (shaft toward -X)
    so = P['servo']
    ear_origin = {'l': [52.5, jy, ear_z], 'r': [-52.5, jy, ear_z]}
    tilt_origin = [-14.0, jy, tilt_z]
    head_servos = [('servo_ear_l', 'Ear servo left MG90S', ear_origin['l'], '+x', '-z', 0),
                   ('servo_ear_r', 'Ear servo right MG90S', ear_origin['r'], '-x', '-z', 1),
                   ('servo_tilt', 'Head tilt servo MG90S', tilt_origin, '-x', '-z', 3)]
    for sid, name, o, hd, ld, ch in head_servos:
        parts.append(part(sid, name + ' (PCA9685 channel %d)' % ch, 'head', 'servo', 'servo', 'assumed',
                          servo_shapes(o, hd, ld), mass_g=so['mass_g'],
                          note='nominal MG90S envelope; screwed through its tabs into the rib on the chassis plate'))
        # mount rib in the plane of the tabs, on the case-bottom side of the tabs, with a window for the case
        top = so['boss_h'] + so['case'][2]
        hs = 1.0 if hd[0] == '+' else -1.0
        tab_face = o[0] + hs * (-top + so['tab_from_bottom'])           # tab face toward the case bottom
        rx = sorted((tab_face, tab_face - hs * 3.0))
        l_lo = o[2] - (so['case'][0] - so['shaft_from_end']) - (so['tab_span'] - so['case'][0]) / 2.0 - 0.5
        l_hi = o[2] + so['shaft_from_end'] + (so['tab_span'] - so['case'][0]) / 2.0 + 0.5
        back_adds.append(box2((rx[0], -so['case'][1] / 2 - 0.5, max(l_lo, hz0 + w)), (rx[1], plate_y[0] + 0.1, min(l_hi, hz1 - w))))
        back_cuts.append(box2((rx[0] - 1, -so['case'][1] / 2 - 0.3, o[2] - (so['case'][0] - so['shaft_from_end']) - 0.3),
                              (rx[1] + 1, so['case'][1] / 2 + 0.3, o[2] + so['shaft_from_end'] + 0.3), 'cut'))
        for hc in servo_tab_holes(o, hd, ld):
            back_cuts.append(cyl('x', (hc[1], hc[2]), (rx[0] - 1, rx[1] + 1), 1.8, op='cut'))
    # tilt idler boss on the far side of the tilt servo
    idler_x = (12.9, 14.2)
    back_adds.append(box2((idler_x[0], -4.0, tilt_z - 5.0), (idler_x[1], plate_y[0] + 0.1, tilt_z + 5.0)))
    back_adds.append(cyl('x', (jy, tilt_z), idler_x, 9.0))
    back_cuts.append(cyl('x', (jy, tilt_z), (idler_x[0] - 1, idler_x[1] + 1), 3.2, op='cut'))
    # PCA9685 standoffs on the plate back face
    pca_z = (136.5, 161.9)
    pca_y = (hy(-37.6) - 2.0 - 1.6, hy(-37.6) - 2.0)
    for sx in (-1, 1):
        for zz in (pca_z[0] + 3.0, pca_z[1] - 3.0):
            back_adds.append(cyl('y', (sx * 28.25, zz), (pca_y[1], plate_y[0] + 0.1), 5.0))
    # ear axle holes in the side walls
    for sx in (-1, 1):
        back_cuts.append(cyl('x', (jy, ear_z), (sx * (hx - w - 1.0), sx * (hx + 1.0)), 6.6, op='cut'))
    parts.append(part('head_back', 'Head back shell with chassis plate (board, servos, PCA9685)', 'head', 'shell', 'ivory',
                      'nominal', head_common + back_adds + back_cuts + floor_cuts +
                      [box2((-hx - 5, hby - 5, hz0 - 5), (hx + 5, split, hz1 + 5), 'keep')],
                      material='PETG, ivory (structural)', printed=True,
                      bed_note='back face down; the plate is a bridge over the servo bay, supports inside the shell',
                      allow=['servo_ear_l', 'servo_ear_r', 'servo_tilt'],
                      note='the plate is the head chassis; front shell screws to it with 4 M2.5'))

    # bezel and visor
    vis = P['visor']
    bz_y0 = hfy - bez['depth']
    parts.append(part('bezel', 'Screen bezel (lilac rim)', 'head', 'shell', 'lilac', 'nominal',
                      [rbox((-bez['w'] / 2, bz_y0, vz - bez['h'] / 2), (bez['w'] / 2, hfy, vz + bez['h'] / 2), 'y', bez['r'], 1.2, caps='max'),
                       rbox((-vis['visible'][0] / 2, bz_y0 - 1, vz - vis['visible'][1] / 2), (vis['visible'][0] / 2, hfy + 1, vz + vis['visible'][1] / 2),
                            'y', vis['visible'][2], op='cut'),
                       rbox((-vis['w'] / 2 - 0.3, bz_y0 - 1, vz - vis['h'] / 2 - 0.3), (vis['w'] / 2 + 0.3, hfy - bez['lip'], vz + vis['h'] / 2 + 0.3),
                            'y', vis['r'] + 0.3, op='cut')],
                      material='PLA, lilac', printed=True, bed_note='lip face down',
                      note='holds the smoked visor in its rebate; glue or friction fit into the front shell'))
    parts.append(part('visor', 'Visor, 2 mm smoked grey acrylic', 'head', 'face', 'smoke', 'nominal',
                      [rbox((-vis['w'] / 2, hfy - bez['lip'] - vis['t'], vz - vis['h'] / 2), (vis['w'] / 2, hfy - bez['lip'], vz + vis['h'] / 2), 'y', vis['r'])],
                      mass_g=round(vis['w'] * vis['h'] * vis['t'] / 1000.0 * P['acrylic_density'], 1),
                      note='laser or hand cut; dark tint hides the LCD border so the face reads as glass'))

    # display module
    dz = hz0 + D['z_center']
    d_pcb_y = (hy(-6.7 - D['pcb'][2]), hy(-6.7))
    d_glass_y = (hy(-6.7), hy(-6.7 + D['glass'][2]))
    dshapes = [box2((-D['pcb'][0] / 2, d_pcb_y[0], dz - D['pcb'][1] / 2), (D['pcb'][0] / 2, d_pcb_y[1], dz + D['pcb'][1] / 2)),
               box2((-D['glass'][0] / 2, d_glass_y[0], dz - D['glass'][1] / 2), (D['glass'][0] / 2, d_glass_y[1], dz + D['glass'][1] / 2)),
               box2((-D['pcb'][0] / 2, hy(-14.0), dz - 18.0), (-D['pcb'][0] / 2 + 4.0, d_pcb_y[0], dz + 18.0))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            dshapes.append(cyl('y', (sx * (D['pcb'][0] / 2 - D['hole_inset']), dz + sz * (D['pcb'][1] / 2 - D['hole_inset'])),
                               (d_pcb_y[0] - 1, d_pcb_y[1] + 1), 3.0, op='cut'))
    parts.append(part('display', '3.5 inch SPI TFT 480x320 (ST7796S or ILI9488)', 'head', 'face', 'black', 'assumed', dshapes, mass_g=40.0,
                      note='LCDwiki MSP3520/MSP3526 class module; pin header on the viewer\'s left end, wired to the face shield'))
    parts.append(part('display_active', 'Display active area (eyes, smile, cheeks are drawn here)', 'head', 'face', 'navy', 'assumed',
                      [box2((-D['active'][0] / 2, d_glass_y[1] - 0.05, dz - D['active'][1] / 2), (D['active'][0] / 2, d_glass_y[1], dz + D['active'][1] / 2))],
                      mass_g=0.0, allow=['display']))
    for i, cz in enumerate((dz - 25.0, dz + 25.0)):
        parts.append(part('display_bar_%d' % i, 'Display carrier bar %d' % (i + 1), 'head', 'shell', 'ivory', 'nominal',
                          [box2((-hx + w + 0.5, car_y[0], cz - 2.0), (hx - w - 0.5, car_y[1], cz + 2.0)),
                           cyl('y', (-(hx - w - 2.3), cz), (car_y[0] - 1, car_y[1] + 1), 2.6, op='cut'),
                           cyl('y', ((hx - w - 2.3), cz), (car_y[0] - 1, car_y[1] + 1), 2.6, op='cut')],
                          material='PETG', printed=True, bed_note='flat',
                          note='presses the display glass against the visor; M2 screws into the shell bosses'))

    # the board, portrait, top side facing forward
    by0, by1 = hy(P['board_top_y'] - B['t']), hy(P['board_top_y'])
    bshapes = [rbox((bx(B['w']), by0, bz(0.0)), (bx(0.0), by1, bz(B['l'])), 'y', B['corner_r'])]
    for u, v in holes_uv:
        bshapes.append(cyl('y', (bx(v), bz(u)), (by0 - 1, by1 + 1), B['hole_d'], op='cut'))
    parts.append(part('board', 'ST B-L475E-IOT01A (90 x 62, portrait, top side forward)', 'head', 'electronics', 'pcb_blue', 'published',
                      bshapes, mass_g=32.0,
                      note='outline and holes from UM2153 fig. 5; mic pair horizontal, so sound_dir becomes true left/right of the face'))
    feats = []
    # Arduino female headers (two columns in portrait)
    for hv in B['header_v']:
        feats.append(box2((bx(hv) - 1.27, by1, bz(B['header_u'][0])), (bx(hv) + 1.27, by1 + 8.5, bz(B['header_u'][1]))))
    # modules and parts that matter for the shell
    feats.append(box2((bx(54.0), by1, bz(12.0)), (bx(24.0), by1 + 2.2, bz(26.5))))           # Wi-Fi module can (estimated)
    feats.append(box2((bx(21.7), by1, bz(80.3)), (bx(12.4), by1 + 2.0, bz(89.7))))           # BLE module
    feats.append(box2((bx(53.2), by1, bz(80.3)), (bx(41.7), by1 + 2.5, bz(89.7))))           # sub-GHz module
    for u in (B['usb_otg_u'], B['usb_stlink_u']):
        feats.append(box2((bx(B['w']) - 1.0, by1, bz(u) - 3.8), (bx(B['w']) + 5.0, by1 + 2.6, bz(u) + 3.8)))
    for bu, bv in (B['btn_user'], B['btn_reset']):
        feats.append(box2((bx(bv) - 3.0, by1, bz(bu) - 2.3 + 0.5), (bx(bv) + 3.0, by1 + 5.0, bz(bu) + 3.7)))
    parts.append(part('board_parts', 'Board top-side parts that matter: headers, radio modules, USB, buttons', 'head', 'electronics',
                      'black', 'estimated', feats, mass_g=0.0, allow=['board'],
                      note='positions read from UM2153 figures 3 and 5; measure before printing the front shell'))
    sens = [box2((tof_x - 2.2, by1, tof_z - 1.2), (tof_x + 2.2, by1 + 1.0, tof_z + 1.2))]
    for mx in mic_xs:
        sens.append(box2((mx - 1.5, by1, mic_z - 2.0), (mx + 1.5, by1 + 1.0, mic_z + 2.0)))
    sens.append(box2((bx(B['hts221'][1]) - 1.0, by1, bz(B['hts221'][0]) - 1.0), (bx(B['hts221'][1]) + 1.0, by1 + 0.9, bz(B['hts221'][0]) + 1.0)))
    parts.append(part('board_sensors', 'VL53L0X ToF (nose), MP34DT01 mics 21 mm apart, HTS221', 'head', 'electronics', 'cyan', 'estimated',
                      sens, mass_g=0.0, allow=['board']))
    parts.append(part('board_underside', 'Board underside parts (ST-LINK side), 3 mm envelope', 'head', 'keepout', 'keepout', 'estimated',
                      [box2((bx(B['w'] - 1.5), by0 - B['bottom_parts'], bz(6.0)), (bx(1.5), by0, bz(B['l'] - 6.0)))],
                      mass_g=0.0, allow=['board', 'head_back']))
    parts.append(part('usb_pigtail', 'Micro USB pigtail: ST-LINK port to a panel socket in the left side', 'head', 'keepout', 'reserve', 'assumed',
                      [box2((-hx + w, by1 - 1.5, port_z - 7.0), (bx(B['w']), port_y + 7.5, port_z + 7.0))], mass_g=6.0,
                      allow=['board_parts', 'head_front'],
                      note='flashing and serial without opening the head; panel socket with two M2 ears'))
    # face shield: proto board on the Arduino headers carrying the display and I2C wiring
    sh_y = (by1 + 11.0, by1 + 12.6)
    parts.append(part('face_shield', 'Face shield: proto board on the Arduino headers (display SPI, I2C, power)', 'head', 'electronics',
                      'proto', 'nominal',
                      [box2((bx(60.0), sh_y[0], bz(26.0)), (bx(2.0), sh_y[1], bz(76.0)))], mass_g=8.0,
                      note='male pins into CN1 to CN4; wires soldered flat on top; 3 mm left for wiring to the display'))
    parts.append(part('wiring_head', 'Wiring space between shield and display', 'head', 'keepout', 'reserve', 'nominal',
                      [box2((bx(58.0), sh_y[1], bz(28.0)), (bx(4.0), hy(-14.0) - 0.3, bz(74.0)))], mass_g=8.0,
                      allow=['face_shield']))
    # PCA9685 behind the plate, leads soldered straight on (no header pins, saves 20 mm)
    parts.append(part('pca9685', 'PCA9685 16 channel servo driver (Adafruit 815 size), no headers', 'head', 'electronics', 'pcb_blue',
                      'assumed', [box2((-31.25, pca_y[0], pca_z[0]), (31.25, pca_y[1], pca_z[1])),
                                  box2((-29.0, pca_y[0] - 2.5, pca_z[0] + 2.0), (29.0, pca_y[0], pca_z[1] - 2.0))],
                      mass_g=9.0, note='I2C1 on the Arduino header (D14/D15), address 0x40; servo leads soldered to the pads'))
    # mic ducts: from each mic port up to a hole in the head top
    mshapes = []
    for mx in mic_xs:
        mshapes.append(box2((mx - 3.2, by1 + 1.2, mic_z - 1.5), (mx + 3.2, mic_ys + 2.6, hz1 - w + 0.1)))
        mshapes.append(cyl('z', (mx, mic_ys), (mic_z, hz1 - w + 0.5), 2.2, op='cut'))
        mshapes.append(cyl('y', (mx, mic_z), (by1 + 1.0, mic_ys), 2.2, op='cut'))
    parts.append(part('mic_ducts', 'Mic ducts: board mics to two holes on top of the head', 'head', 'shell', 'ivory', 'nominal',
                      mshapes, material='PLA, any colour', printed=True, bed_note='standing',
                      note='equal length ducts keep the 21 mm time difference; foam ring on each mic',
                      allow=['head_front']))
    # plungers for the user (setup) button and reset
    parts.append(part('plunger_user', 'Setup button plunger (blue user button)', 'head', 'shell', 'lilac', 'nominal',
                      [cyl('y', btn_user, (by1 + 5.3, hfy + 0.8), 4.0), cyl('y', btn_user, (hy(-14.0), hy(-12.5)), 6.0)],
                      material='PLA', printed=True, bed_note='standing', note='hold at boot for Bluetooth setup mode'))
    parts.append(part('plunger_reset', 'Reset plunger (pin hole on the face)', 'head', 'shell', 'ivory', 'nominal',
                      [cyl('y', btn_reset, (by1 + 5.3, hfy - w - 0.2), 4.0), cyl('y', btn_reset, (hy(-14.0), hy(-12.5)), 6.0)],
                      material='PLA', printed=True, bed_note='standing'))
    parts.append(part('idler_pin', 'Tilt idler pin, M3 shoulder screw', 'neck', 'hardware', 'metal', 'nominal',
                      [cyl('x', (jy, tilt_z), (idler_x[0] + 0.05, arm_x[1][1] + 0.5), 3.0)], mass_g=1.0, allow=['head_back', 'yoke']))

    # ============================ NECK (pan) ============================
    pan_o = [0.0, 0.0, 81.0]
    parts.append(part('servo_pan', 'Pan servo MG90S (PCA9685 channel 2)', 'body', 'servo', 'servo', 'assumed',
                      servo_shapes(pan_o, '+z', '+x'), mass_g=so['mass_g'],
                      note='hangs from pads under the torso top; carries the whole head on its bearing'))
    parts.append(part('horn_pan', 'Pan servo disc horn', 'neck', 'hardware', 'white', 'assumed',
                      [cyl('z', (0, 0), (pan_o[2] + 0.3, pan_o[2] + 2.0), 7.0), cyl('z', (0, 0), (pan_o[2] + 2.0, pan_o[2] + 4.0), 20.0)],
                      mass_g=1.0, allow=['servo_pan']))
    base_z = (pan_o[2] + 4.0, pan_o[2] + 7.0)
    yoke = [cyl('z', (0, 0), base_z, 36.0), cyl('z', (0, 0), (base_z[1] - 0.1, base_z[1] + 1.0), 36.0),
            cyl('z', (0, 0), (base_z[1], base_z[1] + 1.5), 31.0, op='cut'),
            box2((arm_x[0][0], -4.0, base_z[0]), (arm_x[1][1], 4.0, base_z[1]))]
    for x0, x1 in arm_x:
        yoke.append(box2((x0, -3.0, base_z[0]), (x1, 3.0, tilt_z)))
        yoke.append(cyl('x', (jy, tilt_z), (x0, x1), 6.0))
    yoke.append(cyl('x', (jy, tilt_z), (arm_x[1][0] - 0.5, arm_x[1][1] + 0.5), 3.2, op='cut'))
    parts.append(part('yoke', 'Neck yoke: collar on the pan horn and two posts to the tilt axis', 'neck', 'shell', 'joint', 'nominal', yoke,
                      material='PETG, lilac (structural)', printed=True, bed_note='collar down, posts standing',
                      allow=['horn_pan', 'horn_tilt', 'idler_pin'],
                      note='left post takes the tilt horn (2 screws), right post the M3 idler pin'))
    parts.append(part('horn_tilt', 'Tilt servo horn, screwed to the left yoke post', 'neck', 'hardware', 'white', 'assumed',
                      [cyl('x', (jy, tilt_z), (arm_x[0][1], tilt_origin[0] - so['spline_h']), 12.0)], mass_g=1.0,
                      allow=['servo_tilt', 'yoke']))

    # ============================ EARS ============================
    for side, sx, fin_h, splay in (('l', 1.0, 60.0, 8.0), ('r', -1.0, 50.0, 14.0)):
        lid = 'ear_' + side
        o = ear_origin[side]
        spline_end = o[0] + sx * so['spline_h']
        parts.append(part(lid + '_drive', 'Ear %s drive: spline adapter and 6 mm axle through the wall' % side, lid, 'shell', 'joint', 'nominal',
                          [cyl('x', (jy, ear_z), sorted((spline_end, spline_end + sx * 3.2)), 9.0),
                           cyl('x', (jy, ear_z), sorted((spline_end + sx * 3.2, sx * (hx + 0.5))), 6.0)],
                          material='PETG', printed=True, bed_note='standing on the adapter',
                          allow=['servo_ear_' + side, 'head_back']))
        parts.append(part(lid + '_hub', 'Ear %s hinge hub' % side, lid, 'shell', 'lilac', 'nominal',
                          [cyl('x', (jy, ear_z), sorted((sx * (hx + 0.5), sx * (hx + 5.0))), 18.0)],
                          material='PLA, lilac', printed=True, bed_note='flat', allow=[lid + '_drive', lid + '_fin']))
        fx0, fx1 = sorted((sx * (hx + 3.5), sx * (hx + 21.5)))
        fin = [rbox((fx0, jy - 5.0, ear_z - 12.0), (fx1, jy + 5.0, ear_z - 12.0 + fin_h), 'y', 8.9, 2.5)]
        panel = [rbox((fx0 + 2.5, jy + 4.0, ear_z + 10.0), (fx1 - 2.5, jy + 5.8, ear_z - 12.0 + fin_h - 5.0), 'y', 6.4)]
        pivot = [sx * (hx + 12.5), jy, ear_z]
        rot(fin, 'y', -sx * splay, pivot)
        rot(panel, 'y', -sx * splay, pivot)
        parts.append(part(lid + '_fin', 'Ear %s fin (fennec ear)' % side, lid, 'shell', 'ivory', 'nominal', fin,
                          material='PLA, ivory', printed=True, bed_note='flat, front face up',
                          note='splayed %d degrees outward; left taller than right as in the app art' % splay, allow=[lid + '_hub']))
        parts.append(part(lid + '_panel', 'Ear %s inner panel, translucent lilac' % side, lid, 'shell', 'lilac_light', 'nominal', panel,
                          material='PETG, translucent lilac', printed=True, bed_note='flat', allow=[lid + '_fin']))

    # ============================ TORSO ============================
    tx = T['w'] / 2.0
    tw = T['wall']
    t_outer = rbox((-tx, T['y0'], T['z0']), (tx, T['y1'], T['z1']), 'y', T['r'], T['cap'])
    t_inner = rbox((-tx + tw, T['y0'] + tw, T['z0'] + tw), (tx - tw, T['y1'] - tw, T['z1'] - tw), 'y', T['r'] - tw, T['cap'] - tw, op='cut')
    tail_o = [P['tail_axis'][0], T['y0'] - 0.5, P['tail_axis'][1]]
    t_cuts = [
        cyl('z', (0, 0), (T['z1'] - tw - 1, T['z1'] + 1), 13.0, op='cut'),                       # pan boss
        cyl('z', (-16.0, 8.0), (T['z1'] - tw - 1, T['z1'] + 1), 9.0, op='cut'),                  # neck cable
        cyl('y', (tail_o[0], tail_o[2]), (T['y0'] - 1, T['y0'] + tw + 1), 13.0, op='cut'),       # tail boss
        rbox((4.25, T['y0'] - 1, 34.5), (13.75, T['y0'] + tw + 1, 38.3), 'y', 1.5, op='cut'),    # USB-C power in
        cyl('y', (0.0, 68.0), (T['y1'] - tw - 1, T['y1'] + 1), 8.6, op='cut'),                   # chest light
    ]
    for dyy, dzz in ((0, 0), (5, 0), (-5, 0), (2.5, 4.3), (-2.5, 4.3), (2.5, -4.3), (-2.5, -4.3)):   # speaker grille, left side
        t_cuts.append(cyl('x', (13.0 + dyy, 52.0 + dzz), (-tx - 1, -tx + tw + 1), 2.2, op='cut'))
    for sx in (-1, 1):
        t_cuts.append(cyl('x', (13.0, 59.0), sorted((sx * (tx - tw - 1), sx * (tx + 1))), 4.2, op='cut'))    # arm pegs
    t_adds = []
    for hc in servo_tab_holes(pan_o, '+z', '+x'):
        t_adds.append(box2((hc[0] - 3.5, -5.5, hc[2] + 1.25), (hc[0] + 3.5, 5.5, T['z1'] - tw + 0.1)))
        t_cuts.append(cyl('z', (hc[0], hc[1]), (hc[2], T['z1'] - tw), 1.8, op='cut'))
    for hc in servo_tab_holes(tail_o, '-y', '-z'):
        t_adds.append(cyl('y', (hc[0], hc[2]), (T['y0'] + tw - 0.1, hc[1] - 1.25), 6.0))
        t_cuts.append(cyl('y', (hc[0], hc[2]), (T['y0'] + tw, hc[1] - 1.25 + 0.1), 1.8, op='cut'))
    for name, ylo, yhi, note, bed in (('torso_back', T['y0'] - 5, T['split_y'], 'pan and tail servo mounts, USB-C power in', 'back face down'),
                                      ('torso_front', T['split_y'], T['y1'] + 5, 'chest light window', 'front face down')):
        parts.append(part(name, 'Torso %s shell (%s)' % (name.split('_')[1], note), 'body', 'shell', 'lilac_light', 'nominal',
                          [t_outer, t_inner] + t_adds + t_cuts + [box2((-tx - 5, ylo, T['z0'] - 5), (tx + 5, yhi, T['z1'] + 5), 'keep')],
                          material='PLA, light lilac', printed=True, bed_note=bed,
                          allow=['servo_pan', 'servo_tail']))
    # ivory chest panel on the front, with the status light
    parts.append(part('chest_panel', 'Chest panel (ivory)', 'body', 'shell', 'ivory', 'nominal',
                      [rbox((-19.0, T['y1'], 36.0), (19.0, T['y1'] + 2.5, 60.0), 'y', 10.0, 1.2, caps='max')],
                      material='PLA, ivory', printed=True, bed_note='flat'))
    parts.append(part('chest_light', 'Chest status light: RGB LED behind a diffuser (PCA9685 ch 5 to 7)', 'body', 'face', 'cyan', 'nominal',
                      [cyl('y', (0.0, 68.0), (T['y1'] - tw - 3.0, T['y1'] + 1.0), 8.4), cyl('y', (0.0, 68.0), (T['y1'], T['y1'] + 1.6), 12.0)],
                      mass_g=2.0, allow=['torso_front'],
                      note='takes over the cheek LED channels: the cheeks are now drawn on the screen'))
    parts.append(part('servo_tail', 'Tail servo MG90S (PCA9685 channel 4)', 'body', 'servo', 'servo', 'assumed',
                      servo_shapes(tail_o, '-y', '-z'), mass_g=so['mass_g']))
    parts.append(part('usb_c_in', 'USB-C 5 V 3 A input breakout', 'body', 'electronics', 'black', 'assumed',
                      [box2((2.0, T['y0'] + tw, 32.0), (16.0, T['y0'] + tw + 3.0, 40.8))], mass_g=2.0))
    parts.append(part('power_board', 'Power distribution perfboard: 5 V bus, 1000 uF, fuse', 'body', 'electronics', 'proto', 'nominal',
                      [box2((-6.0, 0.0, T['z0'] + tw + 0.1), (14.0, 18.0, T['z0'] + tw + 1.7))], mass_g=6.0,
                      note='on the torso floor; 5 V from USB-C to the servo rail and the board'))
    parts.append(part('reserve_ear_chip', 'Reserve: ear chip XIAO ESP32S3 Sense (phase 2 product path)', 'body', 'reserve', 'reserve', 'reserve',
                      [box2((-9.0, 9.0, 62.0), (8.5, 30.0, 76.5))], mass_g=0.0))
    parts.append(part('reserve_speaker', 'Reserve: 20 x 15 mm micro speaker for the voice, behind the left grille', 'body', 'reserve', 'reserve', 'reserve',
                      [box2((-tx + tw + 0.1, 3.0, 44.5), (-tx + tw + 4.1, 23.0, 59.5))], mass_g=0.0))
    parts.append(part('reserve_battery', 'Reserve: 2S 1000 mAh pack and 5 V regulator (untethered)', 'body', 'reserve', 'reserve', 'reserve',
                      [box2((-24.0, 21.0, 32.0), (24.0, 30.0, 52.0))], mass_g=0.0))

    # arms (static) with shoulder caps
    for side, sx in (('l', -1.0), ('r', 1.0)):
        piv = [sx * 36.0, 13.0, 61.0]
        ax0, ax1 = sorted((sx * 34.5, sx * 51.5))
        arm = [rbox((ax0, 3.5, 33.0), (ax1, 22.5, 63.0), 'y', 8.4, 3.0)]
        cap = [rbox((ax0 + 0.8, 4.2, 33.0), (ax1 - 0.8, 21.8, 39.5), 'y', 6.0, 1.5)]
        rot(arm, 'y', sx * -22.0, piv)
        rot(cap, 'y', sx * -22.0, piv)
        parts.append(part('arm_' + side, 'Arm %s (static, pegged into the torso)' % side, 'body', 'shell', 'ivory', 'nominal', arm,
                          material='PLA, ivory', printed=True, bed_note='flat on its back', allow=['shoulder_' + side, 'wrist_' + side]))
        parts.append(part('wrist_' + side, 'Wrist cap %s' % side, 'body', 'shell', 'lilac', 'nominal', cap,
                          material='PLA, lilac', printed=True, bed_note='flat', allow=['arm_' + side]))
        parts.append(part('shoulder_' + side, 'Shoulder cap %s' % side, 'body', 'shell', 'joint', 'nominal',
                          [cyl('x', (13.0, 59.0), sorted((sx * 33.0, sx * 39.0)), 13.0), cyl('x', (13.0, 59.0), sorted((sx * 30.6, sx * 33.1)), 4.0)],
                          material='PLA, dark lilac', printed=True, bed_note='flat',
                          allow=['torso_back', 'torso_front', 'arm_' + side]))

    # feet: lilac soles with ballast pockets, ivory boots
    for side, sx in (('l', -1.0), ('r', 1.0)):
        fx0, fx1 = sorted((sx * 3.0, sx * 35.0))
        parts.append(part('sole_' + side, 'Sole %s with ballast pocket' % side, 'body', 'shell', 'lilac', 'nominal',
                          [rbox((fx0, -4.0, 0.0), (fx1, 38.0, 9.0), 'z', 11.0, 3.0, caps='max'),
                           cyl('z', ((fx0 + fx1) / 2.0, 20.0), (3.0, 9.1), 20.6, op='cut')],
                          material='PLA, lilac', printed=True, bed_note='bottom down',
                          note='a 20 x 6 mm steel disc (15 g) or stacked washers in each sole lower the centre of mass; rubber pads under'))
        parts.append(part('ballast_' + side, 'Ballast: steel disc 20 x 6 mm', 'body', 'hardware', 'metal', 'nominal',
                          [cyl('z', ((fx0 + fx1) / 2.0, 20.0), (3.0, 9.0), 20.0)], mass_g=15.0, allow=['sole_' + side]))
        parts.append(part('boot_' + side, 'Boot %s' % side, 'body', 'shell', 'ivory', 'nominal',
                          [rbox((fx0 + 1.0, -3.0, 9.0), (fx1 - 1.0, 37.0, 26.5), 'x', 8.5, 4.0)],
                          material='PLA, ivory', printed=True, bed_note='on its side',
                          allow=['sole_' + side, 'torso_back', 'torso_front']))
        parts.append(part('ankle_' + side, 'Ankle hinge %s (cosmetic)' % side, 'body', 'shell', 'joint', 'nominal',
                          [cyl('x', (11.0, 25.5), sorted((sx * 8.0, sx * 30.0)), 6.0)],
                          material='PLA, dark lilac', printed=True, bed_note='flat',
                          allow=['boot_' + side, 'torso_back', 'torso_front']))
        parts.append(part('boot_light_' + side, 'Boot light %s (cosmetic, optional LED)' % side, 'body', 'face', 'cyan', 'nominal',
                          [cyl('x', (17.0, 17.5), sorted((sx * 34.5, sx * 35.6)), 7.0)], mass_g=0.3, allow=['boot_' + side]))

    # ============================ TAIL ============================
    hub_y = (T['y0'] - 0.5 - so['spline_h'] - 5.0, T['y0'] - 0.5 - so['spline_h'] + 0.2)
    ty = sum(hub_y) / 2.0
    ax_, az_ = P['tail_axis']
    path = [(ax_ - dx, az_ + dz) for dx, dz in ((5.5, -1.5), (12, -4), (27, -3), (40, 5), (48, 17), (51, 30))]
    tip = path[-1]
    parts.append(part('tail_hub', 'Tail hub on the tail servo', 'tail', 'shell', 'joint', 'nominal',
                      [cyl('y', (ax_, az_), hub_y, 13.0)], material='PETG', printed=True, bed_note='flat',
                      allow=['servo_tail', 'tail_cable']))
    parts.append(part('tail_cable', 'Tail (curved cable)', 'tail', 'shell', 'lilac', 'nominal',
                      [sweep_xz(ty, path, 7.0)] + [sphere((x, ty, z), 9.0) for x, z in path[1:-1]],
                      material='PLA, lilac (print flat) or TPU', printed=True, bed_note='flat in the XZ plane',
                      allow=['tail_hub', 'tail_tip']))
    parts.append(part('tail_tip', 'Tail tip shell', 'tail', 'shell', 'ivory', 'nominal', [sphere((tip[0], ty, tip[1]), 11.0)],
                      material='PLA, ivory', printed=True, bed_note='with support', allow=['tail_cable', 'tail_beacon']))
    parts.append(part('tail_beacon', 'Tail tip beacon (translucent lilac)', 'tail', 'face', 'lilac_glow', 'nominal',
                      [sphere((tip[0] - 1.5, ty, tip[1] + 3.5), 7.5)], mass_g=0.5, allow=['tail_tip', 'tail_cable']))

    # outputs
    data = dict(revision=P['revision'], frame='X viewer right, Y front, Z up, mm; origin on the desk under the pan axis',
                parameters=P, colours=COLOURS, links=links, parts=parts)
    return data


def main():
    data = build()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'fennec_body.json')
    with open(path, 'w') as f:
        json.dump(data, f, indent=1)
    n_printed = sum(1 for p in data['parts'] if p.get('printed'))
    print('wrote %s: %d parts (%d printed), %d links' % (os.path.relpath(path), len(data['parts']), n_printed, len(data['links'])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
