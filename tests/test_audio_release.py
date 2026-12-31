"""Regression cases for speaker + app mute, with no changes to real devices."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PyQt6.QtWidgets import QApplication
from audio_control import SharedAudioMute
from audio_targets import AudioTarget
import family_audio_guard as guard


class Volume:
    def __init__(self, muted=False):
        self.muted = muted
        self.ignore = False

    def GetMute(self):
        return self.muted

    def SetMute(self, mute, _):
        if not self.ignore:
            self.muted = bool(mute)


class AudioReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.speaker = Volume()
        self.player = Volume()
        self.targets = [AudioTarget("out:1", "speakers", self.speaker),
                        AudioTarget("app:2", "player.exe", self.player)]
        self.audio = self.controller()

    def controller(self):
        return SharedAudioMute(self.path, scan=lambda: (self.targets, []))

    def test_long_playback_and_independent_volume_changes(self):
        for i in range(90):
            if i % 5 == 0:
                self.player.muted = False
            if i % 7 == 0:
                self.speaker.muted = False
            self.assertTrue(self.audio.mute_for_lock())
            self.assertTrue(self.speaker.muted and self.player.muted)
        self.assertIn("app[player.exe]=1->1", self.audio.details)
        self.assertTrue(self.audio.restore())
        self.assertFalse(self.player.muted or self.speaker.muted)

    def test_ignored_speaker_write_still_mutes_player_and_reports_failure(self):
        self.speaker.ignore = True
        self.assertFalse(self.audio.mute_for_lock())
        self.assertIn("回读不符", self.audio.last_error)
        self.assertIn("output[speakers]=0->0", self.audio.details)
        self.assertTrue(self.player.muted)
        self.speaker.ignore = False
        self.assertTrue(self.audio.mute_for_lock())
        self.assertTrue(self.speaker.muted)
        self.audio.restore()

    def test_new_devices_and_inactive_apps(self):
        self.assertTrue(self.audio.mute_for_lock())
        headset, hdmi, new_player = Volume(), Volume(True), Volume()
        self.targets.extend([AudioTarget("out:3", "headset", headset),
                             AudioTarget("out:4", "HDMI", hdmi),
                             AudioTarget("app:5", "browser", new_player, False)])
        self.assertTrue(self.audio.mute_for_lock())
        self.assertTrue(headset.muted and hdmi.muted)
        self.assertFalse(new_player.muted)
        self.targets[-1].active = True
        self.assertTrue(self.audio.mute_for_lock())
        self.assertTrue(new_player.muted)
        self.targets[-1].active = False
        self.assertTrue(self.audio.restore())
        self.assertFalse(headset.muted or new_player.muted)
        self.assertTrue(hdmi.muted)

    def test_parent_switch_and_overlapping_learning_screen(self):
        learning = self.controller()
        self.assertTrue(learning.mute_for_lock())
        self.assertTrue(self.audio.mute_for_lock())
        self.assertTrue(learning.restore())
        self.assertTrue(self.speaker.muted and self.player.muted)
        self.assertTrue(self.audio.mute_apps_only())
        self.assertFalse(self.speaker.muted)
        self.assertTrue(self.player.muted)
        self.speaker.muted = True  # Parent mutes the PC before returning.
        self.assertTrue(self.audio.mute_for_lock())
        self.assertTrue(self.audio.restore())
        self.assertTrue(self.speaker.muted)
        self.assertFalse(self.player.muted)

    def test_restore_failure_and_disconnection_retry(self):
        self.audio.mute_for_lock()
        speaker = self.targets.pop(0)
        self.player.ignore = True
        self.assertFalse(self.audio.restore())
        self.targets.append(speaker)
        self.player.ignore = False
        self.assertTrue(self.audio.restore())
        self.assertFalse(self.player.muted or self.speaker.muted)
        self.assertFalse((self.path / "audio-state.json").exists())

    def test_bad_json_and_backup_recovery(self):
        state = self.path / "audio-state.json"
        state.write_bytes(b"")
        self.assertFalse(self.audio.mute_for_lock())
        self.assertTrue(self.player.muted and self.speaker.muted)
        self.assertTrue(list(self.path.glob("*.damaged")))
        state.write_bytes(b"")
        self.assertTrue(self.audio.restore())
        self.assertFalse(self.player.muted or self.speaker.muted)

    def test_import_original_from_old_default_endpoint(self):
        state = self.path / "audio-state.json"
        state.write_text(json.dumps({"owners": [], "original": False}))
        self.speaker.muted = True
        old = SharedAudioMute(self.path, lambda: self.speaker)
        self.assertTrue(old.restore())
        self.assertFalse(self.speaker.muted)

    def test_guard_single_instance_and_takeover(self):
        with patch.object(guard, "APP_DATA_DIR", self.path), patch.object(guard, "FamilyAudioGuard") as factory:
            host, other = guard.GuardHost("standalone"), guard.GuardHost("embedded")
            self.assertTrue(host.start())
            self.assertFalse(other.start())
            self.assertTrue(other._retry.isActive())
            host.stop()
            self.assertTrue(other.start())
            self.assertFalse(other._retry.isActive())
            self.assertTrue(other.start())
            self.assertEqual(factory.call_count, 2)
            other.stop()
            other.stop()
            self.assertEqual(factory.return_value.stop.call_count, 2)

    @unittest.skipUnless(os.name == "nt", "Windows Core Audio")
    def test_windows_audio_api_and_child_session_scope(self):
        from pycaw.constants import AudioSessionState
        from audio_targets import _add_apps, _session_id
        self.assertIsInstance(_session_id(os.getpid()), int)
        self.assertIsInstance(guard.visible_lock_window(), str)
        device = MagicMock()
        device.id = "speakers"
        device.AudioSessionManager.GetSessionEnumerator.return_value.GetCount.return_value = 3
        sessions = [MagicMock(ProcessId=i, State=AudioSessionState.Active, Identifier=str(i))
                    for i in (0, 100, 200)]
        targets, errors = [], []
        with patch("pycaw.pycaw.AudioSession", side_effect=sessions), \
                patch("audio_targets._session_id", side_effect={100: 1, 200: 2}.__getitem__):
            _add_apps(device, targets, errors, 1)
        self.assertEqual(errors, [])
        self.assertEqual(len(targets), 1)
        self.assertIs(targets[0].volume, sessions[1].SimpleAudioVolume)
