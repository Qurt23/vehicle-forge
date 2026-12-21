"""Source lighting workspace. Selection never writes to the project."""
import base64
from collections import Counter
from pathlib import Path
import numpy as np
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QTreeWidget,QTreeWidgetItem,
    QAbstractItemView,QLabel,QLineEdit,QComboBox,QCheckBox,QDoubleSpinBox,QFileDialog,
    QColorDialog,QPushButton,QMessageBox)
from PySide6.QtGui import QColor,QPixmap
from PySide6.QtCore import Qt
from light_assignments import (FUNCTIONS,MASKS,primitives,triangles,islands,fingerprint,
                               resolve_auto,resolve,custom_image,mapped_texture)
from native_materials import front_variants,led_mask,srgb


class LightingPanel(QWidget):
    def __init__(self,host):
        super().__init__()
        self.host=host
        self.overlay=[]
        self.token=None
        self.tree_items={}
        self.undo,self.redo=[],[]
        self.color=[1.,1.,1.]
        self.png=None
        box=QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        from emitter_panel import EmitterPanel
        self.mode=QComboBox()
        self.mode.addItems(["Emissive surfaces","Light emitters"])
        box.addWidget(self.mode)
        self.emitters=EmitterPanel(host)
        box.addWidget(self.emitters)
        self.emitters.hide()
        self.surfaces=QWidget()
        box.addWidget(self.surfaces)
        box=QVBoxLayout(self.surfaces)
        box.setContentsMargins(0,0,0,0)
        self.mode.currentIndexChanged.connect(self.switch_mode)
        def label(value):
            w=QLabel(value)
            w.setWordWrap(True)
            box.addWidget(w)
            return w
        def actions(*items):
            row=QHBoxLayout()
            for title,fn in items:
                b=QPushButton(title)
                b.clicked.connect(lambda checked=False,f=fn:f())
                row.addWidget(b)
            box.addLayout(row)
        label("Emissive surfaces")
        actions(("Auto-detect Lighting",lambda:self.refresh(True)),("Reset all",self.reset))
        self.info=label("Open a vehicle to begin.")
        self.functions=QComboBox()
        self.functions.addItem("All functions",None)
        for key,name in FUNCTIONS.items():
            self.functions.addItem(name,key)
        box.addWidget(self.functions)
        self.preview=QCheckBox("Preview assigned surfaces")
        box.addWidget(self.preview)
        self.braking=QCheckBox("Preview braking (static simulation)")
        self.braking.toggled.connect(self.highlight)
        box.addWidget(self.braking)
        label("Studio preview • static emission only. Native switching, damage and overlapping functions are unverified.")
        self.search=QLineEdit()
        self.search.setPlaceholderText("Search meshes, materials or status")
        box.addWidget(self.search)
        self.tree=QTreeWidget()
        self.tree.setHeaderLabels(["Mesh / surface","Assignment"])
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setMinimumHeight(210)
        self.tree.setColumnWidth(0,155)
        box.addWidget(self.tree)
        self.detail=label("Click geometry or select rows. Ctrl adds or removes. Expand to select islands.")
        self.role=QComboBox()
        for key,name in FUNCTIONS.items():
            self.role.addItem(name,key)
        box.addWidget(self.role)
        self.tint=QPushButton()
        self.tint.clicked.connect(self.choose_color)
        box.addWidget(self.tint)
        self.strength=QDoubleSpinBox()
        self.strength.setRange(0,100)
        self.strength.setPrefix("Intensity   ")
        self.strength.setValue(10)
        box.addWidget(self.strength)
        self.mask=QComboBox()
        self.mask.addItems(MASKS)
        box.addWidget(self.mask)
        self.image=label("")
        actions(("Load PNG",self.choose_mask),("Apply to selection",self.apply))
        actions(("Exclude",lambda:self.change({"role":"ignore"})),("Restore auto",lambda:self.change(None)))
        actions(("Undo",lambda:self.history(False)),("Redo",lambda:self.history(True)),
                ("Advanced preview…",host.lighting_dialog))
        label("Exclude prevents automatic reassignment. Original material emission remains intact. Distant LOD uses diffuse only.")
        self.functions.currentIndexChanged.connect(self.filter)
        self.search.textChanged.connect(self.filter)
        self.tree.itemExpanded.connect(self.expand)
        self.tree.itemSelectionChanged.connect(self.selection)
        self.preview.toggled.connect(self.highlight)
        self.mask.currentIndexChanged.connect(self.show_mask)
        self.strength.valueChanged.connect(self.highlight)
        self.paint_button()

    def switch_mode(self,index):
        self.surfaces.setVisible(index==0)
        self.emitters.setVisible(index==1)
        if not index:
            self.emitters.stop()
        self.refresh()

    def refresh(self,force=False):
        h=self.host
        if not h.p:return
        cfg=h.p["config"]
        token=(id(h.p),id(h.doc),str(cfg.get("orientation")),str(cfg.get("material_overrides")))
        if token!=self.token or force:
            if not self.token or self.token[:2]!=token[:2]:
                self.undo.clear()
                self.redo.clear()
            self.token=token
            self.overlay=[]
            self.digest=fingerprint(h.doc,h.data)
            self.prims={"%s:%s"%pair:p for pair,p in primitives(h.doc,cfg) if "material" in p}
            self.auto={}
            self.rear={}
            self.auto_masks={}
            self.island_mask={}
            self.warning=""
            self.islands={}
            try:
                lamps,_,white,led=resolve_auto(Path(h.p["source"]),h.doc,h.data,cfg,h.view.rows,self.rear)
                preview=dict(materials=list(h.doc["materials"]),automotive=list(h.view.rows))
                variants=front_variants(preview,led,cfg.get("material_overrides",{}),white.copy())
                for key,l in lamps.items():
                    pair=key.rsplit(":",1)[0]
                    role=l["role"]
                    if role=="indicator":role="front" if not l["yaw"] else "rear"
                    if role=="review" and l["material"] in white:role="daytime"
                    self.auto.setdefault(pair,set()).add((role,l["confidence"]))
                for key,(_,_,_,item) in self.rear.items():
                    root=key.rsplit(":",1)[0]
                    self.auto.setdefault(root,set()).discard(("review","low"))
                    self.auto[root].add((item["role"],item["confidence"]))
                for pair,indices in variants.items():
                    key="%s:%s"%pair
                    if any(preview["automotive"][slot].get("ledIslands") for slot in set(indices.values())):
                        self.island_mask[key]=set(indices)
                    for slot in set(indices.values()):
                        role=preview["automotive"][slot].get("neutralRole") or "daytime"
                        self.auto.setdefault(key,set()).add((role,"medium"))
                    self.auto[key].discard(("review","low"))
            except (ValueError,KeyError,IndexError,OSError) as exc:
                self.warning="Auto detection incomplete. "+str(exc)
            self.rear_roots={k.rsplit(":",1)[0] for k in self.rear}
            self.rebuild()
        if self.mode.currentIndex():
            self.overlay=[]
            self.emitters.start()
        else:
            self.highlight()

    @property
    def changes(self):
        return self.host.p["config"].get("lighting",{}).get("changes",{})

    def state(self,key):
        root=":".join(key.split(":")[:2])
        edit=self.changes.get(key,self.changes.get(root))
        if edit:return edit["role"],"Manual" if edit["role"]!="ignore" else "Excluded"
        if key in self.rear:
            item=self.rear[key][3]
            return item["role"],"Auto "+item["confidence"]
        if key!=root and root in self.rear_roots and root not in self.island_mask:
            return None,"Unassigned"
        if key!=root and root in self.island_mask and int(key.split(":")[-1]) not in self.island_mask[root]:
            return None,"Unassigned"
        opts=self.auto.get(root,set())
        if not opts:return None,"Unassigned"
        roles={role for role,_ in opts}
        if len(roles)!=1 or "review" in roles:return None,"Review"
        return next(iter(roles)),"Auto "+min(conf for _,conf in opts)

    def row(self,parent,key,name):
        role,status=self.state(key)
        item=QTreeWidgetItem(parent,[name,(FUNCTIONS.get(role,"")+" "+status).strip()])
        item.setData(0,Qt.UserRole,key)
        item.setToolTip(0,name)
        item.setToolTip(1,item.text(1))
        self.tree_items[key]=item
        return item

    def rebuild(self):
        selected=self.keys()
        self.tree.blockSignals(True)
        self.tree.clear()
        self.tree_items={}
        doc=self.host.doc
        counts=Counter()
        for key,p in self.prims.items():
            i,j=map(int,key.split(":"))
            mat=doc["materials"][p["material"]]
            name=f'{doc["nodes"][i]["name"]} / {j} · {mat.get("name") or p["material"]}'
            item=self.row(self.tree,key,name)
            item.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
            counts[self.state(key)[0]]+=1
        for key in set(self.changes)|set(selected):
            root=key.rsplit(":",1)[0]
            if root in self.prims:
                self.expand(self.tree_items[root])
                self.tree_items[root].setExpanded(True)
        for key,item in self.tree_items.items():
            if key in selected:item.setSelected(True)
            if key.count(":")==2 and key in self.changes:counts[self.state(key)[0]]+=1
        self.tree.blockSignals(False)
        for i,k in enumerate(FUNCTIONS,1):
            self.functions.setItemText(i,f"{FUNCTIONS[k]}   ·   {counts[k] or 'missing'}")
        stale=self.host.p["config"].get("lighting",{}).get("source",self.digest)!=self.digest
        self.info.setText("Source changed. Reset stale edits before compiling." if stale else self.warning or
            f"{len(self.prims)} surfaces · {len(self.changes)} edits · {sum(self.state(k)[1]=='Review' for k in self.prims)} to review")
        self.filter()
        self.selection()

    def groups(self,key):
        if key not in self.islands:
            self.islands[key]=islands(triangles(self.host.doc,self.host.data,self.prims[key]))
        return self.islands[key]

    def expand(self,item):
        key=item.data(0,Qt.UserRole)
        if key in self.prims and not item.childCount():
            for n,ids in self.groups(key).items():
                self.row(item,f"{key}:{n}",f"Island {n} · {len(ids)} vertices")

    def keys(self):
        return [i.data(0,Qt.UserRole) for i in self.tree.selectedItems() if not i.isHidden()]

    def filter(self,*_):
        if self.token is None:return
        role=self.functions.currentData()
        q=self.search.text().lower()
        for k,it in reversed(list(self.tree_items.items())):
            name=it.toolTip(0)+" "+it.text(1)+(" "+it.parent().text(0) if it.parent() else "")
            match=q in name.lower() and (not role or self.state(k)[0]==role)
            it.setHidden(not match and not any(not it.child(i).isHidden() for i in range(it.childCount())))
        self.highlight()

    def selection(self):
        keys=self.keys()
        if len(keys)==1:
            k=keys[0]
            role,status=self.state(k)
            self.detail.setText(f"{status} · {self.tree_items[k].text(0)}")
            if role in FUNCTIONS:self.role.setCurrentIndex(self.role.findData(role))
            e=self.changes.get(k,self.changes.get(":".join(k.split(":")[:2]),{}))
            mat=self.host.doc["materials"][self.prims[":".join(k.split(":")[:2])]["material"]]
            factor=mat.get("emissiveFactor",[])
            if not e and role in ("tail","brake"):
                e=dict(color=[1.,.004,.001],strength=8 if role=="brake" else 2)
            self.color=e.get("color",factor if any(factor) else [1.,1.,1.])
            strength=mat.get("extensions",{}).get("KHR_materials_emissive_strength",{}).get("emissiveStrength",1)
            self.strength.setValue(e.get("strength",strength if any(factor) else 10))
            self.png=e.get("png")
            root=":".join(k.split(":")[:2])
            mat=self.host.doc["materials"][self.prims[root]["material"]]
            default="Source emission" if "emissiveTexture" in mat else self.auto_masks.get(root,"Solid")
            self.mask.setCurrentText(e.get("mask",default))
            self.paint_button()
            self.show_mask()
        else:self.detail.setText(f"{len(keys)} selected · Ctrl-click to toggle")
        self.highlight()

    def paint_button(self):
        c=QColor(*(srgb(v) for v in self.color))
        self.tint.setText("Emission   "+c.name())
        self.tint.setStyleSheet("border-left:12px solid "+c.name())

    def choose_color(self):
        col=QColorDialog.getColor(QColor(*(srgb(v) for v in self.color)),self)
        if col.isValid():
            self.color=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in col.getRgbF()[:3]]
            self.paint_button()
            self.highlight()

    def choose_mask(self):
        path,_=QFileDialog.getOpenFileName(self,"Emission mask","","PNG (*.png)")
        if not path:return
        try:
            if Path(path).stat().st_size>9*1024*1024:raise ValueError("Mask exceeds 9 MiB")
            data=base64.b64encode(Path(path).read_bytes()).decode()
            custom_image(data)
            self.png=data
            self.mask.setCurrentText("Custom PNG")
            self.show_mask()
        except (ValueError,OSError) as exc:self.image.setText(str(exc))

    def show_mask(self,*_):
        keys=self.keys()
        self.image.clear()
        if not keys or self.mask.currentIndex()==0:return
        try:
            if self.mask.currentIndex()==3:
                data=custom_image(self.png)
            else:
                h=self.host
                prim=self.prims[":".join(keys[0].split(":")[:2])]
                mat=h.doc["materials"][prim["material"]]
                ref=mat.get("emissiveTexture") if self.mask.currentIndex()==1 else mat.get("pbrMetallicRoughness",{}).get("baseColorTexture")
                if not ref:raise ValueError("No compatible texture")
                data=mapped_texture(Path(h.p["source"]),h.doc,h.data,ref)
                if self.mask.currentIndex()==2:
                    from native_materials import led_mask
                    data=led_mask(data)
            pic=QPixmap()
            if not pic.loadFromData(data):raise ValueError("Cannot preview this texture")
            self.image.setPixmap(pic.scaled(216,86,Qt.KeepAspectRatio))
        except (OSError,ValueError,KeyError) as exc:self.image.setText(str(exc))

    def apply(self):
        edit=dict(role=self.role.currentData(),color=self.color,strength=self.strength.value(),mask=self.mask.currentText())
        if edit["mask"]=="Custom PNG":
            if not self.png:
                self.info.setText("Load a PNG first.")
                return
            edit["png"]=self.png
        self.change(edit)

    def change(self,edit):
        if not self.keys():return
        cfg=self.host.p["config"]
        if cfg.get("lighting",{}).get("source",self.digest)!=self.digest:
            self.info.setText("Reset stale lighting before editing.")
            return
        changes=dict(self.changes)
        for k in self.keys():
            if k in self.prims:
                changes={n:v for n,v in changes.items() if not n.startswith(k+":")}
            if edit:changes[k]=edit
            else:changes.pop(k,None)
        state=dict(version=1,source=self.digest,changes=changes)
        try:
            resolve(self.host.doc,self.host.data,dict(cfg,lighting=state))
        except (ValueError,KeyError,IndexError) as exc:
            self.info.setText(str(exc))
            return
        self.set_state(state if changes else None)

    def set_state(self,state,record=True):
        cfg=self.host.p["config"]
        if record:
            self.undo.append(cfg.get("lighting"))
            self.redo.clear()
        if state:cfg["lighting"]=state
        else:cfg.pop("lighting",None)
        self.rebuild()

    def history(self,forward):
        src,dest=(self.redo,self.undo) if forward else (self.undo,self.redo)
        if src:
            dest.append(self.host.p["config"].get("lighting"))
            self.set_state(src.pop(),False)

    def reset(self):
        if self.token and QMessageBox.question(self,"Reset lighting","Remove all manual lighting assignments and exclusions?")==QMessageBox.Yes:
            self.set_state(None)

    def highlight(self,*_):
        self.overlay=[]
        if not self.token or self.mode.currentIndex():return
        v=self.host.view
        selected=set(self.keys())
        role=self.functions.currentData()
        for pair,part in zip(getattr(v,"part_keys",[]),v.parts):
            if not pair:continue
            key="%s:%s"%pair
            _,_,pts,n,ix=part
            keys=[key]+[k for k in selected|self.changes.keys() if k.startswith(key+":")]
            if (self.preview.isChecked() and key in self.rear_roots and
                    key not in self.changes and key not in selected):
                fs=ix.reshape(-1,3)
                for function in ("tail","brake"):
                    if role and role!=function or function=="brake" and not self.braking.isChecked():
                        continue
                    ids=[vtx for name,(pair_id,_,vertices,item) in self.rear.items()
                         if pair_id==pair and item["role"]==function and name not in keys for vtx in vertices]
                    if ids:
                        indices=fs[np.isin(fs[:,0],ids)].ravel()
                        if indices.size:
                            gain=8 if function=="brake" else 2
                            self.overlay.append((pts,n,indices,[gain,.004*gain,.001*gain]))
                if key not in self.island_mask:keys.remove(key)
            for k in keys:
                r,_=self.state(k)
                if k not in selected and not (self.preview.isChecked() and r in FUNCTIONS and (not role or role==r)):continue
                indices=ix
                if k==key and key in self.island_mask and k not in selected and k not in self.changes:
                    fs=ix.reshape(-1,3)
                    indices=fs[np.isin(fs[:,0],list(self.island_mask[key]))].ravel()
                if k!=key:
                    ids=self.groups(key).get(int(k.split(":")[2]),[])
                    fs=ix.reshape(-1,3)
                    indices=fs[np.isin(fs[:,0],ids)].ravel()
                rgb=[.02,.85,.7]
                if self.preview.isChecked():
                    e=self.changes.get(k,{})
                    color=self.color if k in selected else e.get("color",[1,.08,.02] if r in ("brake","tail") else [1,1,1])
                    intensity=self.strength.value() if k in selected else e.get("strength",1)
                    if r=="brake" and not self.braking.isChecked():
                        intensity=0
                    rgb=[c*intensity for c in color]
                if indices.size:self.overlay.append((pts,n,indices,rgb))
        v.update()

    def pick(self,point,add):
        v=self.host.view
        inv,ok=v.matrix.inverted()
        if not ok:return
        from PySide6.QtGui import QVector3D
        def unproject(z):
            p=inv.map(QVector3D(2*point[0]/v.width()-1,1-2*point[1]/v.height(),z))
            return np.array([p.x(),p.y(),p.z()])
        eye=unproject(-1)
        ray=unproject(1)-eye
        best=float("inf")
        hit=None
        for pair,(mesh,_,pts,_,ix) in zip(v.part_keys,v.parts):
            if not pair or mesh in getattr(v,"hidden",()):continue
            a,b,c=pts[ix.reshape(-1,3)].transpose(1,0,2)
            h=np.cross(ray,c-a)
            det=np.sum((b-a)*h,axis=1)
            scale=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1e-12)
            q=np.cross(eye-a,b-a)
            u=np.sum((eye-a)*h,axis=1)*scale
            w=(q@ray)*scale
            t=np.sum((c-a)*q,axis=1)*scale
            valid=(u>=0)&(w>=0)&(u+w<=1)&(t>0)&(t<best)
            if valid.any():
                i=np.where(valid,t,np.inf).argmin()
                best=t[i]
                hit=("%s:%s"%pair,int(ix[3*i]))
        if not add:self.tree.clearSelection()
        if hit and hit[0] in self.tree_items:
            key,vertex=hit
            self.search.clear()
            self.functions.setCurrentIndex(0)
            item=self.tree_items[key]
            if item.isExpanded():
                sub=next(n for n,ids in self.groups(key).items() if vertex in ids)
                item=self.tree_items[f"{key}:{sub}"]
            item.setSelected(not item.isSelected())
            self.tree.scrollToItem(item)
