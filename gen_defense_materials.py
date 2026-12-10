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
         "项目没有任何后台线程，退出路径只有 main 的 finally 中一次幂等的 DbUtil.shutdown()。Main 由 473 行精简到 304 行。",
         src_slice("Main.java", "private static boolean showMainMenu", "private static void practice")),
        ("数据库底层 DbUtil",
         "进程内共享一个 Connection，static synchronized 简单懒加载单例；外键约束 + busy_timeout 在初始化时开启，"
         "日志模式使用 SQLite 默认 DELETE（不产生 -wal/-shm 侧车文件，整目录拷贝即可换机）。"
         "本系统为单用户命令行程序，所有数据库访问都在主线程一条调用栈上，事务状态用普通字段 txConnection/txDepth；"
         "executeInTransaction 支持返回值，runInTransaction 处理纯写入，嵌套调用走 savepoint，内层失败只回滚到保存点。"
         "数据库版本用 PRAGMA user_version 管理，启动时按 MIGRATIONS 数组增量升级到 v4"
         "（v1→v2 建答题时间复合索引；v2→v3 补 users.exam_year；v3→v4 清理下线子系统遗留表），每步独立事务、幂等、老库数据不丢。"
         "shutdown() 幂等可重复调用，关闭后再访问自动重连。本轮精简移除了旧版为后台提醒线程服务的全局锁与线程隔离事务状态。",
         src_slice("util/DbUtil.java", "public <R> R executeInTransaction", "public void runInTransaction")),
    ],
    "胡娉睿": [
        ("测试体系设计",
         "12 个测试类 147 个用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 145 个，需要时用 test-ui 显式运行）：判分策略、工厂、实体类、密码工具（PBKDF2 与旧格式兼容）、JSON 解析、时间戳解析、"
         "CSV 导出安全各自独立单测；DAO 集成测试用 @TempDir 建临时 SQLite 库，跑完自动清理，不碰真实数据。"
         "测试里把 PBKDF2 迭代数降到 1000 加速执行，生产默认 21 万。./build.sh test 或 .\\build.ps1 test 一键执行。",
         # 只取 setUp/tearDown 骨架展示临时库用法；类头 javadoc 仍残留旧版「艾宾浩斯」字样
         # （test/ 由其他 agent 维护，不在本脚本修改范围），故从 @TempDir 起截取，避免带入过期注释。
         src_slice("../test/dao/DbIntegrationTest.java", "@TempDir", "// ==================== schema 与迁移 ====================")),
        ("集成测试与冒烟测试",
         "集成测试覆盖：建库幂等与版本迁移到 v4、外键生效、事务回滚与 savepoint 嵌套、错题本 UPSERT 连续 40 次重复写入"
         "仍只有 1 行且错次精确累加（应用为单用户单线程，以高频重复写入验证原子性）、掌握度流转（答错收录→标记已掌握→"
         "重做跳过→再答错重新计入）、连续打卡断档即停（countStreak 在 DAO 层实现并有 4 项测试覆盖，界面入口未开放）、"
         "LIKE 通配符转义、shutdown 幂等与自动重连、死表清理与迁移到最新版本校验、老库 v2 无损升级到 v4。"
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
        "这次负责整体架构和数据库底层。最大的收获是学会识别并移除「无对象的复杂度」：旧版为一个后台提醒线程配了全局锁、"
        "线程隔离的事务状态和退出钩子的死锁规避逻辑，线程下线后这些设施全成了负债——单用户命令行程序根本没有并发写入。"
        "删掉后改用共享单连接+普通字段事务状态，行为不变，DbUtil 从 521 行减到 371 行，147 个测试照样全绿。",
        "跨平台工程治理也是实打实的收获：build.ps1/start.cmd 让 Windows 双击即可运行，双构建链强制 UTF-8；"
        ".gitattributes 统一行尾消除了 Mac↔Windows 协作的整文件假 diff；DELETE 日志模式没有侧车文件，整目录拷贝即可换机。"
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
        "错题本原来先查再写，重复答错同一题就撞 UNIQUE 约束。换成 SQLite 的 UPSERT 一条语句搞定，"
        "数据库自己保证原子性，40 次重复写入测试断言仍只有 1 行、错次精确累加，比在 Java 里加锁简单。",
        "复习这轮想明白了：与其维护一套定时提醒的排期机器，不如把错题本本身做扎实——答错自动收录、掌握度 0–3 分级、"
        "标记已掌握后重做跳过、再答错重新计入，闭环短、状态少、每一步都有测试盯着。旧提醒子系统连同后台线程一起下线后，"
        "模块反而更好讲、更好测。连续打卡 countStreak 在 DAO 层实现并有 4 项测试覆盖，界面入口暂未开放，口径写清楚比面板堆满更重要。",
    ],
    "胡娉睿": [
        "这次测试从 41 个补到 147 个，最大的体会是集成测试比单元测试更能抓 bug，"
        "EOF 空转和重复插入都是集成测试和冒烟测试发现的，单测根本覆盖不到。本轮大精简敢动手，正是因为 147 个用例在后面兜底。",
        "用 @TempDir 建临时数据库做测试，跑完自动清理，不碰真实数据。原子性测试改成 40 次重复写入——应用已是单用户单线程，"
        "测 UPSERT 本身的语义而不是想象中的并发；shutdown 幂等与自动重连、死表清理与迁移校验把精简的每个行为变化都固化成防线。"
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
