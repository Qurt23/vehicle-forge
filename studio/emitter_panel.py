"""Direct editing of compiler-owned lamp anchors in the source viewport."""
from copy import deepcopy
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QComboBox, QDoubleSpinBox, QCheckBox)
from vehicle_scene import affine
from vehicle_lighting import bindings, fit_emitters, prefer_source_channels
from light_assignments import resolve, resolve_auto, manual_bindings
from lamp_pose import targets, shared_beam_targets, beam_rotation


def anchors(host):
    """Match the compiler's lamp pass, including exclusions and cover priority."""
    from automotive import plan
    import reference_data
    from complex_drawable import scene_instances
    cfg = host.p["config"]
    doc, data = host.doc, host.data
    rows = plan(doc, cfg.get("material_overrides"))
    rear, middle = {}, []
    lamps, regions, _, _ = resolve_auto(Path(host.p["source"]), doc, data, cfg, rows, rear, middle)
    manual = resolve(doc, data, cfg)
    mid = middle[0] if middle else 0.
    manual_bindings(doc, data, cfg, {**rear, **manual}, lamps, regions, mid)
    fit_emitters(doc, data, cfg, lamps, regions)
    lamps = prefer_source_channels(doc, lamps, regions, manual, cfg.get("material_overrides") or {})
    placement = None
    if reference_data.settings().is_file():
        _, ref = reference_data.reference()
        bones = ref["drawable"]["skeleton"]
        placement = np.asarray(scene_instances(doc, cfg, ref, placement_only=True))
    else:
        bones = None
    mapping = bindings(lamps, rows, bones, regions, offline=bones is None)
    for pair, _, ids, item in manual.values():
        if item["role"] == "ignore":
            for vertex in ids:
                mapping.get(pair, {}).pop(vertex, None)
    owners = {}
    points = targets(np.eye(4), lamps, regions, mapping, {}, owners)
    shared = shared_beam_targets(points, lamps, bones) if bones is not None else points
    records = {}
    for name,key in owners.items():
        high = name.replace("headlight_", "headlight_hi_", 1)
        combined = high in shared and high not in owners
        records[key] = (name, lamps[key]["position"], combined)
    return records, mid, placement


class EmitterPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.view = host.view
        self.placement = None
        self.saved = None
        self.project = None
        self.key = None
        self.undo, self.redo = [], []
        self.records = {}
        box = QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        self.combo = QComboBox()
        box.addWidget(self.combo)
        self.combo.currentIndexChanged.connect(self.render)
        self.mirror = QCheckBox("Mirror edits across vehicle")
        box.addWidget(self.mirror)
        self.fields = []
        for i,axis in enumerate(("X","Y","Z","Yaw","Pitch")):
            field = QDoubleSpinBox()
            field.setPrefix(axis+"    ")
            field.setDecimals(6 if i<3 else 2)
            limit = (1e8,1e8,1e8,360,90)[i]
            field.setRange(-limit,limit)
            field.setSingleStep(.01 if i<3 else 1)
            field.setKeyboardTracking(False)
            if i>=3:
                field.setSuffix("°")
            field.valueChanged.connect(lambda value,index=i:self.set_field(index,value))
            box.addWidget(field)
            self.fields.append(field)
        self.note = QLabel()
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        self.reset = QPushButton("Reset selected to automatic")
        self.reset.clicked.connect(self.reset_selected)
        box.addWidget(self.reset)
        bar = QHBoxLayout()
        for label,forward in (("Undo",False),("Redo",True)):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False,f=forward:self.history(f))
            bar.addWidget(button)
        box.addLayout(bar)
        help_text = QLabel("Drag axes or planes. Green ring turns, blue ring tilts. "
                           "Ctrl snaps, Shift fine-tunes, F frames. XYZ uses oriented source units. "
                           "Save the project and recompile. Cone width and range are guides.")
        help_text.setWordWrap(True)
        box.addWidget(help_text)

    def start(self):
        h,v = self.host,self.view
        if not h.p or getattr(v,"lighting",None) is None:
            return
        if h.lod.currentIndex():
            h.lod.setCurrentIndex(0)
            return
        self.cancel()
        v.drag = None
        identity = (id(h.p),str(h.p["config"].get("orientation")),id(h.p["config"].get("lighting")))
        if identity != self.key:
            self.key = identity
            self.project = h.p
            self.undo.clear()
            self.redo.clear()
            self.mirror.setChecked(False)
        if self.saved is None:
            self.saved = {n:getattr(v,n,None) for n in (
                "pick","read_value","write_value","record","nudge","history","selected",
                "basis","mode","allow_yaw","allow_pitch","axis")}
            v.pick,v.read_value,v.write_value = self.pick,self.read,self.write
            v.record,v.nudge,v.history = self.record,self.nudge,self.history
            v.mode = "move"
            v.axes,v.planes = [],[]
            v.emitter_edit = True
        cfg = h.p["config"]
        low,high = v.source_bounds
        scale = 3.1/max(max(high-low),1e-8)
        v.basis = np.asarray(affine({"rotation":cfg["orientation"]}))[:3,:3]*scale
        self.origin = (low+high)*.5*scale
        key = self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        self.records = {}
        self.problem = "No unique lamp joint. Check the surface assignments."
        try:
            self.records,self.mid,self.placement = anchors(h)
            for k,(name,_,combined) in self.records.items():
                self.combo.addItem(name+("  ·  low + high" if combined else ""),k)
        except (ValueError,KeyError,IndexError,OSError,ZeroDivisionError) as exc:
            self.problem = str(exc)
        self.combo.setCurrentIndex(max(0,self.combo.findData(key)))
        self.combo.blockSignals(False)
        self.render()

    def stop(self):
        if self.saved is None:
            return
        v = self.view
        self.cancel()
        v.drag = None
        v.emitter_edit = False
        for n,value in self.saved.items():
            setattr(v,n,value)
        self.saved = None
        v.lines,v.axes,v.planes,v.targets = [],[],[],{}
        v.update()

    def pick(self,key):
        self.combo.setCurrentIndex(self.combo.findData(key))

    def values(self,key):
        cfg = self.project["config"]
        pos = cfg.get("light_positions",{}).get(key,self.records[key][1])
        angles = cfg.get("headlamp_aim",{}).get(key,[0.,0.])
        return np.array([*pos,*angles],float)

    def read(self):
        return self.values(self.view.selected)

    def peer(self):
        name = self.records[self.view.selected][0]
        stem,side = name.rsplit("_",1)
        other = stem+"_"+("r" if side.startswith("l") else "l")+side[1:]
        return next((k for k,r in self.records.items() if r[0]==other),None)

    def render(self,*_):
        if self.saved is None:
            return
        v = self.view
        v.selected = key = self.combo.currentData()
        v.targets = {k:self.values(k)[:3]@v.basis-self.origin for k in self.records}
        v.lines = []
        v.allow_yaw = v.allow_pitch = bool(key and self.records[key][0].startswith("headlight_"))
        if not v.allow_yaw:
            v.mode = "move"
        self.reset.setEnabled(bool(key))
        self.mirror.setEnabled(bool(key and self.peer()))
        for i,field in enumerate(self.fields):
            field.setEnabled(bool(key and (i<3 or v.allow_yaw)))
            field.blockSignals(True)
            field.setValue(self.read()[i] if key else 0.)
            field.blockSignals(False)
        self.note.setText(self.problem)
        if key:
            self.note.setText("Offline • joint availability checked during compilation." if self.placement is None
                              else "Matched native joint • max displacement 0.5 m.")
            if not v.allow_yaw:
                self.note.setText(self.note.text()+" Direction editing requires a headlamp.")
            if v.allow_yaw:
                rotation,_ = beam_rotation(*self.read()[3:])
                circle = np.linspace(0,2*np.pi,33)
                rays = np.column_stack((.21*np.cos(circle),np.ones(len(circle)),.21*np.sin(circle))) @ rotation
                axes = rays[:,[0,2,1]]*[1,1,-1]
                if self.placement is not None:
                    axes = axes @ np.linalg.inv(self.placement[:3,:3]).T
                pos = v.targets[key]
                ring = pos + (axes@v.basis)/np.linalg.norm(axes[0]@v.basis)
                tint = (.99,.84,.38)
                v.lines.extend((tint,a,b) for a,b in zip(ring,ring[1:]))
                v.lines.extend((tint,pos,b) for b in ring[:-1:4])
        v.update()

    def snapshot(self):
        return {name:deepcopy(self.project["config"].get(name,{}))
                for name in ("light_positions","headlamp_aim")}

    def apply(self,state):
        cfg = self.project["config"]
        for name,value in state.items():
            if value:
                cfg[name] = deepcopy(value)
            else:
                cfg.pop(name,None)
        self.render()

    def history(self,forward=False):
        src,dst = (self.redo,self.undo) if forward else (self.undo,self.redo)
        if src:
            key,state = src.pop()
            dst.append((key,self.snapshot()))
            if key in self.records:
                self.pick(key)
            self.apply(state)

    def write(self,vec,remember=False):
        if not hasattr(self,"before"):
            self.before = self.snapshot()
            self.initial = self.read()
        state = deepcopy(self.before)
        key = self.view.selected
        peer = self.peer() if self.mirror.isChecked() else None
        values = vec.copy()
        if abs(values[3])>360:
            values[3] = (values[3]+180)%360-180
        values[4] = np.clip(values[4],-90,90)
        for k in (key,peer):
            if k is None:
                continue
            if k!=key:
                values[0] = 2*self.mid-values[0]
                values[3] *= -1
            if not np.array_equal(vec[:3],self.initial[:3]):
                if self.placement is not None:
                    delta = self.placement[:3,:3]@(values[:3]-self.records[k][1])
                    if np.linalg.norm(delta)>.5:
                        self.note.setText("Move rejected • keep both anchors within 0.5 m of their automatic positions.")
                        return
                state["light_positions"][k] = values[:3].tolist()
            if self.view.allow_yaw and not np.array_equal(vec[3:],self.initial[3:]):
                state["headlamp_aim"][k] = values[3:].tolist()
        self.apply(state)

    def record(self,old):
        if hasattr(self,"before"):
            if self.before!=self.snapshot():
                self.undo.append((self.view.selected,self.before))
                self.redo.clear()
            del self.before

    def cancel(self):
        if hasattr(self,"before"):
            self.apply(self.before)
            del self.before

    def set_field(self,i,value):
        if self.saved is None or self.view.selected not in self.records:
            return
        vec = self.read()
        vec[i] = value
        self.write(vec)
        self.record(None)
        message = self.note.text()
        self.render()
        self.note.setText(message)

    def nudge(self,i,sign):
        if i>=3 and not self.view.allow_yaw:
            return
        self.set_field(i,self.read()[i]+sign*(self.view.degrees if i>=3 else self.view.snap))

    def reset_selected(self):
        self.before = self.snapshot()
        state = deepcopy(self.before)
        for values in state.values():
            values.pop(self.view.selected,None)
            if self.mirror.isChecked():
                values.pop(self.peer(),None)
        self.apply(state)
        self.record(None)
