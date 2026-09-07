"""EXE打包自检：使用临时记录，不启动锁屏、声音控制或自启动设置。"""
import json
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
            result.update(ok=True, tasks=len(TASKS), grade7_questions=len(QUESTIONS["grade_7_hebei"]),
                          grade8_questions=len(QUESTIONS["grade_8_hebei"]), balance_seconds=ledger.remaining_seconds,
                          completed_task=ledger.exploration_attempts[0]["title"])
            ui.pause_session()
            ui.hide()
            report.hide()
    except Exception:
        result["error"] = traceback.format_exc()
    (destination / "self-check.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if result["ok"] else 1
