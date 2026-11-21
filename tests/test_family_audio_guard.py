"""The Windows Family lock watcher changes audio only on lock transitions."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt6.QtWidgets import QApplication
from family_audio_guard import FamilyAudioGuard, lock_reason


class FamilyAudioGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_mutes_on_lock_and_restores_on_unlock(self):
        states = iter((False, True, True, False, False))
        times = iter((3.0, 12.0))
        audio = MagicMock()
        audio.mute_for_lock.return_value = True
        audio.restore.return_value = True
        audio.last_error = ""
        media = MagicMock()
        with patch.object(FamilyAudioGuard, "_log"):
            guard = FamilyAudioGuard(lambda: next(states), audio, lambda: "edge.exe",
                                     lambda: True, lambda: next(times), media, lambda: True)
            for _ in range(5):
                guard.check()
            guard.stop()
        self.assertEqual(audio.mute_for_lock.call_count, 3)
        self.assertEqual(audio.restore.call_count, 3)
        self.assertEqual(media.pause_if_needed.call_count, 3)
        media.reset.assert_called_once()

    def test_default_desktop_lock_window_mutes_and_browser_restores(self):
        foreground = iter(("edge.exe", "LockApp.exe", "WpcMon.exe", "edge.exe", "edge.exe"))
        times = iter((3.0, 12.0))
        audio = MagicMock()
        audio.mute_for_lock.return_value = True
        audio.restore.return_value = True
        audio.last_error = ""
        media = MagicMock()
        with patch.object(FamilyAudioGuard, "_log"):
            guard = FamilyAudioGuard(lambda: False, audio, lambda: next(foreground),
                                     lambda: True, lambda: next(times), media, lambda: True)
            for _ in range(5):
                guard.check()
        self.assertEqual(audio.mute_for_lock.call_count, 3)
        self.assertEqual(audio.restore.call_count, 2)
        self.assertEqual(media.pause_if_needed.call_count, 3)
        self.assertEqual(lock_reason(False, "ShellExperienceHost.exe"), "")
        self.assertEqual(lock_reason(False, "LockApp.exe"), "foreground:lockapp.exe")

    def test_hidden_launcher_does_not_unmute_family_screen(self):
        foreground = iter(("WpcMon.exe", "powershell.exe", "powershell.exe", "edge.exe", "edge.exe"))
        visible = iter((False, False, True, True))
        times = iter((31.0, 40.0))
        audio = MagicMock()
        audio.mute_for_lock.return_value = True
        audio.restore.return_value = True
        audio.last_error = ""
        media = MagicMock()
        with patch.object(FamilyAudioGuard, "_log"):
            guard = FamilyAudioGuard(lambda: False, audio, lambda: next(foreground),
                                     lambda: next(visible), lambda: next(times), media, lambda: True)
            for _ in range(5):
                guard.check()
        self.assertEqual(audio.mute_for_lock.call_count, 4)
        self.assertEqual(audio.restore.call_count, 1)
        self.assertEqual(media.pause_if_needed.call_count, 4)

    def test_switching_to_parent_does_not_hold_shared_audio_muted(self):
        active = iter((True, False, True))
        foreground = iter(("WpcMon.exe", "edge.exe"))
        audio, media = MagicMock(), MagicMock()
        audio.mute_for_lock.return_value = True
        audio.restore.return_value = True
        audio.last_error = ""
        with patch.object(FamilyAudioGuard, "_log"):
            guard = FamilyAudioGuard(lambda: False, audio, lambda: next(foreground),
                                     lambda: True, lambda: 0.0, media, lambda: next(active))
            for _ in range(3):
                guard.check()
        self.assertEqual(audio.restore.call_count, 2)
        self.assertEqual(media.pause_if_needed.call_count, 1)
        media.reset.assert_called_once()


if __name__ == "__main__":
    unittest.main()
