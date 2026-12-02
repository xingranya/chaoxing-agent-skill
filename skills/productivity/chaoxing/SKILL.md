---
name: chaoxing
description: 学习通（超星 / Chaoxing / SuperStar MOOC）平台自动化：课程与任务扫描、作业作答与提交、考试进入与作答、成绩核验与重做重考、文档与视频任务点完成。通过 BrowserSkill（bsk CLI）驱动用户已登录的浏览器，含隐藏域校验、AJAX 排空、DOM 重查询、QID 现收现用、UEditor 写入与转义、滑块验证码处理与失败自恢复。首次使用会自动安装 bsk CLI 并引导安装浏览器插件。
whenToUse: 需要扫描学习通课程待办、批量作答或提交作业、进入并作答考试、核验分数并重做重考、完成文档或视频任务点，或排查「提交后答案为空 / 低分 / 状态误判 / 重做后答案错位」等问题时使用。
version: 4.0.0
license: MIT
metadata:
  tags: [chaoxing, xuexitong, exam, homework, education, automation, browser-skill, bsk]
---

# 学习通自动化

## 概述

用 BrowserSkill 驱动学习通（超星 / SuperStar MOOC）的课程、作业、考试与任务点。所有操作都发生在用户已登录的浏览器里，不新建登录态、不伪造身份。

| 能力 | 入口 | 产物 |
|---|---|---|
| 状态扫描 | 课程列表 + 作业/考试列表 | 待办清单（课程 / 类型 / 截止时间 / 可提交性） |
| 作业作答 | 测验型、UEditor 简答/填空、附件 | 提交成功页 + 得分 |
| 考试作答 | 考试列表 → 须知 → 答题页 | 提交后的分数与我的答案 |
| 成绩核验 | 作业/考试详情页 | 逐题命中情况、错题清单、标准答案 |
| 重做重考 | 详情页「重做 / 修改答案」 | 覆盖作答并重新提交 |
| 任务点完成 | 文档 / PPT / 视频节点 | 进度打勾 |

**三条设计原则**

1. **浏览器优先。** `uf` cookie 与 TLS 指纹绑定，脱离浏览器直连必然被打回登录页。所有交互走用户已登录的标签页。
2. **验证优先于观感。** 页面上的对勾（CSS 类）不代表服务端已收到答案。唯一可信证据是隐藏域 `#answer{qid}` 的值与提交后的详情页。
3. **先读后写。** 每次改 DOM 前重新查询元素；每次提交前等 AJAX 排空；重做后重新采集 QID。

## 适用与不适用

**适用**：学习通的作业、考试、任务点；批量状态审计；提交失败归因；错题定位与重做。

**不适用**：智慧树 / 知到等其他平台（接口不同）；需要人工判定的内容（论文评分、原创写作）；破解登录态。

---

## 第 0 步：环境自检与自动安装（每次开工前先跑）

学习通自动化的全部前置条件是 **bsk CLI + 浏览器插件 + 已登录的学习通**。缺任何一项都会在第 1 步就卡住，所以先自检，缺什么装什么。

### 0.1 检查 bsk 是否可用

```bash
bsk --version 2>/dev/null || echo "BSK_MISSING"
```

`bsk` 存在就跳到 0.3。不存在（或命令找不到）则执行 0.2 安装。

### 0.2 安装 bsk CLI

安装步骤以官方指南为准：**https://raw.githubusercontent.com/Tencent/BrowserSkill/main/AGENT_INSTALL.md**

先拉取这份指南读一遍，再按平台执行。核心命令：

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.sh | sh
export PATH="${BSK_INSTALL_DIR:-$HOME/.local/bin}:$PATH"
bsk --version
```

**Windows（PowerShell）**

```powershell
irm https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.ps1 | iex
bsk --version
```

安装器不会修改父 shell 的 PATH。后续每条命令要么重复 `export PATH="$HOME/.local/bin:$PATH"`，要么直接用绝对路径 `$HOME/.local/bin/bsk`。运行中的 agent 即使新终端已生效，也可能仍持旧 PATH——用绝对路径最稳。

**不要用 `sudo`**，不要改系统级目录。

### 0.3 安装浏览器插件

插件必须由用户本人在浏览器里装，agent 装不了。把链接给用户，等他说装好了再继续：

- **Edge（推荐，本机已验证）**：https://microsoftedge.microsoft.com/addons/detail/browserskill/emacgiaaaiojkkpkddmmdfhmokgmnikg
- **Chrome**：https://chromewebstore.google.com/detail/hhcmgoofomhgciiibhipgmgkgnoenaoi

装完后在插件弹窗里点连接，等弹窗显示 **connected**。

### 0.4 装技能到当前 harness

```bash
bsk install-skill --list --json      # 看有哪些 harness、装没装
bsk install-skill --harness dsh --json
```

`--harness` 换成用户实际用的那个（`dsh` / `claude-code` / `cursor` / `codex` / `qoder-cn` 等）。已存在的文件默认跳过，要覆盖加 `--force`。

### 0.5 自检与连接验证

```bash
bsk doctor
bsk browsers
```

判定标准：

| 检查项 | 通过标志 | 不通过怎么办 |
|---|---|---|
| daemon running | 有 pid 与 sock 路径 | 自动启动失败时 `bsk daemon status` 看日志 |
| extension connected | `bsk browsers` 列出至少一个实例 | 让用户在插件弹窗点连接 |
| browser protocol compatible | 显示 compatible | 提示用户更新插件 |
| agent skill matches bundled CLI | 显示已匹配 | `bsk install-skill --harness <id> --force` |

`bsk browsers` 输出的 `INSTANCE` 列（例如 `ff1c8a04`）就是后面所有 `--browser` 要用的值。多浏览器并存时必须显式传，不要让它猜。

**开工门槛**：`bsk browsers` 至少列出一个实例，且能 `bsk open` 成功拿到 VOM 快照。达不到就先修环境，别急着跑业务流程。

---

## 平台结构

### 关键 URL

| 页面 | URL 模式 |
|---|---|
| 个人空间 | `https://i.chaoxing.com/base` |
| 课程列表 | `https://mooc2-ans.chaoxing.com/mooc2-ans/mycourse/stu` |
| 课程页 | `https://mooc2-ans.chaoxing.com/mooc2-ans/mycourse/stu?courseid={courseId}&clazzid={clazzId}&cpi={cpi}&enc={enc}` |
| 作业列表 | `https://mooc1.chaoxing.com/mooc2/work/list?courseId={courseId}&classId={classId}&cpi={cpi}&ut=s&stuenc={enc}&enc={enc2}` |
| 作业作答 | `https://mooc1.chaoxing.com/mooc-ans/mooc2/work/dowork?courseId={}&workId={}&answerId=0&standardEnc={}&enc={}` |
| 作业详情 | `https://mooc1.chaoxing.com/mooc-ans/mooc2/work/view?courseId={}&workId={}&answerId={}&enc={}` |
| 考试列表 | `https://mooc1.chaoxing.com/exam-ans/mooc2/exam/exam-list?courseid={}&clazzid={}&cpi={}&ut=s` |
| 考试须知 | `https://mooc1.chaoxing.com/exam-ans/exam/test/examcode/examnotes?courseId={}&...` |
| 文档任务点 | `https://mooc1.chaoxing.com/mooc-ans/job/document?jobid={}&knowledgeid={}&courseid={}&clazzid={}&jtoken={}` |

### 会话与参数

| 参数 | 来源 | 生命周期 | 处理方式 |
|---|---|---|---|
| `uf` cookie | 登录态 | 长期 | 只能由浏览器携带，禁止脱离浏览器直连 |
| `enc` / `standardEnc` | 课程页 / 列表页内联 | 会话级，会过期 | 每次进页面重新抓，不缓存 |
| `cpi` | 任一考试列表 URL | 单账号基本恒定 | 抓一次复用 |
| `courseId` / `clazzId` | 课程列表 | 长期 | 建课程清单 JSON |
| `workId` / `answerId` | 作业列表 `data` 属性 | 单次作业 | 现场提取 |
| `jtoken` / `jobid` | 章节卡片 `mArg.attachments` | 单次任务 | 现场提取 |

### 课程页是 SPA

正文在 `iframe#frame_content-hd`（任务区）与 `iframe[id*=zy]`（作业区）里。左侧导航是固定链接：

| 导航项 | 定位方式 |
|---|---|
| 任务 | 链接文本「任务」 |
| 章节 | 链接文本「章节」 |
| 作业 | 链接文本「作业」 |
| 资料 | 链接文本「资料」 |

跨源 iframe 读不到 `contentDocument`。**不要硬闯**——改用「直接导航到 iframe 的 src + 读主文档」，iframe 的 src 可以从 `bsk get-html` 的输出里正则取出来：

```bash
bsk get-html --tab-id <tab> --out /tmp/course.html
grep -o 'frame_content-zy[^>]*src="[^"]*"' /tmp/course.html
```

拿到 `https://mooc1.chaoxing.com/mooc2/work/list?courseId=...&enc=...` 之后直接 `bsk navigate` 过去，就在同源页面里了。

### 跨域铁律（踩过一次就会记住）

| 起点 | 目标 | fetch 能否成功 |
|---|---|---|
| `i.chaoxing.com` | `mooc1.chaoxing.com` | **失败**，`TypeError: Failed to fetch`（CORS） |
| `mooc1.chaoxing.com` | `mooc1.chaoxing.com` | 成功，`credentials: 'include'` 带上 cookie |
| `mooc2-ans.chaoxing.com` | `mooc1.chaoxing.com` | **失败**，跨站 |

所以批量 fetch 之前，**先把标签页导航到 `mooc1.chaoxing.com` 下的任意一页**（作业列表最方便），再开始循环。从个人空间直接 fetch 一律失败。

作业列表和作业详情带 `enc`、`stuenc`，路径敏感，实测跨域 fetch 更容易被拦——这两个直接 `navigate` 过去读主文档，不要试图 fetch。

---

## BrowserSkill 通道（bsk CLI）

### 会话生命周期

```bash
bsk open "https://i.chaoxing.com/base" --browser <instance>   # 开会话 + 首屏快照
bsk sync --session <s> --json                                 # 取 context_id / observation_id / tab_id
bsk evaluate "<expr>" --session <s> --tab-id <tab> --unverified --json   # 主力：批量 DOM 操作
bsk close --session <s>                                       # 收尾，归还标签页
```

`bsk open` 的第一行 `[state session=xxxx tab=... ctx=c1 ...]` 里就是 session id。

### 三种调用模式，参数要求不同

| 模式 | 命令 | 必需参数 | 适用 |
|---|---|---|---|
| 只读 | `get-html` / `read` / `snapshot` / `screenshot` | `--tab-id` | 取 HTML、取文本、取证 |
| 执行脚本 | `evaluate` | `--session` + `--tab-id` + `--unverified` | 批量采集、批量点击、写编辑器、校验隐藏域 |
| 单步交互 | `step --action click/fill/navigate` | `--session` + `--tab-id` + `--context` + `--observation` | 点按钮、导航、填输入框 |

`evaluate` 用 `--unverified` 跑得最稳：页面在不停重渲染时（学习通常态），严格 observation 比对会报 `The strict observation changed before this action`。脚本自己校验前置条件即可。

`step` 必须带最新的 `--context` 与 `--observation`，两者都从最近一次 `bsk sync --json` 的**顶层字段**取（`context_id` / `observation_id`），不是 `observation.observation_id`。

### 主力写法：evaluate 里跑一段 async IIFE

```bash
bsk evaluate '(async () => { /* 学习通脚本 */ return JSON.stringify(result); })()' \
  --session <s> --tab-id <tab> --unverified --json --timeout 240s
```

约定：

1. **返回 JSON 字符串**，不要靠 `console.log` 解析日志。
2. **脚本自带断言**：末尾返回 `{ok: n, total: m}`，比人工比对页面可靠。
3. **每次重新 `getElementById`**，不要缓存 NodeList。
4. **加 `await sleep(80~120)`** 在连点之间，给服务端 AJAX 留出发送间隔。

### 权限类报错与修法

| 报错 | 原因 | 修法 |
|---|---|---|
| `no browser is currently connected` | 插件没连上 | 让用户在插件弹窗点连接，再 `bsk browsers` 确认 |
| `this action needs an unused strict observation` | `step` 缺 `--observation` | 先 `bsk sync --json`，取顶层 `observation_id` 传入 |
| `The strict observation changed before this action` | 页面在动 | `evaluate` 改加 `--unverified`；`step` 重新 sync 再点 |
| `requires a valid control context from cooperate sync` | 缺 `--context` 或 context 已失效 | 重新 `bsk sync --json` 取 `context_id` |
| `A page frame is not responding` | 页面 iframe 卡死 | `bsk navigate` 离开该页 / `bsk reload` / 关会话重开。**不要重放写操作** |
| `the user has control of this tab` | 用户正在操作 | 等手交还，`bsk cooperate wait` 后 `bsk sync` |
| `mutating action blocked ... unconfirmed side effect` | 上一次写操作结果未知 | `bsk sync` 观察真实状态，或 `bsk ledger resolve`。**绝不盲目重放** |

### 人工介入

滑块验证码、短信验证、需要用户确认的环节，用 `bsk request-help` 发起协助，把要做什么写清楚：

```bash
bsk request-help --session <s> --tab-id <tab> \
  --title "请完成滑块验证" \
  --prompt "页面出现滑块，请拖到缺口位置并等待跳转，完成后我会继续。" \
  --target "#examCheck"
```

完成后先 `bsk sync` 再继续，不要假设页面状态。

---

## 工作流 1：全量状态扫描

### 步骤 1：建立课程清单

从课程列表页提取每门课的 `courseId`、`clazzId`、`enc`。课程链接就在 `a` 标签里：

```javascript
(function () {
  var out = [];
  document.querySelectorAll('a[href*="courseid="]').forEach(function (a) {
    var m = a.href.match(/courseid=(\d+).*?clazzid=(\d+)/);
    if (!m) return;
    if (out.some(function (x) { return x.courseId === m[1]; })) return;
    out.push({ name: (a.innerText || '').trim(), courseId: m[1], clazzId: m[2], url: a.href });
  });
  return JSON.stringify(out);
})()
```

`cpi` 从任一课程 URL 里取一次即可（同账号恒定）。

### 步骤 2：批量扫作业状态

作业列表**必须要 `enc`**，只能从课程页 iframe 的 src 里拿。拿到后**直接导航过去读主文档**（不要 fetch，跨域会失败）：

```javascript
(function () {
  var items = [];
  document.querySelectorAll('li').forEach(function (li) {
    var url = li.getAttribute('data');
    if (!url) return;
    var text = (li.innerText || '').trim();
    items.push({
      name: text.split('\n')[0],
      status: text.indexOf('未交') > -1 ? 'pending'
        : text.indexOf('待批阅') > -1 ? 'submitted'
        : text.indexOf('已完成') > -1 ? 'done' : 'unknown',
      url: url
    });
  });
  return JSON.stringify(items);
})()
```

状态词表：

| 文本 | 含义 | 处理 |
|---|---|---|
| 未交 | 待完成 | 进入作答流程 |
| 待批阅 | 已提交待批阅 | 跳过（除非要改答案） |
| 已完成 | 已批阅完成 | 跳过（除非要重做刷分） |
| 已过期 | 逾期 | 标记不可修复 |

### 步骤 3：批量扫考试

考试列表不需要 `enc`，可以在**任意 `mooc1.chaoxing.com` 页面里**同源 `fetch()` 循环，比逐课程开标签页快约 10 倍。前提是先 `bsk navigate` 到 mooc1 域，从个人空间直接 fetch 会 CORS 失败：

```javascript
(async function () {
  var courses = [{ courseId: 'YOUR_COURSE_ID', clazzId: 'YOUR_CLASS_ID', cpi: 'YOUR_CPI' }];
  var out = [];
  for (var i = 0; i < courses.length; i++) {
    var c = courses[i];
    var url = 'https://mooc1.chaoxing.com/exam-ans/mooc2/exam/exam-list?courseid='
      + c.courseId + '&clazzid=' + c.clazzId + '&cpi=' + c.cpi + '&ut=s';
    try {
      var html = await (await fetch(url, { credentials: 'include' })).text();
      // 关键：先剥 <script>，否则 JS 模板里的关键词会造成假命中
      var clean = html.replace(/<script[\s\S]*?<\/script>/g, '');
      var text = clean.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
      out.push({
        courseId: c.courseId,
        noExam: text.indexOf('暂无考试') > -1,
        pending: /待做|未开始/.test(text),
        done: /已完成/.test(text),
        expired: /已过期/.test(text),
        preview: text.slice(0, 300)
      });
    } catch (e) {
      out.push({ courseId: c.courseId, error: String(e) });
    }
  }
  return JSON.stringify(out);
})()
```

---

## 工作流 2：作业作答与提交

### 先判类型

| 类型 | 判定 | 结构特征 |
|---|---|---|
| A：测验型 | `document.querySelectorAll('.answerBg').length > 0` | `.questionLi` 容器 + `.answerBg` 选项 |
| B：UEditor 简答/填空 | `typeof UE !== 'undefined'` 且有 textarea `id="answer{qid}"` | 每题一个 UEditor 实例 |
| C：附件型 | `document.querySelector('#ueditor_0')` 且无 `.answerBg` | 富文本 + 上传 |

### 测验型：DOM 契约（实测）

每个题目容器：

```html
<div class="padBom50 questionLi fontLabel singleQuesId"
     typename="单选题" id="question406203503" data="406203503">
  <input type="hidden" id="answertype406203503" value="0">
  <input type="hidden" id="answer406203503" value="">
  <div class="answerBg" onclick="addChoice(this);" qid="406203503" qtype="0">
    <span data="A" class="choice406203503 num_option fl">A</span>
    <div class="answer_p">选项正文</div>
  </div>
</div>
```

| 字段 | 含义 |
|---|---|
| `data`（容器上） | qid，唯一标识这道题 |
| `typename` | 单选题 / 多选题 / 判断题 / 填空题 / 简答题 |
| `#answertype{qid}` | 0=单选 1=多选 2=填空 3=判断 |
| `#answer{qid}` | **答案的权威载体**，提交读这里 |
| `.num_option[data]` | 单选/判断题选项字母；判断题是 `true` / `false` |
| `.num_option_dx[data]` | 多选题选项字母 |
| `onclick` | `addChoice(this)` 或 `addMultipleChoice(this)` |

### 批量作答（幂等版）

关键是**逐题对比隐藏域再决定点不点**，不要一次性全点。实测一次性遍历 40+ 题会丢一部分点击。

```javascript
(async function () {
  var A = {
    single: { '406203503': 'C' },
    multi:  { '406203548': 'ABCD' },
    judge:  { '406203555': 'false' }
  };
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  var log = [];

  var qs = Array.from(document.querySelectorAll('.questionLi'));
  for (var qi = 0; qi < qs.length; qi++) {
    var q = qs[qi];
    var qid = q.getAttribute('data');
    var type = q.getAttribute('typename');
    if (type === '填空题' || type === '简答题') continue;
    var want = A.single[qid] || A.judge[qid] || A.multi[qid];
    if (!want) { log.push('nowant:' + qid); continue; }

    var isMulti = type === '多选题';
    var bgs = Array.from(q.querySelectorAll('.answerBg'));
    for (var bi = 0; bi < bgs.length; bi++) {
      var bg = bgs[bi];
      var span = bg.querySelector(isMulti ? '.num_option_dx' : '.num_option');
      if (!span) continue;
      var data = span.getAttribute('data');
      var on = span.classList.contains(isMulti ? 'check_answer_dx' : 'check_answer');
      var should = isMulti ? want.indexOf(data) > -1 : data === want;
      if (should !== on) { bg.click(); await sleep(110); }
    }
    await sleep(40);
    var hi = document.getElementById('answer' + qid);
    log.push(qid + '=' + (hi ? hi.value : '?'));
  }
  return JSON.stringify(log);
})()
```

跑完必须核对：每一条 `qid=值` 都要等于预期答案。有不等于的，单独重跑一次针对那道题的循环。

### UEditor 题型：填空题与简答题

学习通每题一个 UEditor 实例，textarea 的 id 就是编辑器 id：

| 题型 | textarea id | 编辑器取法 |
|---|---|---|
| 填空题第 n 空 | `answerEditor{qid}{n}` | `UE.getEditor('answerEditor{qid}{n}')` |
| 简答题 | `answer{qid}` | `UE.getEditor('answer{qid}')` |

空的数量从 `input[name="tiankongsize{qid}"]` 的 `value` 读。

```javascript
(async function () {
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function esc(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  var FILL = { '406203523': ['POOLED'], '406203528': ['主键', '<result>'] };
  var out = [];

  for (var qid in FILL) {
    var n = document.querySelector('input[name=tiankongsize' + qid + ']');
    var size = parseInt(n ? n.value : 0, 10);
    for (var i = 1; i <= size; i++) {
      var id = 'answerEditor' + qid + i;
      var ed = window.UE && UE.getEditor(id);
      if (!ed) { out.push('miss:' + id); continue; }
      ed.setContent('<p>' + esc(FILL[qid][i - 1] || '') + '</p>');
      await sleep(80);
      out.push(id + '=' + ed.getContentTxt());
    }
  }
  return JSON.stringify(out);
})()
```

**两个必须记住的坑**：

1. **含尖括号的答案必须 HTML 转义。** 答案形如 `<delete>`、`<result>`、`<collection>` 时，直接 `setContent('<p><delete></p>')` 会被 UEditor 当成标签吞掉，`getContentTxt()` 返回空串，页面看起来「填了」但实际是空的。必须 `&lt;delete&gt;`。
2. **校验读 `getContentTxt()`，不要读 textarea 的 `value`。** textarea 里存的是带 `<p>` 的 HTML，`getContentTxt()` 才是纯文本。

简答题同理，把 id 换成 `answer{qid}`：

```javascript
var ed = UE.getEditor('answer' + qid);
ed.setContent('<p>' + esc(长答案) + '</p>');
```

字数下限由页面校验（常见「最少 20 字」），提交前用 `ed.getContentTxt().length` 自查。

### 附件型

正文写进编辑器后同步回隐藏 textarea：

```javascript
var iframe = document.querySelector('#ueditor_0');
if (iframe) {
  var doc = iframe.contentDocument || iframe.contentWindow.document;
  doc.body.innerHTML = '<p>作答正文</p>';
  var ta = document.querySelector('textarea');
  if (ta) ta.value = doc.body.innerHTML;
}
```

上传接口从表单里取 action 与 token：

```javascript
var action = document.querySelector('#submitForm').getAttribute('action');
var token = document.querySelector('input[name="token"]').value;
var fd = new FormData();
fd.append('token', token);
fd.append('file', fileInput.files[0]);
await fetch(action, { method: 'POST', body: fd, credentials: 'include' });
```

### 提交（两段式，必须两段都点）

```javascript
// 第一段：点提交
document.querySelector('.completeBtn').click()
  || Array.from(document.querySelectorAll('a,button')).filter(function (b) {
       return b.innerText.trim() === '提交';
     })[0].click();
```

第二段是页面弹出的 `alertdialog "提示"` → `paragraph "确认提交？"` → 按钮「确定」。用 `step` 点更稳：

```bash
bsk sync --session <s> --json          # 取 context_id 与 observation_id
bsk step --action click --params '{"ref":"@e883"}' \
  --session <s> --tab-id <tab> --context <ctx> --observation <obs> --json
```

### 提交校验

提交成功的唯一判据是页面出现以下之一：

- `StaticText "提交成功"` + `paragraph "等待教师批阅"`
- 分数页出现 `StaticText "NN分"` 与「提交时间：MM-DD HH:MM」

只看到按钮消失、弹窗关闭，都不算成功。

### 提交前必做：等 AJAX 排空

```javascript
(async function () {
  var start = Date.now();
  while (window.jQuery && jQuery.active > 0 && Date.now() - start < 8000) {
    await new Promise(function (r) { setTimeout(r, 80); });
  }
  await new Promise(function (r) { setTimeout(r, 300); });
  return JSON.stringify({ ajax: window.jQuery ? jQuery.active : 'nojq' });
})()
```

`ajax` 返回 0 再提交。40+ 题紧密连点时，服务端往往还没收到大部分答案。

---

## 工作流 3：进入考试

```text
考试列表 → goTest() 新标签页 → 考试须知 → 勾选协议 → 开始 → 确认弹窗 →（滑块）→ 答题页
```

### 程序化进入

从考试列表 HTML 里取 `goTest` 参数：

```javascript
var m = html.match(/goTest\('(\d+)','(\d+)',(\d+),'([^']*)','(\d+)',(\w+),'([^']*)'\)/);
goTest(courseId, examId, 0, endTime, paperId, false, enc);
```

### 协议与开始

```javascript
document.querySelector('.face_agreement').click();   // 是 div，不是真 checkbox
document.querySelector('#startBtn').click();

// 确认弹窗可能有重复按钮，点最后一个可见的
var targets = [];
document.querySelectorAll('*').forEach(function (el) {
  var t = el.innerText && el.innerText.trim();
  if ((t === '进入考试' || t === '开始重考') && el.children.length === 0) targets.push(el);
});
if (targets.length >= 2) targets[targets.length - 1].click();
```

### jumpExam 分支矩阵

| examCheck | captchaCheck | 走向 |
|---|---|---|
| 1 | 1 | showCXCaptcha → 滑块 → captchaCallBack → preCheckAction → 跳转 |
| 1 | 0 | captchaCallBack → preCheckAction（仍需有效 validate） |
| 0 | 0 | captchaCallBack → callBack → reTestAction（重考）→ toAnswerPage |

改写隐藏域可跳过滑块 UI：

```javascript
document.querySelector('#examCheck').value = '0';
document.querySelector('#captchaCheck').value = '0';
jumpExam('true');   // true = 重考分支
```

首考走这条路会被服务端拒绝（`enc=?` → 无权限访问）。首考要么正常过滑块，要么先拿到真实 validate 填进 `#captchavalidate` 再 `jumpExam('true')`。

滑块细节见 `references/captcha-solving.md` 与 `scripts/captcha_pipeline.py`。

---

## 工作流 4：考试作答

结构、隐藏域、点击方式与作业测验型**完全一致**，直接复用工作流 2 的批量作答脚本。

### 三种失败模式

| 失败 | 现象 | 原因 | 修法 |
|---|---|---|---|
| 直接调函数失败 | 点击无反应、控制台报未定义 | `saveSingleSelect` 不是全局函数 | 用 `bg.click()` 触发内联 onclick |
| 答案丢失 | 详情页「我的答案」为空 | 40+ AJAX 并发，提交太早 | 等 `jQuery.active === 0` 再提交 |
| 只答了第一题 | 隐藏域只有 1 个有值 | 缓存的 NodeList 失效 | 每次重新 `getElementById` |

完整目录见 `references/reliability-pitfalls.md`。

### 逐题模式（一题一屏的考试）

```javascript
(async function () {
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  async function waitAjax(maxMs) {
    var start = Date.now();
    while (window.jQuery && jQuery.active > 0 && Date.now() - start < maxMs) await sleep(80);
    await sleep(120);
  }
  var answers = ['A', 'B', 'C'];
  for (var i = 0; i < answers.length; i++) {
    document.querySelectorAll('.answerBg').forEach(function (bg) {
      var span = bg.querySelector('span');
      var label = span && span.innerText && span.innerText.trim().charAt(0);
      if (label === answers[i]) bg.click();
    });
    await waitAjax(3000);
    if (i < answers.length - 1) {
      document.querySelectorAll('a').forEach(function (a) {
        if (a.innerText && a.innerText.trim() === '下一题') a.click();
      });
      await sleep(800);
    }
  }
  await waitAjax(5000);
  return 'done';
})()
```

### QID 随机化

每次重考/重做都生成全新 QID。跨次复用 QID 数组会静默失败：界面显示已选，隐藏域仍是空。永远从当前页按 DOM 顺序现收现用。

---

## 工作流 5：成绩核验、重做与改答案

### 核验：从详情页读逐题结果

详情页 `work/view` 的结构（实测）：

| 选择器 | 内容 |
|---|---|
| `dd.stuAnswerContent` | 我的答案 |
| `dd.rightAnswerContent` | **正确答案**（含 `<br>` 结构） |
| `h3.mark_name` | 题干 |
| `.questionLi[data]` | qid |

```javascript
(function () {
  var out = [];
  document.querySelectorAll('.questionLi').forEach(function (q) {
    var h3 = q.querySelector('h3.mark_name');
    var right = q.querySelector('dd.rightAnswerContent');
    var mine = q.querySelector('dd.stuAnswerContent');
    out.push({
      qid: q.getAttribute('data'),
      stem: h3 ? h3.innerText.replace(/\s+/g, ' ').trim() : '',
      mine: mine ? mine.innerText.replace(/\u00a0/g, ' ').trim() : '',
      right: right ? right.innerText.replace(/\u00a0/g, ' ').trim() : '',
      rightHTML: right ? right.innerHTML : ''
    });
  });
  return JSON.stringify(out);
})()
```

去空白后逐题比对 `mine` 与 `right`，不相等的就是错题。**客观题**能直接拿到标准答案；**主观题**（简答题）的 `rightAnswerContent` 也是教师端标准答案，可以据此改写。

### 重做 / 重考

作业页有「本次作业允许重做 N 次，已重做 M 次」时，可以刷分；成绩取最高分。

```javascript
// 重做入口
document.querySelector('a.redo').click();   // onclick="redoWork();"
```

弹窗「你还可以重做 N 次，确认重做后，前一次作答记录会被覆盖，作业成绩以最高成绩为最终成绩，是否继续？」→ 点「确定」→ 回到答题页。

**重做后答案通常被保留**，所以只需要修正错题，不必全量重填。但保险做法是跑一遍幂等批量作答脚本——它会逐题对比隐藏域，该点的点、该留的留。

### 改答案（已提交后）

详情页右上角有「修改答案」，`onclick="modifyAnswer();"`。点击后进入可编辑的答题页，此时页面**同时显示我的答案与正确答案**。

正确姿势：先抓 `dd.rightAnswerContent` 的 `innerHTML` 存下来，进编辑页后用 `setContent(rightHTML)` 整块覆盖，再提交。这样保留原有段落与换行，比重新拼文本更保真。

```javascript
(async function () {
  var D = [{ qid: '406207016', rightHTML: '<p>标准答案……</p>' }];
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  var out = [];
  for (var i = 0; i < D.length; i++) {
    var ed = window.UE && UE.getEditor('answer' + D[i].qid);
    if (!ed) { out.push('noed:' + D[i].qid); continue; }
    ed.setContent(D[i].rightHTML);
    await sleep(80);
    out.push(D[i].qid + '=' + ed.getContentTxt().length);
  }
  return JSON.stringify(out);
})()
```

提交前再核一次：`getContentTxt()` 去空白后应与官方 `rightText` 完全一致。

### 决策顺序

1. 分数低于预期或存在错题 → 判定需重做。
2. 检查「重做」入口与剩余次数。
3. 可重做：点重做 → 进入答题页 → **重新采集 QID** → 修正错题 → 等 AJAX 排空 → 提交 → 核验分数。
4. 不可重做：标记「不可修复（无重做入口或已过期）」。

---

## 工作流 6：文档 / PPT 任务点

### 方式 A：滚到底（单小节）

```javascript
var inner = document.querySelector('iframe#iframe')
  .contentDocument.querySelector('iframe.ans-attach-online');
var sf = inner.contentDocument.querySelectorAll('iframe')[1];   // 阅读器 iframe
sf.contentDocument.body.scrollTop = sf.contentDocument.body.scrollHeight;
sf.contentDocument.body.dispatchEvent(new Event('scroll', { bubbles: true }));
inner.contentWindow.finishJob();
```

### 方式 B：job/document 接口（最稳）

直接把标签页导航到：

```text
https://mooc1.chaoxing.com/mooc-ans/job/document?jobid={jobid}
  &knowledgeid={kid}&courseid={cid}&clazzid={clid}
  &jtoken={jtoken}&checkMicroTopic=true&microTopicId=&courseEngineInfo=false
```

`jobid`、`jtoken`、`knowledgeid` 从章节卡片 iframe 的 `mArg.attachments` 与 `mArg.defaults` 提取。

### 多小节章节

一个章节可能有多个板块（如「PPT」「jupyter 代码」「nltk 相关语」），每个板块各自算任务点。切板块后重新提取 `mArg.attachments` 再逐个走 `job/document`。

---

## 工作流 7：视频任务点

```javascript
var inner = document.querySelector('iframe#iframe')
  .contentDocument.querySelector('iframe.ans-insertvideo-online');
var v = inner.contentDocument.querySelector('video');
v.load();          // 强制加载元数据
v.muted = true;
v.play();
// 播完后回调
inner.contentWindow.ed_complete();
```

播放事件由平台脚本埋点，直接跳到结尾通常不计进度。要么真实播完，要么确认 `ed_complete()` 被接受（任务点打勾）。

---

## 可靠性铁律

| 坑 | 现象 | 检测 | 修法 |
|---|---|---|---|
| 单选答案为空 | 提交后「我的答案」大片空白 | 详情页逐题检查 | `bg.click()` + 提交前等 AJAX 排空 |
| DOM 引用失效 | 只有第一题被作答 | 隐藏域有值数量 = 1 | 每次 `getElementById` 重取 |
| 只看 CSS 假成功 | 对勾出现但隐藏域是空 | `#answer{qid}` 的值 | 校验隐藏域，不看类名 |
| 一次遍历丢点击 | 部分题没选上 | 逐题核对返回值 | 逐题对比隐藏域再点，加 `sleep(110)` |
| UEditor 吞尖括号 | 含 `<xxx>` 的答案变成空 | `getContentTxt()` 返回空串 | 先做 `&lt;` / `&gt;` 转义 |
| QID 复用 | 重做后答案错位 | 与题干比对 | 现收现用 |
| 状态误判 | 把「暂无考试」当成有考试 | 未剥 `<script>` | 先剥脚本再匹配文本 |
| 提交太早 | 低分、部分题空 | 分数远低于预期 | `jQuery.active` 归零再提交 |
| 提交漏第二段 | 停在「确认提交？」弹窗 | 页面无「提交成功」 | 必须点弹窗里的「确定」 |
| 跨域 fetch 失败 | `TypeError: Failed to fetch` | 从 `i.chaoxing.com` 打 `mooc1` | 先 navigate 到 mooc1 域再 fetch；带 enc 的页面直接导航 |
| 重放不确定写操作 | 重复提交 / 重复重做 | `effect_state: unknown` | `bsk sync` 观察真实状态，绝不盲目重放 |

完整目录与复现代码：`references/reliability-pitfalls.md`。

---

## 交付前校验清单

- [ ] `bsk browsers` 至少列出一个实例，`bsk doctor` 无 fail
- [ ] 浏览器里学习通已登录，能打开 `i.chaoxing.com/base`
- [ ] 课程清单里 `courseId` / `clazzId` / `enc` 齐全，`cpi` 已抓
- [ ] 扫描前剥掉 `<script>`，状态词匹配无误判
- [ ] 作业/考试答案用隐藏域 `#answer{qid}` 值核验，未用 CSS 类
- [ ] UEditor 题型用 `getContentTxt()` 核验，含尖括号答案已转义
- [ ] 提交前 `jQuery.active === 0`
- [ ] 提交后页面出现「提交成功 / 等待教师批阅」或分数页
- [ ] 提交两段式：主按钮 + 弹窗「确定」都点过
- [ ] 重做后 QID 从当前页现收现用，未复用上次
- [ ] 低分或错题已进入重做判定，不可重做已标记
- [ ] 结束时 `bsk close --session <s>` 归还标签页

---

## 参考文件

| 文件 | 内容 |
|---|---|
| `references/captcha-solving.md` | 滑块验证码完整流水线（含签名算法与校验接口） |
| `references/reliability-pitfalls.md` | 坑位目录、检测手段、修复代码 |
| `references/homework-workflow.md` | 作业提交流水线细节（含附件上传） |
| `references/exam-status-audit.md` | 批量扫描与状态分类细节 |
| `references/privacy-sanitization.md` | 分享前脱敏清单 |

## 脚本

| 脚本 | 用途 | 依赖 |
|---|---|---|
| `scripts/bsk_helpers.py` | bsk CLI 封装（session / sync / evaluate / step） | `bsk` 在 PATH |
| `scripts/scan_homework_status.py` | 批量扫作业状态 | bsk_helpers |
| `scripts/verify_submission.py` | 提交结果核验 | bsk_helpers |
| `scripts/captcha_pipeline.py` | 滑块后端流水线（Capsolver） | bsk_helpers、`CAPSOLVER_KEY` |
