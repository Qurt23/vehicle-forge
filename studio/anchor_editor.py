import numpy as np
from PySide6.QtWidgets import QApplication,QComboBox,QPushButton,QDoubleSpinBox,QHBoxLayout,QLabel,QCheckBox
from PySide6.QtCore import Qt
from fit_scene import guides,inspect_scene,guide_frame,occupant_units

def install(ui,layout):
    v=ui.view
    ui.edits=[]
    ui.redos=[]
    select=QComboBox()
    select.addItems(["left","right","steering","lf","rf","lr","rr"])
    layout.addWidget(QLabel("Occupant / steering / wheel anchors • Y up"))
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
        if k=="steering":return np.asarray(ui.p["config"]["steering_target"],float)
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
            cfg["seat_preview"][k].update(position=value[:3].tolist(),yaw=float(value[3]),confidence="Manual")
            ui.seat_fields[k].setText(", ".join(map(str,value)))
        elif k=="steering":
            cfg["steering_target"]=value[:3].tolist()
            ui.steering_field.setText(", ".join(map(str,value[:3])))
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
        step=v.degrees if i==3 else v.snap*(v.seat_units[i] if v.selected in ui.seat_fields or v.selected=="steering" else 1.)
        x[i]+=d*step*(.1 if mods&Qt.ShiftModifier else 10 if mods&Qt.ControlModifier else 1)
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

def toggle_occupants(ui):
    if not ui.p or ui.nav.currentRow()!=4:return
    if ui.show_occupants.isChecked() and not ui.guides.isChecked():
        ui.guides.setChecked(True)
    elif ui.guides.isChecked() and ui.lod.currentIndex()==0:
        update(ui)


def read_native_pose(ui,quiet=False):
    if not ui.p:return
    from occupant_pose import current,cached
    state=ui.pose_state.currentData()
    ui.native_occupant_pose=None
    if state not in ("estimated","offline_fixed_grip"):
        try:
            ui.native_occupant_pose=current(ui.p,ui.runner_key,state)
            ui.native_occupant_pose["recorded"]=False
        except (OSError,ValueError,KeyError,TypeError):
            try:
                ui.native_occupant_pose=cached(ui.p,state)
                ui.native_occupant_pose["recorded"]=True
            except (OSError,ValueError,KeyError,TypeError) as exc:
                if not quiet:ui.say(str(exc),"warning")
    if not quiet:
        ui.show_occupants.setChecked(True)
        ui.guides.setChecked(True)
    if getattr(ui,"report",None) is not None and ui.guides.isChecked():update(ui)


def clear_native_pose(ui):
    ui.pose_state.setCurrentIndex(ui.pose_state.findData("estimated"))
    ui.native_occupant_pose=None
    if ui.p:update(ui)


def update(ui,refresh=False):
    cfg=ui.p["config"]
    if refresh:ui.report=inspect_scene(ui.doc,ui.data,cfg)
    info=ui.report
    v=ui.view
    mid,v.basis=guide_frame(cfg,info,v.source_bounds)
    if refresh:
        ui.occupant_units=occupant_units(info)
        # Reuse the same axle fit as native seat placement when configured.
        import reference_data
        from complex_drawable import scene_instances
        if reference_data.settings().is_file():
            try:
                ref=reference_data.reference(cfg.get("donor","phoenix")+".zft")[1]
                placement=scene_instances(ui.doc,cfg,ref,placement_only=True)
                factors=np.diag(placement)[:3]
                if np.isfinite(factors).all() and (factors>0).all():
                    ui.occupant_units=1./factors
            except (OSError,ValueError,KeyError,IndexError,ZeroDivisionError):
                pass  # Offline preview still works before wheel setup.
    v.seat_units=np.broadcast_to(ui.occupant_units,(3,))
    capture=getattr(ui,"native_occupant_pose",None)
    if capture is not None:
        from occupant_pose import placement
        try:
            if (capture["fit"]["donor"]!=ui.p["template"]
                    or not np.allclose(capture["fit"]["orientation"],cfg["orientation"])
                    or not np.allclose(placement(ui.p,ui.doc),capture["fit"]["placement"])):
                ui.native_occupant_pose=capture=None
        except (OSError,ValueError,KeyError,IndexError):
            ui.native_occupant_pose=capture=None
    offline_sequence=ui.pose_state.currentData()=="offline_fixed_grip"
    if refresh:
        ui.offline_steering_sequence=None
        from offline_passenger import load, load_driver
        try:ui.offline_passenger=load(ui.p,ui.doc)
        except (OSError,ValueError,TypeError,KeyError,IndexError,np.linalg.LinAlgError):ui.offline_passenger=None
        try:ui.offline_driver=load_driver(ui.p,ui.doc)
        except (OSError,ValueError,TypeError,KeyError,IndexError,np.linalg.LinAlgError):ui.offline_driver=None
    if offline_sequence and getattr(ui,"offline_steering_sequence",None) is None:
        from offline_passenger import load_steering_sequence
        try:ui.offline_steering_sequence=load_steering_sequence(ui.p,ui.doc)
        except (OSError,ValueError,TypeError,KeyError,IndexError,np.linalg.LinAlgError):ui.offline_steering_sequence=None
    sequence=getattr(ui,"offline_steering_sequence",None) if offline_sequence else None
    ui.steering_phase_label.setVisible(offline_sequence)
    ui.steering_phase.setVisible(offline_sequence)
    ui.steering_phase.setEnabled(bool(sequence))
    if sequence:
        ui.steering_phase.blockSignals(True)
        ui.steering_phase.setRange(0,len(sequence)-1)
        ui.steering_phase.blockSignals(False)
        time,phase_reference=sequence[ui.steering_phase.value()]
        ui.steering_phase_label.setText(f"Fixed-grip animation sample {time:.3f} s (offline)")
    elif offline_sequence:
        ui.steering_phase_label.setText("Prepare the local fixed-grip animation sequence")
    offline=getattr(ui,"offline_passenger",None)
    driver_reference=getattr(ui,"offline_driver",None)
    if offline_sequence:driver_reference=phase_reference if sequence else None
    driver=cfg.get("seat_preview",{}).get("left")
    driver_reference=driver_reference if driver is not None and (capture is None or capture["pose"]["occupants"].get("driver") is None) and ui.pose_state.currentData()!="estimated" else None
    passenger=cfg.get("seat_preview",{}).get("right")
    offline=offline if passenger is not None and (capture is None or capture["pose"]["occupants"].get("passenger") is None) and ui.pose_state.currentData()!="estimated" else None
    estimated_sides=set(cfg.get("seat_preview",{}))
    if capture is not None:
        estimated_sides-={side for role,side in (("driver","left"),("passenger","right"))
                          if capture["pose"]["occupants"].get(role) is not None}
    elif ui.pose_state.currentData()!="estimated":
        estimated_sides.clear()
    if offline is not None:estimated_sides.discard("right")
    if driver_reference is not None:estimated_sides.discard("left")
    v.lines=guides(ui.doc,ui.data,cfg,info,frame=(mid,v.basis),
                   occupants=ui.show_occupants.isChecked(),units=ui.occupant_units,occupant_sides=estimated_sides)
    missing=[title for key,title in (("left","Driver"),("right","Passenger"))
             if key not in cfg.get("seat_preview",{})]
    ui.seat_status.setText((" / ".join(missing)+" seat not detected or set. Use Auto Fit or enter XYZ and yaw.")
                           if missing else "Driver and passenger anchors available.")
    if ui.show_occupants.isChecked():
        if offline is not None:
            from offline_passenger import lines as passenger_lines
            v.lines+=passenger_lines(offline,passenger,mid,v.basis)
        if driver_reference is not None:
            from offline_passenger import lines as driver_lines
            v.lines+=driver_lines(driver_reference,driver,mid,v.basis)
        if capture is not None:
            from occupant_pose import lines
            measured,predicted=lines(capture,mid,v.basis,cfg)
            v.lines+=measured
            status=f"{'Saved native' if capture.get('recorded') else 'Native captured'} pose #{capture['pose']['sample']} (orange; speed {capture['pose'].get('speed') or 0:.2f})."
            samples=capture["pose"].get("seatSamples",{})
            if samples:status+=" Seats: "+", ".join(f"{seat} #{sample['sample']}" for seat,sample in samples.items())+"."
            if predicted:status+=" Edited position preview. Recompile and capture to verify."
            if estimated_sides:status+=" Estimated: "+", ".join("Driver" if side=="left" else "Passenger" for side in sorted(estimated_sides))+"."
            ui.seat_status.setText(status+" Green: measured steering target. Blue: requested target.")
        else:
            if ui.pose_state.currentData()=="estimated":
                status=" Estimated guides (manual preview)."
            elif offline is not None or driver_reference is not None:
                status=" Offline reference poses; runtime animation may differ."
            else:
                status=" No matching native capture or prepared reference. Prepare local reference poses or read a native pose."
            ui.seat_status.setText(ui.seat_status.text()+status)
        if offline is not None:
            ui.seat_status.setText(ui.seat_status.text()+f" Passenger: native {offline[0]} reference animation (offline; runtime IK unverified).")
        if driver_reference is not None:
            if offline_sequence:
                ui.seat_status.setText(ui.seat_status.text()+" Native fixed-grip clip sample. Phase is manually selected; runtime blend, IK and steering input mapping are unverified.")
            else:
                ui.seat_status.setText(ui.seat_status.text()+f" Driver: native {driver_reference[0]} steering reference (offline; runtime IK unverified).")
        if (offline is not None and passenger.get("yaw",0)) or (driver_reference is not None and driver.get("yaw",0)):
            ui.seat_status.setText(ui.seat_status.text()+" Offline native reference retains animation heading; edited yaw is unverified.")
    points={k:s["position"] for k,s in cfg.get("seat_preview",{}).items()}
    if "steering_target" in cfg:
        points["steering"]=cfg["steering_target"]
        if "steering_normal" in cfg:
            normal=np.asarray(cfg["steering_normal"],dtype=float)
            if normal.shape==(3,) and np.isfinite(normal).all() and np.linalg.norm(normal)>1e-8:
                origin=np.asarray(cfg["steering_target"],dtype=float)
                end=origin+normal/np.linalg.norm(normal)*.2*float(np.mean(ui.occupant_units))
                v.lines.append(((.34,.82,1.),(origin-mid)@v.basis,(end-mid)@v.basis))
    for k,w in cfg.get("wheels",{}).items():
        if w["node"] in info["matrices"]:
            points[k]=(info["matrices"][w["node"]]@np.r_[w["point"],1])[:3]
    v.targets={k:(x-mid)@v.basis for k,x in points.items()}
    v.update()
