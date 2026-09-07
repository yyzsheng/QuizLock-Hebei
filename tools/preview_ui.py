"""用临时数据离屏渲染界面；不启动键盘拦截、不修改声音或家长真实记录。"""
from pathlib import Path
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"


def main():
    destination = ROOT / "build" / "preview"
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        os.environ["QUIZLOCK_DATA_DIR"] = temporary
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QFont, QFontDatabase
        from config import Config
        from records import LearningRecords
        from exploration_engine import ExplorationEngine
        from exploration_tasks import TASKS
        from admin_panel import StudyReportDialog, AdminPanel

        app = QApplication([])
        # Qt 的 Windows offscreen 插件不自动枚举系统字体。
        font_id = QFontDatabase.addApplicationFont("C:/Windows/Fonts/msyh.ttc")
        families = QFontDatabase.applicationFontFamilies(font_id)
        app.setFont(QFont(families[0] if families else "sans-serif", 10))
        cfg, ledger = Config(), LearningRecords()
        engine = ExplorationEngine(cfg, ledger)
        engine.resize(1120, 720)
        engine.show()
        app.processEvents()
        engine.grab().save(str(destination / "home.png"))
        engine._start(TASKS[4], include_reviews=False)
        engine._save(prediction="我猜40秒，因为每秒播放1.5秒内容。", reflection="把内容时长除以倍速，得到实际用时。", step=3)
        engine._render()
        app.processEvents()
        engine.grab().save(str(destination / "question.png"))
        for q in TASKS[4]["checks"]:
            ledger.record_exploration_check(engine.session["id"], q, q["answer"], "", False, True)
        ledger.finish_exploration(engine.session["id"], 2)
        ledger.award_exploration(engine.session["id"])
        ledger.save_observation(True, True, True, "差不多", 10, "能解释1.5倍速为什么用40秒，主动想再试90秒的版本。")
        report = StudyReportDialog(ledger, config=cfg)
        report.resize(1150, 760)
        report.show()
        app.processEvents()
        report.grab().save(str(destination / "report.png"))
        settings = AdminPanel(cfg, ledger)
        settings.show()
        app.processEvents()
        settings.grab().save(str(destination / "settings.png"))
        for widget in (engine, report, settings):
            widget.hide()
        print(destination)


if __name__ == "__main__":
    main()
