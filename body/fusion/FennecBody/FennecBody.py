"""
Fennec body: Fusion script.

Builds a new Fusion design "Fennec body" from body/out (run body/export.py
first): one component per moving link (body, neck, head, ear_l, ear_r,
tail) imported from body/out/step, coloured from the JSON, the body
grounded, and revolute as-built joints with the mechanical limits at the
real joint axes. Drag a link, or use the joint's Drive command, to see the
creature move.

Run: UTILITIES > ADD-INS > Scripts and Add-Ins > + > pick this folder > Run.
Joints whose axis is negative in the JSON (pan and both ears) show the
opposite sign in Fusion: Fusion angle = minus firmware angle.
"""
import json
import math
import os
import traceback

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'out'))
JSON_PATH = os.path.join(OUT, 'fennec_body.json')
STEP_DIR = os.path.join(OUT, 'step')
MM = 0.1
DOC_NAME = 'Fennec body'


def _appearance(app, design, cache, key, rgba, warn):
    if key in cache:
        return cache[key]
    ap = design.appearances.itemByName('Fennec ' + key)
    if ap is None:
        base = None
        try:
            for i in range(app.materialLibraries.count):
                lib = app.materialLibraries.item(i)
                if 'ppearance' not in lib.name:
                    continue
                for nm in ('Plastic - Glossy (White)', 'Plastic - Matte (White)', 'Paint - Enamel Glossy (White)'):
                    base = lib.appearances.itemByName(nm)
                    if base:
                        break
                if base:
                    break
        except Exception:
            base = None
        if base is not None:
            try:
                ap = design.appearances.addByCopy(base, 'Fennec ' + key)
                prop = ap.appearanceProperties.itemByName('Color')
                if prop:
                    adsk.core.ColorProperty.cast(prop).value = adsk.core.Color.create(int(rgba[0]), int(rgba[1]), int(rgba[2]), 255)
            except Exception as ex:
                warn('colour %s: %s' % (key, str(ex)[:60]))
                ap = None
    cache[key] = ap
    return ap


def _bodies(comp):
    out = []
    for i in range(comp.bRepBodies.count):
        out.append(comp.bRepBodies.item(i))
    for i in range(comp.allOccurrences.count):
        sub = comp.allOccurrences.item(i)
        for j in range(sub.bRepBodies.count):
            out.append(sub.bRepBodies.item(j))
    return out


def _part_for(body, parts):
    """Match an imported body to a part id by its (sub)component name."""
    names = [body.parentComponent.name, body.name]
    for n in names:
        base = n.split(':')[0].split(' (')[0].strip()
        if base in parts:
            return parts[base]
    for n in names:
        for pid in sorted(parts, key=len, reverse=True):
            if n.startswith(pid):
                return parts[pid]
    return None


def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    warns = []
    try:
        data = json.load(open(JSON_PATH))
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        try:
            doc.name = DOC_NAME
        except Exception:
            pass
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        try:
            design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        except Exception:
            pass
        root = design.rootComponent
        parts = {p['id']: p for p in data['parts']}
        cache = {}
        occs = {}
        for link in data['links']:
            occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            occ.component.name = link['name']
            occs[link['id']] = occ
            step = os.path.join(STEP_DIR, link['id'] + '.step')
            if not os.path.exists(step):
                warns.append('missing ' + step)
                continue
            opts = app.importManager.createSTEPImportOptions(step)
            opts.isViewFit = False
            app.importManager.importToTarget(opts, occ.component)
            for b in _bodies(occ.component):
                p = _part_for(b, parts)
                if p is None:
                    continue
                rgba = data['colours'][p['colour']]
                ap = _appearance(app, design, cache, p['colour'], rgba, warns.append)
                try:
                    if ap is not None:
                        b.appearance = ap
                    if rgba[3] < 1.0:
                        b.opacity = float(rgba[3])
                    b.attributes.add('Fennec', 'id', p['id'])
                    b.attributes.add('Fennec', 'status', p['status'])
                except Exception:
                    pass
        occs['body'].isGrounded = True

        # revolute joints at the real axes, with the mechanical limits
        dirs = {'x': adsk.fusion.JointDirections.XAxisJointDirection,
                'y': adsk.fusion.JointDirections.YAxisJointDirection,
                'z': adsk.fusion.JointDirections.ZAxisJointDirection}
        for link in data['links']:
            j = link.get('joint')
            if not j:
                continue
            child, parent = occs[link['id']], occs[link['parent']]
            try:
                sk = parent.component.sketches.add(parent.component.xYConstructionPlane)
                sk.name = 'joint ' + link['id']
                sk.isVisible = False
                ox, oy, oz = j['origin']
                sp = sk.sketchPoints.add(adsk.core.Point3D.create(ox * MM, oy * MM, oz * MM))
                geo = adsk.fusion.JointGeometry.createByPoint(sp.createForAssemblyContext(parent))
                jin = root.asBuiltJoints.createInput(child, parent, geo)
                jin.setAsRevoluteJointMotion(dirs[j['axis'][-1]])
                jt = root.asBuiltJoints.add(jin)
                lo, hi = j['limits']
                if j['axis'].startswith('-'):
                    lo, hi = -hi, -lo
                lim = jt.jointMotion.rotationLimits
                lim.isMinimumValueEnabled = True
                lim.minimumValue = math.radians(lo)
                lim.isMaximumValueEnabled = True
                lim.maximumValue = math.radians(hi)
                lim.isRestValueEnabled = True
                lim.restValue = 0.0
                jt.name = '%s (PCA9685 ch %s)' % (j.get('firmware', link['id']), j.get('channel', '?'))
            except Exception as ex:
                warns.append('joint %s: %s' % (link['id'], str(ex).splitlines()[0][:100]))
        vp = app.activeViewport
        cam = vp.camera
        cam.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
        cam.isFitView = True
        vp.camera = cam
        msg = 'Fennec body %s: %d parts in %d links.' % (data['revision'].split(' ')[0], len(data['parts']), len(data['links']))
        if warns:
            msg += '\n' + '\n'.join(warns)
        print(msg)
        return msg
    except Exception:
        err = 'Fennec body script failed:\n' + traceback.format_exc()
        print(err)
        try:
            ui.messageBox(err)
        except Exception:
            pass
        return err


def stop(context):
    pass
