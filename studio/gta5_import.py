"""Studio entry point for the optional local GTA V converter."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import shutil
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QTreeWidget, QTreeWidgetItem,
    QDialogButtonBox, QHeaderView, QLineEdit, QLabel)
from workspace import text

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox, QProgressDialog

from gta5_archive import discover
from gta5_convert import models, convert, make_project
import project


def run_job(ui, label, job):
    progress = QProgressDialog(label, "", 0, 0, ui)
    progress.setWindowTitle("GTA V import · Experimental")
    progress.setMinimumWidth(360)
    progress.setCancelButton(None)
    progress.setWindowModality(Qt.WindowModality.ApplicationModal)
    progress.setMinimumDuration(0)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(job)
        timer = QTimer(progress)
        timer.timeout.connect(lambda: progress.accept() if future.done() else None)
        timer.start(100)
        while not future.done():
            progress.exec()
        timer.stop()
        progress.deleteLater()
        return future.result()


def select_vehicle(ui, choices, files):
    dialog = QDialog(ui)
    dialog.setWindowTitle("Import GTA V vehicle · Experimental")
    dialog.resize(720, 420)
    layout = QVBoxLayout(dialog)
    title = QLabel("Select a vehicle")
    title.setObjectName("head")
    layout.addWidget(title)
    count = sum(key.endswith(".ytd") for key in files)
    layout.addWidget(text(f"Reader available   ·   {len(choices)} candidates   ·   {count} texture dictionaries in source"))
    query = QLineEdit()
    query.setPlaceholderText("Filter by model, edition or package")
    layout.addWidget(query)
    tree = QTreeWidget()
    tree.setRootIsDecorated(False)
    tree.setHeaderLabels(["Model", "Edition", "Package path"])
    tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
    tree.setTextElideMode(Qt.ElideMiddle)
    for key, edition in choices:
        row = QTreeWidgetItem([Path(key).stem, edition, key])
        row.setToolTip(2, key)
        tree.addTopLevelItem(row)
    layout.addWidget(tree, 1)
    layout.addWidget(text("Use trusted sources only. Conversion creates a new editable project. "
                          "Shared textures are checked during conversion."))
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    accept = buttons.button(QDialogButtonBox.Ok)
    accept.setText("Import vehicle")
    accept.setObjectName("primary")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    def filter_rows(value):
        first = None
        for index, (key, edition) in enumerate(choices):
            item = tree.topLevelItem(index)
            hidden = value.casefold() not in (key+" "+edition).casefold()
            item.setHidden(hidden)
            if not hidden and first is None:
                first = item
        tree.setCurrentItem(first)
        accept.setEnabled(first is not None)

    query.textChanged.connect(filter_rows)
    filter_rows("")
    tree.itemActivated.connect(lambda *_: dialog.accept())
    if dialog.exec() and tree.currentItem():
        return choices[tree.currentIndex().row()]


def import_vehicle(ui, path=None):
    reader = Path(__file__).resolve().parents[1]/"tools/gta5/bin/Release/net8.0/Read.dll"
    if not reader.is_file() or not shutil.which("dotnet"):
        QMessageBox.warning(ui, "GTA V reader missing",
                            "Install .NET 8 and build the optional CodeWalker helper. "
                            "See Help > GTA V import guide. GLB / glTF import remains available.")
        return
    manual = False
    if path is None:
        mode, ok = QInputDialog.getItem(ui, "Import GTA V Vehicle · Experimental", "Source",
                                       ["Archive or DLC package", "Extracted mod folder", "Advanced · choose archive variant", "Advanced · choose folder variant"], 0, False)
        if not ok:
            return
        manual = mode.startswith("Advanced")
        path = (QFileDialog.getExistingDirectory(ui, "Select mod folder") if "folder" in mode
                else QFileDialog.getOpenFileName(ui, "Select GTA V mod", "", "Vehicle mods (*.rar *.zip *.rpf)")[0])
    if not path:
        return
    try:
        def scan():
            files = discover(Path(path))
            return files, list(models(files, manual=manual))
        files, choices = run_job(ui, "1 / 2   Scanning vehicle resources…", scan)
        if not choices:
            raise ValueError("No readable Legacy or Enhanced YFT. Select an OPEN DLC or extracted mod folder.")
        selection = select_vehicle(ui, choices, files) if manual or len(choices)>1 else choices[0]
        if not selection:
            return
        key, edition = selection

        def build():
            base = project.project_directory()
            base.mkdir(parents=True,exist_ok=True)
            folder = Path(tempfile.mkdtemp(prefix="gta5-",dir=base))
            glb = folder/"vehicle.glb"
            info = convert(files,key,glb)
            info["edition"] = edition
            p = make_project(glb,info)
            p["source"]=glb.name
            target = folder/"import.vehicle"
            project.save(target,p)
            return target,info

        target,info = run_job(ui, "2 / 2   Converting geometry, textures and anchors…", build)
        if ui.open(target) is True:
            ui.console.show()
            ui.console.setCurrentIndex(0)
            ui.say(f"GTA V {edition} · {info['sourceModel']} imported into {target.parent}", "success")
            ui.say("Review identity, wheels, seat preview and materials. Collision and handling use the SDK template.")
            if info.get("colorVariations"):
                ui.say("Source paint palette preserved. Indexed colours require a matching palette and may differ in-game.","warning")
            if info["missingTextures"]:
                ui.say("Missing GTA V textures: "+", ".join(info["missingTextures"])+
                       ". Keep the original YTDs beside the model or set VEHICLE_FORGE_GTAV_TEXTURES "
                       "to an authorized same-edition shared dictionary folder, restart Studio and "
                       "reimport. Runtime display textures may not have a static image.","warning")
            if info["sourceHandling"]:
                ui.say("Source handling: "+str(info["sourceHandling"])+". Only in-range mass is applied.")
    except Exception as exc:
        QMessageBox.warning(ui,"GTA V import failed",str(exc)+"\nSee docs/GTA-V.md for reader setup and supported files.")
