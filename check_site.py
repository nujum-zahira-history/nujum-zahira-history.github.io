#!/usr/bin/env python3
"""فحص سلامة صفحتي موقع النجوم الزاهرة قبل اعتبار أي تعديل خلص.

الاستخدام:
    python3 tools/check_site.py index.html index-en.html
    python3 tools/check_site.py            # بيجيب الصفحتين من GitHub raw

بيرجع 0 لو كله سليم، و1 لو فيه أي مشكلة. بيطبع تقرير مختصر.
"""
import re
import sys
import urllib.request
from html.parser import HTMLParser

RAW = "https://raw.githubusercontent.com/nujum-zahira-history/nujum-zahira-history.github.io/main/"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
YT_ID = re.compile(r"(?:youtube\.com/watch\?v=|youtube\.com/shorts/|youtu\.be/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")


class Balance(HTMLParser):
    """يتابع الوسوم المفتوحة والمقفولة، وبيبلّغ عن أي عدم تطابق."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        self.stack.append((tag, self.getpos()))

    def handle_startendtag(self, tag, attrs):
        return

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"وسم مقفول من غير فتح: </{tag}> عند سطر {self.getpos()[0]}")
            return
        if self.stack[-1][0] == tag:
            self.stack.pop()
            return
        # ابحث عن أقرب فتح مطابق في المكدس
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                unclosed = [t for t, _ in self.stack[i + 1:]]
                self.errors.append(
                    f"</{tag}> عند سطر {self.getpos()[0]} بيقفل قبل ما يتقفل: {', '.join(unclosed)}"
                )
                del self.stack[i:]
                return
        self.errors.append(f"وسم مقفول من غير فتح: </{tag}> عند سطر {self.getpos()[0]}")


def check_text(name, html):
    problems = []

    # 1) أنماط الأخطاء المتكررة
    for pattern, label in [
        (r"</a>a\s", "</a>a "),
        (r"</a>a>", "</a>a>"),
        (r"(?<!<)a class=\"", "وسم <a> ناقص علامة <"),
        (r"<li>\s*<li>", "<li> جوه <li>"),
        (r"</li></li>", "</li></li>"),
    ]:
        for m in re.finditer(pattern, html):
            line = html.count("\n", 0, m.start()) + 1
            problems.append(f"{label} عند سطر {line}")

    # 2) توازن <a> و </a>
    opens = len(re.findall(r"<a\b", html))
    closes = len(re.findall(r"</a>", html))
    if opens != closes:
        problems.append(f"عدد <a> ({opens}) مش مطابق لعدد </a> ({closes})")

    # 3) توازن الوسوم عامة
    p = Balance()
    p.feed(html)
    problems.extend(p.errors)
    for tag, pos in p.stack:
        problems.append(f"وسم مفتوح مش مقفول: <{tag}> عند سطر {pos[0]}")

    # 4) لينكات يوتيوب: لازم ID صالح 11 حرف
    for m in re.finditer(r'href="([^"]*youtu[^"]*)"', html):
        href = m.group(1)
        if "youtube.com/watch?v=" in href or "youtube.com/shorts/" in href or "youtu.be/" in href:
            if not YT_ID.search(href):
                line = html.count("\n", 0, m.start()) + 1
                problems.append(f"لينك يوتيوب بـID مش صالح عند سطر {line}: {href}")

    # 5) أرقام العدّاد
    eps = len(re.findall(r'<a class="ep" href="https://www\.youtube\.com/watch\?v=', html))
    shs = len(re.findall(r'<a class="srow" href="https://www\.youtube\.com/shorts/', html))

    return {"name": name, "episodes": eps, "shorts": shs, "problems": problems}


def load(path):
    if path.startswith("http"):
        with urllib.request.urlopen(path, timeout=30) as r:
            return r.read().decode("utf-8")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        with urllib.request.urlopen(RAW + path, timeout=30) as r:
            return r.read().decode("utf-8")


def main(argv):
    targets = argv[1:]
    if not targets:
        targets = ["index.html", "index-en.html"]
    failed = False
    for t in targets:
        try:
            html = load(t)
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {t}: مقدرتش أقرا الملف ({e})")
            failed = True
            continue
        res = check_text(t, html)
        status = "OK" if not res["problems"] else "FAIL"
        print(f"{status} {t}: {res['episodes']} حلقة، {res['shorts']} مقطع")
        for p in res["problems"]:
            print("   -", p)
        failed = failed or bool(res["problems"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
