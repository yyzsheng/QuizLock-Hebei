"""EXE打包自检：使用临时记录，不启动锁屏、声音控制或自启动设置。"""
import json
import asyncio
import os
from pathlib import Path
import tempfile
import traceback
from contextlib import ExitStack
from unittest.mock import patch


def run(output):
    destination = Path(output).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    result = {"ok": False}
    try:
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            from PyQt6.QtWidgets import QApplication
            from PyQt6.QtGui import QFont, QFontDatabase
            import config
            import records
            from questions import QUESTIONS
            from exploration_tasks import TASKS
            from exploration_engine import ExplorationEngine
            from admin_panel import StudyReportDialog
            from study_gate import TOPICS
            from study_gate_widget import StudyGateWidget
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
            # Verify frozen Core Audio bindings without changing any real device.
            from pycaw.pycaw import AudioUtilities, AudioDevice, AudioSession, IAudioSessionControl2, DEVICE_STATE, EDataFlow
            from pycaw.constants import AudioSessionState
            assert callable(AudioUtilities.GetDeviceEnumerator)
            assert AudioSessionState.Active == 1 and EDataFlow.eRender.value == 0

            async def probe_media_sessions():
                media_manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()
                return len(media_manager.get_sessions())

            # The media broker can hang when a packaged self-check runs through
            # SSH or outside the interactive child session. Importing the API
            # above verifies the bundled binding; probe it only on explicit request.
            media_session_count = None
            media_probe_error = "Skipped outside interactive media-session check"
            if os.environ.get("QUIZLOCK_SELF_CHECK_MEDIA") == "1":
                try:
                    media_session_count = asyncio.run(asyncio.wait_for(probe_media_sessions(), timeout=5))
                    media_probe_error = None
                except (OSError, asyncio.TimeoutError) as exc:
                    media_probe_error = str(exc)

            folder = Path(temporary)
            stack.enter_context(patch.object(config, "APP_DATA_DIR", folder))
            stack.enter_context(patch.object(config, "CONFIG_FILE", folder / "config.json"))
            for key in ("STATE_FILE", "MISTAKES_FILE", "PAPER_ATTEMPTS_FILE", "PROGRESS_FILE"):
                stack.enter_context(patch.object(records, key, folder / (key + ".json")))
            app = QApplication.instance() or QApplication([])
            font_id = QFontDatabase.addApplicationFont("C:/Windows/Fonts/msyh.ttc")
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                app.setFont(QFont(families[0], 10))
            cfg, ledger = config.Config(), records.LearningRecords()
            ui = ExplorationEngine(cfg, ledger)
            ui.resize(1120, 720)
            ui.show()
            app.processEvents()
            ui.grab().save(str(destination / "packaged-home.png"))
            ui._start(TASKS[4], include_reviews=False)
            ui._save(prediction="40秒", reflection="60除以1.5等于40", step=3)
            ui._render()
            for _ in range(2):
                ui.group.button("ABCD".index(ui.question["answer"])).setChecked(True)
                ui._submit_answer()
                ui._accept_check()
            ui._finish()
            assert ledger.summary()["learning_reward_seconds"] == 600
            assert ledger.remaining_seconds == 4200
            assert len(TASKS) == 12
            assert len(QUESTIONS["grade_7_hebei"]) >= 500
            report = StudyReportDialog(ledger, config=cfg)
            report.resize(1150, 760)
            report.show()
            app.processEvents()
            report.grab().save(str(destination / "packaged-report.png"))
            gate_ui = StudyGateWidget(ledger)
            gate_ui.resize(1100, 740)
            gate_ui.show()
            app.processEvents()
            gate_ui.grab().save(str(destination / "packaged-study-gate-intro.png"))
            gate_ui.start("数学")
            app.processEvents()
            gate_ui.grab().save(str(destination / "packaged-study-gate-question.png"))
            ledger.study_gate.submit("wrong")
            gate_ui.reset()
            app.processEvents()
            gate_ui.grab().save(str(destination / "packaged-study-gate-feedback.png"))
            ledger.study_gate.retry()
            # Simulate verified active intervals in temporary test data only.
            for subject in ("数学", "英语"):
                for _ in range(7 if subject == "数学" else 8):
                    ledger.study_gate.start(subject)
                    q = ledger.study_gate.state["current"]
                    ledger.study_gate.submit(q["answer"])
                    ledger.study_gate.retry()
            assert ledger.study_gate.satisfied
            assert ledger.remaining_seconds == 4200
            gate_ui.hide()
            result.update(ok=True, tasks=len(TASKS), grade7_questions=len(QUESTIONS["grade_7_hebei"]),
                          grade8_questions=len(QUESTIONS["grade_8_hebei"]), balance_seconds=ledger.remaining_seconds,
                          completed_task=ledger.exploration_attempts[0]["title"],
                          study_gate_passed=True, daily_gate_topics=len(TOPICS) * 2,
                          audio_binding_ok=True, media_binding_ok=True, media_session_api_ok=media_probe_error is None,
                          media_session_count=media_session_count, media_probe_error=media_probe_error)
            ui.pause_session()
            ui.hide()
            report.hide()
    except Exception:
        result["error"] = traceback.format_exc()
    (destination / "self-check.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if result["ok"] else 1
