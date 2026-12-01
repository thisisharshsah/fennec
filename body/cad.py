"""
CadQuery shape engine for the Fennec body (used by check.py and export.py).

Shape kinds: box, cyl, rbox (box with rounded edges along an axis and filleted
end caps), sphere, sweep (round section along a spline in an XZ plane).
Each shape has op add, cut or keep (intersect) and an optional rotation.
Parts belong to links; pose() moves a link's solids by its joint angles.
"""
import json
import math
import os

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, 'out', 'fennec_body.json')
SEL = {'x': '|X', 'y': '|Y', 'z': '|Z'}
CAP = {'x': ('>X', '<X'), 'y': ('>Y', '<Y'), 'z': ('>Z', '<Z')}


def load():
    with open(JSON) as f:
        return json.load(f)


def _box(s):
    return cq.Workplane('XY').box(*s['size'], centered=False).translate(tuple(s['origin']))


def _cyl(s):
    a0, a1 = s['span']
    h, r = a1 - a0, s['d'] / 2.0
    u, v = s['center']
    if s['axis'] == 'z':
        return cq.Workplane('XY').center(u, v).circle(r).extrude(h).translate((0, 0, a0))
    if s['axis'] == 'x':
        return cq.Workplane('YZ').center(u, v).circle(r).extrude(h).translate((a0, 0, 0))
    return cq.Workplane('XZ').center(u, v).circle(r).extrude(-h).translate((0, a0, 0))


def _rbox(s, warn):
    wp = cq.Workplane('XY').box(*s['size'], centered=False)
    ax = s['axis']
    if s.get('r', 0) > 0:
        r = min(s['r'], 0.499 * min(s['size'][i] for i in range(3) if 'xyz'[i] != ax))
        wp = wp.edges(SEL[ax]).fillet(r)
    cap = s.get('cap', 0.0)
    if cap > 0:
        sides = {'both': CAP[ax], 'max': CAP[ax][:1], 'min': CAP[ax][1:]}[s.get('caps', 'both')]
        for sel in sides:
            try:
                wp = wp.faces(sel).edges().fillet(cap)
            except Exception as ex:
                warn('cap fillet %.1f skipped (%s)' % (cap, str(ex)[:40]))
    return wp.translate(tuple(s['origin']))


def _sphere(s):
    return cq.Workplane('XY').sphere(s['d'] / 2.0).translate(tuple(s['center']))


def _sweep(s):
    y = s['at']
    pts = [cq.Vector(x, y, z) for x, z in s['points']]
    path = cq.Workplane('XY').spline(pts, includeCurrent=False)
    t = (pts[1] - pts[0]).normalized()
    plane = cq.Plane(origin=pts[0], xDir=cq.Vector(0, 1, 0).cross(t).normalized(), normal=t)
    return cq.Workplane(plane).circle(s['d'] / 2.0).sweep(path, isFrenet=True)


def make_shape(s, warn):
    k = s['kind']
    sh = {'box': _box, 'cyl': _cyl, 'sphere': _sphere, 'sweep': _sweep}.get(k)
    sh = sh(s) if sh else _rbox(s, warn)
    if 'rot' in s:
        r = s['rot']
        a = cq.Vector(*r['about'])
        d = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[r['axis']]
        sh = sh.rotate(a, a + cq.Vector(*d), r['deg'])
    return sh


def build_part(p, warn=None):
    warn = warn or (lambda m: None)
    body = None
    for s in p['shapes']:
        sh = make_shape(s, lambda m: warn('%s: %s' % (p['id'], m)))
        op = s.get('op', 'add')
        if op == 'add':
            body = sh if body is None else body.union(sh)
        elif op == 'cut':
            body = body.cut(sh)
        else:
            body = body.intersect(sh)
    return body


def build_all(data, warn=None):
    return {p['id']: build_part(p, warn) for p in data['parts']}


def chain(data, link_id):
    """Links from the root down to link_id."""
    by = {l['id']: l for l in data['links']}
    out = []
    while link_id:
        out.append(by[link_id])
        link_id = by[link_id]['parent']
    return list(reversed(out))


def axis_vector(axis):
    """'x', '-x', 'y', ... to a unit vector; a leading minus flips the positive direction."""
    sign = -1.0 if axis.startswith('-') else 1.0
    v = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis[-1]]
    return cq.Vector(*[sign * c for c in v])


def link_location(data, link_id, angles):
    """cq.Location that moves a link from the as-modelled pose to the given joint angles (degrees)."""
    loc = cq.Location()
    for l in chain(data, link_id):
        j = l.get('joint')
        if not j:
            continue
        a = angles.get(l['id'], 0.0)
        if abs(a) < 1e-9:
            continue
        o = cq.Vector(*j['origin'])
        d = axis_vector(j['axis'])
        loc = loc * cq.Location(o) * cq.Location(cq.Vector(), d, a) * cq.Location(-o)
    return loc


def posed(data, solids, angles):
    out = {}
    for p in data['parts']:
        loc = link_location(data, p['link'], angles)
        out[p['id']] = solids[p['id']].val().moved(loc)
    return out


def bbox(shape):
    b = shape.BoundingBox()
    return (b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)


def boxes_overlap(a, b, tol=0.0):
    return all(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) > tol for i in range(3))


def common_volume(a, b):
    try:
        return a.intersect(b).Volume()
    except Exception:
        return float('nan')
