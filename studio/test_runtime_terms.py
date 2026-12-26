"""Studio's Windows runtime agreement, with isolated settings and no network."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QPlainTextEdit, QToolButton

import runtime_terms as terms
from vehicle_runtime import player


class RuntimeTermsTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = str(self.root / "settings.ini")
        self.prefs = QSettings(self.path, QSettings.IniFormat)
        self.enterContext(patch.object(terms, "settings", return_value=self.prefs))
        self.enterContext(patch.object(sys, "platform", "win32"))

    def choose(self, action):
        # Exercise the actual modal dialog, without touching the user's preferences.
        def respond():
            dialog = self.app.activeModalWidget()
            if isinstance(dialog, terms.TermsDialog):
                getattr(dialog, action).click()
            elif dialog:
                dialog.reject()

        QTimer.singleShot(0, respond)
        return terms.allow_start()

    def test_existing_setup_cannot_supply_consent_and_refusal_changes_nothing(self):
        self.prefs.setValue("setupCompleted", True)
        self.prefs.setValue("activeRunner", "lmb")
        self.prefs.sync()
        before = Path(self.path).read_bytes()
        with patch("urllib.request.urlopen") as network:
            self.assertFalse(self.choose("cancel"))
            self.assertEqual(Path(self.path).read_bytes(), before)
            with self.assertRaisesRegex(ValueError, "Studio first"):
                terms.require_accepted()
            network.assert_not_called()
        self.assertTrue(self.choose("agree"))
        self.assertEqual(self.prefs.value("activeRunner"), "lmb")
        record = json.loads(self.prefs.value(terms.KEY))
        self.assertEqual(set(record), {"version", "accepted", "sha256", "acceptedAt"})
        self.assertTrue(record["accepted"] is True)
        self.assertTrue(record["acceptedAt"].endswith("Z"))
        terms.require_accepted()

    def test_persistence_offline_runner_and_project_switches(self):
        self.assertTrue(self.choose("agree"))
        initial = self.prefs.value(terms.KEY)
        with patch.object(terms, "TermsDialog", side_effect=AssertionError("unexpected prompt")), \
                patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network")):
            for runner in ("vodka", "lmb", "vodka"):
                fresh = QSettings(self.path, QSettings.IniFormat)
                fresh.setValue("activeRunner", runner)
                fresh.setValue("project", runner + ".vehicle")
                self.assertTrue(terms.allow_start(fresh))
                self.assertEqual(fresh.value(terms.KEY), initial)
        probe = ("from PySide6.QtCore import QSettings\n"
                 "import sys; sys.path.insert(0,'studio')\n"
                 "import runtime_terms as t, sys\n"
                 "s=QSettings(sys.argv[1],QSettings.IniFormat)\n"
                 "sys.exit(0 if t.accepted(s,t.document()) else 1)")
        subprocess.run([sys.executable, "-B", "-c", probe, self.path],
                       cwd=terms.ROOT, check=True, timeout=30)

    def test_invalid_missing_stale_and_modified_receipts(self):
        self.assertTrue(self.choose("agree"))
        value = json.loads(self.prefs.value(terms.KEY))
        for bad in ["{", "null", "[]", "true", "", "{}", *(
                json.dumps(dict(value, **change)) for change in (
                    {"version": "0"}, {"accepted": False}, {"accepted": 1},
                    {"sha256": "0" * 64}, {"acceptedAt": "yesterday"},
                    {"acceptedAt": "9999-12-30T00:00:00Z"}))]:
            self.prefs.setValue(terms.KEY, bad)
            self.assertFalse(terms.accepted(self.prefs, terms.document()), bad)
        self.prefs.remove(terms.KEY)
        self.assertFalse(self.choose("cancel"))

    def test_material_amendment_prompts_again_but_line_endings_do_not(self):
        self.assertTrue(self.choose("agree"))
        path = self.root / "terms.txt"
        text = terms.document()[1]
        path.write_bytes(text.replace("\n", "\r\n").encode())
        with patch.object(terms, "FILE", path):
            terms.require_accepted()
            path.write_text(text + "\nAdditional condition", encoding="utf-8")
            self.assertFalse(self.choose("cancel"))
            with self.assertRaises(ValueError):
                terms.require_accepted()
            self.assertTrue(self.choose("agree"))
            path.unlink()
            with self.assertRaises(ValueError):
                terms.require_accepted()

    def test_no_default_consent_and_offline_terms_review(self):
        dialog = terms.TermsDialog(terms.document())
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(dialog.agree.isDefault())
        self.assertFalse(dialog.agree.autoDefault())
        dialog.findChild(QToolButton).click()
        reader = dialog.findChild(QPlainTextEdit)
        self.assertTrue(reader.isReadOnly())
        for component in ("vehicle-texture-encoder.exe", "xinput1_4.dll", "vise_core.dll",
                          "vise-menu.asi", "vise-vfs.asi", "GPL-3.0-only", "MIT"):
            self.assertIn(component, reader.toPlainText())
        review = terms.TermsDialog(terms.document(), review=True)
        self.addCleanup(review.deleteLater)
        self.assertFalse(hasattr(review, "agree"))
        self.assertFalse(self.prefs.contains(terms.KEY))

    def test_failed_write_does_not_authorize_start(self):
        dialog = terms.TermsDialog(terms.document())
        self.addCleanup(dialog.deleteLater)
        with patch.object(self.prefs, "status", return_value=QSettings.AccessError):
            dialog.save_choice(self.prefs, terms.document())
            self.assertEqual(dialog.result(), QDialog.Rejected)
            self.assertFalse(dialog.error.isHidden())
            self.assertFalse(terms.accepted(self.prefs, terms.document()))

    def test_first_launch_orders_consent_before_probe_and_acquisition(self):
        payload = b"synthetic release"
        response = io.BytesIO(payload)
        response.url = player.LAYERED_URL
        self.enterContext(patch.object(player, "LAYERED_SIZE", len(payload)))
        self.enterContext(patch.object(player, "LAYERED_PIN", hashlib.sha256(payload).hexdigest()))
        self.enterContext(patch.object(player, "cache_base", return_value=self.root / "cache"))
        self.enterContext(patch.object(player, "OFFLINE", self.root / "empty"))
        download = self.enterContext(patch("urllib.request.urlopen", return_value=response))
        probe = self.enterContext(patch("tools.bootstrap.prepare_vehicle_compiler"))

        def attempt(choice):
            QTimer.singleShot(0, lambda: getattr(self.app.activeModalWidget(), choice).click())
            if terms.start_windows_session():
                return player.fetch(lambda _: None, lambda: False, layered=True)

        self.assertIsNone(attempt("cancel"))
        probe.assert_not_called()
        download.assert_not_called()
        self.assertEqual(attempt("agree").read_bytes(), payload)
        probe.assert_called_once_with()
        download.assert_called_once_with(player.LAYERED_URL, timeout=30)
