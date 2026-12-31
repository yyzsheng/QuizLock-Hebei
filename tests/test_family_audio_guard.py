"""The Windows Family lock watcher keeps checking while locked."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt6.QtWidgets import QApplication
from family_audio_guard import FamilyAudioGuard, lock_reason


class FamilyAudioGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.audio, self.media = MagicMock(), MagicMock()
        self.audio.last_error = self.audio.details = ""
        self.audio.mute_for_lock.return_value = self.audio.restore.return_value = True
        self.foreground, self.blocker = "edge.exe", ""
        self.visible = self.active = True
        self.secure = False
        self.now = 0
        self.guard = FamilyAudioGuard(
            lambda: self.secure, self.audio, lambda: self.foreground,
            lambda: self.visible, lambda: self.now, self.media,
            lambda: self.active, lambda: self.blocker)
        self.guard._log = MagicMock()

    def tick(self, times=1):
        for _ in range(times):
            self.now += 1
            self.guard.check()
        self.assertNotIn("guard_error", str(self.guard._log.call_args_list))

    def test_mutes_on_lock_and_restores_on_unlock(self):
        self.tick()
        self.secure = True
        self.tick(2)
        self.secure = False
        self.tick(15)
        self.assertEqual(self.audio.mute_for_lock.call_count, 17)
        self.assertEqual(self.media.pause_if_needed.call_count, 17)
        self.assertEqual(self.audio.restore.call_count, 1)
        self.tick()
        self.assertEqual(self.audio.restore.call_count, 2)
        self.media.reset.assert_called_once()

    def test_default_desktop_lock_window_mutes_and_browser_restores(self):
        self.foreground = "LockApp.exe"
        self.tick()
        self.foreground = "WpcMon.exe"
        self.tick()
        self.foreground = "edge.exe"
        self.tick(10)
        self.foreground = "WpcMon.exe"
        self.tick()
        self.foreground = "edge.exe"
        self.tick(15)
        self.audio.restore.assert_not_called()
        self.tick()
        self.audio.restore.assert_called_once()
        self.assertEqual(lock_reason(False, "ShellExperienceHost.exe"), "")
        self.assertEqual(lock_reason(False, "LockApp.exe"), "foreground:lockapp.exe")

    def test_hidden_launcher_does_not_unmute_family_screen(self):
        self.foreground = "WpcMon.exe"
        self.tick()
        self.foreground = "powershell.exe"
        self.visible = False
        self.tick(30)
        self.visible = True
        self.foreground = "edge.exe"
        self.tick(16)
        self.assertEqual(self.audio.mute_for_lock.call_count, 46)
        self.audio.restore.assert_called_once()

    def test_background_blocker_and_sleep_do_not_count_as_unlock(self):
        self.blocker = "wpcmon.exe"
        self.tick(20)
        self.blocker = ""
        self.tick(8)
        self.now += 3600
        self.tick(15)
        self.audio.restore.assert_not_called()
        self.tick()
        self.audio.restore.assert_called_once()

    def test_switch_between_samples_only_mutes_own_apps(self):
        self.tick()
        self.active = False
        self.tick(3)
        self.assertEqual(self.audio.mute_apps_only.call_count, 3)
        self.media.pause_if_needed.assert_not_called()
        self.audio.mute_for_lock.assert_not_called()

    def test_switching_to_parent_releases_endpoint_only_and_keeps_latch(self):
        self.foreground = "WpcMon.exe"
        self.tick()
        self.active = False
        self.tick(20)
        self.assertEqual(self.audio.mute_apps_only.call_count, 20)
        self.media.pause_if_needed.assert_called_once()
        self.media.reset.assert_called_once()
        self.active = True
        self.foreground = "edge.exe"
        self.tick(9)
        self.audio.restore.assert_not_called()
        self.tick(7)
        self.audio.restore.assert_called_once()


if __name__ == "__main__":
    unittest.main()
