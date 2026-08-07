# QuizLock 学习闯关版（河北初一通用课标版 v0.3.1）

这是基于开源项目 [quiz-screen-lock](https://github.com/baotoan1905/quiz-screen-lock) 修改的 Windows 学习与屏幕时间工具。当前默认面向河北初一学生，保留初二旧版供家长切换；四大名著题目依据公版原著情节重新表述。

## 当前功能

- 全中文锁屏、家长设置和系统托盘菜单。
- 初一版常规题共500题：数学150题（TAL-SCQ5K筛选100题、MathBench筛选50题并补充学习提示）、原创英语150题、四大名著200题。
- 首次使用先完成20题入学水平测试（数学10题、英语10题），便于家长了解基础。
- 默认每20题包含数学8题、英语8题、四大名著4题（每部作品各1题），孩子不能只刷一种科目或只选简单题。
- 四大名著共200题，每部作品50题，题干重新表述并保留公版原著来源链接。
- 默认每张试卷20题，正确率达到80%奖励15分钟。
- 每天累计最多获得120分钟；重启程序不会重置当天时间。
- 整张试卷一次显示全部题目，答题时不提示对错，全部完成后统一交卷。
- 交卷后逐题显示孩子选择、正确答案和解析，错题自动进入错题本。
- 保存最近100份完整试卷；家长可以查看用时、总分、分科成绩和每题作答明细。
- 每题独立记录学习进度；连续答对5次即标为已掌握，不再出现在普通试卷，答错会把连续次数清零。
- 家长密码使用 PBKDF2 加盐摘要保存，不在配置文件中保存明文。
- 锁屏出现时自动保存原静音状态并将电脑静音，解锁或家长放行后恢复原状态。
- 支持登录 Windows 后自动启动、立即锁屏和家长临时放行；开机时会等待系统托盘就绪，启动记录保存在 `.quizlock_hebei/startup.log`。

## 初始密码

初始家长密码是 `quizlock123`。第一次启动时会提示，请立即在“家长设置”中更改。

## 运行源码

需要 Windows 10/11 和 Python 3.10 或更高版本：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\main.py
```

## 打包 EXE

双击 `build.bat`，或执行：

直接双击 `build.bat`，脚本会把 `src\question_banks` 一并打入 EXE。

生成文件位于 `dist\QuizLock-Hebei.exe`。安装包需要另外安装 Inno Setup，然后编译 `installer\QuizLock.iss`。

## 本地数据

设置、每日时间、试卷记录和错题保存在当前 Windows 用户目录下的 `.quizlock_hebei` 文件夹中。新的一天会自动建立新的每日记录，试卷最多保留100份，错题最多保留最近300条。

## 家长增加或更新题库

把UTF-8编码的 `.json` 或 `.jsonl` 文件放入：

`C:\Users\孩子的Windows用户名\.quizlock_hebei\question_banks\`

完全退出并重新启动 QuizLock 后，程序会自动读取。每题格式如下：

```json
{"id":"parent-math-001","grade_band":"grade_7_hebei","subject":"数学","difficulty":"easy","question":"1+1等于多少？","choices":["1","2","3","4"],"answer":"B","explanation":"1+1=2。"}
```

`subject` 可用“数学、英语、四大名著”，`difficulty` 可用 `easy、moderate、difficult`。`id` 必须长期保持不变，否则更新题干后会被当作一道新题。若某个文件格式错误，其他正确文件仍会继续加载。

重新生成内置开源数学题库可运行 `python tools\build_curated_banks.py`。筛选规则和来源写在脚本中，生成结果可复核、可重复。

## 家长必须知道的限制

QuizLock 是普通桌面程序，不是 Windows 系统级安全产品。必须让孩子使用“标准用户”账户，家长账户保留管理员权限和密码。管理员账户、任务管理器、系统安全模式或直接卸载程序都可能绕过普通桌面锁屏。

这一版管理的是整台电脑的可用时间，暂时不能区分“学习软件时间”和“游戏时间”，也不能只允许指定程序。应用白名单属于后续版本，需要配合 Windows 系统策略实现。

## 开源许可

本修改版保留上游项目的 MIT License。详见 [LICENSE](LICENSE) 和 [NOTICE.md](NOTICE.md)。
