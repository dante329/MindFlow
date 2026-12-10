#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""读回五份 docx 全文（含表格），扫描过期口径残留与必须出现的新口径。"""
import sys
sys.path.insert(0, '/Users/dante/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/lib/python3.12/site-packages')
from docx import Document

FILES = [
    "G01-MindFlow考研复习系统设计文档.docx",
    "G01-MindFlow考研复习系统测试用例说明.docx",
    "G01-MindFlow考研复习系统测试总报告.docx",
    "G01-MindFlow考研复习系统实验设计报告.docx",
    "G01-MindFlow考研复习系统开发文档.docx",
]

# (pattern, description) — 命中即残留
BANNED = [
    ("v4", "schema v4"),
    ("8 张表", "8 张表"),
    ("8张表", "8张表"),
    ("DELETE 日志", "DELETE 日志"),
    ("journal_mode=DELETE", "journal_mode=DELETE"),
    ("synchronous=FULL", "synchronous=FULL"),
    ("普通字段事务", "普通字段事务"),
    ("普通字段txConnection", "普通字段txConnection"),
    ("static synchronized的", "static synchronized 单例描述"),
    ("static synchronized 简单懒加载", "static synchronized 懒加载描述"),
    ("改为 static synchronized", "改为 static synchronized"),
    ("采用static synchronized", "采用 static synchronized"),
    ("371 行", "DbUtil 371 行"),
    ("371行", "DbUtil 371行"),
    ("521→371", "521→371"),
    ("DbUtil 371", "DbUtil 371"),
    ("222 行", "BaseDao 222 行"),
    ("222行", "BaseDao 222行"),
    ("242→222", "242→222"),
    ("BaseDao 222", "BaseDao 222"),
    ("已移除全局锁", "已移除全局锁"),
    ("无对象的复杂度", "无对象的复杂度"),
    ("40 次重复写入", "40 次重复写入"),
    ("40次重复写入", "40次重复写入"),
    ("死表清理", "死表清理"),
    ("147 个", "147 个用例"),
    ("147个", "147个用例"),
    ("147 条", "147 条用例"),
    ("147条", "147条用例"),
    ("147 tests", "147 tests"),
    ("147用例", "147用例"),
    ("合计 147", "合计147"),
    ("145 个", "145 个用例"),
    ("145个", "145个用例"),
    ("145 tests", "145 tests"),
    ("默认执行 145", "默认执行145"),
    ("默认执行145", "默认执行145"),
    ("6332", "6332 行"),
    ("6386", "6386 行"),
    ("DROP TABLE IF EXISTS review_reminders", "DROP review_reminders"),
    ("review_reminders 表已删除", "review_reminders 已删除"),
    ("review_reminders表被删除", "review_reminders 被删除"),
    ("uk_review_pending索引已不存在", "uk_review_pending 不存在"),
    ("无需全局锁", "无需全局锁"),
    ("不需要额外的全局锁", "不需要全局锁"),
    ("单线程所以不需要锁", "单线程不需要锁"),
    ("ReentrantLock/ThreadLocal 均已删除", "锁已删除"),
    ("DbIntegrationTest 41", "DbIntegrationTest 41"),
    ("shutdown 幂等无残留", "shutdown 幂等无残留"),
    ("Main 473→304", "Main 304"),
    ("PasswordDialog（79行）", "PasswordDialog 79"),
]

REQUIRED = ["ReentrantLock", "ThreadLocal", "WAL", "review_reminders", "uk_review_pending"]


def full_text(path):
    doc = Document(path)
    parts = []
    for p in doc.paragraphs:
        parts.append(p.text)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                parts.append(cell.text)
    # 页眉页脚也扫
    for s in doc.sections:
        for part in (s.header, s.footer, s.first_page_header, s.first_page_footer,
                     s.even_page_header, s.even_page_footer):
            for p in part.paragraphs:
                parts.append(p.text)
    return "\n".join(parts)


def main():
    total_hits = 0
    for f in FILES:
        txt = full_text(f)
        hits = []
        for pat, desc in BANNED:
            start = 0
            while True:
                i = txt.find(pat, start)
                if i < 0:
                    break
                ctx = txt[max(0, i - 40):i + len(pat) + 40].replace("\n", "⏎")
                hits.append((pat, ctx))
                start = i + len(pat)
        missing = [r for r in REQUIRED if r not in txt]
        print(f"== {f}")
        if hits:
            total_hits += len(hits)
            for pat, ctx in hits:
                print(f"  [残留] {pat!r}: …{ctx}…")
        else:
            print("  [干净] 无禁用表述")
        if missing:
            print(f"  [注意] 未出现应有关键词: {missing}")
    print(f"\n总残留命中: {total_hits}")
    return 1 if total_hits else 0


if __name__ == "__main__":
    sys.exit(main())