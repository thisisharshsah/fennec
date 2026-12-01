#!/usr/bin/env python3
"""
Checks for the Fennec body, on real solids (CadQuery):

  1. collisions at rest, every part against every other part
  2. collisions through the motion range: each joint at both limits, and the
     pan and tilt corners together, moving links against everything else
  3. centre of mass against the feet (tipping margin and angle), at rest and
     with the head pitched to both tilt limits and panned to the side
  4. gravity torque on the tilt, ear and tail servos against the MG90S rating
  5. every printed part against the print bed

    python3 body/check.py          writes body/out/check_report.json

A clean report means the reference envelopes clear each other. It is not a
fit proof: the board feature positions and the display module are estimates
until they are measured on the real parts.
"""
import itertools
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cad  # noqa: E402

REPORT = os.path.join(HERE, 'out', 'check_report.json')
G = 9.81
TOL_MM3 = 0.5


def masses(data, solids):
    dens = data['parameters']['pla_density']
    out = {}
    for p in data['parts']:
        if 'mass_g' in p:
            out[p['id']] = float(p['mass_g'])
        elif p['group'] in ('keepout', 'reserve'):
            out[p['id']] = 0.0
        else:
            out[p['id']] = solids[p['id']].val().Volume() / 1000.0 * dens
    return out


def centre_of_mass(data, shapes, m, which=None):
    tot, acc = 0.0, [0.0, 0.0, 0.0]
    for p in data['parts']:
        if which and p['link'] not in which:
            continue
        mi = m[p['id']]
        if mi <= 0:
            continue
        c = shapes[p['id']].Center() if hasattr(shapes[p['id']], 'Center') else shapes[p['id']].val().Center()
        tot += mi
        for i, v in enumerate((c.x, c.y, c.z)):
            acc[i] += mi * v
    return tot, [a / tot for a in acc]


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def margin_inside(poly, q):
    """Smallest distance from q to the hull edges; negative if q is outside."""
    best = float('inf')
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ex, ey)
        d = ((q[0] - a[0]) * ey - (q[1] - a[1]) * ex) / L     # positive on the right of a->b
        best = min(best, -d)                                  # hull is counter clockwise: inside is on the left
    return best


def feet_polygon(data):
    pts = []
    for p in data['parts']:
        if not p['id'].startswith('sole_'):
            continue
        s = p['shapes'][0]
        x0, y0 = s['origin'][0], s['origin'][1]
        x1, y1 = x0 + s['size'][0], y0 + s['size'][1]
        r = s['r']
        for cx, cy, a0 in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)):
            for k in range(7):
                a = math.radians(a0 + k * 15)
                pts.append((round(cx + r * math.cos(a), 3), round(cy + r * math.sin(a), 3)))
    return hull(pts)


def poses(data):
    lim = {l['id']: l['joint']['limits'] for l in data['links'] if l.get('joint')}
    out = [('rest', {})]
    for lid, (lo, hi) in lim.items():
        out.append(('%s %+g' % (lid, lo), {lid: lo}))
        out.append(('%s %+g' % (lid, hi), {lid: hi}))
    for pa, ta in itertools.product(lim['neck'], lim['head']):
        out.append(('pan %+g tilt %+g' % (pa, ta), {'neck': pa, 'head': ta}))
    for ta, ea in itertools.product(lim['head'], lim['ear_l']):
        out.append(('tilt %+g ears %+g' % (ta, ea), {'head': ta, 'ear_l': ea, 'ear_r': ea}))
    for pa, tl in itertools.product(lim['neck'], lim['tail']):
        out.append(('pan %+g tail %+g' % (pa, tl), {'neck': pa, 'tail': tl}))
    return out


def moved_links(data, angles):
    """Links whose pose differs from rest (a link moves if it or any ancestor moved)."""
    out = set()
    for l in data['links']:
        if any(c['id'] in angles and abs(angles[c['id']]) > 1e-9 for c in cad.chain(data, l['id'])):
            out.add(l['id'])
    return out


def allowed(pa, pb):
    return pb['id'] in pa.get('allow', []) or pa['id'] in pb.get('allow', [])


def collisions(data, shapes, angles, only_moving):
    parts = data['parts']
    moved = moved_links(data, angles)
    boxes = {p['id']: cad.bbox(shapes[p['id']]) for p in parts}
    hits = []
    for pa, pb in itertools.combinations(parts, 2):
        if allowed(pa, pb):
            continue
        if only_moving and (pa['link'] in moved) == (pb['link'] in moved):
            continue
        if not cad.boxes_overlap(boxes[pa['id']], boxes[pb['id']]):
            continue
        v = cad.common_volume(shapes[pa['id']], shapes[pb['id']])
        if not (v < TOL_MM3):
            hits.append((pa['id'], pb['id'], round(v, 1)))
    return hits


def main():
    data = cad.load()
    warns = []
    solids = cad.build_all(data, warns.append)
    for w in warns:
        print('warning:', w)
    m = masses(data, solids)
    report = dict(revision=data['revision'], warnings=warns)

    # overall size
    rest = cad.posed(data, solids, {})
    allb = [cad.bbox(s) for s in rest.values()]
    lo = [min(b[i] for b in allb) for i in range(3)]
    hi = [max(b[i + 3] for b in allb) for i in range(3)]
    report['overall_mm'] = [round(hi[i] - lo[i], 1) for i in range(3)]
    report['mass_g'] = round(sum(m.values()), 1)
    print('Fennec body', data['revision'])
    print('overall %.0f W x %.0f D x %.0f H mm, %.0f g' % (tuple(report['overall_mm']) + (report['mass_g'],)))

    # 1 and 2: collisions
    coll = []
    for name, angles in poses(data):
        shapes = rest if not angles else cad.posed(data, solids, angles)
        hits = collisions(data, shapes, angles, only_moving=bool(angles))
        coll.append(dict(pose=name, angles=angles, hits=hits))
        flag = 'clear' if not hits else '%d hit(s)' % len(hits)
        print('  %-26s %s' % (name, flag))
        for h in hits:
            print('      %s x %s: %s mm3' % h)
    report['collisions'] = coll

    # 3: tipping
    feet = feet_polygon(data)
    tip = []
    lim = {l['id']: l['joint']['limits'] for l in data['links'] if l.get('joint')}
    for name, angles in (('rest', {}), ('tilt down', {'head': lim['head'][0]}), ('tilt up', {'head': lim['head'][1]}),
                         ('pan 60, tilt down', {'neck': lim['neck'][1], 'head': lim['head'][0]}),
                         ('pan -60, tilt down', {'neck': lim['neck'][0], 'head': lim['head'][0]})):
        shapes = cad.posed(data, solids, angles)
        tot, c = centre_of_mass(data, shapes, m)
        mg = margin_inside(feet, (c[0], c[1]))
        ang = math.degrees(math.atan2(mg, c[2]))
        tip.append(dict(pose=name, com_mm=[round(v, 1) for v in c], margin_mm=round(mg, 1), tip_angle_deg=round(ang, 1)))
        print('  CoM %-20s (%.1f, %.1f, %.1f)  margin %.1f mm  tips at %.1f deg' % (name, c[0], c[1], c[2], mg, ang))
    report['tipping'] = dict(feet_polygon=feet, poses=tip)

    # 4: servo torque
    sv = data['parameters']['servo']
    stall = sv['stall_kgcm_4v8'] * G / 100.0
    tq = []
    joints = {l['id']: l for l in data['links'] if l.get('joint')}

    def subtree(lid):
        return {l['id'] for l in data['links'] if lid in [c['id'] for c in cad.chain(data, l['id'])]}
    for lid, angles_list in (('head', [{'head': a} for a in lim['head']] + [{}]),
                             ('ear_l', [{'ear_l': a} for a in lim['ear_l']] + [{}]),
                             ('tail', [{'tail': a} for a in lim['tail']] + [{}])):
        j = joints[lid]['joint']
        worst = 0.0
        for angles in angles_list:
            shapes = cad.posed(data, solids, angles)
            mass, c = centre_of_mass(data, shapes, m, which=subtree(lid))
            o = j['origin']
            if j['axis'][-1] == 'x':
                arm = abs(c[1] - o[1])
            elif j['axis'][-1] == 'y':
                arm = abs(c[0] - o[0])
            else:
                arm = 0.0
            worst = max(worst, mass / 1000.0 * G * arm / 1000.0)
        tq.append(dict(joint=lid, mass_g=round(mass, 1), worst_torque_Nm=round(worst, 4),
                       percent_of_stall_4v8=round(100.0 * worst / stall, 1)))
        print('  torque %-6s %.0f g, worst %.3f N m = %.0f%% of MG90S stall at 4.8 V' % (lid, mass, worst, 100.0 * worst / stall))
    above_pan = sum(m[p['id']] for p in data['parts'] if p['link'] in subtree('neck'))
    tq.append(dict(joint='neck', axial_load_g=round(above_pan, 1), note='vertical axis: no gravity torque, the bearing carries the head'))
    print('  pan    carries %.0f g on its output bearing' % above_pan)
    report['torque'] = tq

    # 5: print bed
    bed = sorted(data['parameters']['bed']['bambu'])
    prints = []
    for p in data['parts']:
        if not p.get('printed'):
            continue
        b = cad.bbox(solids[p['id']].val())
        dims = sorted(b[i + 3] - b[i] for i in range(3))
        fits = all(dims[i] <= bed[i] for i in range(3))
        prints.append(dict(id=p['id'], dims_mm=[round(d, 1) for d in dims], fits=fits, mass_g=round(m[p['id']], 1),
                           material=p.get('material', ''), orientation=p.get('bed_note', '')))
    bad = [q['id'] for q in prints if not q['fits']]
    print('  print: %d parts, %.0f g of filament, all fit the 256 mm bed: %s' % (
        len(prints), sum(q['mass_g'] for q in prints), 'yes' if not bad else 'no ' + str(bad)))
    report['prints'] = prints

    n_hits = sum(len(c['hits']) for c in coll)
    report['summary'] = dict(collision_hits=n_hits, worst_tip_margin_mm=min(t['margin_mm'] for t in tip),
                             all_prints_fit=not bad)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, 'w') as f:
        json.dump(report, f, indent=1)
    print('%d collision hit(s); report in %s' % (n_hits, os.path.relpath(REPORT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
