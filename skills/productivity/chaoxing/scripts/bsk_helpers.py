#!/usr/bin/env python3
"""学习通自动化的 bsk CLI 封装。

所有函数都通过调用 `bsk` 命令完成，不需要常驻进程，也不依赖第三方 Python 包。

前置：`bsk` 在 PATH 上。检查：
    python scripts/bsk_helpers.py --check

用法：
    from bsk_helpers import BskSession

    with BskSession(browser="ff1c8a04") as s:
        s.open("https://i.chaoxing.com/base")
        print(s.evaluate("document.title"))
        s.close()
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


# ── 定位 bsk ──────────────────────────────────────────────────

def find_bsk() -> str:
    """找到 bsk 可执行文件，找不到抛异常并给出安装指引。"""
    found = shutil.which("bsk")
    if found:
        return found

    for cand in (
        Path.home() / ".local" / "bin" / "bsk",
        Path.home() / ".local" / "bin" / "bsk.exe",
    ):
        if cand.is_file():
            return str(cand)

    raise RuntimeError(
        "找不到 bsk。先安装 BrowserSkill CLI：\n"
        "  macOS/Linux: curl -fsSL https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.sh | sh\n"
        "  Windows:     irm https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.ps1 | iex\n"
        "安装后把 $HOME/.local/bin 加进 PATH，再装浏览器插件。\n"
        "完整步骤见 https://raw.githubusercontent.com/Tencent/BrowserSkill/main/AGENT_INSTALL.md"
    )


# ── 底层调用 ──────────────────────────────────────────────────

def run_bsk(args: list[str], timeout: int = 180) -> str:
    """执行一条 bsk 命令，返回 stdout。非零退出码时抛异常。"""
    cmd = [find_bsk()] + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        detail = (proc.stdout or "") + (proc.stderr or "")
        raise RuntimeError(f"bsk {' '.join(args[:2])} 失败：{detail.strip()[:800]}")
    return proc.stdout


def run_bsk_json(args: list[str], timeout: int = 180) -> dict[str, Any]:
    """执行 bsk 命令并解析 JSON 输出。"""
    out = run_bsk(args, timeout=timeout)
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"bsk 返回的不是 JSON：{out[:500]}") from exc


# ── 会话对象 ──────────────────────────────────────────────────

class BskSession:
    """一次浏览器会话。封装 open / sync / evaluate / step / close。"""

    def __init__(self, browser: str | None = None, scope: str | None = None) -> None:
        self.browser = browser
        self.scope = scope
        self.session_id: str | None = None
        self.tab_id: int | None = None
        self.context_id: str | None = None
        self.observation_id: str | None = None

    # -- 生命周期 --------------------------------------------------

    def __enter__(self) -> "BskSession":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def open(self, url: str, wait_for: str | None = None, timeout: int = 180) -> str:
        """开会话并导航到 url，返回 VOM 文本。"""
        args = ["open", url]
        if self.browser:
            args += ["--browser", self.browser]
        if self.scope:
            args += ["--scope", self.scope]
        if wait_for:
            args += ["--wait-for", wait_for]
        out = run_bsk(args, timeout=timeout)

        # 第一行形如：[state session=vesb tab=2054622654 ctx=c1 ...]
        first = out.splitlines()[0] if out else ""
        for token in first.replace("[", " ").replace("]", " ").split():
            if token.startswith("session="):
                self.session_id = token.split("=", 1)[1]
            elif token.startswith("tab="):
                self.tab_id = int(token.split("=", 1)[1])
        if not self.session_id:
            raise RuntimeError(f"没能从 bsk open 的输出里解析出 session：{first[:300]}")
        return out

    def attach(self, session_id: str) -> None:
        """接管一个已经存在的会话（不要重复 open）。"""
        self.session_id = session_id
        self.sync()

    def attach_tab(self, tab_id: int) -> None:
        """按 tab id 反查所属会话并接管。"""
        sid = resolve_session_by_tab(tab_id)
        if not sid:
            raise RuntimeError(
                f"没有会话持有 tab {tab_id}。先 bsk open 建会话，或用 --attach <session_id>。"
            )
        self.attach(sid)
        self.tab_id = tab_id

    def sync(self) -> dict[str, Any]:
        """同步页面并刷新 context_id / observation_id / tab_id。"""
        self._require_session()
        data = run_bsk_json(["sync", "--session", self.session_id, "--json"])
        self.context_id = data.get("context_id")
        self.observation_id = data.get("observation_id")
        if data.get("tab_id"):
            self.tab_id = int(data["tab_id"])
        return data

    def close(self) -> None:
        """关闭会话，归还借用的标签页。重复调用安全。"""
        if not self.session_id:
            return
        try:
            run_bsk(["close", "--session", self.session_id], timeout=60)
        except RuntimeError:
            pass
        self.session_id = None

    # -- 读 --------------------------------------------------------

    def vom(self) -> str:
        """取当前页面 VOM 文本（含 @eN 引用）。"""
        return self.sync().get("observation", {}).get("text", "")

    def html(self, out_path: str | None = None, max_bytes: int = 400_000) -> str:
        """取当前页面 HTML。给 out_path 时写盘并返回路径。"""
        self._require_tab()
        args = ["get-html", "--tab-id", str(self.tab_id)]
        if out_path:
            args += ["--out", out_path]
            run_bsk(args)
            return out_path
        args += ["--max-bytes", str(max_bytes)]
        return run_bsk(args)

    # -- 写 --------------------------------------------------------

    def evaluate(self, expression: str, timeout: str = "240s") -> Any:
        """在页面里执行 JS 表达式，返回其值。

        用 --unverified：学习通页面持续重渲染，严格 observation 比对会误报
        「The strict observation changed」。脚本自己断言前置条件。
        """
        self._require_tab()
        data = run_bsk_json(
            [
                "evaluate", expression,
                "--session", self.session_id,
                "--tab-id", str(self.tab_id),
                "--unverified",
                "--json",
                "--timeout", timeout,
            ],
            timeout=300,
        )
        if "value" not in data:
            raise RuntimeError(f"evaluate 没返回值：{json.dumps(data, ensure_ascii=False)[:600]}")
        return data["value"]

    def evaluate_json(self, expression: str, timeout: str = "240s") -> Any:
        """执行返回 JSON 字符串的脚本，并解析成 Python 对象。"""
        raw = self.evaluate(expression, timeout=timeout)
        if isinstance(raw, (dict, list)):
            return raw
        return json.loads(raw)

    def step(self, action: str, params: dict[str, Any], timeout: int = 180) -> dict[str, Any]:
        """执行单步交互（click / fill / select / press / navigate）。

        step 必须带最新的 context_id 与 observation_id，这里自动 sync 一次。
        """
        self._require_tab()
        self.sync()
        return run_bsk_json(
            [
                "step",
                "--action", action,
                "--params", json.dumps(params, ensure_ascii=False),
                "--session", self.session_id,
                "--tab-id", str(self.tab_id),
                "--context", self.context_id or "",
                "--observation", self.observation_id or "",
                "--json",
            ],
            timeout=timeout,
        )

    def navigate(self, url: str) -> dict[str, Any]:
        """导航到 url。"""
        return self.step("navigate", {"url": url})

    def click(self, ref: str) -> dict[str, Any]:
        """点击快照引用，如 @e12。"""
        return self.step("click", {"ref": ref})

    def request_help(self, prompt: str, title: str = "需要你操作一下",
                     target: str | None = None, timeout: str = "5m") -> str:
        """请用户完成页面内步骤（滑块、短信验证等）。"""
        self._require_tab()
        args = [
            "request-help",
            "--session", self.session_id,
            "--tab-id", str(self.tab_id),
            "--title", title,
            "--prompt", prompt,
            "--timeout", timeout,
        ]
        if target:
            args += ["--target", target]
        return run_bsk(args, timeout=360)

    # -- 内部 ------------------------------------------------------

    def _require_session(self) -> None:
        if not self.session_id:
            raise RuntimeError("会话还没启动，先调用 open() 或 attach()")

    def _require_tab(self) -> None:
        self._require_session()
        if not self.tab_id:
            self.sync()


# ── 常用工具函数 ──────────────────────────────────────────────

def wait_ajax(session: BskSession, max_ms: int = 8000) -> int:
    """等 jQuery AJAX 排空，返回剩余的 active 数（0 = 干净）。"""
    expr = (
        "(async function(){var t=Date.now();"
        f"while(window.jQuery&&jQuery.active>0&&Date.now()-t<{max_ms})"
        "await new Promise(function(r){setTimeout(r,80)});"
        "await new Promise(function(r){setTimeout(r,300)});"
        "return window.jQuery?jQuery.active:0;})()"
    )
    value = session.evaluate(expr, timeout="60s")
    return int(value or 0)


def list_browsers() -> list[dict[str, Any]]:
    """列出已连接的浏览器实例。

    `bsk browsers` 的表格用两个以上空格分列，列间内容本身也可能带空格
    （浏览器名 + 版本），所以按 2+ 空格切分，不按单空格。
    """
    out = run_bsk(["browsers"])
    rows: list[dict[str, Any]] = []
    lines = [ln for ln in out.splitlines() if ln.strip()]
    for line in lines[1:]:  # 跳过表头
        cols = [c.strip() for c in re.split(r"\s{2,}", line.strip()) if c.strip()]
        if len(cols) < 4:
            continue
        rows.append({
            "instance": cols[0],
            "browser": cols[1],
            "extension": cols[2],
            "label": cols[3],
            "sessions": cols[4] if len(cols) > 4 else "0",
        })
    return rows


def doctor() -> str:
    """跑 bsk doctor，返回原始报告。"""
    return run_bsk(["doctor"], timeout=120)


def list_sessions() -> list[str]:
    """列出当前活跃会话 id。"""
    out = run_bsk(["session", "list"])
    ids: list[str] = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if parts and not parts[0].startswith("SESSION"):
            ids.append(parts[0])
    return ids


def resolve_session_by_tab(tab_id: int) -> str | None:
    """反查哪个会话正持有给定 tab。找不到返回 None。"""
    for sid in list_sessions():
        try:
            data = run_bsk_json(["sync", "--session", sid, "--json"], timeout=60)
        except RuntimeError:
            continue
        if int(data.get("tab_id") or 0) == tab_id:
            return sid
    return None


# ── 自检入口 ──────────────────────────────────────────────────

def _self_check() -> int:
    print(f"bsk: {find_bsk()}")
    try:
        ver = run_bsk(["--version"]).strip()
        print(f"version: {ver}")
    except RuntimeError as exc:
        print(f"version: 读取失败 — {exc}")
        return 1

    try:
        browsers = list_browsers()
    except RuntimeError as exc:
        print(f"browsers: 查询失败 — {exc}")
        return 1

    if not browsers:
        print("browsers: 没有已连接的浏览器")
        print("  让用户在插件弹窗点连接，然后重跑本检查")
        return 1

    for b in browsers:
        print(f"browsers: {b['instance']} | {b['browser']} | ext {b['extension']} | {b['label']} | sessions {b['sessions']}")
    print("OK")
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(_self_check())
    print(__doc__)
