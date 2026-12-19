import numpy as np
from PySide6.QtWidgets import QApplication,QComboBox,QPushButton,QDoubleSpinBox,QHBoxLayout,QLabel,QCheckBox
from PySide6.QtCore import Qt
from viewport import affine
from fit_scene import guides,inspect_scene

def install(ui,layout):
    v=ui.view
    ui.edits=[]
    ui.redos=[]
    select=QComboBox()
    select.addItems(["left","right","lf","rf","lr","rr"])
    layout.addWidget(QLabel("Seat preview / wheel fit anchors • Y up"))
    layout.addWidget(select)
    def pick(name):
        select.setCurrentText(name)
        v.selected=name
        v.mode="move"
        v.update()
    select.activated.connect(lambda _:pick(select.currentText()))
    v.pick=pick
    layout.addWidget(QLabel("Turn guides on in Source view to edit anchors"))

    def read():
        k=v.selected
        if k in ui.seat_fields:
            s=ui.p["config"]["seat_preview"][k]
            return np.array([*s["position"],s["yaw"]],float)
        w=ui.p["config"]["wheels"][k]
        return (ui.report["matrices"][w["node"]]@np.r_[w["point"],1])[:3]
    def record(old):
        if not np.allclose(old,read(),rtol=0,atol=1e-10):
            ui.edits.append((v.selected,old,read()))
            ui.redos.clear()
    def write(value,remember):
        k=v.selected
        old=read()
        cfg=ui.p["config"]
        if k in ui.seat_fields:
            cfg["seat_preview"][k].update(position=value[:3].tolist(),yaw=float(value[3]))
            ui.seat_fields[k].setText(", ".join(map(str,value)))
        else:
            w=cfg["wheels"][k]
            w["point"]=(np.linalg.inv(ui.report["matrices"][w["node"]])@np.r_[value,1])[:3].tolist()
            ui.wheels[k][1].setText(", ".join(map(str,w["point"])))
        update(ui)
        if remember:record(old)
    def nudge(i,d):
        if v.selected not in v.targets:return
        x=read()
        if i>=len(x):return
        mods=QApplication.keyboardModifiers()
        x[i]+=d*(v.degrees if i==3 else v.snap)*(.1 if mods&Qt.ShiftModifier else 10 if mods&Qt.ControlModifier else 1)
        write(x,True)
    def history(redo):
        src,dest=(ui.redos,ui.edits) if redo else (ui.edits,ui.redos)
        if not src:return
        if src[-1][0]=="setup":
            k,a,b=src.pop()
            ui.restore_setup(b if redo else a)
            dest.append((k,a,b))
            return
        if src[-1][0] not in v.targets:return
        k,a,b=src.pop()
        pick(k)
        write(b if redo else a,False)
        dest.append((k,a,b))
    v.read_value,v.write_value,v.nudge,v.history,v.record=read,write,nudge,history,record
    row=QHBoxLayout()
    layout.addLayout(row)
    for title,attr,start in ((" mm","snap",10),("°","degrees",5)):
        spin=QDoubleSpinBox()
        spin.setRange(.1,180)
        spin.setSuffix(title)
        spin.setValue(start)
        spin.valueChanged.connect(lambda x,key=attr:setattr(v,key,x/1000 if key=="snap" else x))
        row.addWidget(spin)
    for i,name in enumerate(("X","Y","Z","Yaw")):
        if i%2==0:
            row=QHBoxLayout()
            layout.addLayout(row)
        for d in (-1,1):
            b=QPushButton(name+("−" if d<0 else "+"))
            b.setAutoRepeat(True)
            b.clicked.connect(lambda _,j=i,s=d:nudge(j,s))
            row.addWidget(b)
    row=QHBoxLayout()
    layout.addLayout(row)
    for title,attr in (("X-ray","xray"),("Wireframe","wire")):
        box=QCheckBox(title)
        if attr=="wire":
            ui.wire_box=box
            box.toggled.connect(lambda on:ui.shading.setCurrentIndex(2 if on else 0)
                                if on!=(ui.shading.currentIndex()==2) else None)
        else:
            box.toggled.connect(lambda on,k=attr:(setattr(v,k,on),v.update()))
        row.addWidget(box)

def update(ui,refresh=False):
    cfg=ui.p["config"]
    if refresh:ui.report=inspect_scene(ui.doc,ui.data,cfg)
    info=ui.report
    v=ui.view
    low,high=np.asarray(info["bounds"])
    mid=(low+high)/2
    v.basis=np.asarray(affine({"rotation":cfg["orientation"]}))[:3,:3]*3.1/max(high-low)
    v.lines=guides(ui.doc,ui.data,cfg,info)
    points={k:s["position"] for k,s in cfg.get("seat_preview",{}).items()}
    for k,w in cfg.get("wheels",{}).items():
        if w["node"] in info["matrices"]:
            points[k]=(info["matrices"][w["node"]]@np.r_[w["point"],1])[:3]
    v.targets={k:(x-mid)@v.basis for k,x in points.items()}
    v.update()
