"""Studio entry point for the optional local GTA V converter."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox, QProgressDialog

from gta5_archive import discover
from gta5_convert import models, convert, make_project
import project


def run_job(ui, label, job):
    progress = QProgressDialog(label, "", 0, 0, ui)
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


def import_vehicle(ui):
    mode, ok = QInputDialog.getItem(ui, "Import GTA V Vehicle", "Source",
                                   ["Archive or DLC package", "Extracted mod folder"], 0, False)
    if not ok:
        return
    path = (QFileDialog.getExistingDirectory(ui, "Select mod folder") if mode.startswith("Extracted")
            else QFileDialog.getOpenFileName(ui, "Select GTA V mod", "", "Vehicle mods (*.rar *.zip *.rpf)")[0])
    if not path:
        return
    try:
        files = run_job(ui, "Reading mod containers…", lambda: discover(Path(path)))
        choices = {f"{Path(key).stem}  /  {edition}  /  {key}":key for key,edition in models(files)}
        if not choices:
            raise ValueError("No readable Legacy or Enhanced YFT. Select an OPEN DLC or extracted mod folder.")
        choice, ok = QInputDialog.getItem(ui, "Import GTA V Vehicle", "Vehicle and edition",
                                         list(choices), 0, False)
        if not ok:
            return

        def build():
            base = project.HOME/"Projects"
            base.mkdir(parents=True,exist_ok=True)
            folder = Path(tempfile.mkdtemp(prefix="gta5-",dir=base))
            glb = folder/"vehicle.glb"
            info = convert(files,choices[choice],glb)
            p = make_project(glb,info)
            p["source"]=glb.name
            target = folder/"import.vehicle"
            project.save(target,p)
            return target,info

        target,info = run_job(ui, "Converting model, textures and vehicle anchors…", build)
        if ui.open(target) is True:
            ui.say("GTA V project created in "+str(target.parent))
            ui.say("Review identity, wheels, seat preview and materials. Collision and handling use the SDK template.")
            if info["missingTextures"]:
                ui.say("Missing GTA V textures: "+", ".join(info["missingTextures"])+
                       ". Keep the original YTDs beside the model or set VEHICLE_FORGE_GTAV_TEXTURES "
                       "to an authorized same-edition shared dictionary folder, restart Studio and "
                       "reimport. Runtime display textures may not have a static image.","warning")
            if info["sourceHandling"]:
                ui.say("Source handling: "+str(info["sourceHandling"])+". Only in-range mass is applied.")
    except Exception as exc:
        QMessageBox.warning(ui,"GTA V import failed",str(exc)+"\nSee docs/GTA-V.md for reader setup and supported files.")
