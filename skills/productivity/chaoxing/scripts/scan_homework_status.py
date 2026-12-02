#!/usr/bin/env python3
"""批量扫描各课程作业状态。

逐课程导航到作业列表页再从主文档抓取。

注意：不能从 i.chaoxing.com 用 fetch() 打 mooc1.chaoxing.com——跨子域，会被 CORS 拦成
`TypeError: Failed to fetch`。所以每门课都先 navigate 到它的 homeworkListUrl，就在同源页面里了。

用法：
    python scan_homework_status.py <course_inventory.json> [output.json]
    python scan_homework_status.py --attach <session_id> <inventory.json>

course_inventory.json 每条至少要有 name / courseId / clazzId / homeworkListUrl。
homeworkListUrl 从课程页 iframe 的 src 里取（见 SKILL.md「课程页是 SPA」）。

前置：bsk 在 PATH 上，浏览器已登录学习通。先跑一次：
    python bsk_helpers.py --check
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bsk_helpers import BskSession, wait_ajax  # noqa: E402


SCAN_JS = """
(function() {{
    try {{
        var text = (document.body && document.body.innerText || '').replace(/\\s+/g, ' ').trim();

        var items = [];
        document.querySelectorAll('li').forEach(function(li) {{
            var dataUrl = li.getAttribute('data');
            if (!dataUrl) return;
            var itemText = li.innerText.trim();
            var lines = itemText.split('\\n').filter(function(l) {{ return l.trim(); }});
            var status = 'unknown';
            if (itemText.indexOf('未交') > -1) status = 'pending';
            else if (itemText.indexOf('待批阅') > -1) status = 'submitted';
            else if (itemText.indexOf('已完成') > -1) status = 'done';
            else if (itemText.indexOf('已过期') > -1) status = 'expired';
            items.push({{
                name: lines[0] || '',
                status: status,
                url: dataUrl,
                text: itemText.substring(0, 200)
            }});
        }});

        return JSON.stringify({{
            course: {name},
            courseId: {course_id},
            itemCount: items.length,
            hasNoHomework: text.indexOf('暂无作业') > -1,
            items: items,
            textPreview: text.substring(0, 500)
        }});
    }} catch (e) {{
        return JSON.stringify({{course: {name}, error: String(e)}});
    }}
}})()
"""


def scan_course(session: BskSession, course: dict) -> dict:
    """扫描单门课程的作业列表。"""
    list_url = course.get("homeworkListUrl")
    if not list_url:
        return {"course": course.get("name"), "error": "no_list_url"}

    session.navigate(list_url)
    js = SCAN_JS.format(
        name=json.dumps(course.get("name", ""), ensure_ascii=False),
        course_id=json.dumps(str(course.get("courseId", ""))),
    )
    raw = session.evaluate(js, timeout="90s")
    return json.loads(raw) if isinstance(raw, str) else raw


def main() -> None:
    args = [a for a in sys.argv[1:]]
    session_id = None
    if args and args[0] == "--attach":
        if len(args) < 2:
            print("--attach 后面要跟 session id")
            sys.exit(1)
        session_id = args[1]
        args = args[2:]

    if not args:
        print(__doc__)
        print("Usage: python scan_homework_status.py <inventory.json> [output.json]")
        sys.exit(1)

    inventory_path = Path(args[0])
    output_path = Path(args[1]) if len(args) > 1 else Path("homework_scan_results.json")
    courses = json.loads(inventory_path.read_text(encoding="utf-8"))

    session = BskSession()
    try:
        if session_id:
            session.attach(session_id)
        else:
            # 学习通个人空间，保证当前页在 mooc1 域下，fetch 才能带上 cookie
            session.open("https://i.chaoxing.com/base", wait_for="我学的课")

        results = []
        for course in courses:
            try:
                rec = scan_course(session, course)
                print(f"  {rec.get('course')}: {rec.get('itemCount', 0)} items, "
                      f"noHomework={rec.get('hasNoHomework')}")
            except Exception as exc:  # noqa: BLE001
                rec = {"course": course.get("name"), "error": str(exc)}
                print(f"  ERROR {course.get('name')}: {exc}")
            results.append(rec)

        output_path.write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        all_items = [it for r in results for it in r.get("items", [])]
        counts = Counter(it["status"] for it in all_items)
        print(f"\n课程数 {len(results)}，作业条目 {len(all_items)}")
        print(f"状态分布 {dict(counts)}")

        pending = [it for it in all_items if it["status"] == "pending"]
        print(f"\n待完成 {len(pending)}：")
        for it in pending:
            print(f"  [未交] {it['name']}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
