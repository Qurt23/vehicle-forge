"""Qt workspace layout, view management and project recovery."""
import json, os, time, sys
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtGui import QAction,QColor,QIcon,QPixmap,QPainter,QFont,QKeySequence,QShortcut
from PySide6.QtCore import Qt,QSize,QTimer,QSettings,QSignalBlocker
from project import HOME, workspace_paths, package_storage, load, save, model_hash, read_geometry_source
from vehicle_runtime import library, runners
from runner_status import format_status, unavailable_status

PAGES=["Overview / Identity","Geometry","Materials","Components","Seats & Occupants",
       "Wheels & Suspension","Advanced / Skeleton","Handling & Physics","LODs","Build & Install","Package Manager","Lighting"]
GLYPHS=[0xe80f,0xf158,0xe790,0xe74c,0xe77b,0xe804,0xe8a9,0xe9d9,0xe81e,0xe90f,0xe7b8,0xe706]

def icon(code,col="#c9d1db"):
    pix=QPixmap(48,48)
    pix.fill(Qt.transparent)
    paint=QPainter(pix)
    font=QFont("Segoe MDL2 Assets")
    font.setPixelSize(34)
    paint.setFont(font)
    paint.setPen(QColor(col))
    paint.drawText(pix.rect(),Qt.AlignCenter,chr(code))
    paint.end()
    return QIcon(pix)

def text(s):
    out=QLabel(s)
    out.setWordWrap(True)
    out.setTextFormat(Qt.PlainText)
    out.setObjectName("muted")
    return out

def button(layout,title,func,primary=False):
    b=QPushButton(title)
    if primary:b.setObjectName("primary")
    b.clicked.connect(lambda:func())
    layout.addWidget(b)
    return b

THEME="""
QMainWindow,QWidget{background:#151b21;color:#dce1e8;font:10pt 'Segoe UI'}
QMenuBar,QMenuBar::item,QMenu,QMenu::item,QToolBar{background:#192128}
QMenuBar::item{padding:5px 10px}
QMenu::item{padding:7px 26px}
QMenu::item:selected,QMenuBar::item:selected{background:#343e4a}
QToolBar{spacing:3px;padding:4px 8px;border:0;border-bottom:1px solid #373b43}
QToolBar::separator{background:#3a404a;width:1px;margin:6px}
QToolButton{padding:6px;border-radius:3px;background:transparent}
QToolButton:hover,QPushButton:hover{background:#39434e}
QToolButton:pressed,QPushButton:pressed{background:#405260}
QToolButton#install,QPushButton#primary{background:#63dfc7;color:#102624;font-weight:600}
QToolButton#install:hover,QPushButton#primary:hover{background:#90ead7}
QPushButton{background:#2b3038;border:1px solid #3a4049;border-radius:3px;padding:7px 9px}
QWidget:disabled{color:#8594a2}
QPushButton#primary:disabled{background:#29363e;color:#94a1ac}
QLabel#success{color:#69e3bf;font-weight:600}
QLabel#error{color:#ff9797;font-weight:600}
QLabel#brand{color:#71dfc6;font-weight:600;padding:5px 2px}
QLabel#muted{color:#bac6d3;font-size:9pt}
QLabel#head{font:600 12pt 'Segoe UI';color:#f3f5f8}
QLabel#hero{font:600 18pt 'Segoe UI';color:#f3f5f8}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QPlainTextEdit{padding:6px;background:#14171c;border:1px solid #363b44;border-radius:3px;selection-background-color:#33685f}
QLineEdit:focus,QComboBox:focus,QPushButton:focus,QDoubleSpinBox:focus{border:1px solid #65cfbb}
QComboBox QAbstractItemView{background:#22262c;selection-background-color:#355952}
QTreeWidget,QListWidget{border:0;background:#11171d;outline:none}
QTreeWidget::item,QListWidget::item{padding:5px 3px;border-radius:3px}
QListWidget#nav::item{padding:4px 5px}
QListWidget::item:hover,QTreeWidget::item:hover{background:#2b3139}
QTreeWidget::item:selected,QListWidget::item:selected{background:#24433f;color:#92e9d8}
QScrollArea,QTabWidget::pane{border:0}
QSplitter::handle{background:#101216;width:3px}
QTabBar::tab{padding:6px 12px;color:#a8b2c1;background:#192128;border-bottom:2px solid transparent}
QTabBar::tab:selected{border-color:#63dfc7;color:#f0f3f5}
QStatusBar{border-top:1px solid #353942}
QProgressBar{border:0;background:#252930}
QProgressBar::chunk{background:#63dfc7}
QScrollBar:vertical{width:10px;background:#181b20}
QScrollBar::handle:vertical{background:#49505a;min-height:24px;border-radius:3px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QLabel,QCheckBox,QRadioButton{background:transparent}
QDialog,QWizard,QWizardPage,QMessageBox{background:#151b21}
QHeaderView::section{background:#202b33;color:#c1cdd7;font-weight:600;padding:7px;border:0;border-bottom:1px solid #35434d}
QTreeWidget#library::item{padding:10px 6px;border-bottom:1px solid #202b33}
QTreeWidget{alternate-background-color:#172028;selection-background-color:#204841}
QWidget#rail{background:#11171d;border-right:1px solid #29363e}
QWidget#rail QPushButton{text-align:left;padding:9px 12px}
QLabel#eyebrow{font:600 9pt 'Segoe UI';color:#73dcca;padding:2px 0}
QListWidget#nav::item:selected{border-left:3px solid #63dfc7;background:#1f3a39;color:#91efdb}
QGroupBox{border:1px solid #35424a;margin-top:12px;padding-top:10px}
QGroupBox::title{color:#74dfca;subcontrol-origin:margin;left:8px;padding:0 6px}
QCheckBox,QRadioButton{spacing:7px;padding:2px 0}
QCheckBox::indicator,QTreeWidget::indicator{width:13px;height:13px;border:1px solid #728596;border-radius:2px;background:#11171d}
QCheckBox::indicator:checked,QTreeWidget::indicator:checked{background:#63dfc7;border:2px solid #305d58;width:11px;height:11px}
QCheckBox::indicator:indeterminate,QTreeWidget::indicator:indeterminate{background:#48766e}
QCheckBox::indicator:disabled{border-color:#44545e}
QToolTip{background:#24323d;color:white;border:1px solid #49616b;padding:5px}
QProgressBar{text-align:center;color:#e5f4f3;min-height:4px}
QProgressBar::chunk{background:#20766e}
QSplitter::handle:hover{background:#4cb8a8}
QSplitter::handle:horizontal{width:5px}
QSplitter::handle:vertical{height:5px}
QPlainTextEdit#log{font:9pt 'Consolas';background:#10161b}
QStatusBar::item{border:0}
"""

class Workspace:
    def shell(self,root,col):
        self.prefs=(QSettings(str(HOME/"verify.ini"), QSettings.IniFormat)
                    if getattr(self,"_test_settings",False) else QSettings("VehicleForge","VehicleForge"))
        self.setWindowIcon(QIcon(str(Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))/"assets/branding/app.ico")))
        self.stack=QStackedWidget()
        self.setCentralWidget(self.stack)
        self.stack.addWidget(root)
        self.welcome=QWidget()
        self.stack.addWidget(self.welcome)
        self.stack.setCurrentIndex(1)
        self.packages=[]
        self.setAcceptDrops(True)
        self.stack.currentChanged.connect(lambda index:self.tools.setVisible(index==0))
        self.menus={s:self.menuBar().addMenu(s) for s in ("File","Edit","View","Vehicle","Tools","Build","Help")}
        self.tools=self.addToolBar("Vehicle tools")
        self.tools.setMovable(False)
        self.tools.setIconSize(QSize(19,19))
        self.tools.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.requires=[]
        def cmd(menu,name,fn,code=None,key=None,project=True,short=None):
            a=QAction(icon(code) if code else QIcon(),name,self)
            a.triggered.connect(lambda:fn())
            if key:a.setShortcut(QKeySequence(key))
            a.setToolTip(name+("   "+key if key else ""))
            self.menus[menu].addAction(a)
            if code:
                self.tools.addAction(a)
                w=self.tools.widgetForAction(a)
                if short:a.setIconText(short)
                else:w.setToolButtonStyle(Qt.ToolButtonIconOnly)
            if project:self.requires.append(a)
            return a
        cmd("File","Welcome",self.home,0xe80f,project=False)
        cmd("File","Installed vehicles",lambda:(self.home(),self.landing.show_installed()),project=False)
        cmd("File","New vehicle",self.wizard,0xe710,"Ctrl+N",False)
        cmd("File","Open project",self.open_file,0xe8e5,"Ctrl+O",False)
        cmd("File","Save project",self.save_file,0xe74e,"Ctrl+S")
        from import_dialog import auto_import, diagnostics
        cmd("File","Auto Import Vehicle",lambda:auto_import(self),0xe8b5,"Ctrl+Shift+I",False,"Auto Import")
        cmd("File","Import GLB / glTF",self.import_file,None,"Ctrl+I",False)
        from gta5_import import import_vehicle
        cmd("File","Import GTA V Vehicle (Experimental)",lambda:import_vehicle(self),0xe804,project=False,short="GTA V")
        cmd("Vehicle","Import diagnostics",lambda:diagnostics(self),0xe9d9,"Ctrl+Shift+D",True)
        cmd("File","Duplicate project",lambda:self.save_file(True))
        cmd("File","Export source package",self.export_file)
        self.tools.addSeparator()
        cmd("Edit","Undo anchor edit",lambda:self.view.history(False),0xe7a7)
        cmd("Edit","Redo anchor edit",lambda:self.view.history(True),0xe7a6)
        cmd("Edit","Preferences",self.settings_dialog,project=False)
        self.tools.addSeparator()
        cmd("Vehicle","Auto Configure Vehicle",self.auto_dialog,0xe945,short="Configure")
        cmd("Vehicle","Lighting...",lambda:self.navigate(11))
        cmd("Vehicle","Inspect handling",lambda:self.navigate(7))
        cmd("Tools","Validate project",self.validate_async,0xe73e,"F7",short="Validate")
        cmd("Tools","Open build directory",self.open_builds,project=False)
        cmd("View","Viewport only",self.full_view,None,"F11")
        cmd("View","Restore layout",self.restore_layout)
        cmd("View","Output panel",self.toggle_console,None,"Ctrl+J")
        cmd("Help","Vehicle Forge guide",self.guide,project=False)
        cmd("Help","GTA V import guide",lambda:os.startfile("https://github.com/zexrox/vehicle-forge/blob/main/docs/GTA-V.md"),project=False)
        spacer=QWidget()
        spacer.setStyleSheet("background:transparent")
        spacer.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
        self.tools.addWidget(spacer)
        cmd("Build","Compile vehicle",lambda:self.build(False),0xe90f,"F8",short="Compile")
        add=cmd("Build","Compile and install",lambda:self.build(True),0xe896,"Ctrl+F8",short="Compile + install")
        self.install_action=add
        self.tools.widgetForAction(add).setObjectName("install")
        add.setIcon(icon(0xe896,"#132a26"))
        cmd("Build","Launch Game",self.launch_game,0xe768,project=False,short="Launch Game")
        for a in self.requires:a.setEnabled(False)
        self.split=QSplitter()
        self.vertical=QSplitter(Qt.Vertical)
        self.vertical.addWidget(self.split)
        self.vertical.setCollapsible(0,False)
        col.addWidget(self.vertical,1)
        self.left=QWidget()
        self.split.addWidget(self.left)
        l=QVBoxLayout(self.left)
        l.setContentsMargins(8,8,8,8)
        title=QLabel("PROJECT")
        title.setObjectName("eyebrow")
        l.addWidget(title)
        self.nav=QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setIconSize(QSize(19,19))
        for i,s in enumerate(PAGES):
            item=QListWidgetItem(icon(GLYPHS[i]),"  "+s,self.nav)
            item.setToolTip(s)
        self.nav.setMaximumHeight(440)
        self.nav.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.project_split=QSplitter(Qt.Vertical)
        self.project_split.setChildrenCollapsible(False)
        l.addWidget(self.project_split)
        self.project_split.addWidget(self.nav)
        hierarchy=QWidget()
        self.project_split.addWidget(hierarchy)
        l=QVBoxLayout(hierarchy)
        l.setContentsMargins(0,5,0,0)
        section=QLabel("HIERARCHY")
        section.setObjectName("eyebrow")
        l.addWidget(section)
        self.search=QLineEdit()
        self.search.setPlaceholderText("Filter meshes and materials")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_tree)
        l.addWidget(self.search)
        self.tree=QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.currentItemChanged.connect(self.inspect)
        self.tree.itemChanged.connect(self.visibility)
        l.addWidget(self.tree,2)
        self.project_split.setSizes([365,240])
        self.installed=QListWidget()
        self.installed.setMaximumHeight(180)
        self.installed.currentItemChanged.connect(self.package_details)
        self.panel_map={}
        self.clean_state=""
        self.validation="Unchecked"
        self.last_job=""
        return self.split

    def init_inspector(self):
        self.inspector=QWidget()
        layout=QVBoxLayout(self.inspector)
        layout.setContentsMargins(7,6,6,2)
        self.heading=QLabel("Overview")
        self.heading.setObjectName("head")
        layout.addWidget(self.heading)
        self.tabs=QTabWidget()
        self.tabs.tabBar().hide()
        layout.addWidget(self.tabs)
        self.split.addWidget(self.inspector)
        self.split.setCollapsible(1,False)
        self.split.setSizes([216,940,348])
        self.split.setStretchFactor(1,1)
        self.left.setMinimumWidth(202)
        self.inspector.setMinimumWidth(292)

    def page(self,tab):
        s=QScrollArea()
        s.setWidgetResizable(True)
        w=QWidget()
        layout=QVBoxLayout(w)
        layout.setContentsMargins(4,8,7,6)
        layout.setSpacing(9)
        s.setWidget(w)
        self.tabs.addTab(s,tab)
        self.panel_map[tab]=layout
        return layout

    def complete_shell(self,col):
        self.panel_map["Identity"].insertWidget(0,text("Vehicle details and package identity"))
        self.panel_map["Materials"].insertWidget(0,text("CLASSIFICATION   /   AUTO OR OVERRIDE"))
        self.panel_map["Materials"].insertWidget(2,text("Use the hierarchy to find and highlight materials. Swatches show source color without texture sampling."))
        for title in ("Model","LODs","Build","Packages"):
            box=self.page(title)
            if title=="Model":
                self.model_info=text("")
                box.addWidget(self.model_info)
                button(box,"Isolate selection",self.isolate)
                button(box,"Show all geometry",self.show_all)
                button(box,"Frame vehicle",self.reset)
                box.addWidget(text("Visibility changes affect the preview only. Use Components for compiled donor exclusions."))
            elif title=="LODs":
                self.lod_info=text("")
                box.addWidget(self.lod_info)
                for i,s in enumerate(("Source","High","Medium","Distant")):
                    button(box,s,lambda n=i:self.set_lod(n))
                box.addWidget(text("Fitted views estimate geometry after wheel alignment. The runtime selects the active native LOD. Compile to rebuild all three resources."))
                button(box,"Rebuild all resources",lambda:self.build(False))
            elif title=="Build":
                self.build_state=text("Validate the source before compiling.")
                box.addWidget(self.build_state)
                self.requirements=text("Native prerequisites have not been checked.")
                box.addWidget(self.requirements)
                button(box,"Check build prerequisites",lambda:self.start_job("requirements"))
                button(box,"Game Data && Resources…",self.prepare_references)
                self.runner_label=text(self.runner_summary())
                self.runner_label.setWordWrap(True)
                box.addWidget(self.runner_label)
                button(box,"Runner profiles…",self.runner_dialog)
                button(box,"Install existing package…",self.copy_package)
                button(box,"Validate source",self.validate_async)
                button(box,"Compile vehicle",lambda:self.build(False))
                button(box,"Compile + install",lambda:self.build(True),True)
                button(box,"Export source package",self.export_file)
                button(box,"Open build directory",self.open_builds)
                button(box,"Show output",lambda:self.console.setVisible(True))
                if (HOME/"multi-host.json").is_file():
                    box.addWidget(text("ISOLATED HOST   /   BETWEEN SESSIONS"))
                    button(box,"Build startup",lambda:self.stage(False))
                    button(box,"Build startup + launch",lambda:self.stage(True))
            else:
                self.package_summary=text("")
                box.addWidget(self.package_summary)
                button(box,"Refresh session status",self.refresh)
                box.addWidget(self.installed)
                self.package_info=text("Select an installed vehicle.")
                box.addWidget(self.package_info)
                button(box,"Inspect installed dependencies",self.package_details)
                button(box,"Open package directory",lambda:os.startfile(self.package_root()))
                button(box,"Open source package",self.open_file)
                button(box,"Install existing package…",self.copy_package)
                button(box,"Compile + install current project",lambda:self.build(True))
                button(box,"Uninstall selected",self.uninstall)
            box.addStretch()
        from lighting_panel import LightingPanel
        self.lighting=LightingPanel(self)
        self.page("Lighting").addWidget(self.lighting)
        self.status=QLabel()
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.statusBar().addWidget(self.status,1)
        self.progress=QProgressBar()
        self.progress.setFixedSize(105,6)
        self.progress.hide()
        self.progress.setTextVisible(False)
        self.statusBar().addPermanentWidget(self.progress)
        self.console=QTabWidget()
        self.console.setMinimumHeight(116)
        self.log=QPlainTextEdit()
        self.validation_log=QPlainTextEdit()
        self.resources=QPlainTextEdit()
        for title,w in [("Build output",self.log),("Diagnostics",self.validation_log),("Resources",self.resources)]:
            w.setReadOnly(True)
            self.console.addTab(self.output_panel() if w is self.log else w,title)
        self.log.setObjectName("log")
        self.vertical.addWidget(self.console)
        self.vertical.setCollapsible(1,False)
        self.vertical.setStretchFactor(0,1)
        self.vertical.setSizes([740,184])
        hide=QToolButton()
        hide.setIcon(icon(0xe70d))
        hide.setToolTip("Hide output (Ctrl+J)")
        hide.clicked.connect(self.console.hide)
        self.console.setCornerWidget(hide)
        self.console.hide()
        b=QToolButton()
        b.setText("Output   Ctrl+J")
        b.clicked.connect(self.toggle_console)
        self.statusBar().addPermanentWidget(b)
        self.stack.currentChanged.connect(lambda index:b.setVisible(index==0))
        b.hide()
        self.nav.currentRowChanged.connect(self.navigate)
        self.nav.setCurrentRow(0)
        self.dirty_tick=QTimer(self)
        self.dirty_tick.timeout.connect(self.update_status)
        self.dirty_tick.start(900)
        self.backup=QTimer(self)
        self.backup.timeout.connect(self.autosave)
        self.backup.start(int(self.prefs.value("autosave",120))*1000)
        self.welcome_layout=QVBoxLayout(self.welcome)
        self.welcome_layout.setContentsMargins(0,0,0,0)
        from studio_library import StudioLibrary
        self.landing=StudioLibrary(self)
        self.welcome_layout.addWidget(self.landing)
        self.home()
        if self.prefs.contains("split"):self.split.restoreState(self.prefs.value("split"))
        if self.prefs.contains("geometry"):self.restoreGeometry(self.prefs.value("geometry"))

    def filter_tree(self,s):
        def match(node,all_nodes=False):
            keep=all_nodes or s.casefold() in node.text(0).casefold()
            child_hits=[match(node.child(i),keep) for i in range(node.childCount())]
            node.setHidden(not (keep or any(child_hits)))
            if s and any(child_hits):node.setExpanded(True)
            return keep or any(child_hits)
        for i in range(self.tree.topLevelItemCount()):match(self.tree.topLevelItem(i))

    def hierarchy(self,doc,rows):
        block=QSignalBlocker(self.tree)
        self.tree.clear()
        self.view.hidden=set()
        self.search.clear()
        root=QTreeWidgetItem(self.tree,[self.p["name"]])
        root.setExpanded(True)
        groups={s:QTreeWidgetItem(root,[s]) for s in ("Body","Interior","Lights","Materials","Seats","Wheels","Skeleton","Collision","Optional components","LODs")}
        for k in ("left","right","lf","rf","lr","rr"):
            s="Seats" if len(k)>2 else "Wheels"
            node=QTreeWidgetItem(groups[s],[{"left":"Driver · left","right":"Passenger · right","lf":"Front left","rf":"Front right","lr":"Rear left","rr":"Rear right"}[k]])
            node.setData(0,Qt.UserRole,("anchor",k))
        for i,m in enumerate(doc["meshes"]):
            title=m.get("name") or f"Mesh {i}"
            roles={rows[p["material"]]["role"] for p in m["primitives"] if "material" in p}
            key="Interior" if "interior" in roles else "Lights" if "light" in roles else "Wheels" if "rubber" in roles else "Body"
            item=QTreeWidgetItem(groups[key],[title])
            item.setData(0,Qt.UserRole,("mesh",i))
            item.setToolTip(0,title)
            item.setCheckState(0,Qt.Checked)
        for i,m in enumerate(rows):
            item=QTreeWidgetItem(groups["Materials"],[m["name"]])
            item.setData(0,Qt.UserRole,("material",i))
            pix=QPixmap(16,16)
            pix.fill(QColor.fromRgbF(*[max(0,min(1,x))**(1/2.2) for x in m["linear"][:3]]))
            item.setIcon(0,QIcon(pix))
            self.material.setItemIcon(i,QIcon(pix))
        self.attachment_nodes={}
        for k,box in self.attachments.items():
            item=QTreeWidgetItem(groups["Optional components"],[k])
            item.setData(0,Qt.UserRole,("optional",k))
            item.setToolTip(0,"Checked = included in compiled donor assembly")
            item.setCheckState(0,Qt.Checked if box.isChecked() else Qt.Unchecked)
            self.attachment_nodes[k]=item
        for i,s in enumerate(("Source","High","Medium","Distant")):
            item=QTreeWidgetItem(groups["LODs"],[s])
            item.setData(0,Qt.UserRole,("lod",i))
        for s in ("Skeleton","Collision"):
            QTreeWidgetItem(groups[s],["Inherited · "+self.p["template"]]).setData(0,Qt.UserRole,("profile",0))
        for s,g in groups.items():g.setText(0,f"{s}   {g.childCount()}")
        self.model_info.setText(f"{len(doc['meshes'])} meshes   /   {len(rows)} materials\n\n"+self.p["source"])

    def visibility(self,item,col):
        key=item.data(0,Qt.UserRole)
        if not key:return
        if key[0]=="optional":self.attachments[key[1]].setChecked(item.checkState(0)==Qt.Checked)
        if key[0]=="mesh":
            (self.view.hidden.discard if item.checkState(0)==Qt.Checked else self.view.hidden.add)(key[1])
            self.view.update()

    def isolate(self):
        key=self.view.focus
        if not key or key[0] not in ("mesh","material"):raise ValueError("Select a mesh or material in the hierarchy first.")
        self.show_all({p[0] for p in self.view.parts if p[0 if key[0]=="mesh" else 1]==key[1]})

    def show_all(self,only=None):
        it=QTreeWidgetItemIterator(self.tree)
        while it.value():
            item=it.value()
            key=item.data(0,Qt.UserRole)
            if key and key[0]=="mesh":item.setCheckState(0,Qt.Checked if only is None or key[1] in only else Qt.Unchecked)
            it+=1

    def navigate(self,i):
        if i<0:return
        if self.nav.currentRow()!=i:
            self.nav.setCurrentRow(i)
            return
        self.heading.setText(PAGES[i])
        self.tabs.setCurrentIndex([0,5,1,2,2,2,3,4,6,7,8,9][i])
        if i!=11:
            self.lighting.emitters.stop()
        self.view.lighting=self.lighting if i==11 else None
        if self.p and i==11:
            self.lod.setCurrentIndex(0)
            self.view.focus=None
            self.view.targets={}
            self.view.lines=[]
            self.lighting.refresh()
        self.view.update()
        if i in (3,4,5):
            for widget,sections in self.sections:widget.setVisible(i in sections)
            if i in (4,5) and self.p:
                self.lod.setCurrentIndex(0)
                self.guides.setChecked(True)
                self.preview()
                self.view.pick("left" if i==4 else "lf")
        if i==9:
            self.console.show()
            self.runner_label.setText(self.runner_summary())
        if i==10 and not self.proc:self.refresh()
        if i==10 and self.installed.count() and self.installed.currentRow()<0:self.installed.setCurrentRow(0)

    def set_lod(self,i):
        self.lod.setCurrentIndex(i)
        self.preview()
    def toggle_console(self):
        if self.stack.currentIndex()==1:
            if not self.p:
                return
            self.stack.setCurrentIndex(0)
            self.console.show()
        else:
            self.console.setVisible(self.console.isHidden())
    def full_view(self):
        flag=self.left.isHidden()
        self.left.setVisible(flag)
        self.inspector.setVisible(flag)
        if not flag:self.console.hide()
    def restore_layout(self):
        self.left.show()
        self.inspector.show()
        self.split.setSizes([216,940,348])
        self.project_split.setSizes([365,240])
        self.vertical.setSizes([740,184])
        self.console.hide()
    def package_root(self):
        item=self.installed.currentItem()
        if not item:raise ValueError("Select an installed vehicle")
        return self.package_library()/item.text().split()[0]
    def package_details(self,*args):
        if not self.installed.currentItem():
            self.package_info.setText("Select an installed package.")
            return
        root=self.package_root()
        r=library.check_build(root)
        meta=r["identity"]
        size=sum(p.stat().st_size for p in root.iterdir() if p.is_file())
        self.package_info.setText("\n".join([library.display_name(meta),r["modelId"],"0x"+r["modelHash"],
            "Version "+meta["version"],meta["author"],meta["license"],"Local files verified • %.1f MiB"%(size/1048576),
            "Build "+r["build"]+" • "+r["donor"],time.strftime("%Y-%m-%d %H:%M",time.localtime((root/"package.json").stat().st_mtime)),*r["files"].keys()]))

    def update_status(self):
        if not self.p or self.stack.currentIndex()==1:
            self.status.setText("Local workspace   ·   Drop a vehicle source or project to open")
            return
        try:
            self.sync()
            state=json.dumps(self.p,sort_keys=True)
        except (ValueError,TypeError):
            state=None
        changed=state is None or state!=self.saved
        if getattr(self,"ready_snapshot",None) and state!=self.ready_snapshot:
            self.ready_snapshot=None
            self.requirements.setText("Project changed. Recheck prerequisites.")
        if state!=self.clean_state:self.validation="Unchecked"
        status="Installed" if (self.package_library()/self.p["model"]/"package.json").is_file() else "Local project"
        self.status.setText("    ·    ".join([self.p["model"],"Modified" if changed else "Saved",self.lod.currentText(),self.validation,status]))
        self.build_state.setText("Project: "+self.validation+"   ·   "+status+
                                 "\nCompile checks local prerequisites before geometry processing.")
        self.status.setToolTip(self.status.text())
        if hasattr(self,"attachment_nodes"):
            with QSignalBlocker(self.tree):
                for k,box in self.attachments.items():
                    self.attachment_nodes[k].setCheckState(0,Qt.Checked if box.isChecked() else Qt.Unchecked)
    def remember(self):
        self.stack.setCurrentIndex(0)
        for a in self.requires:a.setEnabled(True)
        if self.path:
            paths=[str(self.path),*[s for s in self.recent() if s!=str(self.path)]]
            self.prefs.setValue("recent",paths[:10])
        self.update_status()
    def recent(self):
        return [v for v in self.prefs.value("recent",[],type=list) if Path(v).is_file()]
    def autosave(self):
        if not self.p:return
        try:self.sync()
        except ValueError:return
        if json.dumps(self.p,sort_keys=True)==self.saved:return
        try:
            folder=workspace_paths.root(HOME)/"Recovery"
            folder.mkdir(exist_ok=True)
        except (OSError,ValueError) as exc:
            self.say("Autosave unavailable: "+str(exc),"warning")
            return
        dest=folder/(model_hash(self.p["model"]) + ".vehicle")
        temp=dest.with_suffix(".tmp")
        save(temp,self.p)
        temp.replace(dest)
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "install_action"):
            compact=self.width()<1150
            for action in self.tools.actions():
                widget=self.tools.widgetForAction(action)
                if isinstance(widget,QToolButton) and action.iconText() in (
                    "Auto Import","Configure","Validate","GTA V"):
                    widget.setToolButtonStyle(Qt.ToolButtonIconOnly if compact else Qt.ToolButtonTextBesideIcon)

    def home(self):
        self.stack.setCurrentIndex(1)
        self.tools.hide()
        self.landing.reload()
        self.update_status()

    def dragEnterEvent(self, event):
        urls=event.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and not self.proc:
            path=Path(urls[0].toLocalFile())
            if path.is_dir() or path.suffix.lower() in (".vehicle",".vadd",".glb",".gltf",".rar",".zip",".rpf"):
                event.acceptProposedAction()

    def dropEvent(self, event):
        urls=event.mimeData().urls()
        if self.proc or len(urls)!=1 or not urls[0].isLocalFile():
            return
        from import_dialog import auto_import
        path=Path(urls[0].toLocalFile())
        event.acceptProposedAction()
        if path.suffix.lower() in (".vehicle",".vadd"):
            QTimer.singleShot(0, lambda:self.open(path))
        else:
            QTimer.singleShot(0, lambda:auto_import(self,path))

    def recover(self):
        path=QFileDialog.getOpenFileName(self,"Recover project",str(workspace_paths.root(HOME)/"Recovery"),"Autosaves (*.vehicle)")[0]
        if path:
            self.open(Path(path))
            if self.path==Path(path):self.path=self.saved=None
    def open_builds(self):
        try:
            os.startfile(package_storage.builds(HOME))
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,"Compiled packages",str(exc))

    def package_library(self):
        return package_storage.installed(runners.directory(self.runner_key),checked=False)

    def runner_summary(self):
        try:
            info=runners.inspect(self.runner_key, display=True)
            conflict=runners.target_conflict(self.runner_key,info)
            return format_status(dict(info,error=conflict) if conflict else info)
        except (OSError,ValueError,KeyError) as exc:
            return unavailable_status("No local runner configured" if isinstance(exc, FileNotFoundError) else str(exc))

    def runner_dialog(self):
        if self.proc:
            raise ValueError("Wait for the current job before changing runners")
        d=QDialog(self)
        from vehicle_runtime.runner_selection import versions, description, preferred, version_hint
        from vehicle_runtime.local_pairing import approval
        d.setWindowTitle("Runner profiles — VODKA / PascalVODKA / LARP City")
        d.setMinimumWidth(580)
        box=QVBoxLayout(d)
        box.addWidget(QLabel("Runner version · build target"))
        version=QComboBox()
        version.setObjectName("runnerVersion")
        for item in versions():
            version.addItem(description(item), item)
        box.addWidget(version)
        box.addWidget(QLabel("Installed profile · select an executable or prepare a source checkout"))
        combo=QComboBox()
        combo.setObjectName("runnerProfile")
        box.addWidget(combo)
        rows={}
        manual=runners.saved_target(self.runner_key)
        warning=QLabel()
        warning.setWordWrap(True)
        warning.setTextFormat(Qt.PlainText)
        box.addWidget(warning)
        def accept_detected():
            nonlocal manual
            manual=None
            show()
        accept=button(box,"Use detected version",accept_detected)
        status=QLabel()
        status.setTextFormat(Qt.PlainText)
        status.setWordWrap(True)
        status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        status.setAlignment(Qt.AlignTop)
        details=QScrollArea()
        details.setWidgetResizable(True)
        details.setWidget(status)
        details.setMinimumHeight(300)
        box.addWidget(details)
        d.resize(760,560)
        def select(key):
            rows.clear()
            with QSignalBlocker(combo):
                combo.clear()
                for k in runners.profiles():
                    try:
                        info=rows[k]=runners.inspect(k, display=True)
                        name=info["name"]+" · "+info["version"]
                        label=runners.label(k)
                    except (OSError,KeyError,ValueError):
                        if k == runners.REFERENCE and not (HOME/"multi-host.json").exists():
                            name,label="Local library","No runner configured"
                        else:
                            name,label="Unavailable",k[:8]
                    combo.addItem(name+" · "+label,k)
                combo.setCurrentIndex(combo.findData(key))
            show()
        def choose_version():
            nonlocal manual
            manual=version.currentData()
            if combo.currentData() in rows:
                show()
                return
            matches={k:s for k,s in rows.items() if s["profile_id"]==version.currentData()}
            key=preferred(matches) or next((k for k,s in matches.items() if not s["error"]), next(iter(matches),None))
            with QSignalBlocker(combo):
                combo.setCurrentIndex(combo.findData(key) if key else -1)
            show()
        def show():
            k=combo.currentData()
            warning.clear()
            accept.hide()
            if manual:
                with QSignalBlocker(version):
                    version.setCurrentIndex(max(0, version.findData(manual)))
            for control in profile_controls:
                control.setEnabled(bool(k))
            if not k:
                status.setText("No installation selected. The target version is unverified. Add an executable or choose Prepare source.")
                return
            try:
                s=runners.inspect(k, display=True)
                rows[k]=s
                with QSignalBlocker(version):
                    version.setCurrentIndex(max(0, version.findData(manual or s["profile_id"])))
                if manual and manual!=s["profile_id"]:
                    launch.setEnabled(False)
                    if s["profile_id"]:
                        warning.setText("Target conflict. Detected "+description(s["profile_id"])+
                                        ". Keep the target for configuration or use the detected version. Installation and launch are blocked.")
                        accept.show()
                    else:
                        warning.setText("Unverified executable. The selected build target is for configuration only.")
                elif not s["abi"]:
                    launch.setEnabled(False)
                prepare.setEnabled(version.currentData()!="larp-city")
                evidence=("Release evidence · "+description(s["profile_id"]) if s["profile_id"] else
                          version_hint(s["path"],s["sha256"]))
                try:
                    packages=", ".join(r["modelId"] for r in library.discover(runners.directory(k)))
                except (OSError,KeyError,ValueError) as exc:
                    packages="Unavailable · "+str(exc)
                status.setText("\n".join([s["path"],evidence,format_status(s),
                    "Vise Forge · "+s["vise"]+"    Runtime component · "+s["runtime"],
                    "Capabilities · "+(", ".join(s["capabilities"]) or "none"),
                    s["limitations"],
                    "Library · "+(packages or "empty")]))
            except FileNotFoundError:
                with QSignalBlocker(version):
                    version.setCurrentIndex(max(0,version.findData(manual)))
                status.setText(unavailable_status("No local runner configured. The suggested version is unverified."))
            except (OSError,KeyError,ValueError) as exc:
                status.setText(unavailable_status(str(exc)))
        def add():
            path=QFileDialog.getOpenFileName(d,"Select runner executable","","Windows programs (*.exe)")[0]
            if path:
                try:select(runners.add(path))
                except (ValueError,OSError) as exc:QMessageBox.warning(d,"Cannot add profile",str(exc))
        def configure():
            path=QFileDialog.getOpenFileName(d,"Authorized isolated test copy only","","Game executable (*.exe)")[0]
            if path:
                try:
                    runners.configure(combo.currentData(),path)
                    show()
                except (KeyError,ValueError,OSError) as exc:
                    QMessageBox.warning(d,"Cannot configure runner",str(exc))
        def prepare_source():
            import subprocess
            from tools.runner_architecture import inspect_source
            from tools.runner_dependencies import selected_spec
            from vehicle_runtime.local_pairing import RUNNER_PROFILES
            root = QFileDialog.getExistingDirectory(d, "Select a trusted upstream Git checkout")
            if not root:
                return
            try:
                profile, revision, present = inspect_source(Path(root))
                if not profile:
                    raise ValueError(f"{revision} matches the startup layout but is unlisted. Use --candidate for review only.")
                spec = selected_spec(Path(root), profile, revision)
                family = "PascalVODKA" if profile.startswith("pascal") else "VODKA"
                if version.currentData() != profile:
                    raise ValueError(f"Checkout is {family} {RUNNER_PROFILES[profile][2]}. Select its matching version first.")
                current = rows.get(combo.currentData(), {})
                if (current.get("pairing_status") == "verified" and current.get("dependency_status") == "available"
                        and current.get("profile_id") == profile):
                    QMessageBox.information(d, "Existing pair", "This profile already has a verified pair for this release. No rebuild needed.")
                    return
                text = (f"{family} {RUNNER_PROFILES[profile][2]} · {revision[:12]}\n"
                        f"ABI 1 · {'existing bridge' if present else 'patch available'} · source check only\n"
                        f"{len(spec['shaderFiles'])} shader files · Agility {spec['agilityPackage']}\n"
                        "Cache · Update host keeps the current same-family session. Other families need a new profile.\n"
                        "Build a separate host? Studio can reuse an approved local component set. "
                        "Only build trusted sources. Review the new fingerprints in the console. "
                        "For a first build use docs/BUILD.md.")
                if QMessageBox.question(d, "Prepare runner", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
                vise = QFileDialog.getExistingDirectory(d, "Select trusted Vise Forge source")
                if not vise:
                    return
                build_args=[]
                for key in dict.fromkeys((combo.currentData(),self.runner_key,*rows)):
                    info=rows.get(key)
                    if info and info["pairing_status"]=="verified" and approval(Path(info["path"]),info["sha256"]):
                        build_args=["--reuse-pair",str(Path(info["path"]).parent)]
                        break
                if not build_args:
                    inputs=QFileDialog.getExistingDirectory(d,"Select authorized upstream VISE checkout")
                    if not inputs:return
                    profiles=QFileDialog.getExistingDirectory(d,"Select prepared title profiles (two JSON files)")
                    if not profiles:return
                    build_args=["--native-inputs",inputs,"--profiles",profiles]
                target = workspace_paths.root(HOME) / "RunnerBuilds"
                target.mkdir(exist_ok=True)
                output = target / (profile + "-" + str(time.time_ns()))
                python = Path(sys.executable).with_name("python.exe")
                script = Path(__file__).resolve().parents[1] / "tools/build_runner.py"
                if not python.is_file() or not script.is_file():
                    raise ValueError("Use the source checkout with its Python environment. See docs/BUILD.md.")
                subprocess.Popen([str(python), "-i", str(script), profile, "--upstream", root,
                                  "--vise", vise, *build_args,
                                  "--local-evaluation", "--output", str(output)],
                                 cwd=script.parent.parent, creationflags=subprocess.CREATE_NEW_CONSOLE)
                QMessageBox.information(d, "Local build", f"After approval use Update host for the same family or Add executable for a new profile.\n{output}")
            except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
                QMessageBox.warning(d, "Cannot prepare runner", str(exc))
        def manage(action):
            key=combo.currentData()
            try:
                if action=="update":
                    path = QFileDialog.getOpenFileName(d, "Select approved same-family host", "", "Runner (vodka.exe)")[0]
                    if path and QMessageBox.question(d, "Update host", "Keep this profile, installed vehicles and upstream-managed cache? Use a new profile for a different GPU or renderer.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
                        runners.update_host(key, path)
                        select(key)
                elif action=="folder":
                    folder=QFileDialog.getExistingDirectory(d,"Choose runner directory")
                    if folder:select(runners.add(folder))
                elif action=="edit":
                    name,ok=QInputDialog.getText(d,"Edit profile","Profile name",text=runners.label(key))
                    if ok:
                        runners.rename(key,name)
                        select(key)
                elif action=="remove":
                    if QMessageBox.question(d,"Remove profile","Hide this profile? Files and packages will be retained. Add the executable again to restore it.")==QMessageBox.Yes:
                        runners.retire(key)
                        select(self.runner_key)
                elif action=="open":
                    os.startfile(runners.executable(key).parent)
                elif action=="check":
                    show()
                    QMessageBox.information(d,"Integration diagnostics",runners.diagnostics(key))
                elif action=="launch":
                    actual=runners.inspect(key)
                    if manual and manual!=actual["profile_id"]:
                        raise ValueError("Choose a matching runner before launch.")
                    runners.require(key)
                    d.done(2)
                else:
                    from vehicle_runtime.integration import change
                    folder=runners.executable(key).parent
                    component_source=None
                    if action=="repair":
                        component_source=QFileDialog.getExistingDirectory(d,"Select the verified component set")
                        if not component_source:
                            return
                    prompt="Restore the previous components" if action=="restore" else "Install or replace VISE components and runtime"
                    if QMessageBox.question(d,"Confirm integration change",f"{prompt} in {folder}? Existing files will be backed up. This does not add a startup adapter to a stock runner.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                        result=change(key,restore=action=="restore",component_source=component_source)
                        show()
                        QMessageBox.information(d,"Integration",result)
            except (OSError,ValueError,KeyError) as exc:
                QMessageBox.warning(d,"Runner profiles",str(exc))
        profile_controls=[]
        combo.currentIndexChanged.connect(show)
        version.currentIndexChanged.connect(choose_version)
        # Re-selecting the suggested version is also an explicit choice.
        version.activated.connect(lambda:choose_version() if manual!=version.currentData() else None)
        for group in ((("Add directory…","folder"),("Edit profile","edit"),("Remove profile","remove"),("Open directory","open")),
                      (("Check integration / diagnostics","check"),("Install / repair Vise Forge","repair"),("Restore backup","restore"))):
            line=QHBoxLayout()
            box.addLayout(line)
            for title,action in group:
                control=button(line,title,lambda a=action:manage(a))
                if action!="folder":profile_controls.append(control)
        line=QHBoxLayout()
        box.addLayout(line)
        def rescan():
            runners.detect(auto_select=False)
            select(self.runner_key)
        button(line,"Rescan",rescan)
        prepare=button(line,"Prepare source…",prepare_source)
        version.currentIndexChanged.connect(lambda:prepare.setEnabled(version.currentData()!="larp-city"))
        profile_controls.append(button(line,"Update host…",lambda:manage("update")))
        button(line,"Add executable…",add)
        line=QHBoxLayout()
        box.addLayout(line)
        profile_controls.append(button(line,"Bind isolated game copy…",configure))
        launch=button(line,"Launch runner",lambda:manage("launch"))
        profile_controls.append(launch)
        profile_controls.append(button(line,"Set active runner",d.accept,True))
        select(self.runner_key)
        if combo.currentIndex()<0:choose_version()
        if d.exec() and combo.currentData():
            key=combo.currentData()
            save(HOME/"active-runner.json",dict(profile=key,target=manual))
            self.runner_key=key
            self.requirements.setText("Runner changed. Check prerequisites again.")
            self.runner_label.setText(self.runner_summary())
            self.refresh()
            self.update_status()
            if d.result()==2:self.stage(True)

    def copy_package(self):
        choices={}
        for key in runners.profiles():
            if key==self.runner_key:continue
            for path in package_storage.installed(runners.directory(key)).glob("*"):
                if not path.is_dir() or path.name.startswith("."):continue
                model=path.name
                choices[model+" · "+key[:8]]=dict(model=model, **{"from":key})
        if not choices:raise ValueError("No packages in other profiles")
        label,ok=QInputDialog.getItem(self,"Install existing package","Source package and profile",list(choices),0,False)
        if ok:
            record=choices[label]
            self.start_job("copy",record)

    def settings_dialog(self):
        d=QDialog(self)
        d.setWindowTitle("Vehicle Forge settings")
        d.resize(530,360)
        layout=QFormLayout(d)
        seconds=QSpinBox()
        seconds.setRange(15,3600)
        seconds.setValue(int(self.prefs.value("autosave",120)))
        layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        layout.addRow("Autosave interval (s)",seconds)
        import workspace_storage
        from project_library import location
        state = workspace_paths.state(HOME)
        current = workspace_paths.location(HOME)
        layout.addRow(text("WORKSPACE"))
        layout.addRow("Active workspace",text(str(current)))
        if current == HOME:
            layout.addRow("Projects",text(str(location(HOME))))
            layout.addRow("Compiled packages",text(str(package_storage.location(HOME))))
        folder = QComboBox()
        folder.setObjectName("workspaceLocation")
        folder.setMinimumContentsLength(32)
        folder.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        layout.addRow("Workspace location", folder)
        def select(path):
            label = str(path)
            if folder.findText(label)<0:
                folder.addItem(label)
            folder.setCurrentText(label)
        for previous in [HOME,*state["locations"].values(),current]:
            select(previous)
        controls=QHBoxLayout()
        layout.addRow(controls)
        def browse():
            path=QFileDialog.getExistingDirectory(d,"Choose an empty workspace folder",folder.currentText())
            if path:select(Path(path))
        def reveal():
            try:os.startfile(package_storage.check_folder(Path(folder.currentText())))
            except (OSError,ValueError) as exc:QMessageBox.warning(d,"Workspace",str(exc))
        button(controls,"Browse…",browse)
        button(controls,"Open Workspace Folder",reveal)
        button(controls,"Reset to Default",lambda:select(HOME))
        copy=QCheckBox("Copy and verify current workspace into the new folder")
        layout.addRow(copy)
        note=text("")
        layout.addRow(note)
        def update():
            existing=folder.currentText() in [str(HOME),*state["locations"].values()]
            copy.setEnabled(not existing)
            if existing:copy.setChecked(False)
            note.setText("Reopen the selected workspace with its existing projects and installations."
                         if existing else "Without copying, the new workspace starts empty. Select the previous location here to reopen its data.")
            folder.setToolTip(folder.currentText())
        folder.currentTextChanged.connect(update)
        update()
        button(layout,"Game Data && Resources…",self.prepare_references)
        button(layout,"Runner profiles and compatibility…",self.runner_dialog)
        button(layout,"Restore panel layout",self.restore_layout)
        button(layout,"Save",d.accept,True)
        if d.exec():
            try:
                target = Path(folder.currentText())
                if target != current:
                    if self.proc:raise ValueError("Finish the current job before switching workspaces.")
                    def confirm(required,free):
                        action = (f"Copy and verify {required:,} bytes? Available space: {free:,} bytes."
                                  if copy.isChecked() else "Start a new empty workspace without copying?")
                        return QMessageBox.question(self,"Change workspace",
                            f"{action}\n{target}\nOriginal files remain at their current locations. Open projects keep their current paths until reopened.",
                            QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
                    mappings=workspace_storage.activate(HOME,target,migrate=copy.isChecked(),confirm=confirm)
                    if mappings is None:return
                    if mappings:
                        recent=self.prefs.value("recent",[],type=list)
                        self.prefs.setValue("recent",[workspace_storage.redirect(p,mappings) for p in recent])
                    self.refresh()
                self.landing.reload()
            except (OSError,ValueError,KeyError) as exc:
                QMessageBox.warning(self,"Storage settings",str(exc))
                return
            self.prefs.setValue("autosave",seconds.value())
            self.backup.start(seconds.value()*1000)
    def guide(self):
        QMessageBox.information(self,"Vehicle Forge guide","Choose GLB / glTF or GTA V Vehicle (experimental) from File, or drop a model or mod archive here. Confirm its identity and inspect the wheel roots. Check fitted geometry before enabling native seat bases. Validate, compile and install between sessions. Build startup before launching.\n\nOrbit with left drag, pan with right drag, zoom with the wheel. Select a seat or wheel and drag a colored handle. Ctrl snaps, Shift fine-tunes. F frames the anchor. F11 hides panels. Ctrl+J opens output.\n\nOnly export source assets you have permission to share.")
    def wizard(self):
        src=self.choose("Choose a model","glTF (*.glb *.gltf)")
        if not src:return
        d=QDialog(self)
        d.setWindowTitle("Create vehicle")
        f=QFormLayout(d)
        import project
        p=project.new(Path(src))
        name=QLineEdit(p["name"])
        model=QLineEdit(p["model"])
        make=QLineEdit(p['manufacturer'])
        f.addRow("Display name",name)
        f.addRow("Manufacturer",make)
        f.addRow("Model ID",model)
        f.addRow("Native template",QLabel("Phoenix · 1.0.2.1"))
        doc,_=read_geometry_source(Path(src))
        f.addRow(text(f"{len(doc['meshes'])} meshes · {len(doc.get('materials',[]))} materials"))
        button(f,"Review setup",d.accept,True)
        if not d.exec():return
        self.open(Path(src))
        if not self.p or Path(self.p["source"])!=Path(src):return
        self.change_identity({key:field.text() for key,field in [("model",model),("name",name),("manufacturer",make)] if field.isModified()})
        self.sync()
        self.auto_dialog()
    def lighting_dialog(self):
        from lighting_editor import edit
        self.sync()
        try:
            edit(self)
        except (ValueError, KeyError, IndexError) as exc:
            QMessageBox.warning(self,"Lighting",str(exc))

    def auto_dialog(self):
        if not self.p:return
        d=QDialog(self)
        d.setWindowTitle("Configure vehicle")
        layout=QVBoxLayout(d)
        layout.addWidget(text("Select operations. Existing seats are retained. Wheel anchors require confirmation."))
        choices={}
        for key,label in [("wheels","Detect and fit wheel anchors"),("seats","Estimate missing seats"),("lights","Detect light groups"),("brakes","Apply native brake profile"),("clean","Exclude optional donor visuals")]:
            box=QCheckBox(label)
            box.setChecked(key in ("seats","wheels","lights"))
            layout.addWidget(box)
            choices[key]=box
        button(layout,"Run selected",d.accept,True)
        if not d.exec():return
        start=self.log.blockCount()
        try:
            self.configure_vehicle("all",{k for k,b in choices.items() if b.isChecked()})
            verdict="Project validation passed"
        except ValueError as exc:
            verdict="Needs review: "+str(exc)
        self.say(verdict)
        QMessageBox.information(self,"Configuration results","\n".join(self.log.toPlainText().splitlines()[start:])+"\n\nUnsupported: independent physics, native wheel relocation, seat rotation. Review the fitted preview before building.")
