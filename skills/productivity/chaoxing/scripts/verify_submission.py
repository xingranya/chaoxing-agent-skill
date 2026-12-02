#!/usr/bin/env python3
"""核验作业 / 考试提交结果。

逐个导航到任务 URL，按最终 URL 与正文关键词分类：

    submitted_prompt  已提交，待批阅（/work/prompt 或「提交成功 / 等待教师批阅」）
    submitted_view    已批阅，可看详情（/work/view 或「作业详情 / 我的答案」）
    needs_submit      可作答（/work/dowork 或「作业作答」）
    closed            已过期或已截止
    unknown           其他

用法：
    python verify_submission.py <tasks.json> [output.json]
    python verify_submission.py --attach <session_id> <tasks.json>

tasks.json：
    [{"name": "任务名", "url": "https://mooc1.chaoxing.com/mooc-ans/..."}]

跨域限制：不能从 i.chaoxing.com 用 fetch() 打 mooc1.chaoxing.com（CORS 会拦成
`TypeError: Failed to fetch`），所以每项都先 navigate 再读主文档。

前置：bsk 在 PATH 上，浏览器已登录学习通。先跑一次：
    python bsk_helpers.py --check
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bsk_helpers import BskSession  # noqa: E402


CLASSIFY_JS = """
(function() {{
    try {{
        var finalUrl = location.href;
        var text = (document.body && document.body.innerText || '').replace(/\\s+/g, ' ').trim();

        var status = 'unknown';
        if (finalUrl.indexOf('/work/prompt') > -1 || /提交成功|等待教师批阅/.test(text)) {{
            status = 'submitted_prompt';
        }} else if (finalUrl.indexOf('/work/view') > -1 || /作业详情|我的答案|正确答案/.test(text)) {{
            status = 'submitted_view';
        }} else if (finalUrl.indexOf('/work/dowork') > -1 || /暂时保存|作业作答/.test(text)) {{
            status = 'needs_submit';
        }} else if (/已过期|已截止|已结束/.test(text)) {{
            status = 'closed';
        }}

        var scoreMatch = text.match(/(\\d+(?:\\.\\d+)?)\\s*分/);
        return JSON.stringify({{
            name: {name},
            status: status,
            finalUrl: finalUrl,
            score: scoreMatch ? parseFloat(scoreMatch[1]) : null,
            textPreview: text.substring(0, 300)
        }});
    }} catch (e) {{
        return JSON.stringify({{name: {name}, status: 'error', error: String(e)}});
    }}
}})();
"""


def classify(session: BskSession, task: dict) -> dict:
    """判断单个任务的提交状态。"""
    session.navigate(task["url"])
    js = CLASSIFY_JS.format(
        name=json.dumps(task.get("name", ""), ensure_ascii=False),
    )
    raw = session.evaluate(js, timeout="90s")
    return json.loads(raw) if isinstance(raw, str) else raw


def main() -> None:
    args = list(sys.argv[1:])
    session_id = None
    if args and args[0] == "--attach":
        if len(args) < 2:
            print("--attach 后面要跟 session id")
            sys.exit(1)
        session_id = args[1]
        args = args[2:]

    if not args:
        print(__doc__)
        sys.exit(1)

    tasks_path = Path(args[0])
    output_path = Path(args[1]) if len(args) > 1 else Path("verify_results.json")
    tasks = json.loads(tasks_path.read_text(encoding="utf-8"))

    session = BskSession()
    try:
        if session_id:
            session.attach(session_id)
        else:
            session.open("https://i.chaoxing.com/base", wait_for="我学的课")

        results = []
        for task in tasks:
            try:
                rec = classify(session, task)
            except Exception as exc:  # noqa: BLE001
                rec = {"name": task.get("name"), "status": "error", "error": str(exc)}
            results.append(rec)
            score = f" {rec['score']}分" if rec.get("score") is not None else ""
            print(f"  [{rec['status']}]{score} {rec.get('name')}")

        output_path.write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\n结果已写入 {output_path}")

        needs = [r for r in results if r.get("status") == "needs_submit"]
        if needs:
            print(f"\n还需提交 {len(needs)} 项：")
            for r in needs:
                print(f"  {r.get('name')}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
