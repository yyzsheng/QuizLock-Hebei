# QuizLock 初二探索版 v0.4.0

Windows 中文学习与屏幕时间工具，基于 [quiz-screen-lock](https://github.com/baotoan1905/quiz-screen-lock) 修改。探索模式通过选择、预测、操作、表达和检验，把任务完成与知识掌握分开记录。全部核心学习功能离线运行，不依赖在线 AI。

## 开始使用

双击 `dist/QuizLock-Hebei.exe`。初始家长密码为 `quizlock123`，请及时更改。

- 新安装默认**初二探索模式**，基础娱乐60分钟，每日学习奖励最多10分钟一次。
- 已有安装保留年级、密码、旧模式和历史记录；在家长设置中切换“探索模式”。
- 托盘 Q 图标可打开学习页、暂停娱乐计时或进入家长设置。基础时间无需先做题。
- 具体规则、每日陪伴与观察方法见 [两周试用指南](两周试用指南.md)。

## 探索模式

- 12个原创任务：配音、双结局故事、英文字幕、标题证据、倍速、剪辑时间线、长宽比、平均数、视觉大小、纸动画、影子与纸桥实验。
- 首页三个方向各一个选择，允许换一组；四大名著作为可选课内练习，不混入所有任务。
- 每次约10—15分钟，先预测，再操作/阅读、写发现，最后做2道检验题；有到期复习时最多加1题。
- 首次答案、提示、订正和独立答对分开保存；两题连续卡住时给例子，不要求重刷整套。
- 创作由家长看作品后确认，客观任务完成订正/查看解释后结束。额外刷题不增加奖励。
- 任务进度可保存恢复；孩子可以标记“有意思／一般／不想再做”。
- 1、3、7、14天复习；有同知识点变式时优先换题，同日刷题不推进间隔。
- 家长报告展示主题、作品、提示位置、复习表现和两周观察，支持导出探索记录 JSON。

## 时间与兼容

基础时间、探索奖励、旧版额度、家长临时放行分别记录，重启不重复发放，当日余额不结转。基础额度当天只初始化一次，修改后的基础值次日生效。升级当天已发旧额度保留，不叠加一整份基础时间。

保留旧版综合试卷：默认20题、数学/英语/四大名著按2∶2∶1出题，80%达标奖励15分钟，旧模式每日默认上限120分钟。旧掌握记录仍可查看，已掌握题到期后也会复习，不永久移出题池。

程序支持Windows登录启动、时间到期提醒、家长临时放行，以及锁屏静音/解锁恢复。每个数据目录只允许运行一个实例，避免多个进程覆盖时间账本。

## 题库导入

将UTF-8 `.json`（题目列表）或 `.jsonl`（每行一题）放在：

```text
C:\Users\孩子的Windows用户名\.quizlock_hebei\question_banks\
```

完全退出后重新启动。初一、初二外置题库均会合并到实际题池。同年级按稳定编号去重，后读取的文件覆盖相同编号；不同年级互不覆盖。内置目录先加载，家长目录后加载。

```json
{"id":"parent-grade8-ratio-001","grade_band":"grade_8_hebei","subject":"数学","topic":"比例与倍速","difficulty":"easy","question":"60秒内容以1.5倍速播放，需要几秒？","choices":["40秒","60秒","90秒","120秒"],"answer":"A","hint":"内容时长除以倍速。","explanation":"60÷1.5=40秒。"}
```

科目支持数学、英语、四大名著、物理、语文；难度为 `easy`、`moderate`、`difficult`。`id` 应保持稳定；`topic` 建议填写准确知识点，未填写的旧题不会被误认成同一个概念。某个文件出错不会阻止其他文件读取。

探索任务为通用内容，并非学校某一教材版本的完整同步课程。原有初一500题与初二题库保留，内容来源见 [NOTICE.md](NOTICE.md)。

## 源码运行与打包

Windows 10/11、Python 3.10或以上：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\main.py
```

双击 `build.bat` 打包单文件EXE；Inno Setup可编译 `installer/QuizLock.iss` 生成安装程序。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\preview_ui.py
```

测试在临时目录保存数据；界面预览输出到 `build/preview`，不启动真实键盘拦截或修改系统声音。`QUIZLOCK_DATA_DIR` 可为开发测试指定独立数据目录。

## 本地数据与限制

默认数据目录为当前用户的 `.quizlock_hebei`：

- `config.json`：设置与PBKDF2加盐密码摘要。
- `daily_state.json`：当日分类额度与使用时间。
- `exploration_records.json`：任务、作品说明、逐题结果、知识点复习和家长观察。
- `paper_attempts.json`、`mistakes.json`、`question_progress.json`：保留旧记录。

正常退出后复制整个目录即可备份。没有云端上传；家长自行选择导出的保存位置。

QuizLock是普通桌面工具，不是Windows系统级安全产品。孩子应使用标准账户，家长保管管理员权限。当前计时针对离开学习页后的整台电脑，不能区分学习软件、游戏或浏览器内容；外部资源需由家长另行安排。自动检查不替代真实多屏、休眠唤醒及音频设备的试用验证。

## 许可

保留上游 MIT License；本版新增原创任务随项目以 MIT 发布。见 [LICENSE](LICENSE) 与 [NOTICE.md](NOTICE.md)。
