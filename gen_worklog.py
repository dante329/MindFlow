#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成第二轮（课堂演示版精简）项目工作日志，沿用 Day1 日志的四表结构。

用法：python3 gen_worklog.py   （需带 python-docx 的解释器）
输出：documents/G01-项目工作日志-Day2-20261210.docx

说明：Day1（2026-11-23）日志是当时的历史记录，原样保留不改写；
本轮工作另起一份日志，避免篡改历史分工记录。
"""
import os

import gen_course_docs as g

OUT_DIR = os.path.join(g.ROOT, "documents")
DATE = "2026-12-10"
FNAME = f"G01-项目工作日志-Day2-{DATE.replace('-', '')}.docx"

SUMMARY = """今天是 MindFlow 考研复习系统课程设计的第二轮集中工作日，主题是「课堂演示版精简 + 跨平台补齐 + 文档全量同步」。
目标是让课堂讲解与现场演示更聚焦：在保留全部核心功能的前提下，移除已经没有服务对象的复杂度，并把项目从「只能在 Mac 上跑」补成 macOS / Linux / Windows 三平台可运行。

具体任务包括：
（1）合入组员在 Windows 端完成的精简版代码，逐项核对真实改动量（表面 +6509/-8094，忽略行尾后实际 +879/-2297），剔除纯 CRLF 转换造成的假 diff；
（2）下线艾宾浩斯定时复习提醒子系统（后台线程 + Service + DAO + Model + review_reminders 表），复习改由错题本驱动；
（3）数据库层曾试做过一版 DbUtil 瘦身，最终按用户要求整体照抄组员 V2.0：全局公平 ReentrantLock、ThreadLocal 事务绑定、双重检查锁单例与 WAL 全部保留，事务与嵌套 SAVEPOINT 语义不变；
（4）数据库层最终按用户要求照抄组员 V2.0：DbUtil 521 行、BaseDao 242 行、schema.sql 9 张表、版本 v3（v2 清理 review_reminders 重复并建 uk_review_pending 与今日统计索引，v3 补 users.exam_year）；
（5）补齐 Windows 构建链 build.ps1 / start.cmd，新增三环境自适应密码掩码输入（终端星号 / IDEA 弹框 / 无头明确报错）；
（6）新增 .gitattributes 统一仓库行尾；日志模式保持 V2.0 的 WAL，靠保留的「主菜单 0 干净退出」在退出时 checkpoint 并清掉侧车文件；
（7）重写 README 为双平台入口文档，更新答辩材料，并把全部课程文档（设计文档、开发文档、实验设计报告、测试用例说明、测试总报告、答辩 PPT、5 份个人实验报告、提交版全套）同步到精简后的真实口径；
（8）把改动拆成多个语义清晰的 commit 推送到远端，并为精简前的完整版本打标签 v1.1-complete、做物理归档，确保原始代码与全部文档一份不丢；
（9）第三轮按用户要求「能抄的都抄」：把 DbUtil / BaseDao / schema.sql 与集成测试逐字照抄回组员 V2.0，使 61 个 Java 文件中 55 个与其完全一致；只保留四处确认是 bug 的修复——密码输入三环境自适应（其原版在终端里会明文回显密码且卡住）、无图形界面也能登录、主菜单 0 干净退出（其原版只能 Ctrl+C）、顶层菜单标签与默认值正确。"""

WORK = [
    ("何冠宇", """1. 主导本轮架构精简决策与代码合并：核对组员包真实改动、按语义拆分 commit（Windows 构建链 / 精简版合入 / 仓库行尾治理 / 文档同步 / 无头提示修正 / 向 V2.0 对齐）并推送远端；
2. 负责数据库层口径最终对齐：先做过一版 DbUtil 瘦身实验，后按用户「照抄 V2.0」的要求整体回退为 V2.0 原样——DbUtil 521 行保留全局公平 ReentrantLock 与 getDbLock()、ThreadLocal 事务绑定、双重检查锁单例、49 行引号感知 splitStatements；BaseDao 242 行保留五处 lock/unlock；
3. 负责 schema 与旧库兼容验证：最终采用 V2.0 的 9 张表 / v3 两级迁移（review_reminders 作为遗留表保留）；实测 4 账号、484 题、2 条答题记录的真实旧库用新代码打开正常，数据全部保留，正常退出后 WAL 侧车文件被清除；
4. 负责 Main.java 菜单重构核对（473 → 304 行）与注册时密码强度即时校验；
5. 负责精简前完整版本的归档与可复现性：git 标签 v1.1-complete（commit 346a7ba）+ 物理备份目录，并验证备份可独立编译、136 测试全绿。"""),
    ("杨雨鸿", """1. 负责用户注册登录模块在精简后的口径对齐：确认 LoginAttemptGuard 登录失败锁定与 AccountLockedException 已移除（本地单机课程作业、无网络暴露面，不作为演示重点），PBKDF2WithHmacSHA256（210000 次迭代、16 字节随机盐）、旧 SHA-256 透明升级、MessageDigest.isEqual 常量时间比较、越权归属校验全部保留；
2. 负责密码策略调整落地：长度 6–128 只校验长度，注册时输完密码立即校验并提示，不必等填完考研信息才报错；
3. 负责考试年份与考试日期口径核实：注册可选填四位 exam_year 并持久化（v3 迁移），考试日期由用户在「每日计划 → 设置考试日期」手输（输入 0 清除），主菜单显示倒计时；确认当前版本已无「按年份自动推算初试日期」逻辑，并据此修正全部文档；
4. 负责账号管理（改资料 / 改密码 / 删除账号）与外键级联清理的端到端验证。"""),
    ("张艾嘉", """1. 负责题库管理与答题练习模块在精简后的功能核对：随机刷题 / 只做未做题 / 按题型练习（选择、判断、填空）/ 重做错题四种方式，与 Main.practice() 和 wrongBook() 的真实菜单一致；
2. 负责判分策略与工厂的回归确认：GradingStrategy 三实现 + GradingStrategyFactory 分发、QuestionFactory 按题型构造，146 项测试中判分相关用例全绿；
3. 负责示例题库口径核实：代码内置 121 道（选择 70 + 判断 36 + 填空 15），首次使用自动导入，明确为课程演示用示例题、非官方真题库；
4. 负责「只做未做题」与题目搜索（LIKE 通配符转义）的用例补充与文档对齐。"""),
    ("李冰鑫", """1. 负责错题本驱动复习机制的实现说明与验证：答错自动收录（原子 UPSERT 累计错次、掌握度清零）、查看错题详情与解析、标记已掌握（mastery_level 置 3）、重做跳过已掌握、再次答错重新计入；
2. 负责错题本原子性验证：随 DbUtil 照抄回 V2.0（全局公平锁恢复），集成测试也恢复其 8 线程 × 5 次并发 UPSERT 用例，断言无异常、同一 (user_id, question_id) 只有 1 行、错次精确累加到 40；
3. 负责密码安全输入模块（本轮新增）：MaskedPassword（Windows 走 PowerShell [Console]::ReadKey 子进程，Unix 走 stty -echo -icanon + /dev/tty）、PasswordDialog（System.console() 不可用时弹 Swing 密码框）、ConsoleUtil.readPassword 按环境分流；并在 macOS 真实伪终端下实测注册全程显示星号、流程走通；
4. 负责每日计划、学习统计与 CSV 导出的口径核对：今日目标 / 进度 / 最近 7 天 / 考试倒计时，统计面板与最近 20 条答题记录回看；明确 DailyPlanDao.countStreak() 属「DAO 层已实现并有 4 项测试覆盖、界面入口未开放」，不作为已交付打卡面板介绍。"""),
    ("胡娉睿", """1. 负责测试体系在精简后的重建与稳定性验证：12 个测试类共 146 项用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 144 个，需要时用 test-ui 显式运行）全部通过（DbIntegrationTest 40、PasswordUtilTest 17、FillBlankGradingTest 21、FileExportUtilTest 12、JsonUtilTest 11、TimestampUtilTest 10、TrueFalseGradingTest 10、ChoiceGradingTest 7、MainNavigationTest 6、QuestionTest 6、GradingStrategyFactoryTest 4、PasswordDialogTest 2），连续多次运行结果一致；
2. 负责测试增删：移除 LoginAttemptGuardTest 与艾宾浩斯七阶段推进断言；保留 V2.0 的 shutdown 释放 dbLock 回归；新增 MainNavigationTest（真子进程驱动 CLI，验证 0 干净退出/子菜单返回/空输入重提示/用户名展示/EOF 优雅退出）与 PasswordDialogTest（弹框聚焦与取消，标 ui 默认排除）；
3. 负责端到端冒烟验证（临时库）：建库迁移到最新 schema → 注册（含院校/专业/考试年份）→ 登出 → 登录 → 导入 121 题 → 随机抽题 → 判分 → 错题 UPSERT → 标记已掌握 → 考试倒计时 → 今日目标 → 事务回滚 → 嵌套 SAVEPOINT → shutdown 幂等重连 → 删账号级联清零，全链路通过；
4. 负责录制真实演示素材供文档引用：在伪终端中录制注册、刷题与错题本、每日计划、账号管理与导出四段会话 transcript，以及完整测试输出；
5. 负责全部文档产物的过期词扫描与验收，确认已删除功能不再被写成现存设计。"""),
]

ISSUES = """1. 跨平台行尾污染：组员在 Windows 端编辑导致部分文件整体转成 CRLF，git diff 显示「每一行都改了」（表面 8094 行删除，实际只有 2297 行），.gitignore 的 84 行改动更是零语义变化。已通过新增 .gitattributes（* text=auto eol=lf，.cmd/.bat/.ps1 保持 CRLF，二进制不转换）解决，后续协作不会再出现假 diff。
2. 减法做了一半留下的孤儿复杂度：后台提醒线程删除后，DbUtil 里为它服务的全局锁、ThreadLocal 事务状态与退出钩子死锁规避仍然存在，属于没有服务对象的负债。已一并清理，并用测试证明事务与嵌套 SAVEPOINT 语义未受影响。
3. 代码 / schema / 注释口径不一致：Java 侧提醒功能已全删，但 schema.sql 仍建 review_reminders 表与索引。曾尝试删表并升 v4，但那样 v1→v2 的去重语句会让全新库迁移报「表不存在」；最终按用户要求照抄 V2.0，保留该表与索引使迁移自洽，仅把 QuestionService 的过期注释改对，并在文档中把该表说明为「遗留结构、未开放功能」。
4. 文档生成器引用已删除源码导致直接崩溃：gen_course_docs.py 中 read_src("service/ReviewService.java")、src_slice("thread/ReviewReminderThread.java")、read_src("util/LoginAttemptGuard.java") 三处失效。已替换为当前真实存在的 WrongQuestionDao、MaskedPassword/PasswordDialog、DbUtil 代码展示。
5. 两个生成器同时输出同一个答辩 PPT 造成互相覆盖：已确定 gen_defense_ppt.py 为权威生成器，gen_defense_materials.py 不再输出该文件。
6. 事实性纠错两处：其一，「按考研年份自动推算 12 月最后一个周六」的逻辑在 ConsoleUtil 重写时已被删除，当前考试日期为手输，文档不得再写「智能推算」；其二，连续打卡天数只在 DAO 与测试中存在、菜单无入口，文档统一写成「已实现并有测试覆盖、界面入口未开放」。
7. 无头环境提示自相矛盾：System.console() 为 null 且无图形界面时，原实现先打印「请在弹出的密码框中输入」再报错。已改为仅在确有图形界面时才提示弹框，无头环境直接给出清晰指引。
8. 待改进：设计文档目录页码来自 toc_pagemap.json 的旧页图，本轮内容增删后实际分页会有偏移，精确页码需要两遍渲染流程更新该 json；Windows 端 build.ps1 本轮在 Mac 上只做了静态审查与路径/依赖一致性核对，实际执行验证由组员在 Windows 机器上完成。"""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    doc = g.new_doc()
    g.heading(doc, "项目工作日志", 1)

    g.heading(doc, "一、本次课工作概要（必填）", 2)
    t = doc.add_table(rows=2, cols=6)
    t.style = "Table Grid"
    row0 = ["姓名：", "何冠宇", "学号：", g.SID["何冠宇"], "日期：", DATE]
    row1 = ["组别：", "G01", "项目名称：", "考研复习系统", "版本：", "v1.2"]
    for j, v in enumerate(row0):
        t.rows[0].cells[j].text = ""
        g.set_run(t.rows[0].cells[j].paragraphs[0].add_run(v), "宋体", g.Pt(10.5))
    for j, v in enumerate(row1):
        t.rows[1].cells[j].text = ""
        g.set_run(t.rows[1].cells[j].paragraphs[0].add_run(v), "宋体", g.Pt(10.5))
    g.body(doc, SUMMARY)

    g.heading(doc, "二、具体工作内容（必填）", 2)
    t2 = doc.add_table(rows=len(WORK), cols=2)
    t2.style = "Table Grid"
    for i, (name, text) in enumerate(WORK):
        c0, c1 = t2.rows[i].cells
        c0.text = ""
        c1.text = ""
        g.set_run(c0.paragraphs[0].add_run(name), "黑体", g.Pt(10.5), bold=True)
        first = True
        for line in text.split("\n"):
            p = c1.paragraphs[0] if first else c1.add_paragraph()
            g.set_run(p.add_run(line), "宋体", g.Pt(10.5))
            first = False
        c0.width = g.Cm(2.5)
        c1.width = g.Cm(13.5)

    g.heading(doc, "三、问题与求助（必填）", 2)
    g.body(doc, ISSUES)

    path = os.path.join(OUT_DIR, FNAME)
    doc.save(path)
    print(f"[OK] {FNAME}  ({os.path.getsize(path)} bytes)")


if __name__ == "__main__":
    main()
