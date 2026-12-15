# 拍好就剪 — 项目基线审查（Baseline Audit）

- 日期：2026-12-15
- 审查对象：`main` 分支，commit `b79d7ff`（与 GitHub `origin/main` 一致，工作区无未提交改动）
- 线上网址：https://kenvoon3666.github.io/paihaojiujian/
- 审查方式：逐项对照文档和 `index.html` 源代码；在这台 Mac 上用 Playwright + Chromium 跑完全部 10 个测试脚本；用浏览器打开线上网站检查
- 原则：只把**有代码、且测试或实际运行确认过**的功能列为「可用」。没有在真手机或真 AI 钥匙上验证过的，一律标为「未验证」

---

## 1. 项目结构

```
paihaojiujian/
├── index.html              app 全部代码（1220 行，约 206 KB，HTML+CSS+JS 一个文件）
├── sw.js                   service worker（network-first，缓存 phj-v1）
├── manifest.webmanifest    PWA 安装资料
├── icon-192/512/maskable-512.png
├── CLAUDE.md               给 Claude Code 的技术说明
├── README.md               中文简介
├── docs/
│   ├── roadmap.md          进度与待办
│   ├── selling-points.md   卖点文案
│   └── BASELINE_AUDIT.md   本文件
├── dev/
│   ├── start-prompt.txt    第一次搬家用的提示词（已完成，可归档）
│   ├── i18n/translations.json   翻译表导出（与代码一致：586 条）
│   └── tests/              10 个 Playwright 脚本 + 7 个测试素材 + run_all.sh
├── extras/                 不上传 GitHub（.gitignore）
│   ├── backups/            旧版本 HTML（claude-artifact v1–v9、pwa v6–v12）
│   ├── claude-artifact-version/index.html   用 Claude 内置 AI 的旧版
│   ├── icons-local-backup/ 搬家时的图标副本（与 GitHub 版外观相同）
│   └── tutorial/           教程视频 2 个 + 配音稿（约 26 MB）
├── 开始 Claude Code.command / 打开 Claude Code.app / .claude-started   旧启动文件（已 ignore）
└── .DS_Store               macOS 系统文件（已 ignore）
```

### 结构检查结果
| 项目 | 结果 |
|---|---|
| app 源代码 | ✅ 完整。`index.html` 与 GitHub 原版逐字节相同；图标用 GitHub 版 |
| 重复文件 | `extras/icons-local-backup/` 与根目录图标外观相同（只是压缩不同）——可删 |
| 过时 / 临时文件 | `dev/start-prompt.txt`（一次性提示词）、两个启动文件、`.claude-started`、`.DS_Store` |
| 放错位置 | 没有明显放错的。`dev/start-prompt.txt` 若要保留，较适合放 `extras/` |
| **缺少的文档** | 要求核对的 `PROJECT_OVERVIEW.md`、`ARCHITECTURE.md`、`DEVELOPMENT_PLAN.md`、`CHANGELOG.md`、`TEST_REPORT.md`、`API_SETUP.md` **在本文件夹和整台 Mac 上都不存在**。目前对应的内容分散在：概述→README.md / CLAUDE.md「What it is」；架构→CLAUDE.md「Architecture」；计划→docs/roadmap.md；变更记录→只有 git commit 历史；测试→dev/tests/README.md（没有测试报告）；API→CLAUDE.md「AI providers」一段 |

**没有删除任何文件。**

---

## 2. 文档准确性（对照源代码）

| 文档 | 准确度 | 发现的问题 |
|---|---|---|
| README.md | 大致准确 | 「在 Claude Code 里开始」一段说第一次要接 GitHub——已经做完，过时 |
| CLAUDE.md | 架构描述**准确**：所列 50 多个函数 / 常量（`render`、`frame`、`timeline`、`bake`、`makePlan`、`fallbackPlan`、`STY`、`MST`、`ARS`、`UI_DICT` 等）全部在代码里找得到；localStorage 键、IndexedDB `phj`/`w`、4K 降级逻辑都对得上 | ① 「First-time setup」一节已完成，过时 ② 「Recorded voice per segment」不准确：app **没有在 app 内录音**（代码没有 `getUserMedia`），实际是每段「选一个声音文件」（`#fVoice`，接受音频 / 视频文件）③ AI 供应商没写到预设的 DeepSeek（「其他」选项的示例）④ 没提到 Google Fonts 外部依赖 |
| docs/roadmap.md | 大致诚实（已把「真手机实测」列为待办） | 「已完成」里的「录旁白」同上，其实是上传录音档；「人脸 / 车牌打码（需 AI）」和「一键接 Gemini」只用**模拟的** Gemini 回复测试过，从没用真钥匙在本次审查中验证；没有日期以外的版本记录 |
| dev/tests/README.md | 脚本说明准确 | 安装步骤写 `pip install playwright`，但这台 Mac 没有系统 Python；`run_all.sh` 用 `python3`，**在这台 Mac 上会直接失败**（要用 `~/.venvs/phj/bin/python`） |
| dev/i18n/translations.json | ✅ 与代码中的 `UI_DICT` 完全一致（586 条，无多无少） | — |

---

## 3. 应用健康检查

### 依赖
- **无构建步骤、无 npm / 无第三方 JS 库**。纯 HTML/CSS/JS + 浏览器内置 API（Canvas 2D、Web Audio、MediaRecorder、IndexedDB、Service Worker、Web Share、SpeechSynthesis）。
- 外部网络依赖：Google Fonts（Noto Sans SC，断网时退回系统字体）；AI 供应商 API（可选）。
- 测试依赖：Python 3.12 + Playwright 1.66 + Chromium headless（装在 `~/.venvs/phj`，不在项目里）。

### 环境配置 / 密钥
- 没有 `.env`，也不需要。AI 钥匙由用户在手机上填，存在该手机浏览器的 localStorage `phj-ai`。
- 已扫描源代码：**没有任何硬编码的 API 钥匙**（Google / OpenAI / Anthropic 格式都检查过）。

### 构建
- 不需要构建。GitHub Pages 直接发布 repo 根目录。

### 运行
- 线上网站能正常打开（首页、语言选择、新建、品牌、示例、AI 设置入口都在）。
- `sw.js`、`manifest.webmanifest`、图标都返回 200；在 Playwright 的 Chromium 里 service worker 成功激活。
  （Claude 内置浏览器面板里 service worker 注册失败——这是该面板的限制，在正式 Chromium 里正常，不算 app 的问题。）

### 测试结果（2026-12-15，这台 Mac，Chromium headless）
> 注意：这些脚本**没有 assert**，只打印结果；「通过」是我逐项读输出后判断的。

| 脚本 | 结果 | 重点 |
|---|---|---|
| ui_translation.py | ✅ | 英文界面只剩允许的「拍好就剪 / 中文 / 中+EN / 中+BM」；无页面错误 |
| ai_connect.py（模拟 Gemini） | ✅ | 好钥匙→接上并选到模型；坏钥匙→正确提示；不回应→20 秒后提示 |
| clip_analysis.py | ✅ | 视频片段起点 `ss=4`（预期约 4） |
| e2e.py zh travel 916 zh+en | ✅ | 去掉 2 张（重复 + 模糊），用 5 个素材 5 段；18 秒出片；720×1280（本机慢，自动降级，预期内） |
| e2e.py en event 169 en+ms | ✅ | 14 秒出片，1280×720，全英文提示 |
| e2e_biz.py ms product 11 ms | ✅ | 要求 4K，本机自动降到 1080×1080（预期内）；马来文提示 |
| e2e_ai.py（模拟 Gemini） | ✅ | AI 选的重复照片被去掉；提示词含跳过说明、故事结构、风格 |
| e2e_reedit.py | ✅ | 直接出片 → 改字幕 → 重新生成 → 可撤销 → 从首页重开仍有视频 |
| styles.py | ✅ | 9 种风格节奏和转场各不相同；4 种风格出片 |
| wide_layout.py | ✅ | 电脑宽度无横向滚动 |

出片格式：Chromium 产出的是 **MP4**（测试把文件命名为 `.webm`，但内容是 MP4）。

### API 接入
| 供应商 | 代码 | 本次验证 |
|---|---|---|
| Gemini（默认） | `generativelanguage.googleapis.com`，`x-goog-api-key`，自动列模型、20 秒超时 | 只有**模拟回复**测试通过；真钥匙未测 |
| OpenAI | `api.openai.com/v1` chat/completions，预设模型 `gpt-5.6-luna` | 未测 |
| Claude | `api.anthropic.com/v1/messages`，带浏览器直连 header，预设 `claude-haiku-5-5` | 未测 |
| 豆包 | `ark.cn-beijing.volces.com/api/v3` | 未测；代码自己的说明写「如果连不上，要先加后台转接」→ 浏览器直连很可能被 CORS 挡，而项目原则是不做后端 |
| 其他（OpenAI 兼容，如 DeepSeek） | 用户自填 base URL | 未测 |

---

## 4. 功能现状

### A. 可用（有代码 + 本次测试确认）
- 4 步新建流程（素材 → 类别 → 文字 → 风格），中 / 英 / 马三语界面
- 不接 AI 的完整出片：重复照片和模糊照片过滤、视频挑精彩 3 秒、开场 / 发展 / 高潮 / 结尾结构、三语自动字幕
- 分镜先看（换顺序、改字幕），再生成
- 9 种剪辑风格（节奏、转场、调色、音乐各不同）
- 9:16、16:9、1:1 三种尺寸；双语字幕
- 4K 做不动时自动降到 1080p / 720p
- 改字幕后重新生成、撤销、从首页重开作品
- 生意模式（马来文、1:1）完整走通
- AI 连接的出错处理（坏钥匙、超时）——以模拟回复验证
- 电脑宽度版面正常；PWA 文件齐全，service worker 能激活

### B. 部分可用 / 未在真实环境验证
- **真 AI 路径**（Gemini 真钥匙、看图写字幕、贴文）：逻辑以模拟回复测过，真 API 未验证
- **人脸 / 车牌打码**：依赖 AI 找位置，有手动调整界面，未测
- **旁白**：只能为每段选一个录好的声音文件，app 里没有录音按钮；AI 朗读只在 app 里播放，不会进下载的视频（已在界面说明）
- **自己的歌 + 自动卡点**：有代码（`analyzeSong`），没有测试覆盖
- **内置音乐的听感、音量平衡、原声时音乐变小**：有代码，测试只看出片成功，没检查声音
- **结尾品牌卡、LOGO 水印、分享按钮**：有代码，没有测试覆盖
- **真手机表现**（Android Chrome 安装、4K 是否做得动、出片速度、下载 / 分享）：roadmap 已列为待办，本次无法验证

### C. 未实现
- 在 app 内直接录音（录旁白）
- 声音克隆
- 真正的 AI 补清晰度（现在只是锐化）
- Google Play 上架（TWA 包装）
- 英文 / 马来文 app 名称
- Cloudflare 托管
- 作品云端备份（作品只存在该手机的浏览器里）

### D. 需要外部 API 设定
- Gemini / OpenAI / Claude / 豆包 / 其他：都要用户自己的钥匙（OpenAI、Claude 要先充值）
- 豆包：很可能还需要后端转接（与「不做后端」原则冲突）
- 依赖 AI 的功能：看图写字幕和贴文、人脸 / 车牌打码、更聪明的分镜

---

## 5. 已知问题与技术风险
1. **测试不会自己判断失败**：脚本没有 assert，出错时多数情况下 exit code 仍是 0，必须人工读输出。
2. **`run_all.sh` 在这台 Mac 上跑不起来**（用 `python3`，本机没有系统 Python）。
3. **单一大文件**：所有代码在一个 1220 行、206 KB 的 `index.html`，大多数行非常长（压缩式写法），改动容易互相影响、diff 难读。
4. **没有真钥匙 / 真手机的自动测试**：AI 供应商的回复格式一变，现有测试不会发现。
5. **预设模型名会过时**：`gpt-5.6-luna`、`claude-haiku-5-5`、Gemini 模型清单写在代码里（Gemini 有自动挑选，其他两个没有）。
6. **作品只存在浏览器**：清除浏览器资料或换手机就会丢（界面有提醒）。
7. **旧版本备份只在这台 Mac**：`extras/`（旧版 HTML、教程视频）被 git 忽略，没有其他备份。
8. **Service worker 缓存名固定 `phj-v1`**：因为是 network-first，平常没问题；但如果以后改成缓存优先，就要记得换版本名。
9. **Google Fonts**：断网或在中国大陆可能载不到，会退回系统字体（不影响功能）。
10. 文档有几处与代码不符（见第 2 节），且要求的 6 份文档还不存在。

---

## 6. 建议的开发优先顺序
1. **真手机实测**（Ken 的 Android）：安装、出片速度、4K、下载 / 分享、真 Gemini 钥匙——这是目前最大的未知数。
2. **让测试会自己报失败**：给 10 个脚本加检查条件，`run_all.sh` 改用正确的 Python，以后「测试通过」才有意义。
3. **修正文档**：更新 CLAUDE.md / README / roadmap 中过时和不准确的地方；决定要不要建立 CHANGELOG、TEST_REPORT 等文档。
4. **备份 `extras/`**（例如放到 Google Drive 或另一个私人 repo）。
5. 之后再按 roadmap 做新功能（例如 app 内录音、Google Play 上架）。
