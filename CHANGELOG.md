# Changelog

All notable changes to QuizLock will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.3]

微软家庭限时和 Windows 锁屏时按设备、应用静音并回读，复查媒体暂停结果。主程序内置可选守护，延迟确认解锁，切换用户时释放共享输出。增加版本路径日志、音频状态备份和恢复测试。详见[中文升级说明](升级说明.md)。

## [1.0.2]

修复配置和账本恢复、跨日计时、学习模式切换、题库判分、探索与奖励、静音及报告问题。正式构建增加 EXE 自检。详见[中文升级说明](升级说明.md)。

## [0.4.0] - 2026-09-06

### Added
- 初二探索模式、12个原创短任务、24道检验题与24道同知识点变式。
- 预测、操作、表达、提示与订正流程；暂停恢复、兴趣反馈、创作家长确认。
- 基础60分钟与每日最多一次10分钟奖励，分类账本与完成后中断恢复结算。
- 知识点1/3/7/14天复习、兴趣与进步报告、两周家庭观察与JSON导出。
- 临时数据自动测试与离屏界面预览工具。

### Fixed
- 外置初二题库实际合并、同年级稳定编号去重与家长更新覆盖。
- 升级保留家长选择的年级和旧模式；旧掌握题恢复到期复习。
- 重复实例互斥、跨日界面刷新、家长放行单独记录。

## [Unreleased]

### Added
- 每日必做改为16题，英语和数学各8题；16题全部提交后独立答对至少8题通过，不足8题补做同类新题。
- 四类英语考点各40道句子，扩大方程正负数及勾股数组合，优先避开最近7天出现过的题。

### Changed
- 取消每科学习满5分钟的通过门槛；页面用时只供家长查看，电脑娱乐额度及到期锁屏规则保持原样。
- 旧版当天已完成或家长放行的记录保持有效；未完成记录归档，新规则从16题开始。
- Windows 开发构建新增打包后隔离自检。

### CI
- GitHub Actions CI/CD workflows:
  - `dev-build.yml`: builds `QuizLock.exe` on push to `dev`, uploads as artifact `QuizLock-dev-{run_number}` (retained 7 days)
  - `prod-release.yml`: builds `QuizLock.exe` on push to `main`, auto-increments semver tag, creates a GitHub Release with the exe attached

## [0.3.1] - 2026-08-07

### Changed
- 扩大试卷滚动窗口，减少顶部区域和题目卡片留白。
- 较短的四个选项改为两列显示；长英语句子仍保持单列，避免文字被截断。
- 试卷最大宽度由1080像素增加到1600像素，宽屏和小屏都能利用更多可见区域。

## [0.3.0] - 2026-08-07

### Added
- 默认题库改为河北初一通用课标版：TAL-SCQ5K课内数学100题、MathBench基础数学50题、原创英语150题。
- 首次运行提供20题入学水平测试（数学10题、英语10题），完成情况保存在家长后台。
- 自动读取内置以及家长目录中的JSON/JSONL题库文件，便于以后直接增加题目。
- 保存每道题的连续答对次数；连续答对5次后标为“已掌握”，不再进入普通试卷。
- 家长报告显示已掌握题数、有记录题数和入学测试状态。

### Changed
- 家长设置可在“河北初一通用课标版”和原有“河北初二旧版”之间选择。

## [0.2.0] - 2026-08-07

### Added
- 整张试卷模式：一次显示全部题目，答题期间不提示对错，完成后统一交卷判分。
- 交卷后逐题显示孩子选择、正确答案和解析，查看后才可领取奖励或重新测试。
- 保存最近100份试卷，包含答题用时、总成绩、分科成绩和每题作答明细。
- 家长学习后台增加“试卷记录”与“错题本”分页。

## [0.1.4] - 2026-08-05

### Fixed
- Windows 登录启动时最多等待系统托盘 60 秒，避免 Explorer 尚未就绪导致程序立即退出。
- 开机启动命令增加专用启动参数，并把启动过程写入用户目录下的 `.quizlock_hebei/startup.log`。

## [0.1.3] - 2026-08-05

### Added
- 锁屏生效时保存电脑原来的静音状态并自动静音，解锁或正常退出时恢复。
- 锁屏期间拦截键盘静音键和音量加减键。
- 答错题后保留正确答案与解析，等待点击“我已看懂解析，下一题”再继续。

## [1.0.0] - 2026-04-12

### Added
- Fullscreen always-on-top lock screen overlay (`lock_screen.py`)
- Quiz engine with 100+ questions across 5 grade bands (`quiz_engine.py`, `questions.py`)
  - Grades 1–2: arithmetic, basic science, days/months
  - Grades 3–4: multiplication, fractions, world geography, history
  - Grades 5–6: pre-algebra, earth science, world history, literature
  - Grades 7–9: algebra, biology, chemistry, Shakespeare
  - Grades 10–12: calculus, thermodynamics, advanced literature
- Floating countdown timer widget showing remaining screen-time budget (`timer_widget.py`)
- System tray icon with Lock Now / Settings / Quit menu items (`main.py`)
- Password-protected admin settings panel (`admin_panel.py`)
  - Configure grade band, daily budget, reward per correct answer
  - Change admin password
  - Lock-on-startup option
- Windows low-level keyboard hook to suppress Escape / Win keys while locked (`keyboard_hook.py`)
- JSON-based configuration persisted to `~/.quizlock/config.json` (`config.py`)
- `build.bat` for one-step PyInstaller packaging into `QuizLock.exe`
- MIT License
