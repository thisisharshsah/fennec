#!/usr/bin/env python3
"""
Export the Fennec body from body/out/fennec_body.json:

    python3 body/export.py            STEP files and rendered views
    python3 body/export.py nostep     rendered views only

Outputs in body/out/:
    step/fennec_body.step             whole assembly, one named solid per part
    step/<link>.step                  one file per moving link (Fusion imports these)
    render_front.png, render_side.png, render_iso.png, render_back.png
    render_xray.png                   shells see-through: what sits where
    render_moods.png                  four poses from the firmware mood table
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cad  # noqa: E402

OUT = os.path.join(HERE, 'out')
STEP_DIR = os.path.join(OUT, 'step')


def export_steps(data, solids):
    import cadquery as cq
    os.makedirs(STEP_DIR, exist_ok=True)
    full = cq.Assembly(name='fennec_body')
    per = {l['id']: cq.Assembly(name=l['id']) for l in data['links']}
    for p in data['parts']:
        r, g, b, a = data['colours'][p['colour']]
        col = cq.Color(r / 255.0, g / 255.0, b / 255.0, a)
        full.add(solids[p['id']], name=p['id'], color=col)
        per[p['link']].add(solids[p['id']], name=p['id'], color=col)
    full.save(os.path.join(STEP_DIR, 'fennec_body.step'))
    for lid, asm in per.items():
        asm.save(os.path.join(STEP_DIR, lid + '.step'))
    print('STEP ->', os.path.relpath(STEP_DIR), '(%d parts, %d links)' % (len(data['parts']), len(per)))


def _polydata(shape, tol=0.15):
    import vtk
    verts, tris = shape.tessellate(tol, 0.25)
    pts = vtk.vtkPoints()
    for v in verts:
        pts.InsertNextPoint(v.x, v.y, v.z)
    cells = vtk.vtkCellArray()
    for t in tris:
        cells.InsertNextCell(3)
        for i in t:
            cells.InsertCellPoint(i)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    nrm = vtk.vtkPolyDataNormals()
    nrm.SetInputData(pd)
    nrm.SetFeatureAngle(35.0)
    nrm.SplittingOn()
    nrm.ConsistencyOn()
    nrm.Update()
    return nrm.GetOutput()


def render(data, shapes, path, view, size=(1400, 1400), xray=False, skip=(), title=None):
    import vtk
    ren = vtk.vtkRenderer()
    ren.SetBackground(0.93, 0.92, 0.96)
    ren.SetBackground2(0.80, 0.80, 0.88)
    ren.GradientBackgroundOn()
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(*size)
    win.AddRenderer(ren)
    win.SetMultiSamples(8)
    for p in data['parts']:
        if p['group'] in skip or p['id'] in skip:
            continue
        if p['group'] in ('keepout', 'reserve') and not xray:
            continue
        r, g, b, a = data['colours'][p['colour']]
        if xray and p['group'] == 'shell' and p['link'] in ('head', 'body') and p['id'] not in ('yoke',):
            a = min(a, 0.28)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(_polydata(shapes[p['id']]))
        act = vtk.vtkActor()
        act.SetMapper(mapper)
        pr = act.GetProperty()
        pr.SetColor(r / 255.0, g / 255.0, b / 255.0)
        pr.SetOpacity(a)
        pr.SetAmbient(0.18)
        pr.SetDiffuse(0.78)
        pr.SetSpecular(0.35 if p['colour'] in ('ivory', 'lilac', 'lilac_light', 'joint', 'smoke', 'navy') else 0.12)
        pr.SetSpecularPower(28)
        if p['colour'] in ('cyan', 'lilac_glow') or p['group'] == 'screen':
            pr.SetAmbient(0.9)
            pr.SetDiffuse(0.3)
            pr.SetOpacity(1.0)
        ren.AddActor(act)
    ren.SetUseDepthPeeling(1)
    ren.SetMaximumNumberOfPeels(40)
    ren.SetOcclusionRatio(0.0)
    win.SetAlphaBitPlanes(1)
    for pos, inten, colr in (((-400, 500, 600), 0.85, (1.0, 0.96, 0.9)), ((500, 300, 200), 0.45, (0.85, 0.9, 1.0)),
                             ((150, -500, 450), 0.55, (0.85, 0.8, 1.0))):
        lt = vtk.vtkLight()
        lt.SetPosition(*pos)
        lt.SetFocalPoint(0, 15, 110)
        lt.SetIntensity(inten)
        lt.SetColor(*colr)
        ren.AddLight(lt)
    cam = ren.GetActiveCamera()
    focal = (0, 15, 112)
    dist = 720
    az, el = view
    cam.SetFocalPoint(*focal)
    cam.SetPosition(focal[0] + dist * math.cos(math.radians(el)) * math.sin(math.radians(az)),
                    focal[1] + dist * math.cos(math.radians(el)) * math.cos(math.radians(az)),
                    focal[2] + dist * math.sin(math.radians(el)))
    cam.SetViewUp(0, 0, 1)
    cam.SetViewAngle(24)
    ren.ResetCameraClippingRange()
    if title:
        txt = vtk.vtkTextActor()
        txt.SetInput(title)
        tp = txt.GetTextProperty()
        tp.SetFontSize(30)
        tp.SetColor(0.25, 0.22, 0.35)
        txt.SetDisplayPosition(30, 30)
        ren.AddViewProp(txt)
    win.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.SetInputBufferTypeToRGB()
    w2i.ReadFrontBufferOff()
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(path)
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    print('PNG  ->', os.path.relpath(path))


def montage(paths, out, cols=2):
    import vtk
    readers = []
    for pth in paths:
        rd = vtk.vtkPNGReader()
        rd.SetFileName(pth)
        rd.Update()
        readers.append(rd)
    rows = []
    for i in range(0, len(readers), cols):
        app = vtk.vtkImageAppend()
        app.SetAppendAxis(0)
        for rd in readers[i:i + cols]:
            app.AddInputConnection(rd.GetOutputPort())
        app.Update()
        rows.append(app)
    col = vtk.vtkImageAppend()
    col.SetAppendAxis(1)
    for rw in reversed(rows):
        col.AddInputConnection(rw.GetOutputPort())
    col.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(out)
    wr.SetInputConnection(col.GetOutputPort())
    wr.Write()
    for pth in paths:
        os.remove(pth)
    print('PNG  ->', os.path.relpath(out))


def main():
    data = cad.load()
    solids = cad.build_all(data)
    if 'nostep' not in sys.argv:
        export_steps(data, solids)
    rest = cad.posed(data, solids, {})
    render(data, rest, os.path.join(OUT, 'render_front.png'), (0, 6))
    render(data, rest, os.path.join(OUT, 'render_iso.png'), (-35, 18))
    render(data, rest, os.path.join(OUT, 'render_side.png'), (90, 4))
    render(data, rest, os.path.join(OUT, 'render_back.png'), (150, 20))
    render(data, rest, os.path.join(OUT, 'render_xray.png'), (-35, 18), xray=True)
    moods = [('neutral', {'ear_l': 10, 'ear_r': 10}),
             ('alert: ears up, head up', {'ear_l': 45, 'ear_r': 45, 'head': 10}),
             ('curious: one ear, head turned', {'ear_l': 30, 'ear_r': 10, 'head': 8, 'neck': 30}),
             ('sleepy: ears down, head down', {'ear_l': -40, 'ear_r': -40, 'head': -15, 'tail': -20})]
    tiles = []
    for i, (name, ang) in enumerate(moods):
        pth = os.path.join(OUT, '_mood%d.png' % i)
        render(data, cad.posed(data, solids, ang), pth, (-28, 12), size=(800, 800), title=name)
        tiles.append(pth)
    montage(tiles, os.path.join(OUT, 'render_moods.png'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
