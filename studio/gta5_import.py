"""Studio entry point for the optional local GTA V converter."""
from activity import read_task as run_job, CancelledError
from pathlib import Path
import json
import tempfile
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QTreeWidget, QTreeWidgetItem,
    QDialogButtonBox, QHeaderView, QLineEdit, QLabel)
from workspace import text

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QInputDialog

from gta5_archive import discover
from gta5_convert import models, convert, make_project
import project


def select_vehicle(ui, choices, files):
    dialog = QDialog(ui)
    dialog.setWindowTitle("Import GTA V Vehicle")
    dialog.resize(720, 420)
    layout = QVBoxLayout(dialog)
    title = QLabel("Select a vehicle")
    title.setObjectName("head")
    layout.addWidget(title)
    count = sum(key.endswith(".ytd") for key in files)
    layout.addWidget(text(f"{len(choices)} candidates   ·   {count} texture dictionaries in source"))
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


def save_import_defaults(ui, target):
    ui.sync()
    state = json.dumps(ui.p, sort_keys=True)
    if ui.path == target and state != ui.saved:
        project.save(target, dict(ui.p, source="vehicle.glb"))
        ui.saved = state
        ui.update_status()


def dependency_notices(info):
    """Report source references separately from actual unresolved samplers."""
    report = info.get("sourceDependencies", {})
    if report.get("metadata") == "replacement-or-incomplete":
        yield ("No matching vehicles.meta entry. This may be a replacement or an incomplete add-on. "
               "Check the model identity and include its data folder when reimporting.")
    if report.get("missingDictionaries"):
        yield ("Referenced dictionaries outside this import: " + ", ".join(report["missingDictionaries"]) +
               ". If textures are missing, supply the matching edition and reimport.")
    if report.get("missingHandling"):
        yield ("Handling record unavailable: " + report["missingHandling"] +
               ". The template settings apply. Include the matching handling.meta to import eligible values.")
    if report.get("conflictingVariations"):
        yield ("Conflicting paint variations for this vehicle. Choose a single package before reimporting.")


def publish_import(staging, p):
    """Expose the editable model and its relative source together on the same volume."""
    from uuid import uuid4
    project.save(staging/"import.vehicle",p)
    folder=staging.parent/("gta5-"+uuid4().hex)
    staging.rename(folder)
    return folder/"import.vehicle"


def import_vehicle(ui, path=None):
    manual = False
    if path is None:
        mode, ok = QInputDialog.getItem(ui, "Import GTA V Vehicle", "Source",
                                       ["Archive or DLC package", "Extracted mod folder", "Advanced · choose archive variant", "Advanced · choose folder variant"], 0, False)
        if not ok:
            return
        manual = mode.startswith("Advanced")
        path = (QFileDialog.getExistingDirectory(ui, "Select mod folder") if "folder" in mode
                else QFileDialog.getOpenFileName(ui, "Select GTA V mod", "", "Vehicle mods (*.rar *.zip *.rpf)")[0])
    if not path:
        return
    from reader_setup import ensure_reader
    if not ensure_reader(ui):
        return
    if ui.p and not ui.confirm_leave():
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
        base = project.project_directory()
        with tempfile.TemporaryDirectory(prefix=".import-",dir=base) as staging:
            def build():
                glb = Path(staging)/"vehicle.glb"
                info = convert(files,key,glb)
                info["edition"] = edition
                p = make_project(glb,info)
                p["source"]=glb.name
                return p,info

            p,info = run_job(ui, "2 / 2   Converting geometry, textures and anchors…", build)
            target = publish_import(Path(staging),p)
        if ui.open(target,confirmed=True) is True:
            # Opening initializes controls such as automatic seat anchors. Only
            # this newly created project can adopt those defaults without review.
            save_import_defaults(ui, target)
            ui.activity.report("Imported "+info["sourceModel"]+" · GTA V "+edition)
            ui.say(f"GTA V {edition} · {info['sourceModel']} imported into {target.parent}", "success")
            ui.say("Review identity, wheels, seat preview and materials. Collision and handling use the SDK template.")
            for notice in dependency_notices(info):
                ui.say(notice, "warning")
            if info.get("resolvedPaint"):
                indices = sorted({str(r["index"]) for r in info["resolvedPaint"]})
                ui.say("First GTA V paint variation baked into materials. Resolved indices: "+", ".join(indices))
            elif info.get("colorVariations"):
                ui.say("No supported paint selector matched the first variation. Check the source materials.","warning")
            if info.get("ambiguousTextures"):
                ui.say("Skipped ambiguous GTA V textures: "+", ".join(info["ambiguousTextures"])+
                       ". Check duplicate names in the supplied texture dictionaries.","warning")
            if info["missingTextures"]:
                ui.activity.report("Some textures are missing. Add the matching texture files and reimport.",
                                   details="\n".join(map(str,info["missingTextures"])),error=True)
                ui.say("Missing GTA V textures: "+", ".join(info["missingTextures"])+
                       ". Keep the original YTDs beside the model or set VEHICLE_FORGE_GTAV_TEXTURES "
                       "to an authorized same-edition shared dictionary folder, restart Studio and "
                       "reimport. Runtime display textures may not have a static image.","warning")
            if info["sourceHandling"]:
                ui.say("Source handling: "+str(info["sourceHandling"])+". Only in-range mass is applied.")
    except CancelledError:
        ui.statusBar().showMessage("Import cancelled",4000)
    except Exception as exc:
        ui.activity.failed("GTA V import failed",exc,lambda:import_vehicle(ui,path))
