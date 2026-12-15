# InspireCameraTools（亿方展台管家）项目约定

> 本文件是仓库级协作约定：Git 工作流、版本与开发代号、发布格式、打包链、代码结构与质量要求。
> 修改本文件属于流程变更，需要与功能改动分开提交。

## 项目定位

希沃视频展台（EasiCamera）的辅助工具箱：一键补丁（字节级 IL 补丁）、状态调试（HID 灯/触摸灯/MCU）、
历史版本下载、破坏自动更新、一键相机（机身拍照键模拟）。与希沃（Seewo/CVTE）无关，仅供个人学习、
兼容性研究与互操作使用。仓库许可证 **GPL-3.0**，不包含希沃官方程序文件。

---

## Git 工作流

- 提交信息**用中文**，前缀 `feat:` / `fix:`；文档改动用 `docs:`，构建/打包链改动用 `build:`，
  杂务用 `chore:`。一行标题讲清"改了什么、为什么"，能写出影响面就写出来。
- 默认分支 `main`，本地跟踪 `cnb/main`。远端有两个、是两条独立地址（不是一个 remote 配两个 push 地址）：
  - `origin` → <https://github.com/XiaoYangTech/InspireCameraTools.git>
  - `cnb` → <https://cnb.cool/InspireWorks/InspireCameraTools.git>
- **推送由项目所有者明确指示后才做**，本项目不做"提交后自动推送"。收到指示后按目标远端分别执行
  `git push origin main` 与/或 `git push cnb main`；tag 同理（`git push origin vX.X.X`）。
  没有得到指示时，只做本地提交（或只改文件不提交），不要擅自 tag、不要擅自触发云构建。
- 与本次任务无关的他人改动不要纳入提交（例如莫名的文件删除、`video/` 等本地素材、并行的其它任务
  正在写的文件）。提交前先 `git status`，逐个确认 `git add` 的对象。
- **构建产物、第三方程序文件、本地分析物一律不入库**（`.gitignore` 已覆盖，不要用 `git add -f` 绕过）：
  `InspireCameraTools/dist/`、`InspireCameraTools/build/_pyinstaller/`、`InspireCameraTools/build/nuitka_dist/`、
  `InspireCameraTools/build/nuitka_build/`、`release/`、`installers/`、`extracted/`、`work/`、`.tools/`、
  `seewo-easicamera-analysis/`、`__pycache__/`、`*.pyc`。
- 每个独立能力一个提交；不要把"功能 + 版本号 + README + 打包链"混成一个巨型提交（发布提交除外）。

---

## 版本与开发代号

### 主题：中国教育发展之路

每个版本的开发代号取自**中国教育发展历程**中的里程碑、事件或口号，并**按历史时间顺序依次向后取用**。
代号是版本的年轮：看到代号就应该知道这一版"走到了哪一年"。不重复、不跳代、不逆序。

### 规则

1. **一版一号**：一个版本只用一个代号，短语化（2–4 字最佳），必须是真实存在的中国教育史节点/口号/文件名。
2. **代号要配解释**：每版在 `RELEASE_NOTES.md` 最前面写 2–4 句引言 —— 先说这个词的历史含义，
   再说它和本版更新内容的呼应。只甩名词不合格。
3. **只从候选池取**：已用代号登记在下方"已用"表末尾；新版本从"下一批候选"里按时间线取第一个合适的，
   取用后从候选移到已用。不得跨序取用、不得重复取用。
4. **候选池保持储备**：每次发版只消耗 1 个，正文里始终保留 ≥6 个未用候选，避免过早用尽。
5. **时间线只向前**：v1.0.0 以 1949 年「扫盲运动」为基线，后续版本必须晚于上一版；只有在重新起算基线
   （例如 2.0 整体重写）时才允许回到更早节点，并须在 `RELEASE_NOTES.md` 引言里说明"重新起算"。

### 已用

| 版本 | 代号 | 时间节点 | 为什么用它 |
| --- | --- | --- | --- |
| v1.0.0 | **扫盲运动** | 1949–1956 | 新中国成立后第一次全国性扫盲运动，把识字教育从少数人推向普通大众。本项目的第一个公开版本也从"从零开始、面向所有人"这个起点出发：先把安装、兼容、核心功能打牢，让普通老师看得懂、装得上、用得了 |
| v1.0.1 | **恢复高考** | 1977 | 1977 年恢复高考，中断十年的考试秩序重新接上。本版给一键相机注入 CaptureBridge 通用拍照桥（不依赖机型/HID/UI），补上单击/双击、速度优化、云端版本上报与 CNB 更新页 |
| v1.0.2 | **义务教育** | 1986《义务教育法》 | 1986 年《义务教育法》把义务教育立成制度。本版把后台运行规则补齐：关窗口隐藏到系统托盘、一键相机继续监听；修复 EasiCamera 已打开却误报未运行，打/恢复补丁自动结束进程，缩短拍照确认等待，并把一键补丁改为按当前文件逐项检测功能可用性 |
| v1.0.3 | **普九** | 1990s–2000s | 1990 年代到 2000 年代基本普及九年义务教育。本版收尾基础问题：Remoting 代理类型编进助手 exe 不再依赖单独 DLL、去掉最小化通知、开机自启不再闪窗并加单实例、打开展台不再被灯状态帧误触发拍照 |
| v1.0.4 | **素质教育** | 1999《关于深化教育改革全面推进素质教育的决定》 | 这一年教育从"只盯分数"转向"把人培养好"。本版不堆新功能：锁画面两项改为互斥、破坏更新只动 Updater.exe 不再误伤其它希沃任务、功能说明按窗口宽度换行 |
| v1.0.5 | **高校扩招** | 1999 起 | 1999 年起高校连续扩招，让更多人有机会接受高等教育。本版修复看照片/切回实时画面后偶发的 Remoting 类型加载失败，代理内嵌助手资源、失败自动重试 |

> v1.1.0–v1.1.2 曾发布后按所有者要求撤回，对应代号作废、不计入正式版本。

后续版本严格排在"扫盲运动"之后的时间线上。

### 下一批候选（按时间线排列）

| 序 | 代号 | 时间节点 | 备注 |
| --- | --- | --- | --- |
| 1 | 两基攻坚 | 2000s | 基本普及九年义务教育 + 基本扫除青壮年文盲，适合"补短板 / 收尾历史遗留"类版本 |
| 2 | 教育信息化 | 2010s（2010 教育规划纲要、2012「三通两平台」） | 适合"云服务 / 联网能力"类版本 |
| 3 | 双减 | 2021 | 减轻作业负担与校外培训负担，适合"精简 / 去冗余 / 砍功能"类版本 |
| 4 | 教育数字化 | 2022 起（国家教育数字化战略行动） | 适合"数据 / 远程 / 自动化"类版本 |
| 5 | 教育强国 | 2023–2025（建设教育强国规划纲要） | 长线大目标，留给较大版本收束 |

---

## 发布格式

- **发布提交**：`feat: 发布 vX.X.X（开发代号：X）`
  例：`feat: 发布 v1.0.0（开发代号：扫盲运动）`
- **tag**：`vX.X.X`（纯版本号，不带代号、不带 `v` 以外的前缀），与提交中的版本号一致。
- **`RELEASE_NOTES.md` 覆盖式维护**：根目录 `RELEASE_NOTES.md` 是**当版**说明的唯一载体。
  发版时必须用新版本说明**整体覆盖**旧内容，**禁止往上追加历史段落** —— 追加会让上一版内容重复出现在
  新 Release 正文里。历史版本的发布说明以 GitHub / CNB 的 Releases 页面为准，仓库里不保留
  `RELEASE_NOTES_vX.X.X.md` 之类的分版本文件。
- **CI 契约**：`.github/workflows/release.yml` 在 tag `v*` 触发，把根目录 `RELEASE_NOTES.md` **全文**
  作为该 tag 的 GitHub Release 正文（不再回退任何 `RELEASE_NOTES_vX.X.X.md`；文件缺失即构建失败，
  不允许 CI 自动生成正文）。
- **`RELEASE_NOTES.md` 结构固定，只写两块**：
  1. 一级标题 + **2–4 句代号解释**（这个词的历史含义 + 与本版更新的呼应）；
  2. `## 本次更新` + **用户能看见/感知到的变化**列表。
  禁止写：代号规则或「详见 AGENTS.md」、安装与校验表、已知限制、免责声明、未签名提示、
  仓库/下载链接、内部重构、兼容性说明等与用户无关的内容。
- **只写"用户能感知的变化"**：文案微调、内部重构、服务器后端改动、与 bug 修复/功能新增无关的内容
  不要写进 `RELEASE_NOTES.md`。
- **发版时四处版本号必须一致**（改完一起提交）：
  1. `InspireCameraTools/core/settings.py` 的 `APP_VERSION`（应用内显示，单一真源）
  2. `InspireCameraTools/main.py` 的 `APP_VERSION`（`--version` 输出）
  3. `build/build_installer.py` 的 `VERSION`（传给 makensis 的 `/DAPPVERSION`）
  4. `build/installer.nsi` 里 `!ifndef APP_VERSION` 的兜底默认值
  另外 `InspireCameraTools/core/__init__.py` 的 `__version__` 是**补丁引擎内部版本**，不跟随应用版本，
  改引擎接口时才动它。

---

## 打包与发布

- **Windows x64 发布链（唯一发布方式）**：Python **3.8.10 x64** + **PyInstaller 5.13.2**，
  one-folder 构建（`--uac-admin --windowed`，随包带 `assets/` 与 `core.rules`，以及
  `ucrtbase.dll` + `api-ms-win-crt-*.dll`——Windows 7/8.1 没有内置 UCRT，缺了会 0xc000007b）。
  约定文件：根 `requirements-py38.txt`（Py3.8 依赖钉版）、`InspireCameraTools/build/build_py38.py`
  （输出 `InspireCameraTools/build/py38_dist/InspireCameraTools/`）。所有源码保持 3.8 语法兼容。
  **不按系统版本区分、不单独出兼容版**：只产出一个 Windows x64 安装包。
- **现代开发链（仅本地开发/调试，不对外发布）**：`python InspireCameraTools/build/build_nuitka.py` 可出 Nuitka
  standalone；或 `python InspireCameraTools/build/build.py` 出 PyInstaller 现代版。对外 Release 只用上面的 3.8 x64 链。
- **NSIS 安装包（per-machine + UAC）**：`build/installer.nsi` + `build/build_installer.py`，
  `RequestExecutionLevel admin`、`InstallDirRegKey HKLM`、`$PROGRAMFILES64` 安装，
  安装/卸载都需要管理员权限（一次 UAC）；保留"允许用户更改安装目录"、桌面与开始菜单快捷方式、标准卸载项。
- **默认安装目录必须是英文路径**：`C:\Program Files\InspireWorks\InspireCameraTools`
  （`$PROGRAMFILES64\InspireWorks\InspireCameraTools`），不要改成中文目录。
- **产物命名**：`release/InspireCameraTools-x.x.x-Setup.exe`（唯一安装包，不加系统版本后缀）。
  `release/` 不入库，附件与 `SHA256SUMS.txt` 上传到对应 tag 的 Release。
- **tag 触发云构建**：推送 `v*` tag 后在 GitHub Actions `windows-latest` 上执行
  「Python 3.8.10 x64 → `build_py38.py` → `choco install nsis` → `build_installer.py --source …` →
  上传 `release/InspireCameraTools-<版本>-Setup.exe` 到该 tag 的 Release」。CI 只做构建与上传，
  **不自动改版本号、不自动生成正文**。
- 本地一键打包：`python InspireCameraTools/build/build_py38.py` →
  `python build/build_installer.py --source InspireCameraTools/build/py38_dist/InspireCameraTools`。
- **CNB Release 自动同步**：`release.yml` 的 `sync-cnb` job 用仓库 Secret `CNB_TOKEN`
  在 CNB 创建/更新同 tag Release 并上传安装包；`publish-cloud` 依赖它，保证智云里的
  安装包 URL 有效。
- **亿方智云版本记录（ci_publish）**：Release 构建完成后由
  `.github/workflows/cloud-publish.yml` 调用 `https://api.yfyw.top/api.php?route=ci_publish`
  写入 `slug=ict` 的版本/正文/下载页（x64 安装包 size+SHA-256）；需要仓库 Secret
  `YF_RELEASE_TOKEN`（未配置则跳过并 warning）。GitHub/CNB Release 不会自动同步到智云，
  发版必须确认智云 `app_info.latest_version` 已更新。

---

## 代码结构与质量

```
InspireCameraTools/
├── main.py                 # 入口：DPI 感知、主题、参数（--version/--self-check/--smoke-test/--background）
├── app/                    # 页面：主页、一键补丁、状态调试、历史版本下载、破坏自动更新、一键相机、设置关于
├── core/
│   ├── patch_engine.py     # 检测/计划/打补丁/恢复，备份与清单
│   ├── features.py         # 固定 feature id 表
│   ├── rules/v2_*.py       # 每个 EasiCamera 版本一个规则模块（RULES 字典）
│   ├── autoupdate.py       # 展台更新器/计划任务/服务的检测、破坏、还原
│   ├── hid.py / sysinfo.py / downloader.py / startup.py / settings.py / cli.py
├── assets/                 # 图标与运行时资源
├── tests/                  # unittest 自测（补丁引擎、路径、云、远控、拍照触发）
└── build/                  # build.py / build_nuitka.py / build_py38.py / *.spec
```

- **规则模块约定**：`core/rules/vX_Y_Z_XXXX.py` 一版一模块，导出 `RULES` 字典，键为 `core/features.py`
  里的固定 feature id；每条规则带文件、偏移、原字节、补丁字节、说明。新增版本 = 新规则模块 +
  `analysis/<版本>/` 分析记录 + 校验脚本，不改引擎接口；接口真要变先打招呼。
- **补丁质量红线**：优先**等长 IL 替换**（不改方法体长度、不动 PE 布局）；打前逐字节校验原字节，
  打后校验哈希；必须自动备份、可一键恢复；改 BAML 要格外谨慎。
- **机身拍照键只用启发式，不维护版本白名单/黑名单**：`dotnet_meta` 解析 .NET 元数据定位
  `_needNotify` 字段，再按 IL 模式在 `TimerOnTick` 里定位 `ldc.i4.0`；并用 IL 结构定位
  `Business.dll` 的 `HandleCameraHidMessage` 注册门控（`brfalse.s`）。两处补丁必须同时生效；
  生产代码不读取版本号/哈希表，代表性版本只作回归测试样本。
- **自测**（提交前至少在 `InspireCameraTools/` 下跑通）：
  ```
  python -m unittest discover -s tests -v
  python main.py --version
  python main.py --self-check
  python main.py --smoke-test        # 构建 UI 后 3 秒自动退出
  ```
  Py3.8 兼容期额外跑 `python -m compileall InspireCameraTools`。
- **不要运行/安装 EasiCamera 做破坏性验证**；验证补丁请在解包副本或临时目录上进行，原解包树保持干净。
- **文档与分析记录**：逆向结论写 `analysis/<版本>/`（IL 证据、偏移、原/补丁字节、验证结果、可用性矩阵）；
  文档不虚构不存在的能力、版本或路径。

---

## 提交前检查

1. `git status` 无意外改动（尤其没有 `video/`、`extracted/`、`dist/`、`release/` 混进来）。
2. 版本号改动时，四处版本号一致（见"发布格式"）。
3. 自测命令全绿；UI 改动至少跑一次 `--smoke-test` 并肉眼确认页面不崩、不出现页面级滚动条。
4. 发版时 `RELEASE_NOTES.md` 已**整体覆盖**为当版内容，且含当版代号引言。
5. 没有擅自 `git commit -f`/`push`/`tag`：推送与发版等所有者指示。

---

> 发布链与云构建：根 `requirements-py38.txt`、`InspireCameraTools/build/build_py38.py`、
> `packaging/py38/`（环境/验证/风险说明）、`.github/workflows/release.yml`（tag 触发）。
> 只出一个 Windows x64 安装包，不按系统版本拆分。本文件为长期契约；改链路先改本文件再改脚本。
