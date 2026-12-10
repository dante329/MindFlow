#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 生成"提交版"文档（交作业/答辩用，不入仓库）。
叙事：主体自己写；安全类"原方案→AI优化"（真实历史）；架构类如实标"AI辅助实现"。
本轮口径对齐 DOC_FACTS.md 第 16 节：复习提醒子系统 Java 代码下线（错题本驱动复习）、无后台线程、
DbUtil 共享单连接 + 全局可重入公平锁串行化 + ThreadLocal 事务 + SAVEPOINT、WAL 日志模式（干净退出触发 checkpoint）、
schema v3 / 9 张表（review_reminders 保留但未开放完整菜单功能）、
146 用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 144 个，需要时用 test-ui 显式运行） / 12 测试类、密码策略 6–128 只校验长度、三平台构建与密码掩码输入。
用法：python3 提交版/gen_submission.py
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
SUB = os.path.join(REPO, "提交版")
os.makedirs(SUB, exist_ok=True)

import gen_course_docs as g
import generate_doc as gd
import gen_defense_materials as gm
from docx import Document

# 输出重定向到 提交版/（SRC/TEST/RUN_DIR 不受影响）
g.ROOT = SUB
gd.OUTPUT_PATH = os.path.join(SUB, "G01-MindFlow考研复习系统设计文档.docx")
# 模板只借样式：用仓库已有设计文档，避免依赖微信临时模板
gd.TEMPLATE_PATH = os.path.join(REPO, "G01-MindFlow考研复习系统设计文档.docx")

# ---------------- 甲类：安全加固（真有 原方案→AI优化 历史） ----------------
JIA = [
    ["密码存储", "单轮 SHA-256 + 盐", "算得太快，GPU 可离线暴力破解", "PBKDF2WithHmacSHA256 21万次迭代+盐；常量时间比较；旧格式登录时透明升级", "PasswordUtilTest + 旧账号升级冒烟"],
    ["密码回显", "明文回显密码", "旁人窥屏 / IDE 控制台留痕", "三环境自适应掩码：终端逐字星号(MaskedPassword)、IDEA 弹独立密码框(PasswordDialog)、无头环境明确报错", "macOS 真实伪终端实测注册全程 ********"],
    ["错误提示", "区分“用户不存在/密码错误”", "可枚举账号", "统一“用户名或密码不正确，请重试”", "登录冒烟对比两种失败提示一致"],
    ["越权访问", "按 ID 直接查/删", "拿别人 ID 能查/删别人数据(IDOR)", "Service 层归属校验，非本人数据拒绝", "越权用例：跨用户访问被拒"],
    ["搜索注入", "关键词直接拼 LIKE", "通配符注入 / 全表拖库", "转义 % _ 加 ESCAPE 子句", "LIKE 转义用例"],
    ["CSV 导出", "单元格直接写", "Excel 打开执行公式(CSV注入)", "= + - @ 开头加 ' 前缀中和", "FileExportUtilTest"],
    ["错题写入", "先查后写", "重复插入(TOCTOU)", "原生 UPSERT ON CONFLICT 原子写入，错次累计不产生重复行", "8线程×5次并发UPSERT集成测试"],
    ["错题本驱动复习", "答错记录散落、无掌握度概念", "复习没有抓手、已会的题反复出现", "答错原子 UPSERT 累计错次 + 掌握度 0–3 分级 + 标记已掌握后重做跳过、再答错重新计入", "UPSERT 累计错次 / 掌握度流转集成测试"],
    ["查询性能", "循环逐条查(N+1)", "列表慢", "批量 IN / GROUP BY 一次取回", "集成测试对比"],
    ["输入耗尽", "EOF 直接崩溃", "管道/重定向输入异常退出", "EndOfInputException 优雅退出", "EOF 冒烟"],
    ["学习统计", "会话不写库、打卡口径错", "今日时长恒0、连续打卡失真", "study_sessions 落库 + countStreak 真实回溯（DAO 层已实现并有测试覆盖，界面入口未开放）", "统计与连续打卡断档集成测试"],
]

# ---------------- 乙类：AI 辅助架构（无简单原版，如实声明） ----------------
YI = [
    ["ThreadLocal 事务状态 + SAVEPOINT 嵌套", "事务绑定连接与嵌套深度用 ThreadLocal（txConnection/txDepth）按线程记录，同一事务的多步写库共用一个连接；内层失败只回滚到保存点", "多步写库要么全成功要么全失败，且嵌套调用不互相破坏；线程隔离让事务绑定语义清晰、可扩展", "事务回滚 / SAVEPOINT 嵌套集成测试；读懂后能画出连接绑定流程"],
    ["共享单连接 + 全局公平锁 + 幂等 shutdown()", "全进程共用一个 SQLite 连接，全局可重入公平锁（ReentrantLock dbLock）串行化数据库访问，BaseDao 五处 lock/unlock 配对；退出只在 main() finally 调一次 shutdown()，可重复调用且 finally 释放 dbLock；关闭后再访问自动重建连接", "贴合 SQLite 单写者语义：公平锁保证访问串行化不交错，并发 UPSERT 测试成立；漏放锁会让进程无法退出，故有专门回归", "8线程×5次并发UPSERT测试 + shutdown 释放 dbLock 回归（holdCount 归零、tryLock 成功）+ 自动重连测试"],
    ["WAL 日志模式 / busy_timeout / 外键约束", "journal_mode=WAL 写前日志提升读写并发、崩溃可恢复；synchronous=NORMAL 为 WAL 推荐折中；忙等5秒；开外键保证引用完整。本版本主菜单 [0] 干净退出触发 checkpoint，-wal/-shm 侧车文件随之删除（实测正常退出后只剩 mindflow.db）", "读写并发更好且退出干净；换机前先正常退出再整目录拷贝（Mac/Linux/Windows），数据不出现孤儿记录", "外键级联删除集成测试 + 正常退出后侧车删除实测"],
    ["user_version 增量迁移", "给库记版本号，升级时按版本顺序补结构：v1 基线建 9 张表；v2 清理 review_reminders 历史重复、建 uk_review_pending 部分唯一索引与答题复合索引；v3 users.exam_year（注册可选填四位年份并持久化）。review_reminders 表保留但未开放完整菜单功能", "老用户数据不丢、结构可演进", "v1→v3 迁移测试 + 老库 v2→v3 无损升级实测（4账号/484题/2记录全保留）"],
    ["双重检查锁懒加载单例", "getInstance() 用 volatile instance + synchronized 块双重检查：首次创建加锁，之后无锁快路径直接返回", "DbUtil 构造涉及建连与迁移，懒加载避免类加载即建库；DCL 兼顾线程安全与调用开销，Service/DAO 全局唯一", "建库幂等测试（重复 init 不重复建表）"],
    ["手写 JsonUtil 解析器", "不引第三方库，逐字符解析 JSON", "课程要求不引框架，填空题答案需要轻量解析", "JsonUtilTest 边界用例"],
    ["Windows 构建链 + 行尾治理", "build.ps1/start.cmd 与 build.sh 动作一致，双脚本强制 UTF-8；.gitattributes 统一行尾（.cmd/.bat/.ps1 保持 CRLF）", "三平台（Mac/Linux/Windows）都能一键编译运行，中文不乱码，消除跨平台假 diff", "三平台构建运行验证 + JDK≥21/依赖齐全校验"],
]

CARDS = [
    ("PBKDF2 密码哈希", "原来用单轮 SHA-256，算太快能被暴力破解。AI 换成 PBKDF2，故意迭代21万次算得慢。",
     "为什么不用 SHA-256？", "SHA-256 太快，GPU 一秒能试几十亿次；PBKDF2 慢，暴力破解成本极高。盐防彩虹表，常量时间比较防时序攻击。"),
    ("密码掩码输入", "原来密码明文回显。现按环境自适应：系统终端逐字显示星号（Windows 走 PowerShell ReadKey，Unix 走 stty+/dev/tty）；IDEA 等无控制台环境弹 Swing 密码框；无头环境明确报错。",
     "为什么要分三种环境？", "System.console() 在 IDEA 里是 null，直接读会明文回显；纯 SSH 无图形界面时弹框也不可行。判空分流保证任何情况下都不明文回显密码。"),
    ("ThreadLocal 事务状态", "这块是 AI 辅助实现的，我们看懂后采用。事务绑定连接和嵌套深度用 ThreadLocal（txConnection/txDepth）按线程记录，同一事务里几步共用同一个连接。",
     "ThreadLocal 在这里起什么作用？", "它把「当前事务用哪条连接、嵌套到第几层」绑定到执行事务的线程上：getConnection() 在事务中返回事务绑定连接，多步写库天然共用一条连接、要么全提交要么全回滚；嵌套深度决定 SAVEPOINT 名字。即使将来引入多线程，各线程的事务状态也互不串扰，语义清晰可扩展。"),
    ("savepoint 嵌套", "AI 辅助实现。内层事务失败只回滚到保存点，不连累外层。",
     "和直接回滚区别？", "直接回滚会把外层已做的也撤掉；savepoint 只撤内层，粒度更细。"),
    ("共享单连接 + 全局公平锁 + 幂等 shutdown", "AI 辅助实现。全进程共用一个 SQLite 连接，全局可重入公平锁（ReentrantLock dbLock）串行化所有数据库访问，BaseDao 五处操作 lock/unlock 配对；退出只在 main() finally 调一次 DbUtil.shutdown()，重复调用无害、finally 释放 dbLock，关闭后再访问自动重连。",
     "单用户程序为什么还保留公平锁？", "SQLite 是单写者模型，公平锁把访问串行化，保证任何两条 SQL 不交错、事务体独占连接——8 线程并发 UPSERT 集成测试正是靠它成立。可重入让事务内再调 DAO 不自锁；公平模式按排队顺序放行、不饿死。shutdown 必须在 finally 放锁，否则持锁计数残留会让后续 lock() 永久等待，我们有 holdCount 归零 + tryLock 成功的专门回归。"),
    ("WAL 日志模式", "journal_mode=WAL 写前日志：读写并发更好、崩溃可恢复；synchronous=NORMAL 是 WAL 下推荐折中；busy_timeout=5000、foreign_keys=ON 保留。",
     "WAL 的侧车文件怎么处理？", "WAL 运行期会有 -wal/-shm 侧车文件，但本版本保留主菜单 [0] 干净退出：正常退出时连接关闭触发 checkpoint，侧车文件随之删除——实测正常跑完退出后目录里只剩 mindflow.db。所以换机流程是先正常退出、再整目录拷贝，兼顾 WAL 的并发收益与迁移的简单可靠。"),
    ("UPSERT 原子写入", "原来先查后写，会重复插入。AI 改成 ON CONFLICT 一条语句原子完成，答错累计错次、掌握度清零。",
     "解决什么问题？", "查和写之间的时间窗会产生竞态（TOCTOU）；UPSERT 把判断和写入合并成原子操作，重复写入同一题也只有一行、错次正确累计。"),
    ("手写 JSON 解析器", "AI 辅助实现。课程不让引 Gson/Jackson，就自己逐字符解析。",
     "为什么不用库？", "课程要求纯 Java SE 不引框架；填空题答案结构简单，轻量解析足够。"),
    ("user_version 迁移", "AI 辅助实现。给库记版本号，升级按版本补结构：v1 基线建 9 张表；v2 清理提醒历史重复、建 uk_review_pending 部分唯一索引与统计复合索引；v3 加 exam_year 列。review_reminders 表保留但未开放完整菜单功能。",
     "为什么不直接重建表？", "重建会丢老用户数据；迁移保留数据只改结构。实测 user_version=2 的老库（4账号/484题/2记录）升级到 v3 数据全保留。"),
    ("考试日期与倒计时", "注册时可选填目标院校/专业/四位考试年份并持久化；考试日期在「每日计划 → 设置考试日期」手动输入，主菜单据此显示倒计时。",
     "考试年份会自动算出考试日期吗？", "不会。旧版的日期推算逻辑已随 ConsoleUtil 重写移除，现在 exam_year 只是存档资料，考试日期完全由用户手输，口径简单可控。"),
    ("IDOR 归属校验", "原来按 ID 直接查。AI 在 Service 层加“是不是你的数据”校验。",
     "什么是 IDOR？", "不安全的直接对象引用：改个 ID 就能访问别人数据。校验归属即可防住。"),
]


def ai_shuoming():
    doc = g.new_doc()
    g.heading(doc, "AI 辅助开发说明", 1)
    g.body(doc, "本课程允许使用 AI 辅助开发。本说明诚实列出哪些部分由 AI 辅助完成、优化前的原始方案、以及我们如何理解与验证，便于答辩时逐项说明。项目主体（分层架构、核心功能模块、控制台交互、JDBC 增删改查、设计模式运用）由小组成员自行编写；AI 辅助集中在以下两类。")
    g.heading(doc, "一、安全加固类：原方案 → AI 优化（有真实优化历史）", 2)
    g.body(doc, "这些部分我们先写了较简单的原始版本，评审时发现安全隐患，再让 AI 用纯 Java（不引框架）实现加固，最后由我们测试验证。")
    g.table(doc, ["模块", "原方案（自己写）", "发现的隐患", "AI 优化后（纯Java）", "我们的验证"], JIA,
            widths=[2.2, 3.0, 3.2, 4.6, 3.0])
    g.heading(doc, "二、架构辅助类：AI 辅助设计实现（无简单原版，如实声明）", 2)
    g.body(doc, "这些底层组件从一开始就由 AI 辅助设计实现，不存在“我们先写的简单版”。我们逐一学习理解后采用，并编写/运行了对应测试。")
    g.table(doc, ["组件", "作用（大白话）", "为什么需要", "我们的理解与验证"], YI,
            widths=[3.4, 4.6, 4.0, 4.0])
    g.heading(doc, "三、我们如何验证 AI 代码", 2)
    g.body(doc, "1. 逐行阅读 AI 生成的代码，理解后再合入；2. 运行 JUnit 用例（12 个测试类共 146 个，默认执行 144 个、2 个 UI 用例按需 test-ui）全部通过；3. 集成测试用临时 SQLite 库验证事务回滚、SAVEPOINT 嵌套、8 线程×5 次并发 UPSERT 原子性、shutdown 释放 dbLock 与自动重连、v1→v3 迁移与老库无损升级；4. 冒烟测试跑通注册→答题→错题本→统计→每日计划→账号管理→导出全链路。AI 代码不免除我们的理解与测试责任。")
    g.heading(doc, "四、本轮精简与新增成果", 2)
    g.body(doc, "为聚焦课堂讲解与现场演示，本轮精简的真实内容是四件事：① 艾宾浩斯定时复习提醒子系统 Java 代码整体下线（ReviewService/ReviewReminderThread/src/thread 包删除，复习改由错题本驱动；review_reminders 表作为遗留结构保留，未开放完整菜单功能）；② 登录失败锁定移除（属联网服务防护范畴，本地单机课程作业不在演示范围）；③ 菜单重构（Main 473→307 行，主菜单 [0] 干净退出）；④ ConsoleUtil 瘦身（345→125 行）。数据库底层的并发保障保留：DbUtil 521 行维持共享单连接 + 全局可重入公平锁串行化 + ThreadLocal 事务状态 + SAVEPOINT 嵌套。src 从 7707 行/53 文件精简到 6534 行/49 文件。")
    g.body(doc, "新增工程能力：① Windows 构建链 build.ps1/start.cmd，与 build.sh 动作一致，三平台（Mac/Linux/Windows）均可运行，双脚本强制 UTF-8 中文不乱码；② 三环境自适应密码掩码输入（终端星号/IDEA 弹框/无头报错），任何情况下不明文回显；③ .gitattributes 统一行尾，消除 Mac↔Windows 协作的整文件假 diff；④ WAL 日志模式下靠主菜单 [0] 干净退出保证 checkpoint：正常退出时 -wal/-shm 侧车文件随之删除（实测只剩 mindflow.db），换机前先正常退出再整目录拷贝；⑤ 老库 v2→v3 无损升级实测：4 账号/484 题/2 条答题记录全部保留。")
    g.heading(doc, "五、声明与边界", 2)
    g.body(doc, "AI 仅作为实现工具，需求分析、模块划分、测试与文档由小组完成。除上述两类外，其余代码为成员自行编写。本说明与代码一一对应，可现场指认。")
    g.save(doc, "AI辅助开发说明.docx")


def cards():
    doc = g.new_doc()
    g.heading(doc, "答辩问答卡（超纲点速记）", 1)
    g.body(doc, "每张卡：是什么 / 原方案 / 老师可能问 / 怎么答。安全类可讲“原方案→AI优化”；架构类如实讲“AI辅助实现、我们看懂后采用”。")
    for i, (name, what, q, a) in enumerate(CARDS, 1):
        g.heading(doc, f"{i}. {name}", 2)
        g.body(doc, "是什么：" + what)
        g.body(doc, "老师可能问：" + q)
        g.body(doc, "怎么答：" + a)
    g.save(doc, "答辩问答卡.docx")


def append_ai_to_doc(path, extra_heading, extra_paras):
    doc = Document(path)
    g.heading(doc, extra_heading, 1)
    for t in extra_paras:
        g.body(doc, t)
    doc.save(path)


def main():
    # 1) 基础文档（复用现有生成器，输出到 提交版/）
    gd.main()
    g.gen_testcase()
    g.gen_testreport()
    g.gen_labreport()
    g.gen_devdoc()
    for m in g.MEMBERS:
        gm.gen_personal(m)
    gm.gen_ppt()

    # 2) 独立核心文档
    ai_shuoming()
    cards()

    # 3) 设计文档追加叙事 + AI 说明
    append_ai_to_doc(
        os.path.join(SUB, "G01-MindFlow考研复习系统设计文档.docx"),
        "附录A 安全加固：原方案 → AI 优化",
        ["以下安全相关实现采用“先写简单原始版→发现隐患→AI 纯Java加固→我们验证”的方式完成，逐项如下："]
        + [f"{r[0]}：原方案{r[1]}，隐患{r[2]}；AI 优化为{r[3]}；验证：{r[4]}。" for r in JIA])
    append_ai_to_doc(
        os.path.join(SUB, "G01-MindFlow考研复习系统设计文档.docx"),
        "附录B AI 辅助架构说明",
        ["以下底层组件由 AI 辅助设计实现（无简单原版），我们学习理解后采用："]
        + [f"{r[0]}：{r[1]}。为什么需要：{r[2]}。验证：{r[3]}。" for r in YI]
        + ["完整清单见随附《AI辅助开发说明.docx》。"])

    # 4) 其余文档追加简短 AI 注
    for fn in ["G01-MindFlow考研复习系统开发文档.docx",
               "G01-MindFlow考研复习系统测试总报告.docx",
               "G01-MindFlow考研复习系统测试用例说明.docx"]:
        p = os.path.join(SUB, fn)
        if os.path.exists(p):
            append_ai_to_doc(p, "AI 辅助说明",
                             ["本课程允许 AI 辅助。安全加固类为“原方案→AI优化”，架构类为 AI 辅助实现，详见《AI辅助开发说明.docx》。测试与验证由小组完成。"])

    # 5) 个人报告追加本人模块 AI 注
    per = {
        "何冠宇": "本人负责的总体架构与 DbUtil 底层（ThreadLocal 事务状态 + SAVEPOINT 嵌套、共享单连接 + 全局公平锁、增量迁移）属 AI 辅助实现，已学习理解并通过事务回滚/嵌套/并发 UPSERT/shutdown 释放 dbLock 与重连测试；本轮主导菜单重构、ConsoleUtil 瘦身与提醒子系统下线。",
        "杨雨鸿": "本人负责的注册登录模块中，密码 PBKDF2 为“原 SHA-256→AI 加固”，三环境自适应密码掩码输入为本轮新增，已理解并通过测试与真实终端实测。",
        "张艾嘉": "本人负责的题库搜索 LIKE 转义为 AI 加固；判分策略与工厂为自行编写。",
        "李冰鑫": "本人负责的错题 UPSERT 原子写入、错题本驱动复习（掌握度分级/标记已掌握/重做跳过）、统计口径修正为“原方案→AI优化”，已理解并通过集成测试。",
        "胡娉睿": "本人负责测试体系，对 AI 辅助代码编写/运行了单元与集成测试（146 用例、默认执行 144 全过），验证其正确性。",
    }
    for m in g.MEMBERS:
        p = os.path.join(SUB, f"{g.SID[m]}{m}实验报告.docx")
        if os.path.exists(p):
            append_ai_to_doc(p, "AI 辅助说明（本人模块）", [per[m]])

    # 6) 答辩 PPT：先复制权威版本（由 gen_defense_ppt.py 生成），再追加 AI 说明页。
    #    不能直接打开 提交版/ 下的旧 PPT，否则会把说明页追加到过期 deck 上。
    import shutil
    from pptx import Presentation
    from pptx.util import Inches, Pt as PPt

    authoritative = os.path.join(REPO, "G01-MindFlow考研复习系统答辩PPT.pptx")
    pp = os.path.join(SUB, "G01-MindFlow考研复习系统答辩PPT.pptx")
    if not os.path.exists(authoritative):
        raise SystemExit("缺少权威答辩 PPT，请先运行 gen_defense_ppt.py")
    shutil.copyfile(authoritative, pp)

    prs = Presentation(pp)
    blank = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[-1]
    s = prs.slides.add_slide(blank)

    def _tb(x, y, w, h, text, size, bold=False):
        box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = True
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            run = para.add_run()
            run.text = ln
            run.font.size = PPt(size)
            run.font.bold = bold
            run.font.name = "微软雅黑"
        return box

    _tb(0.6, 0.45, 12.1, 0.7, "AI 辅助开发说明", 30, True)
    _tb(0.6, 1.15, 12.1, 0.4, "课程允许 · 诚实声明", 15)
    _tb(0.6, 1.85, 12.1, 4.6, "\n".join([
        "▸ 主体（分层/核心模块/控制台/JDBC/设计模式）：小组自行编写",
        "▸ 安全加固类：原方案→发现隐患→AI 纯Java优化→我们验证（PBKDF2/密码掩码/越权/注入/UPSERT/错题本复习）",
        "▸ 架构辅助类：AI 辅助设计实现，我们学习理解后采用（ThreadLocal事务+SAVEPOINT/共享单连接+全局公平锁/WAL/迁移/JSON解析/Windows构建链）",
        "▸ 本轮精简：提醒子系统下线、登录锁定移除、菜单重构、ConsoleUtil 瘦身，src 7707→6534 行；新增三平台构建与密码掩码",
        "▸ 验证：146 用例（默认执行 144）全过 + 集成/冒烟测试；详见《AI辅助开发说明》",
    ]), 17)
    s.notes_slide.notes_text_frame.text = (
        "诚实说明 AI 辅助范围：安全类有真实优化历史，架构类如实声明。"
        "强调我们理解并测试了 AI 代码；本轮精简下线提醒子系统与登录锁定、重构菜单、瘦身 ConsoleUtil，"
        "DbUtil 并发保障（公平锁/ThreadLocal/WAL）保留。")
    prs.save(pp)
    print(f"[OK] 答辩PPT 已复制权威版本并追加 AI 说明页（{len(prs.slides)} 页）")
    print("[OK] 提交版全部生成")


if __name__ == "__main__":
    main()