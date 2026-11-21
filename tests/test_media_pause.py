"""Media controls are pause-only and do not block the Family lock timer."""
import asyncio
import os
import sys
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from media_pause import MediaPauseController, pause_playing_sessions


class MediaPauseTests(unittest.TestCase):
    def test_pauses_only_playing_sessions_without_resuming(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status

        playing = MagicMock()
        playing.get_playback_info.return_value.playback_status = Status.PLAYING

        async def accepted():
            return True

        playing.try_pause_async.side_effect = accepted
        stopped = MagicMock()
        stopped.get_playback_info.return_value.playback_status = Status.PAUSED
        manager = MagicMock()
        manager.get_sessions.return_value = [playing, stopped]

        async def request():
            return manager

        with patch("media_pause.GlobalSystemMediaTransportControlsSessionManager") as binding:
            binding.request_async.side_effect = request
            result = asyncio.run(pause_playing_sessions())
        self.assertEqual(result, (1, 1))
        playing.try_pause_async.assert_called_once()
        stopped.try_pause_async.assert_not_called()

    def test_request_throttled_and_runs_without_blocking_caller(self):
        started, release, finished = Event(), Event(), Event()
        calls = []
        current = [10.0]

        def pause():
            calls.append(1)
            started.set()
            release.wait(2)
            finished.set()
            return (1, 1)

        controller = MediaPauseController(pause=pause, now=lambda: current[0], interval=5)
        controller.pause_if_needed()
        self.assertTrue(started.wait(1))
        controller.pause_if_needed()
        release.set()
        self.assertTrue(finished.wait(1))
        current[0] = 12
        controller.pause_if_needed()
        self.assertEqual(len(calls), 1)
        current[0] = 16
        controller.pause_if_needed()
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
