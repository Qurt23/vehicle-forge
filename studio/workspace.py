"""Qt workspace layout, view management and project recovery."""
import json, os, time, sys
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtGui import QAction,QColor,QIcon,QPixmap,QPainter,QFont,QKeySequence,QShortcut
from PySide6.QtCore import Qt,QSize,QTimer,QSettings,QSignalBlocker
from project import HOME, workspace_paths, package_storage, load, save, model_hash, read_geometry_source
from vehicle_runtime import library, platform_support, runners
from vehicle_runtime.platform_support import open_path
from runner_status import format_status, unavailable_status

PAGES=["Overview","Geometry","Materials","Components","Seats & Occupants",
       "Wheels & suspension","Skeleton","Handling & Physics","LODs","Build & Install","Installed vehicles","Lighting"]
GLYPHS=[0xe80f,0xf158,0xe790,0xe74c,0xe77b,0xe804,0xe8a9,0xe9d9,0xe81e,0xe90f,0xe7b8,0xe706]

from design import THEME, icon, disclosure, ICON, S, M, L, XL


def installed_item(package, state):
    identity = package["identity"]
    name = library.display_name(identity)
    item = QListWidgetItem(f"{name}   ·   v{identity['version']}\n{state}")
    # Package ownership must never depend on localized text or the displayed name.
    item.setData(Qt.UserRole, package["modelId"])
    item.setData(Qt.UserRole + 1, name)
    item.setToolTip(package["modelId"])
    return item


def confirm_removal(ui, item):
    dialog = QMessageBox(ui)
    dialog.setWindowTitle("Remove vehicle")
    dialog.setTextFormat(Qt.PlainText)
    dialog.setText(f"Remove {item.data(Qt.UserRole + 1)} from installed vehicles?")
    dialog.setInformativeText("Your editable project will stay on this computer.\n\n"
                              f"Model ID   {item.data(Qt.UserRole)}")
    remove = dialog.addButton("Remove vehicle", QMessageBox.DestructiveRole)
    cancel = dialog.addButton(QMessageBox.Cancel)
    dialog.setDefaultButton(cancel)
    dialog.setEscapeButton(cancel)
    dialog.exec()
    return dialog.clickedButton() is remove


def saved_runner_labels(selected):
    # The offline library always has a reference slot, even on a clean PC.
    return [runners.label(key)+("  ·  Selected" if key==selected else "")
            for key in runners.profiles()
            if key!=runners.REFERENCE or (runners.directory(key)/"multi-host.json").is_file()]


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

def workspace_choice(parent, target, existing):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Change workspace")
    dialog.setObjectName("workspaceConfirmation")
    dialog.resize(480, 200)
    layout = QVBoxLayout(dialog)
    layout.setSpacing(12)
    path = text(str(target))
    path.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(path)
    options = []
    def option(mode, title, explanation):
        control = button(layout, title, lambda: dialog.done(options.index(mode)+1), not options)
        control.setObjectName("workspace_"+mode)
        control.setAutoDefault(False)
        options.append(mode)
        layout.addWidget(text(explanation))
    if existing:
        option("open", "Open existing workspace",
               "Reuse the files here without copying. Studio backs up any path metadata it updates.")
    else:
        option("move", "Copy existing data",
               "Copy and verify projects, builds and resources before switching. Originals stay in place.")
        option("create", "Use without copying",
               "Start empty here. Your current workspace stays available.")
    cancel = button(layout, "Cancel", dialog.reject)
    cancel.setDefault(True)
    cancel.setFocus()
    result = dialog.exec()
    return options[result-1] if result else None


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
        self.tools.setIconSize(QSize(ICON,ICON))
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
        cmd("File","Import vehicle",lambda:auto_import(self),0xe8b5,"Ctrl+Shift+I",False,"Import vehicle")
        cmd("File","Import GLB / glTF",self.import_file,None,"Ctrl+I",False)
        from gta5_import import import_vehicle
        cmd("File","Import GTA V Vehicle",lambda:import_vehicle(self),project=False)
        cmd("Vehicle","Import diagnostics",lambda:diagnostics(self),None,"Ctrl+Shift+D",True)
        cmd("File","Duplicate project",lambda:self.save_file(True))
        cmd("File","Export source package",self.export_file)
        self.tools.addSeparator()
        cmd("Edit","Undo anchor edit",lambda:self.view.history(False),0xe7a7)
        cmd("Edit","Redo anchor edit",lambda:self.view.history(True),0xe7a6)
        cmd("Edit","Preferences",self.settings_dialog,project=False)
        self.tools.addSeparator()
        cmd("Vehicle","Auto Configure Vehicle",self.auto_dialog,None)
        cmd("Vehicle","Lighting...",lambda:self.navigate(11))
        cmd("Vehicle","Inspect handling",lambda:self.navigate(7))
        cmd("Tools","Validate project",self.validate_async,None,"F7")
        cmd("Tools","Open build directory",self.open_builds,project=False)
        cmd("View","Viewport only",self.full_view,None,"F11")
        cmd("View","Hierarchy",self.show_hierarchy,None,"Ctrl+Alt+H")
        cmd("View","Restore layout",self.restore_layout)
        cmd("View","Output panel",self.toggle_console,None,"Ctrl+J")
        cmd("Help","Quick Start Guide",self.guide,project=False)
        if platform_support.IS_WINDOWS:
            from runtime_terms import review_terms
            cmd("Help","Microsoft runtime terms",lambda:review_terms(self),project=False)
        cmd("Help","GTA V import guide",self.import_guide,project=False)
        spacer=QWidget()
        spacer.setStyleSheet("background:transparent")
        spacer.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
        self.tools.addWidget(spacer)
        self.profile_button=QToolButton()
        self.profile_button.clicked.connect(lambda:self.runner_dialog())
        self.profile_button.setToolTip("Change runner")
        self.tools.addWidget(self.profile_button)
        cmd("Build","Install a saved build…",self.install_build,project=False)
        cmd("Build","Restore previous vehicle…",lambda:self.install_build(history=True),project=False)
        cmd("Build","Check game startup",lambda:self.stage(False),project=False)
        cmd("Build","Compile vehicle",lambda:self.build(False),None,"F8")
        add=cmd("Build","Compile and install",lambda:self.build(True),0xe896,"Ctrl+F8",short="Compile && Install")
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
        self.nav.setIconSize(QSize(ICON,ICON))
        for i,s in enumerate(PAGES):
            item=QListWidgetItem(icon(GLYPHS[i]),"  "+s,self.nav)
            item.setToolTip(s)
        self.nav.setMaximumHeight(12*32)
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
        self.section_picker=QComboBox()
        self.section_picker.setAccessibleName("Project section")
        self.section_picker.addItems(PAGES+["Hierarchy"])
        self.section_picker.activated.connect(
            lambda i:self.show_hierarchy() if i==len(PAGES) else self.navigate(i))
        self.section_picker.hide()
        layout.addWidget(self.section_picker)
        self.viewport_only=False
        self.narrow=None
        self.tabs=QTabWidget()
        self.tabs.tabBar().hide()
        layout.addWidget(self.tabs)
        self.split.addWidget(self.inspector)
        self.split.setCollapsible(1,False)
        self.split.setSizes([216,940,348])
        self.split.setStretchFactor(1,1)
        self.left.setMinimumWidth(196)
        self.inspector.setMinimumWidth(344)

    def page(self,tab):
        s=QScrollArea()
        s.setWidgetResizable(True)
        w=QWidget()
        layout=QVBoxLayout(w)
        layout.setContentsMargins(S,S,M,S)
        layout.setSpacing(S)
        s.setWidget(w)
        self.tabs.addTab(s,tab)
        self.panel_map[tab]=layout
        return layout

    def complete_shell(self,col):
        self.overlay_preference=None
        self.panel_map["Materials"].insertWidget(0,text("Material assignment"))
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
                button(box,"Compile && Install",lambda:self.build(True),True)
                button(box,"Change runner…",self.runner_dialog)
                box=disclosure(box,"More build tools")
                button(box,"Check build prerequisites",lambda:self.start_job("requirements"))
                button(box,"Original game files && resources…",self.prepare_references)
                self.runner_label=text(self.runner_summary())
                self.runner_label.setWordWrap(True)
                box.addWidget(self.runner_label)
                button(box,"Install existing package…",self.copy_package)
                button(box,"Validate source",self.validate_async)
                button(box,"Compile vehicle",lambda:self.build(False))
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
                button(box,"Open package directory",self.open_package_directory)
                button(box,"Open source package",self.open_file)
                button(box,"Install existing package…",self.copy_package)
                button(box,"Compile && Install current project",lambda:self.build(True))
                button(box,"Remove selected…",self.uninstall).setObjectName("remove")
            self.panel_map[title].addStretch()
        from lighting_panel import LightingPanel
        self.lighting=LightingPanel(self)
        self.page("Lighting").addWidget(self.lighting)
        self.status=QLabel()
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.statusBar().addWidget(self.status,1)
        from activity import Activity
        self.activity=Activity(self)
        container=QWidget()
        outer=QVBoxLayout(container)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        # Extremely small work areas can still reach every control, including
        # the optional console and the library, without resizing off-screen.
        scroll=QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.takeCentralWidget())
        outer.addWidget(scroll,1)
        outer.addWidget(self.activity)
        self.setCentralWidget(container)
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
        self.guides.clicked.connect(self.pin_guides)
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

    def pin_guides(self, checked):
        self.overlay_preference=checked

    def context_guides(self, page):
        show=self.overlay_preference
        if show is None:
            show=page in (4,5) and self.prefs.value("contextGuides", True, type=bool)
        self.guides.setChecked(show)

    def navigate(self,i):
        if i<0:return
        if self.nav.currentRow()!=i:
            self.nav.setCurrentRow(i)
            return
        self.section_picker.setCurrentIndex(i)
        if self.narrow and self.left.isVisible() and not self.viewport_only:
            self.left.hide()
            self.inspector.show()
        self.heading.setText(PAGES[i])
        self.tabs.setCurrentIndex([0,5,1,2,2,2,3,4,6,7,8,9][i])
        if i!=11:
            self.lighting.emitters.stop()
        self.view.lighting=self.lighting if i==11 else None
        if self.p:self.context_guides(i)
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
                self.preview()
                if i==4:
                    import anchor_editor
                    anchor_editor.read_native_pose(self,quiet=True)
                if self.guides.isChecked():self.view.pick("left" if i==4 else "lf")
        if i==9:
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
    def arrange_panels(self):
        self.heading.setVisible(not self.narrow)
        self.section_picker.setVisible(bool(self.narrow))
        self.section_picker.setCurrentIndex(self.nav.currentRow())
        self.left.setVisible(not self.narrow and not self.viewport_only)
        self.inspector.setVisible(not self.viewport_only)
        self.split.setCollapsible(2,not self.narrow)

    def show_hierarchy(self):
        self.viewport_only=False
        self.arrange_panels()
        if self.narrow:
            self.inspector.hide()
            self.left.show()
        self.search.setFocus()

    def full_view(self):
        self.viewport_only=not self.viewport_only
        self.arrange_panels()
        if self.viewport_only:self.console.hide()

    def restore_layout(self):
        self.viewport_only=False
        self.arrange_panels()
        self.split.setSizes([216,940,348])
        self.project_split.setSizes([365,240])
        self.vertical.setSizes([740,184])
        self.console.hide()
    def package_root(self):
        item=self.installed.currentItem()
        if not item:raise ValueError("Select an installed vehicle")
        return self.package_library()/item.data(Qt.UserRole)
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
        try:
            status="Installed" if (self.package_library()/self.p["model"]/"package.json").is_file() else "Local project"
        except (OSError,ValueError,KeyError,TypeError):
            status="Storage unavailable"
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
            compact=self.width()<960
            if hasattr(self,"section_picker") and self.narrow!=compact:
                self.narrow=compact
                self.arrange_panels()
            self.profile_button.setVisible(not compact)
            for action in self.tools.actions():
                widget=self.tools.widgetForAction(action)
                if isinstance(widget,QToolButton) and action.iconText() in (
                    "Import vehicle","Launch Game"):
                    widget.setToolButtonStyle(Qt.ToolButtonIconOnly if compact else Qt.ToolButtonTextBesideIcon)

    def home(self):
        self.landing.show_library()
        self.stack.setCurrentIndex(1)
        self.tools.hide()
        self.landing.reload()
        self.update_status()

    def dragEnterEvent(self, event):
        urls=event.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and not self.proc and not getattr(self,"reading",False):
            path=Path(urls[0].toLocalFile())
            if path.is_dir() or path.suffix.lower() in (".vehicle",".vadd",".glb",".gltf",".obj",".rar",".zip",".rpf"):
                event.acceptProposedAction()

    def dropEvent(self, event):
        urls=event.mimeData().urls()
        if self.proc or getattr(self,"reading",False) or len(urls)!=1 or not urls[0].isLocalFile():
            return
        from import_dialog import auto_import
        path=Path(urls[0].toLocalFile())
        event.acceptProposedAction()
        def handle_drop():
            # Explorer may still cover a selection or permission dialog until
            # Windows completes the drop. Activate only for this direct gesture.
            if not self.testAttribute(Qt.WA_DontShowOnScreen):
                self.raise_()
                self.activateWindow()
            if path.suffix.lower() in (".vehicle",".vadd"):
                self.open(path)
            else:
                auto_import(self,path)
        QTimer.singleShot(0, handle_drop)

    def recover(self):
        path=QFileDialog.getOpenFileName(self,"Recover project",str(workspace_paths.root(HOME)/"Recovery"),"Autosaves (*.vehicle)")[0]
        if path:
            self.open(Path(path))
            if self.path==Path(path):self.path=self.saved=None
    def import_guide(self):
        try:
            open_path("https://github.com/zexrox/vehicle-forge/blob/main/docs/GTA-V.md")
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,"GTA V import guide",str(exc))

    def open_package_directory(self):
        try:
            open_path(self.package_root())
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,"Package directory",str(exc))

    def open_builds(self):
        try:
            open_path(package_storage.builds(HOME))
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,"Compiled packages",str(exc))

    def package_library(self):
        return package_storage.installed(runners.directory(self.runner_key),checked=False)

    def runner_summary(self):
        if not platform_support.IS_WINDOWS:
            return "Offline editing and compilation. Game launch requires Windows."
        try:
            info=runners.inspect(self.runner_key, display=True)
            conflict=runners.target_conflict(self.runner_key,info)
            return format_status(dict(info,error=conflict) if conflict else info)
        except (OSError,ValueError,KeyError) as exc:
            return unavailable_status("No local runner configured" if isinstance(exc, FileNotFoundError) else str(exc))

    def runner_available(self):
        if platform_support.IS_WINDOWS:
            return True
        QMessageBox.information(self,"Offline mode",
                                "Runner setup, installation, startup builds and game launch require Windows.")
        return False

    def runner_dialog(self,browse=False,*,saved=False):
        if not self.runner_available():
            return False
        if self.proc:
            raise ValueError("Wait for the current job before changing runners")
        from runner_setup import RunnerSetup, SELECT
        d=RunnerSetup(self,HOME,automatic=True)
        if saved or browse:
            d.goto(SELECT)
        if browse:
            QTimer.singleShot(0,d.browse_folder)
        if d.exec() and d.key:
            key=d.key
            import tempfile
            with tempfile.NamedTemporaryFile(dir=HOME,delete=False) as handle:
                draft=Path(handle.name)
            try:
                save(draft,dict(profile=key,target=d.manual))
                draft.replace(HOME/"active-runner.json")
            finally:
                draft.unlink(missing_ok=True)
            self.runner_key=key
            self.ready_snapshot=None
            self.prefs.setValue("setupCompleted",True)
            self.requirements.setText("Runner changed. Check prerequisites again.")
            self.runner_label.setText(self.runner_summary())
            self.landing.reload()
            self.refresh()
            self.update_status()
            return d.result()==2
        return False

    def install_build(self,history=False,model=None):
        if not self.runner_available():
            return False
        from vehicle_runtime.studio_history import saved_packages
        rows=saved_packages(runners.directory(self.runner_key),history,model)
        if not rows:
            self.activity.report("No saved versions available. Compile a vehicle first.",error=True)
            return
        labels=[f"{label}  ·  {i+1}" for i,(label,_) in enumerate(rows)]
        index=0
        if not model or len(rows)>1:
            choice,ok=QInputDialog.getItem(self,"Restore a version" if history else "Install a saved build",
                                           "Choose a vehicle and version",labels,0,False)
            if not ok:return
            index=labels.index(choice)
        self.start_job("restore",rows[index][1])

    def copy_package(self):
        if not self.runner_available():
            return False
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

    def refresh_storage(self, mappings=()):
        if mappings:
            from workspace_storage import redirect
            recent=self.prefs.value("recent",[],type=list)
            self.prefs.setValue("recent",[redirect(p,mappings) for p in recent])
            if self.p and self.path and not self.path.exists():
                moved=Path(redirect(str(self.path),mappings))
                if moved.is_file():
                    self.path=moved
                    self.p["source"]=redirect(self.p["source"],mappings)
                    if self.saved:
                        saved=json.loads(self.saved)
                        saved["source"]=redirect(saved["source"],mappings)
                        self.saved=json.dumps(saved,sort_keys=True)
        self.ready_snapshot=None
        self.requirements.setText("Storage changed. Check prerequisites again.")
        self.runner_label.setText(self.runner_summary())
        self.refresh()
        self.landing.reload()
        self.update_status()

    def recovery_dialog(self, settings):
        from studio_recovery import Recovery
        if self.proc:
            QMessageBox.warning(settings,"Studio busy","Finish the current job before resetting Studio.")
            return
        dialog=Recovery(settings,HOME,self.prefs)
        if not dialog.exec():
            return
        settings.reject()
        if dialog.bindings.isChecked():
            self.runner_key=runners.REFERENCE
        self.backup.start(120000)
        self.restore_layout()
        self.refresh_storage(dialog.mappings)
        self.home()
        from first_launch import setup
        QTimer.singleShot(0,lambda:setup(self))

    def settings_dialog(self):
        d=QDialog(self)
        d.setWindowTitle("Vehicle Forge settings")
        area=self.screen().availableGeometry()
        d.resize(min(640,area.width()-32),min(536,area.height()-48))
        outer=QVBoxLayout(d)
        outer.setContentsMargins(L,L,L,L)
        tabs=QTabWidget()
        outer.addWidget(tabs)
        def category(title):
            scroll=QScrollArea()
            scroll.setWidgetResizable(True)
            panel=QWidget()
            scroll.setWidget(panel)
            tabs.addTab(scroll,title)
            form=QFormLayout(panel)
            form.setContentsMargins(L,L,L,L)
            form.setSpacing(M)
            form.setRowWrapPolicy(QFormLayout.WrapLongRows)
            return form
        general=category("General")
        runner=category("Runner")
        layout=category("Workspace")
        advanced=category("Diagnostics")
        seconds=QSpinBox()
        seconds.setRange(15,3600)
        seconds.setValue(int(self.prefs.value("autosave",120)))
        layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        general.addRow(text("Studio keeps recovery copies separately from saved projects."))
        general.addRow("Recovery interval",seconds)
        seconds.setSuffix(" s")
        context=QCheckBox("Show editing guides for seats and wheels")
        context.setChecked(self.prefs.value("contextGuides", True, type=bool))
        general.addRow(context)
        manual=QCheckBox("Review identity and donor on GLB / glTF import")
        manual.setChecked(self.prefs.value("reviewImport",False,type=bool))
        general.addRow(manual)
        button(general,"Restore panel layout",self.restore_layout)
        button(general,"Restore general defaults",lambda:(seconds.setValue(120),
               context.setChecked(True), manual.setChecked(False)))
        import workspace_storage
        from project_library import location
        try:
            state = workspace_paths.state(HOME)
            current = workspace_paths.location(HOME)
            workspace_paths.root(HOME)
            package_storage.builds(HOME)
            unavailable = not location(HOME).is_dir() and location(HOME)!=HOME/"Projects"
        except (OSError,ValueError,TypeError,KeyError):
            from studio_recovery import selection
            state=selection(HOME)
            current=Path(state["locations"].get(state["active"],HOME))
            unavailable=True
        layout.addRow("Active workspace",text(str(current)))
        if not unavailable:
            from storage_review import show_review
            review = button(layout, "Review storage…", lambda: show_review(d, HOME))
            review.setObjectName("reviewStorage")
            review.setEnabled(not self.proc)
        reset=button(advanced,"Reset Studio configuration…",lambda:self.recovery_dialog(d))
        reset.setObjectName("remove")
        advanced.addRow(text("Review the scope before resetting. Your source models stay in place."))
        if unavailable:
            layout.addRow(text("Storage unavailable. Reconnect the drive, open a relocated workspace or reset Studio to restore AppData."))
            tabs.setCurrentIndex(2)
        if current == HOME and not unavailable:
            layout.addRow("Projects",text(str(location(HOME))))
            layout.addRow("Compiled packages",text(str(package_storage.location(HOME))))
        folder = QComboBox()
        folder.setObjectName("workspaceLocation")
        folder.setMinimumContentsLength(18)
        folder.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        layout.addRow("Workspace location", folder)
        def select(path):
            label = str(path)
            if folder.findText(label)<0:
                folder.addItem(label)
            folder.setCurrentText(label)
        for previous in [HOME,*state["locations"].values(),current]:
            select(previous)
        folder.setEditable(True)
        folder.setInsertPolicy(QComboBox.NoInsert)
        folder.setCompleter(None)
        folder.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        controls=QHBoxLayout()
        layout.addRow(controls)
        def browse():
            path=QFileDialog.getExistingDirectory(d,"Choose workspace folder",folder.currentText())
            if path:select(Path(path))
        def reveal():
            try:open_path(package_storage.check_folder(Path(folder.currentText())))
            except (OSError,ValueError) as exc:QMessageBox.warning(d,"Workspace",workspace_storage.message(exc))
        button(controls,"Browse…",browse)
        button(controls,"Open Workspace Folder",reveal)
        button(controls,"Reset to Default",lambda:select(HOME))
        note=text("")
        layout.addRow(note)
        summary=text(self.session_note or "Select a runner to install and launch vehicles.")
        runner.addRow(summary)
        profile_info=text("")
        def populate_profiles():
            summary.setText(self.library_error or self.session_note)
            try:
                labels=saved_runner_labels(self.runner_key)
                profile_info.setText("\n".join(labels) or "No saved runners")
            except (OSError,ValueError,KeyError,TypeError) as exc:
                profile_info.setText(str(exc))
        def configure_runner(browse=False,*,saved=False):
            self.runner_dialog(browse,saved=saved)
            populate_profiles()
        button(runner,"Change runner…",lambda:configure_runner(True),True)
        button(runner,"Use a saved runner…",lambda:configure_runner(saved=True))
        button(runner,"Manage game files…",self.prepare_references)
        runner.addRow("Saved runners",profile_info)
        populate_profiles()
        from support_report import preview
        button(advanced,"Review support report…",lambda:preview(self))
        button(advanced,"Runner details and repair…",configure_runner)
        footer=QHBoxLayout()
        outer.addLayout(footer)
        footer.addStretch()
        button(footer,"Close",d.reject)
        save_button=button(footer,"Save settings",d.accept,True)

        def update():
            target=Path(folder.currentText().strip())
            folder.setToolTip(str(target))
            try:
                kind,_=workspace_storage.destination(HOME,target,state)
                error=""
            except (OSError,ValueError) as exc:
                kind,error="invalid",workspace_storage.message(exc)
            save_button.setEnabled(not error or target==current)
            note.setText(error or ("Existing workspace. Save to open it without copying."
                         if kind=="open" else "Save to copy your current data or start empty."))
            note.setVisible(bool(error) or target!=current)
        folder.currentTextChanged.connect(update)
        update()
        while d.exec():
            try:
                target = Path(folder.currentText().strip())
                if target != current:
                    if self.proc:raise ValueError("Finish the current job before switching workspaces.")
                    kind,_=workspace_storage.destination(HOME,target,workspace_paths.state(HOME))
                    mode=workspace_choice(self,target,kind=="open")
                    if mode is None:
                        return
                    mappings=workspace_storage.activate(HOME,target,action=mode)
                    self.refresh_storage(mappings)
                    if mode=="move" and mappings:
                        self.offer_workspace_cleanup(current,target,mappings)
                else:
                    self.landing.reload()
            except (OSError,ValueError,KeyError,TypeError) as exc:
                QMessageBox.warning(self,"Storage settings",workspace_storage.message(exc))
                update()
                continue
            self.prefs.setValue("contextGuides",context.isChecked())
            self.prefs.setValue("reviewImport",manual.isChecked())
            if self.p:
                self.overlay_preference=None
                self.context_guides(self.nav.currentRow())
            self.prefs.setValue("autosave",seconds.value())
            self.backup.start(seconds.value()*1000)
            break
    def offer_workspace_cleanup(self,prior,target,mappings):
        import workspace_storage
        try:
            candidates=workspace_storage.cleanup_candidates(HOME,prior,target,mappings,editing=bool(self.p))
        except (OSError,ValueError,KeyError) as exc:
            QMessageBox.information(self,"Workspace copied", "The new workspace is active. Original files were retained.\n"+str(exc))
            return
        if not candidates:
            return
        size=sum(row[2] for row in candidates)
        dialog=QMessageBox(self)
        dialog.setWindowTitle("Remove obsolete workspace copies?")
        dialog.setText(f"The new workspace is active. {len(candidates)} identical files remain in the previous workspace ({size/1024**2:,.1f} MiB).")
        dialog.setInformativeText("Only the listed, verified copies can be removed. Existing runner installations, original game files and modified files are retained.")
        dialog.setDetailedText("\n".join(str(row[0]) for row in candidates))
        remove=dialog.addButton("Remove verified copies",QMessageBox.DestructiveRole)
        keep=dialog.addButton("Keep originals",QMessageBox.RejectRole)
        dialog.setDefaultButton(keep)
        dialog.exec()
        if dialog.clickedButton()==remove:
            try:
                removed,reclaimed,skipped=workspace_storage.remove_verified_copies(HOME,prior,target,candidates)
                QMessageBox.information(self,"Workspace cleanup",f"Removed {removed} files ({reclaimed/1024**2:,.1f} MiB). {len(skipped)} changed or inaccessible files were kept.")
            except (OSError,ValueError,KeyError) as exc:
                QMessageBox.warning(self,"Workspace cleanup",str(exc))

    def guide(self):
        from quick_start import show
        show(self)
    def wizard(self):
        src=self.choose("Choose a model","glTF (*.glb *.gltf)")
        if src and self.open(Path(src),review=True):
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
            if key=="clean" and self.p["template"]!="phoenix":continue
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
