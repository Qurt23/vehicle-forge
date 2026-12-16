from pathlib import Path
from PySide6.QtWidgets import QComboBox,QLineEdit,QLabel,QPushButton,QHBoxLayout,QMessageBox
from PySide6.QtCore import Qt
from vehicle_identity import FIELDS,detect,full_name,migrate

class IdentityEditor:
    def identity_tools(self,body):
        self.identity_preview=QLabel()
        self.identity_preview.setWordWrap(True)
        self.identity_preview.setStyleSheet("background:#101820;padding:12px;border-left:3px solid #65cfbf;")
        self.identity_preview.setTextFormat(Qt.PlainText)
        body.addWidget(self.identity_preview)
        self.reset_property=QComboBox()
        for k in FIELDS:self.reset_property.addItem(dict(model="Internal ID",name="Display name",modelName="Model",modelYear="Model year").get(k,k.title()),k)
        body.addWidget(self.reset_property)
        def pair(*actions):
            row=QHBoxLayout()
            for title,fn in actions:
                button=QPushButton(title)
                button.clicked.connect(lambda checked=False,f=fn:f())
                row.addWidget(button)
            body.addLayout(row)
        pair(("Auto Detect Vehicle Information",lambda:self.detect_identity("fill")))
        pair(("Generate Display Name",lambda:self.change_identity({"name":full_name(self.identity_values())})))
        pair(("Reset selected property",lambda:self.detect_identity("one")))
        pair(("Reset to imported metadata",lambda:self.detect_identity("all")))
        pair(("Undo identity",lambda:self.identity_history(False)),("Redo identity",lambda:self.identity_history(True)))
        pair(("Preview in-game vehicle information",lambda:QMessageBox.information(self,"Vehicle Forge preview",self.identity_preview.text())))
        for key in FIELDS:
            field=self.fields[key]
            field.textEdited.connect(lambda value,k=key:self.manual_identity(k))
            field.textChanged.connect(self.render_identity)

    def identity_values(self):
        return {k:self.fields[k].text().strip() for k in FIELDS}

    def begin_identity(self):
        self.identity_undo=[]
        self.identity_redo=[]
        self.last_identity=self.identity_values()
        self.render_identity()

    def manual_identity(self,key):
        self.identity_undo.append((self.last_identity,self.p["identityOrigins"].copy()))
        self.identity_redo.clear()
        self.p["identityOrigins"][key]="User"
        if key in ("manufacturer","modelName","variant"):
            self.update_generated_name()
        self.last_identity=self.identity_values()
        self.render_identity()

    def update_generated_name(self):
        old=self.last_identity
        auto=full_name(old)
        without_make=full_name(dict(old,manufacturer=""))
        if old["name"] in (auto,without_make) or self.p["identityOrigins"].get("name")=="Generated":
            self.fields["name"].setText(full_name(self.identity_values()))
            self.p["identityOrigins"]["name"]="Generated"

    def identity_history(self,redo):
        src,dest=self.identity_undo,self.identity_redo
        if redo:src,dest=dest,src
        if not src:return
        dest.append((self.identity_values(),self.p["identityOrigins"].copy()))
        values,self.p["identityOrigins"]=src.pop()
        for k,v in values.items():self.fields[k].setText(v)
        self.last_identity=self.identity_values()
        self.render_identity()

    def change_identity(self,updates,sources=None):
        if not updates:return
        self.identity_undo.append((self.identity_values(),self.p["identityOrigins"].copy()))
        self.identity_redo.clear()
        for k,v in updates.items():
            self.fields[k].setText(v)
            self.p["identityOrigins"][k]="User" if sources is None else sources.get(k,"Unknown")
        if "name" not in updates and {"manufacturer","modelName","variant"}.intersection(updates):
            self.update_generated_name()
        self.last_identity=self.identity_values()
        self.render_identity()

    def detect_identity(self,mode):
        values,sources=detect(self.doc,Path(self.p["source"]))
        if mode=="fill":
            values={k:v for k,v in values.items() if not self.fields[k].text().strip()}
        elif mode=="one":
            k=self.reset_property.currentData()
            values={k:values.get(k,"")}
        else:
            if QMessageBox.question(self,"Reset identity","Replace all identity fields, including the internal ID?")!=QMessageBox.Yes:return
            values={k:values.get(k,"") for k in FIELDS}
        self.change_identity(values,sources)

    def render_identity(self,*args):
        if not self.p:return
        d=self.identity_values()
        for k,v in d.items():
            self.fields[k].setToolTip(self.p.get("identityOrigins",{}).get(k,"Saved project") if v else "Unknown")
        name=d["name"]
        prefix=d["manufacturer"]+" "
        if name.casefold().startswith(prefix.casefold()):name=name[len(prefix):]
        if d["modelYear"]:name+=" ("+d["modelYear"]+")"
        self.identity_preview.setText("VEHICLE FORGE\n"+d["manufacturer"].upper()+"\n"+name.upper()+
            "\nModel & trim: "+full_name(d)+"\nNative labels require VISE vehicle text support.")
