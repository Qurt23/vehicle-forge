"""Source lighting workspace. Overrides are deliberately separate from native materials."""
from copy import deepcopy
import numpy as np
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                               QPushButton, QCheckBox, QDoubleSpinBox, QMessageBox, QDialogButtonBox)
from vehicle_lighting import detect, diagnostics, ROLES, fit_emitters, prefer_source_channels, joint_name
from transform_view import TransformView
from viewport import scene, affine


def edit(ui):
    cfg = ui.p["config"]
    ui.lighting.refresh()
    saved = cfg.get("light_preview", {})
    dialog = QDialog(ui)
    dialog.setWindowTitle("Lighting • Light emitters")
    dialog.resize(1040, 660)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Drag axes to move in oriented source units. Green ring adjusts yaw. Cone width, color and range are guides only."))
    view = TransformView()
    view.allow_yaw = True
    dialog.finished.connect(dialog.deleteLater)
    frame = []
    view.set_source(ui.p["source"],ui.doc,ui.data,ui.say)
    dialog.finished.connect(view.cleanup)
    view.parts, dims = scene(ui.doc, ui.data, cfg, 0, frame=frame)
    view.rows = ui.view.rows
    view.basis = np.asarray(affine({"rotation":cfg["orientation"]}))[:3,:3]*3.1/max(dims)
    origin = (frame[0]+frame[1])*.5*3.1/max(dims)
    layout.addWidget(view, 1)
    select, role, mode, source = (QComboBox() for _ in range(4))
    role.addItems(ROLES)
    mode.addItems(["all", "off", *ROLES[2:], "left indicator", "right indicator", "hazards"])
    night = QCheckBox("Night")
    for i, node in enumerate(ui.doc["nodes"]):
        if "mesh" not in node:
            continue
        mesh = ui.doc["meshes"][node["mesh"]]
        for j, prim in enumerate(mesh["primitives"]):
            mat = ui.doc["materials"][prim["material"]] if "material" in prim else {}
            source.addItem(f"{i}:{j}  {node.get('name','')} / {mesh.get('name','')} / {mat.get('name','')}", f"{i}:{j}")
    for widget in (select, source):
        widget.setMinimumContentsLength(30)
        widget.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    native = QCheckBox("Compile manual XYZ on automatically matched lamp joints")
    native.setChecked(bool(cfg.get("light_positions")))
    aim = QCheckBox("Compile yaw and pitch for selected headlamp")
    flags = QHBoxLayout()
    flags.addWidget(native)
    flags.addWidget(aim)
    layout.addLayout(flags)
    fields = []
    controls = QHBoxLayout()
    layout.addLayout(controls)
    for axis in "XYZ":
        field = QDoubleSpinBox()
        field.setPrefix(axis+"  ")
        field.setDecimals(7)
        field.setRange(-1e8,1e8)
        field.setSingleStep(float(max(dims))*.001)
        field.setKeyboardTracking(False)
        controls.addWidget(field)
        fields.append(field)
    undo, redo = [], []
    included = set(saved.get("include", []))
    def automatic():
        from light_assignments import resolve, manual_bindings
        regions, midline = {}, []
        lamps = detect(ui.doc, ui.data, cfg, included, regions=regions, midline=midline)
        manual = resolve(ui.doc, ui.data, cfg)
        manual_bindings(ui.doc, ui.data, cfg, {**ui.lighting.rear, **manual}, lamps, regions, midline[0] if midline else 0.)
        fit_emitters(ui.doc, ui.data, cfg, lamps, regions)
        lamps = prefer_source_channels(ui.doc, lamps, regions, manual, cfg.get("material_overrides") or {})
        for lamp in lamps.values():
            lamp.setdefault("confidence","assigned")
            lamp["front"] = lamp["yaw"] == 0 and lamp["role"] not in ("tail","brake","reverse")
            lamp["binding"] = joint_name(lamp)
            lamp["native_aim"] = False
            lamp["yaw"] = lamp.get("aim",0. if lamp["front"] else 180.)
            lamp.setdefault("pitch",0.)
        return lamps

    angles = []
    for name in ("Yaw", "Pitch"):
        field = QDoubleSpinBox()
        field.setPrefix(name+" ")
        field.setSuffix("°")
        limit = 90 if name=="Pitch" else 360
        field.setRange(-limit,limit)
        field.setKeyboardTracking(False)
        controls.addWidget(field)
        angles.append(field)
    note = QLabel()
    layout.addWidget(note)
    lamps = automatic()
    for k, override in saved.get("changes", {}).items():
        if k in lamps and override["role"] in ROLES:
            vec = np.array([*override["position"],override["yaw"]],float)
            if vec.shape == (4,) and np.all(np.isfinite(vec)):
                pitch = float(override.get("pitch",lamps[k]["pitch"]))
                if np.isfinite(pitch):
                    lamps[k]["pitch"] = pitch
                lamps[k].update(position=vec[:3].tolist(), yaw=float(vec[3]), role=override["role"])

    # An existing native setting takes priority over a stale preview.
    for k, point in cfg.get("light_positions",{}).items():
        if k in lamps:
            lamps[k]["position"] = list(point)

    for k, angles_saved in cfg.get("headlamp_aim",{}).items():
        if k in lamps and (lamps[k]["binding"] or "").startswith("headlight_"):
            lamps[k].update(native_aim=True,yaw=angles_saved[0],pitch=angles_saved[1])

    def render():
        aim.setEnabled(False)
        view.lines = []
        view.targets = {}
        view.night = night.isChecked()
        view.selected = select.currentData()
        for field in fields+angles:
            field.setEnabled(view.selected in lamps)
        note.setText("No emitter detected. Include a mesh to inspect it.")
        for key, lamp in lamps.items():
            pos = np.asarray(lamp["position"]) @ view.basis - origin
            kind = lamp["role"]
            if key == view.selected:
                role.setCurrentText(kind)
                binding = lamp["binding"]
                aim.setEnabled((binding or "").startswith("headlight_"))
                aim.blockSignals(True)
                aim.setChecked(lamp["native_aim"])
                aim.blockSignals(False)
                note.setText(("Candidate joint: "+binding+" • requires a unique match during compilation." if binding else
                              "No dedicated joint detected. Preview only.")+" Role is preview only. Unchecked angles are preview only.")
                for field, value in zip(fields+angles,[*lamp["position"],lamp["yaw"],lamp["pitch"]]):
                    field.blockSignals(True)
                    field.setValue(value)
                    field.blockSignals(False)
                view.targets[key] = pos
            state = mode.currentText()
            active = state in ("all", kind) or (kind=="indicator" and state in ("hazards",lamp["side"]+" indicator"))
            if active and kind not in ("ignore","review"):
                view.targets[key] = pos
            if not active or kind in ("ignore","review"):
                continue
            rgb = {"brake":(1,.03,.01), "tail":(.6,.05,.01), "indicator":(1,.55,.04)}.get(kind,(.85,.94,1))
            yaw,pitch = np.radians([lamp["yaw"],lamp["pitch"]])
            side = np.array([np.cos(yaw),0,np.sin(yaw)])
            axis = np.array([np.sin(yaw)*np.cos(pitch),np.sin(pitch),-np.cos(yaw)*np.cos(pitch)])
            up = np.cross(side,axis)
            length = {"high":1.2,"low":.7}.get(kind,.25)
            circle = np.linspace(0,2*np.pi,17)[:,None]
            rays = (axis+.21*(side*np.cos(circle)+up*np.sin(circle))) @ view.basis
            ring = pos + length*rays/np.linalg.norm(axis @ view.basis)
            view.lines.extend((rgb,a,b) for a,b in zip(ring,ring[1:]))
            view.lines.extend((rgb,pos,end) for end in ring[:-1:4])
        view.update()

    def refresh(key=None):
        select.blockSignals(True)
        select.clear()
        for k, lamp in lamps.items():
            select.addItem(f"{k}  {lamp['side']} • {lamp['confidence']} confidence • {lamp['label']}",k)
        select.setCurrentIndex(max(0,select.findData(key)))
        select.blockSignals(False)
        role.setEnabled(bool(lamps))
        render()

    def snapshot():
        return deepcopy(lamps), included.copy()

    def change(old):
        if old != (lamps,included):
            undo.append(old)
            redo.clear()
        render()

    def history(forward=False):
        nonlocal lamps, included
        stack = redo if forward else undo
        if stack:
            (undo if forward else redo).append(snapshot())
            lamps, included = stack.pop()
            refresh(view.selected)

    def read():
        lamp = lamps[view.selected]
        return np.array([*lamp["position"],lamp["yaw"]])

    def write(vec, _):
        lamps[view.selected].update(position=vec[:3].tolist(),yaw=float(vec[3]) if abs(vec[3])<=360 else float(vec[3]) % 360)
        render()

    def record(vec):
        old = snapshot()
        old[0][view.selected].update(position=vec[:3].tolist(),yaw=float(vec[3]))
        change(old)

    def nudge(i, sign):
        old = read()
        new = old.copy()
        new[i] += sign*(view.degrees if i==3 else view.snap)
        write(new,False)
        record(old)

    for i,field in enumerate(fields):
        def set_coordinate(value, axis=i):
            if view.selected in lamps:
                old = snapshot()
                lamps[view.selected]["position"][axis] = value
                change(old)
        field.valueChanged.connect(set_coordinate)

    for field,name in zip(angles,("yaw","pitch")):
        def set_angle(value, axis=name):
            if view.selected in lamps:
                old = snapshot()
                lamps[view.selected][axis] = value
                change(old)
        field.valueChanged.connect(set_angle)

    def set_native_aim(enabled):
        if view.selected in lamps:
            old = snapshot()
            lamps[view.selected]["native_aim"] = enabled
            change(old)
    aim.toggled.connect(set_native_aim)

    def assign():
        old = snapshot()
        lamps[view.selected]["role"] = role.currentText()
        change(old)

    def scan(reset=False, add=False):
        old = snapshot()
        if reset:
            included.clear()
            lamps.clear()
        if add and source.currentData():
            included.add(source.currentData())
        found = automatic()
        for k, lamp in found.items():
            lamps.setdefault(k,lamp)
        change(old)
        match = next((k for k in found if k.startswith(str(source.currentData())+":")),None)
        if add and not match:
            QMessageBox.warning(dialog,"Lighting","No visible triangles in the active scene for this selection.")
        refresh(match if add else view.selected)

    def mirror():
        if not lamps:
            return
        lamp = lamps[view.selected]
        peers = [other for other in lamps.values() if other["side"] != lamp["side"]
                 and other["front"] == lamp["front"] and "center" not in (other["side"],lamp["side"]) and other["role"] == lamp["role"]]
        if len(peers)!=1 or lamp["role"] in ("review","ignore"):
            QMessageBox.information(dialog,"Mirror","Assign the same role to one left and one right group first.")
            return
        old = snapshot()
        x,y,z = lamp["position"]
        mid = (origin @ np.linalg.inv(view.basis))[0]
        peers[0].update(position=[2*mid-x,y,z],yaw=(-lamp["yaw"]) % 360,pitch=lamp["pitch"],
                        native_aim=lamp["native_aim"] and (peers[0]["binding"] or "").startswith("headlight_"))
        change(old)

    view.read_value,view.write_value,view.record = read,write,record
    view.nudge,view.history,view.pick = nudge,history,lambda k:select.setCurrentIndex(select.findData(k))
    select.currentIndexChanged.connect(render)
    role.activated.connect(assign)
    mode.currentIndexChanged.connect(render)
    night.toggled.connect(render)
    for items in ((select,role,mode,night),(source,("Include mesh / material",lambda:scan(add=True))),
                  (("Auto detect",scan),("Reset to automatic",lambda:scan(reset=True)),
                   ("Mirror to opposite",mirror),("Undo",history),("Redo",lambda:history(True)),
                   ("Validate preview",lambda:QMessageBox.information(dialog,"Lighting","\n".join(diagnostics(lamps)))))):
        row = QHBoxLayout()
        layout.addLayout(row)
        for item in items:
            if isinstance(item,tuple):
                button = QPushButton(item[0])
                button.clicked.connect(item[1])
                row.addWidget(button)
            else:
                row.addWidget(item)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    refresh()
    if dialog.exec():
        base = automatic()
        changes = {k:{field:l[field] for field in ("role","position","yaw","pitch")}
                   for k,l in lamps.items() if l!=base.get(k)}
        manual = {k:v["position"] for k,v in changes.items()
                  if k in base and v["position"]!=base[k]["position"]}
        if not native.isChecked():
            manual.clear()
        manual.update({k:v for k,v in cfg.get("light_positions",{}).items() if k not in base})
        if manual:
            cfg["light_positions"] = manual
        else:
            cfg.pop("light_positions",None)
        directions = {k:[l["yaw"],l["pitch"]] for k,l in lamps.items() if l["native_aim"]}
        directions.update({k:v for k,v in cfg.get("headlamp_aim",{}).items() if k not in base})
        if directions:
            cfg["headlamp_aim"] = directions
        else:
            cfg.pop("headlamp_aim",None)
        if changes or included:
            cfg["light_preview"] = dict(include=sorted(included), changes=changes)
        else:
            cfg.pop("light_preview",None)
