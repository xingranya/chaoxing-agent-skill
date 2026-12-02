# 学习通 Chaoxing Agent Skill

一个给 AI 编程助手用的学习通（超星 / Chaoxing / SuperStar MOOC）自动化技能包。基于 [BrowserSkill](https://github.com/Tencent/BrowserSkill)（`bsk` CLI）驱动你**已登录的浏览器**，不新建登录态、不伪造身份。

支持 **DSH（DeepSeek Harness）**、Claude Code、Cursor、Codex、Qoder 等 harness。首次使用会自动装好 `bsk` CLI 并引导你装浏览器插件。

**两个镜像，内容一致，国内用 CNB：**

| 源 | 地址 |
|---|---|
| CNB（国内快） | https://cnb.cool/xingranya/chaoxing-agent-skill |
| GitHub | https://github.com/xingranya/chaoxing-agent-skill |

## ✨ 功能

- **全课程扫描** — 批量检测所有课程的作业与考试状态
- **作业作答** — 测验型（单选/多选/判断）、填空题、简答题、附件型，自动填、自动交、回查确认
- **考试工作流** — 进入考试、提取题目、批量答题、交卷、核验分数
- **成绩核验与重做** — 抓详情页标准答案、定位错题、走「重做 / 修改答案」刷到满分
- **任务点完成** — 文档、PPT、视频节点进度打勾
- **可靠性保障** — 隐藏域校验、AJAX 排空、DOM 重查询、QID 现收现用、UEditor 转义
- **滑块验证码** — Capsolver 后端流水线全自动，或 `bsk request-help` 交给你手动拖

## 🤖 让你的 AI 助手自己装

把下面这段整段复制给助手（国内网络用 CNB 那行，海外用 GitHub 那行）：

```text
帮我在这台电脑上装一个「学习通自动化」技能，按下面步骤做完，每一步做完都告诉我结果。

技能仓库（国内镜像，优先用这个）：
https://cnb.cool/xingranya/chaoxing-agent-skill

如果上面打不开，用 GitHub 镜像：
https://github.com/xingranya/chaoxing-agent-skill

步骤：
1. 先检查 `bsk --version` 能不能跑。跑不了就按
   https://raw.githubusercontent.com/Tencent/BrowserSkill/main/AGENT_INSTALL.md
   安装 BrowserSkill CLI（macOS/Linux 用 install.sh，Windows 用 install.ps1），
   装完 export PATH="$HOME/.local/bin:$PATH"，再确认 `bsk --version` 有输出。
   不要用 sudo。
2. 告诉我浏览器插件要装哪个（Edge 用
   https://microsoftedge.microsoft.com/addons/detail/browserskill/emacgiaaaiojkkpkddmmdfhmokgmnikg
   ），等我装完并在插件里点了连接、显示 connected 再继续。
3. 跑 `bsk install-skill --harness dsh --json`（我用的不是 dsh 就换成我的 harness，
   先用 `bsk install-skill --list --json` 查 id）。
4. 从技能仓库拉下 SKILL.md 和 references/、scripts/ 全套，
   放到我的 skills 目录下 chaoxing/。
   raw 地址格式是：
   https://cnb.cool/xingranya/chaoxing-agent-skill/-/git/raw/main/skills/productivity/chaoxing/SKILL.md
5. 跑这三条自检，把输出贴给我：
   bsk doctor
   bsk browsers
   python3 <skills目录>/chaoxing/scripts/bsk_helpers.py --check
6. 三条都过了，就打开 https://i.chaoxing.com/base，确认我登录着学习通，然后告诉我装好了。
```

助手会读 `SKILL.md` 的「第 0 步：环境自检与自动安装」，按顺序完成：

### 1. 装 bsk CLI

安装步骤以官方指南为准：**https://raw.githubusercontent.com/Tencent/BrowserSkill/main/AGENT_INSTALL.md**

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
bsk --version
```

```powershell
# Windows
irm https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.ps1 | iex
bsk --version
```

不要用 `sudo`。安装器改不了父 shell 的 PATH，后续命令要么重复 `export`，要么用绝对路径 `~/.local/bin/bsk`。

### 2. 装浏览器插件（这步必须你本人做）

- **Edge**：https://microsoftedge.microsoft.com/addons/detail/browserskill/emacgiaaaiojkkpkddmmdfhmokgmnikg
- **Chrome**：https://chromewebstore.google.com/detail/hhcmgoofomhgciiibhipgmgkgnoenaoi

装完在插件弹窗里点连接，等它显示 **connected**。

### 3. 装技能到你的 harness

```bash
bsk install-skill --list --json           # 看有哪些 harness
bsk install-skill --harness dsh --json    # 换成你实际用的
```

### 4. 自检

```bash
bsk doctor
bsk browsers                              # 必须列出至少一个实例
python skills/productivity/chaoxing/scripts/bsk_helpers.py --check
```

四条都过了就能用。

### 其他 harness（不走 bsk install-skill）

```bash
git clone https://github.com/xingranya/chaoxing-agent-skill.git ~/chaoxing-agent-skill
# 把 ~/chaoxing-agent-skill/skills/productivity/chaoxing 放进你的 skills 目录
# 或注册 skills/ 为外部技能目录
```

---

## 🎯 用法示例

| 你说 | AI 做 |
|---|---|
| 「扫一下学习通有哪些作业没交」 | 全课程扫描，列出待处理项 |
| 「帮我把这门课的作业交了」 | 判题型 → 填答案 → 提交 → 回查分数 |
| 「这个考试帮我做一下」 | 进考试 → 采题 → 答题 → 交卷 → 核验 |
| 「作业分数低了，重做一下」 | 抓标准答案 → 定位错题 → 重做 → 重交 → 核验 |
| 「把简答题改成标准答案」 | 从详情页抓 `rightAnswerContent` → 走「修改答案」覆盖 → 重交 |
| 「学习通有什么要处理的」 | 全量审计，区分可处理 / 不可修复 |

---

## 📁 仓库结构

```
chaoxing-agent-skill/
├── README.md
├── skills/productivity/chaoxing/
│   ├── SKILL.md                          ← 主技能文件（AI 直接加载）
│   ├── references/
│   │   ├── captcha-solving.md            ← 滑块验证码流水线（签名算法 + 校验接口）
│   │   ├── reliability-pitfalls.md       ← 坑位目录 + 检测手段 + 修复代码
│   │   ├── homework-workflow.md          ← 作业流程详解（含附件上传）
│   │   ├── exam-status-audit.md          ← 批量审计与状态分类
│   │   └── privacy-sanitization.md       ← 分享前脱敏清单
│   └── scripts/
│       ├── bsk_helpers.py                ← bsk CLI 封装 + 自检
│       ├── scan_homework_status.py       ← 批量扫作业状态
│       ├── verify_submission.py          ← 提交结果核验
│       └── captcha_pipeline.py           ← 滑块后端流水线
└── examples/
```

## ⚙️ 前置要求

| 项 | 必需 | 说明 |
|---|---|---|
| 浏览器已登录学习通 | 是 | 技能复用你的登录态，不碰账号密码 |
| bsk CLI + 浏览器插件 | 是 | 技能会自动装；插件需你本人点装 |
| Capsolver 账号 | 否 | 只有全自动过滑块需要；不装就手动拖 |
| Python 3.9+ | 否 | 只有跑 scripts/ 里的脚本需要 |

## 🔑 关于滑块验证码

考试入口的滑块是唯一需要人的环节。两条路：

1. **全自动** — 配 Capsolver key（约 $0.001/次），`scripts/captcha_pipeline.py` 走完取图 → 算距离 → 换 validate → 注入页面。
2. **手动** — `bsk request-help` 把控制权交给你，拖一下就行，零成本。

```bash
export CAPSOLVER_KEY="CAP-你的key"
```

## 🔒 隐私

本仓库不含任何个人身份信息。`courseId`、`clazzId`、`enc`、`workId` 等一律使用占位符。分享自己的扫描结果前先看 `references/privacy-sanitization.md`。

MIT License
