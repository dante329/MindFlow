#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成答辩材料：5 份个人实验报告（学号+姓名命名）。

用法：python3 gen_defense_materials.py   （需带 python-docx 的解释器）
运行日志依赖 /tmp/mfdemo（当前版本程序在真实伪终端录制的会话）。

注意：答辩 PPT 由 gen_defense_ppt.py 统一生成，本脚本不再输出 PPT，
以免旧内容覆盖权威版本（gen_ppt() 保留为兼容入口，调用即跳过）。
"""
import os

from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

import gen_course_docs as g
from gen_course_docs import (
    SID, ROLE, MEMBERS, CLASS_NAME, TEACHER, PM,
    new_doc, body, heading, code, table, set_run, save,
    read_src, read_run, src_slice, LAB,
)

DATE_CN = "2026 年 12 月 10 日"

# ============================================================
# 个人实验报告
# ============================================================

# 何冠宇 / 胡娉睿 不在 LAB 分工表里，单独补实验过程条目
EXTRA_LAB = {
    "何冠宇": [
        ("总体架构与菜单导航",
         "Main 只负责菜单打印与转发，认证菜单和主菜单各自一个循环，业务全部下沉到 Service。子菜单统一经 "
         "selectFromMenuWithBack 追加[0]返回项，误操作可以逐级退回。主循环按异常类型分层捕获：BusinessException "
         "只提示不打断会话，DataAccessException 写日志后提示重试，EndOfInputException 优雅收尾，避免一处报错整个程序退出。"
         "主菜单显示今日已做题数与考试倒计时（考试日期由用户在「每日计划→设置考试日期」手输，输入 0 清除）。"
         "定时提醒子系统下线后项目没有后台线程，认证菜单与主菜单 [0] 干净退出：main 的 finally 中一次幂等的 "
         "DbUtil.shutdown() 关闭连接并释放 dbLock，WAL 随之 checkpoint、侧车文件删除。Main 由 473 行重构到 307 行。",
         src_slice("Main.java", "private static boolean showMainMenu", "private static void practice")),
        ("数据库底层 DbUtil",
         "DbUtil（521 行）进程内共享一个 Connection，双重检查锁单例（volatile instance + synchronized 块）；"
         "初始化时开启 foreign_keys=ON、journal_mode=WAL、synchronous=NORMAL、busy_timeout=5000。"
         "WAL 写前日志提升读写并发；本版本保留主菜单 [0] 干净退出，正常退出时 WAL checkpoint、-wal/-shm 侧车文件随之删除"
         "（实测正常退出后只剩 mindflow.db），换机仍应先正常退出再整目录拷贝。"
         "全局可重入公平锁（ReentrantLock dbLock + getDbLock()）串行化全部数据库访问，贴合 SQLite 单写者语义，"
         "BaseDao 五处操作 lock/unlock 配对；事务状态用 ThreadLocal（txConnection/txDepth）按线程绑定，同一事务多步共用一个连接。"
         "executeInTransaction 支持返回值，runInTransaction 处理纯写入，嵌套调用走 savepoint，内层失败只回滚到保存点。"
         "数据库版本用 PRAGMA user_version 管理，启动时按 MIGRATIONS 数组增量升级到 v3"
         "（v1 基线建 9 张表；v1→v2 清理 review_reminders 历史重复、建 uk_review_pending 部分唯一索引与答题时间复合索引；"
         "v2→v3 补 users.exam_year），每步独立事务、幂等、老库数据不丢。"
         "review_reminders 表与 knowledge_points 一样保留但未开放完整菜单功能（Java 侧提醒功能已下线）。"
         "shutdown() 幂等可重复调用、finally 中释放 dbLock，关闭后再访问自动重连。",
         src_slice("util/DbUtil.java", "public <R> R executeInTransaction", "public void runInTransaction")),
    ],
    "胡娉睿": [
        ("测试体系设计",
         "12 个测试类 146 个用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 144 个，需要时用 test-ui 显式运行）：判分策略、工厂、实体类、密码工具（PBKDF2 与旧格式兼容）、JSON 解析、时间戳解析、"
         "CSV 导出安全各自独立单测；DAO 集成测试用 @TempDir 建临时 SQLite 库，跑完自动清理，不碰真实数据。"
         "测试里把 PBKDF2 迭代数降到 1000 加速执行，生产默认 21 万。./build.sh test 或 .\\build.ps1 test 一键执行。",
         # 只取 setUp/tearDown 骨架展示临时库用法；类头 javadoc 仍残留旧版「艾宾浩斯」字样
         # （test/ 由其他 agent 维护，不在本脚本修改范围），故从 @TempDir 起截取，避免带入过期注释。
         src_slice("../test/dao/DbIntegrationTest.java", "@TempDir", "// ==================== schema 与迁移 ====================")),
        ("集成测试与冒烟测试",
         "集成测试覆盖：建库幂等与版本迁移到 v3、外键生效、事务回滚与 savepoint 嵌套、错题本 UPSERT 8 线程 × 5 次并发写入"
         "仍只有 1 行且错次精确累加到 40（全局公平锁串行化 + UPSERT 单语句原子性双重保障）、掌握度流转（答错收录→标记已掌握→"
         "重做跳过→再答错重新计入）、连续打卡断档即停（countStreak 在 DAO 层实现并有 4 项测试覆盖，界面入口未开放）、"
         "LIKE 通配符转义、shutdown 释放 dbLock 回归（holdCount 归零、tryLock 成功）与关闭后自动重连、老库 v2 无损升级到 v3。"
         "冒烟测试用管道输入跑注册→答题→错题本→统计→每日计划全流程，验证旧账号透明升级、输入耗尽后干净退出。",
         read_run("test_output.txt")),
    ],
}

# 每人实验结果用的运行日志（/tmp/mfdemo，当前版本真实伪终端录制）
PERSONAL_RUNS = {
    "何冠宇": [("test_output.txt", "Test run finished", 40)],
    "杨雨鸿": [("run1_register.txt", None, 60), ("run4_manage.txt", "用户名：demouser", 45)],
    "张艾嘉": [("run2_quiz.txt", None, 90), ("run4_manage.txt", "找到", 20)],
    "李冰鑫": [("run2_quiz.txt", "错题", 50), ("run3_plan.txt", None, 45),
             ("run4_manage.txt", "报告已导出", 12)],
    "胡娉睿": [("test_output.txt", "Test run finished", 40), ("run1_register.txt", None, 40)],
}

REFLECTIONS = {
    "何冠宇": [
        "这次负责整体架构和数据库底层。最大的收获是把「精简」的边界划清楚：该下线的是没有用户的定时提醒子系统和登录失败锁定，"
        "而 DbUtil（521 行）的并发保障要保留——进程内共享单连接 + 全局可重入公平锁串行化数据库访问，贴合 SQLite 单写者语义；"
        "ThreadLocal 事务状态让同一事务多步共用一个连接，SAVEPOINT 嵌套局部回滚。本轮实际动手的是菜单重构（Main 473→307）、"
        "ConsoleUtil 瘦身（345→125）与注册即时密码校验，默认 144 个测试全绿（总 146）。删功能和删保障要分开，后者不能顺手带走。",
        "跨平台工程治理也是实打实的收获：build.ps1/start.cmd 让 Windows 双击即可运行，双构建链强制 UTF-8；"
        ".gitattributes 统一行尾消除了 Mac↔Windows 协作的整文件假 diff。WAL 日志提升读写并发，配合主菜单 [0] 干净退出，"
        "正常退出时 checkpoint 把 -wal/-shm 侧车文件一并删除（实测只剩 mindflow.db），换机前先正常退出再拷目录。"
        "统筹文档让我把整个项目从头到尾捋了一遍，发现不少代码和文档对不上的地方，都改过来了。",
    ],
    "杨雨鸿": [
        "做密码这块才知道原来 SHA-256 加盐也不够，GPU 跑字典很快，换成 PBKDF2 把迭代次数拉高才是正经做法。"
        "兼容旧账号花了不少心思，最后用格式前缀区分新旧，登录时顺手升级，用户无感知。",
        "登录提示统一成“用户名或密码不正确，请重试。”这个细节是安全审计时学到的，分开提示等于告诉攻击者哪些用户名存在。"
        "登录失败锁定属于联网服务防护范畴，本地单机课程作业不在演示范围，本轮已随精简一并移除。"
        "注册时输完密码立即校验长度（6–128 只校验长度），不合格马上提示；考试年份只是可选资料，考试日期由用户手输，职责清晰。",
    ],
    "张艾嘉": [
        "判分用策略模式之后加题型只要加一个类，不用改原来的代码，这次算是真正体会到开闭原则。"
        "填空题 JSON 解析踩了坑，按逗号 split 遇到答案里有逗号就错，老老实实写了个解析器。",
        "答题保存改事务是因为发现错题本写进去了答题记录却没存的情况，两个写入要么都成功要么都回滚，数据才对得上。"
        "错题重做用 findByIds 批量取题消除 N+1，列表快了，代码反而更短。",
    ],
    "李冰鑫": [
        "错题本原来先查再写，并发场景重复答错同一题就撞 UNIQUE 约束。换成 SQLite 的 UPSERT 一条语句搞定，"
        "数据库自己保证原子性，8 线程 × 5 次并发写入测试断言仍只有 1 行、错次精确累加到 40，配合全局公平锁双保险。",
        "复习这轮想明白了：与其维护一套定时提醒的排期机器，不如把错题本本身做扎实——答错自动收录、掌握度 0–3 分级、"
        "标记已掌握后重做跳过、再答错重新计入，闭环短、状态少、每一步都有测试盯着。旧提醒子系统连同后台线程一起下线后，"
        "模块反而更好讲、更好测。连续打卡 countStreak 在 DAO 层实现并有 4 项测试覆盖，界面入口暂未开放，口径写清楚比面板堆满更重要。",
    ],
    "胡娉睿": [
        "这次测试扩充到 146 个（默认执行 144），最大的体会是集成测试比单元测试更能抓 bug，"
        "EOF 空转和重复插入都是集成测试和冒烟测试发现的，单测根本覆盖不到。本轮精简敢动手，正是因为这 146 个用例在后面兜底。",
        "用 @TempDir 建临时数据库做测试，跑完自动清理，不碰真实数据。并发原子性测试用 8 线程 × 5 次同发令写入同一道错题，"
        "断言只有 1 行、错次精确等于 40——公平锁串行化 + UPSERT 原子性两层保障都要测到；"
        "shutdown 释放 dbLock 回归（holdCount 归零、tryLock 成功）与关闭后自动重连把退出路径的关键行为固化成防线。"
        "测试报告里的运行输出全部用当前版本重新录了一遍，保证文档和程序行为一致。",
    ],
}


def gen_personal(name):
    doc = new_doc()
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("《面向对象框架技术及应用》"), '黑体', Pt(22), bold=True)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("实验报告"), '黑体', Pt(22), bold=True)
    for _ in range(3):
        doc.add_paragraph()
    for label, val in [("学    号", SID[name]), ("姓    名", name),
                       ("班    级", CLASS_NAME), ("组    别", "G01"),
                       ("实验名称", "MindFlow 考研备考复习系统设计与实现"),
                       ("指导老师", TEACHER)]:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run(p.add_run(f"{label}：  {val}  "), '宋体', Pt(14))
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run(DATE_CN), '宋体', Pt(14))
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("湖北师范大学制"), '宋体', Pt(14), bold=True)
    doc.add_page_break()

    heading(doc, "一、实验目的", 1)
    body(doc, "通过完整项目的开发，掌握 Java 面向对象程序设计方法，理解分层架构与常用设计模式的实际用法，"
              "熟悉 JDBC 数据库编程与异常处理，并经历测试与文档交付的完整流程。")

    heading(doc, "二、实验内容", 1)
    entries = [(t.split(' ', 1)[1] if t[:1].isdigit() else t, l, s)
               for t, o, l, s in LAB if o == name] + EXTRA_LAB.get(name, [])
    body(doc, f"本人担任{ROLE[name]}，在 G01 小组中负责以下模块：")
    for i, (t, _, _) in enumerate(entries, 1):
        body(doc, f"{i}. {t}", indent=False)

    heading(doc, "三、实验过程", 1)
    for i, (t, logic, snip) in enumerate(entries, 1):
        heading(doc, f"3.{i} {t}", 2)
        heading(doc, f"3.{i}.1 业务逻辑和代码逻辑", 3)
        # LAB 共享素材由 gen_course_docs.py（另一 agent 并行维护）提供，
        # 引用时把过期口径对齐到 DOC_FACTS 第 16 节；其更新后替换自然为空操作。
        logic = (logic
                 .replace("40次重复写入集成测试验证仍只有1行、错次精确累加",
                          "8线程×5次并发UPSERT集成测试验证仍只有1行、错次精确累加到40")
                 .replace("40 次重复写入集成测试验证仍只有 1 行、错次精确累加",
                          "8 线程 × 5 次并发 UPSERT 集成测试验证仍只有 1 行、错次精确累加到 40"))
        body(doc, logic)
        heading(doc, f"3.{i}.2 主要代码及说明", 3)
        code(doc, snip)

    heading(doc, "四、实验结果", 1)
    body(doc, "以下为所负责模块在终端中的实际运行输出（当前版本程序在真实伪终端录制，节选）：", indent=False)
    for fname, marker, limit in PERSONAL_RUNS[name]:
        txt = read_run(fname)
        if marker:
            lines = txt.split('\n')
            start = next((j for j, l in enumerate(lines) if marker in l), 0)
            txt = '\n'.join(lines[max(0, start - 2):start + limit])
        else:
            txt = '\n'.join(txt.split('\n')[:limit])
        code(doc, txt)

    heading(doc, "五、实验心得", 1)
    for para in REFLECTIONS[name]:
        body(doc, para)

    save(doc, f"{SID[name]}{name}实验报告.docx")


# ============================================================
# 答辩 PPT —— 已停用
# ============================================================
# 答辩 PPT 由 gen_defense_ppt.py 统一生成（权威版本，14 页），此处不再输出以免覆盖。
# 旧版 PPT 构建代码（含已下线的定时提醒子系统、登录限流、并发设施等过期内容）已整体移除；
# gen_ppt() 保留函数名与可调用签名，供 提交版/gen_submission.py 等既有调用方兼容——调用即跳过。


def gen_ppt():
    """兼容入口：答辩 PPT 由 gen_defense_ppt.py 统一生成，此处不再输出以免覆盖。"""
    print("[SKIP] 答辩PPT 由 gen_defense_ppt.py 统一生成，此处不再输出以免覆盖权威版本")


if __name__ == '__main__':
    for m in MEMBERS:
        gen_personal(m)
    gen_ppt()
    print("全部完成")
