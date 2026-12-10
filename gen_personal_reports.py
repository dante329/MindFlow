# -*- coding: utf-8 -*-
"""按 git 提交记录的文件归属，把小组实验设计报告拆成 5 份个人实验报告。
命名规范：学号+姓名+实验报告.docx，输出到 documents/。
复用 gen_course_docs 的排版工具与最新代码切片。
"""
import os
import subprocess

import gen_course_docs as gcd
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

ROOT = gcd.ROOT
OUT_DIR = os.path.join(ROOT, "documents")

# 文件 → 负责人（顺序匹配，先具体后宽泛）
# 注：历史提交里出现过的已删除文件（复习提醒子系统、登录限流等）仍按当时的真实归属映射，
# 仅用于整理 git 提交记录，不代表这些模块现存。
FILE_OWNER = [
    ("src/model/User", "杨雨鸿"),
    ("src/model/Subject", "杨雨鸿"), ("src/model/KnowledgePoint", "杨雨鸿"),
    ("src/model/AnswerRecord", "李冰鑫"), ("src/model/WrongQuestion", "李冰鑫"),
    ("src/model/DailyPlan", "李冰鑫"), ("src/model/ReviewReminder", "李冰鑫"),
    ("src/model/StudySession", "李冰鑫"),
    ("src/service/UserService", "杨雨鸿"), ("src/dao/UserDao", "杨雨鸿"),
    ("src/util/PasswordUtil", "杨雨鸿"), ("src/util/LoginAttemptGuard", "杨雨鸿"),
    ("src/exception/AccountLockedException", "杨雨鸿"),
    ("src/service/SubjectService", "杨雨鸿"), ("src/dao/SubjectDao", "杨雨鸿"),
    ("src/service/QuizService", "张艾嘉"), ("src/service/QuestionService", "张艾嘉"),
    ("src/dao/QuestionDao", "张艾嘉"), ("src/dao/AnswerRecordDao", "张艾嘉"),
    ("src/dao/StudySessionDao", "张艾嘉"),
    ("src/strategy/", "张艾嘉"), ("src/factory/", "张艾嘉"), ("src/model/", "张艾嘉"),
    ("src/util/JsonUtil", "张艾嘉"), ("src/service/SampleDataService", "张艾嘉"),
    ("src/service/WrongBookService", "李冰鑫"), ("src/dao/WrongQuestionDao", "李冰鑫"),
    ("src/service/PlanService", "李冰鑫"), ("src/dao/DailyPlanDao", "李冰鑫"),
    ("src/service/StatisticsService", "李冰鑫"), ("src/util/FileExportUtil", "李冰鑫"),
    ("src/service/ReviewService", "李冰鑫"), ("src/dao/ReviewReminderDao", "李冰鑫"),
    ("src/thread/", "李冰鑫"),
    ("src/util/MaskedPassword", "李冰鑫"), ("src/util/PasswordDialog", "李冰鑫"),
    ("test/", "胡娉睿"),
    ("src/Main.java", "何冠宇"), ("src/util/DbUtil", "何冠宇"),
    ("src/util/ConsoleUtil", "何冠宇"), ("src/util/LogUtil", "何冠宇"),
    ("src/util/TimestampUtil", "何冠宇"), ("src/exception/", "何冠宇"),
    ("src/dao/BaseDao", "何冠宇"), ("src/resources/", "何冠宇"),
    ("build.sh", "何冠宇"), ("build.ps1", "何冠宇"), ("start.cmd", "何冠宇"),
    (".gitattributes", "何冠宇"), (".gitignore", "何冠宇"), ("README", "何冠宇"),
    ("generate_doc.py", "何冠宇"), ("gen_course_docs.py", "何冠宇"), ("lib/", "何冠宇"),
]


def commits_by_member():
    out = subprocess.run(
        ["git", "log", "--pretty=format:@@%h|%s", "--name-only"],
        cwd=ROOT, capture_output=True, text=True, check=True).stdout
    commits, cur = [], None
    for line in out.splitlines():
        if line.startswith("@@"):
            h, s = line[2:].split("|", 1)
            cur = (h, s, [])
            commits.append(cur)
        elif line.strip() and cur is not None:
            cur[2].append(line.strip())
    result = {m: [] for m in gcd.MEMBERS}
    for h, s, files in commits:
        owners = {}
        for f in files:
            for prefix, owner in FILE_OWNER:
                if f.startswith(prefix):
                    owners.setdefault(owner, []).append(f)
                    break
        for m, fs in owners.items():
            result[m].append((h, s, fs))
    return result


def test_slice(rel, start, end=None):
    lines = gcd.read_test(rel).split('\n')
    out, started = [], False
    for ln in lines:
        if not started and start in ln:
            started = True
        if started:
            out.append(ln)
            if end and end in ln and len(out) > 1:
                break
    return '\n'.join(out)


# ================= 何冠宇 / 胡娉睿 的专属章节 =================

HE_SECTIONS = [
    ("3.1 数据访问基础设施 DbUtil",
     "DbUtil 采用 static synchronized 简单懒加载单例，进程内共享一条 SQLite 连接；开启外键约束、"
     "busy_timeout=5000，日志模式使用 SQLite 默认 DELETE（不产生 -wal/-shm 侧车文件，整目录拷贝即可换机）。"
     "本系统为单用户命令行程序，所有数据库访问都在主线程一条调用栈上，事务状态用普通字段 txConnection/txDepth 即可；"
     "executeInTransaction 支持返回值、runInTransaction 处理无返回值场景，嵌套调用以 SAVEPOINT 实现局部回滚而不影响外层事务。"
     "数据库版本以 PRAGMA user_version 管理，MIGRATIONS 数组声明增量脚本，启动时从当前版本逐版迁移到 v4"
     "（v1→v2 建 idx_answer_records_user_time 复合索引；v2→v3 补 users.exam_year 列；v3→v4 DROP TABLE IF EXISTS "
     "review_reminders 清理下线子系统遗留表），每步独立事务并写入新版本号，幂等且老库数据不丢。"
     "Main 只在 finally 里调一次 shutdown()，该方法幂等、可重复调用，关闭后再访问会自动重连。"
     "本轮精简移除了旧版为后台提醒线程服务的全局锁与线程隔离事务状态——那些复杂度没有真实对象，删掉后行为不变、代码更少。",
     gcd.src_slice("util/DbUtil.java", "public <R> R executeInTransaction", "private void migrate")),
    ("3.2 控制台交互与输入健壮性",
     "ConsoleUtil 封装全部输入输出：readLine/readInt 带范围校验与重试，selectFromMenuWithBack 自动追加"
     "[0] 返回项。输入流耗尽（管道跑完、Ctrl+D）时抛 EndOfInputException，主循环捕获后优雅退出，"
     "修复了管道输入跑完后程序空转的问题。readPassword 按环境分流：有系统控制台走 MaskedPassword 掩码读取，"
     "无控制台（IDEA 运行窗口）弹独立 Swing 密码框，纯无头环境明确报错，任何情况下都不明文回显密码。"
     "重写后的 ConsoleUtil 由 345 行精简到 122 行，删除了旧版考试日期推算等无调用方的死代码。",
     gcd.src_slice("util/ConsoleUtil.java", "public static String readLine",
                   "public static int readInt(String prompt, int min, int max)")),
    ("3.3 菜单架构与进程生命周期",
     "Main 只做菜单转发，业务全部下沉 Service；认证菜单与主菜单分层，异常按 Business/DataAccess/EOF "
     "三类分别隔离处理，数据访问异常不向用户暴露 SQL 细节。主菜单显示今日已做题数与考试倒计时"
     "（考试日期由用户在「每日计划→设置考试日期」手输，输入 0 清除）。项目没有任何后台线程，"
     "退出路径只有一条：main 的 finally 中调用一次幂等的 DbUtil.shutdown() 关闭共享连接，进程干净结束。"
     "Main 由 473 行精简到 304 行。",
     gcd.src_slice("Main.java", "public static void main", "private static boolean showAccountMenu")),
    ("3.4 构建脚本与跨平台工程规范",
     "build.sh 提供 compile/test/run/clean 四个子命令并校验 JDK 21；编译前清理陈旧 class 目录，"
     "修复了旧产物遮蔽新源码导致 NoSuchMethodError 的问题；测试 classpath 显式展开 lib 下 jar"
     "（JUnit --class-path 不展开通配符）。本轮新增 Windows 构建链 build.ps1/start.cmd：动作集合与 build.sh 一致，"
     "校验 JDK ≥ 21 与 lib/ 依赖齐全，清理产物时防路径穿越与符号链接，Windows 双击 start.cmd 即可运行；"
     "两条构建链都强制 UTF-8（-Dfile.encoding/-Dstdout.encoding/-Dstderr.encoding），中文跨平台不乱码。"
     "新增 .gitattributes 统一行尾：源码/脚本强制 LF，.cmd/.bat/.ps1 强制 CRLF（cmd.exe 需要），"
     "jar/db/docx 等标记 binary 不转换，消除 Mac↔Windows 协作的整文件假 diff。"
     ".gitignore 排除 out/、数据库文件与日志侧车文件、exports/、docx 产物。",
     open(os.path.join(gcd.REPO, "build.sh"), encoding="utf-8").read()),
]

HU_SECTIONS = [
    ("3.1 测试体系设计",
     "测试分两层：单元测试覆盖判分策略、工厂、实体、密码工具、JSON、时间戳、CSV 导出等纯逻辑；"
     "集成测试基于 @TempDir 临时 SQLite 库覆盖 DAO 与事务的真实行为，互不污染。密码测试通过系统属性把 "
     "PBKDF2 迭代数降到 1000 保证秒级跑完，生产默认 210000。共 12 个测试类 147 个用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 145 个，需要时用 test-ui 显式运行），"
     "./build.sh test 或 .\\build.ps1 test 一键执行。",
     None),
    ("3.2 DAO 集成测试",
     "原子性测试对同一用户同一题目连续 40 次调用错题本 UPSERT，断言最终只有 1 行且错次精确累加，"
     "验证 ON CONFLICT DO UPDATE 单语句的原子性（应用为单用户单线程，共享单连接不跨线程使用，"
     "故以高频重复写入替代旧版多线程测试）；事务测试验证异常整体回滚与 savepoint 局部回滚；"
     "掌握度流转测试验证答错收录→标记已掌握→重做跳过→再答错重新计入的完整闭环；"
     "打卡测试构造断档日期验证连续 streak 语义（countStreak 在 DAO 层实现并有 4 项测试覆盖，界面入口未开放）；"
     "shutdown 幂等与自动重连测试连续关闭两次后再访问，验证退出路径安全；"
     "死表清理测试断言 review_reminders 表不存在且库版本迁移到最新；"
     "老库升级测试把库降回 v2 后重开，验证自动升级到 v4 且账号/题目/记录全保留。",
     test_slice("dao/DbIntegrationTest.java",
                   "void repeatedAddOrUpdateShouldStayAtomicWithoutDuplicateRows",
                   "void summaryShouldReturnTotalAndUnresolvedInOneQuery")),
    ("3.3 安全专项测试",
     "密码测试验证 PBKDF2 自描述格式、同密码两次哈希因盐不同而不同、错误密码与篡改哈希拒绝、"
     "旧 SHA-256 格式仍可校验、needsRehash 正确标记待升级（含低迭代参数）、长度策略 6–128 只校验长度"
     "（纯数字/纯字母均可通过）；导出测试验证 CSV 公式注入中和、文件名路径穿越净化、BOM 与转义。",
     test_slice("util/PasswordUtilTest.java", "void legacySha256HashShouldStillVerify",
                   "void lowIterationHashShouldBeFlaggedForRehash")
     + "\n" + test_slice("util/FileExportUtilTest.java", "void formulaLeadingEqualsShouldBeNeutralized",
                            "void normalTextShouldStayUntouched")),
    ("3.4 用例编制与冒烟测试",
     "编制 18 份功能测试用例（含错题本驱动复习、三环境密码掩码输入、老库 v2→v4 无损迁移、LIKE 转义、"
     "CSV 公式注入步骤），执行端到端冒烟：注册（含考研目标信息）→121 道示例题→答题→错题本→统计→"
     "每日计划与考试倒计时全链路，验证旧账号透明升级与管道输入耗尽后干净退出。"
     "实验报告与开发文档中的终端输出均用当前版本程序在真实伪终端重新录制（/tmp/mfdemo）。",
     None),
]

TEST_CLASS_TABLE = [
    ["DbIntegrationTest", "41", "DAO/事务/UPSERT原子性/掌握度流转/打卡/迁移（临时库集成）"],
    ["PasswordUtilTest", "17", "PBKDF2 往返、旧格式兼容、长度策略"],
    ["FillBlankGradingTest", "21", "多空判分、等价答案、全角分隔符、(should) 可选词、空白归一、JSON 容错"],
    ["FileExportUtilTest", "12", "BOM、公式注入中和、文件名净化"],
    ["JsonUtilTest", "11", "手写解析器、转义、畸形输入"],
    ["TrueFalseGradingTest", "10", "T/F 与中文对错等价"],
    ["TimestampUtilTest", "10", "多格式时间解析回退"],
    ["ChoiceGradingTest", "7", "选择题判分与大小写容错"],
    ["QuestionTest", "6", "实体封装与难度钳制"],
    ["MainNavigationTest", "6", "真子进程驱动 CLI：0 退出/子菜单返回/空输入重提示/用户名展示/EOF 优雅退出"],
    ["GradingStrategyFactoryTest", "4", "策略分发与未知题型"],
    ["PasswordDialogTest", "2", "密码弹框自动聚焦、取消不结束进程（无图形界面时跳过）"],
]

# 各人实验结果素材：(标题, 目录, 文件, 标记, 行数上限)
# 素材均为当前版本程序在真实伪终端录制的会话（/tmp/mfdemo）。
RESULTS = {
    "何冠宇": [("4.1 自动化测试执行结果", "/tmp/mfdemo", "test_output.txt", None, None)],
    "杨雨鸿": [("4.1 注册功能运行结果", "/tmp/mfdemo", "run1_register.txt", None, 60),
             ("4.2 登录与账号管理运行结果", "/tmp/mfdemo", "run4_manage.txt", "用户名：demouser", 45)],
    "张艾嘉": [("4.1 答题练习运行结果", "/tmp/mfdemo", "run2_quiz.txt", None, 90),
             ("4.2 题库搜索运行结果", "/tmp/mfdemo", "run4_manage.txt", "找到", 20)],
    "李冰鑫": [("4.1 错题本运行结果", "/tmp/mfdemo", "run2_quiz.txt", "错题", 60),
             ("4.2 每日计划运行结果", "/tmp/mfdemo", "run3_plan.txt", None, 60),
             ("4.3 学习统计与CSV导出运行结果", "/tmp/mfdemo", "run4_manage.txt", "报告已导出", 12)],
    "胡娉睿": [("4.1 自动化测试执行结果", "/tmp/mfdemo", "test_output.txt", None, None),
             ("4.2 端到端冒烟运行结果（注册链路）", "/tmp/mfdemo", "run1_register.txt", None, 40)],
}

REFLECTIONS = {
    "何冠宇": [
        "作为项目经理，这次最大的收获是学会识别并移除\"无对象的复杂度\"。旧版为了一个后台提醒线程，"
        "给 DbUtil 配了全局锁、线程隔离的事务状态和退出钩子的死锁规避逻辑；线程下线之后这些设施全部成了负债——"
        "单用户命令行程序的所有数据库访问都在主线程一条调用栈上，根本不存在需要串行化的并发。"
        "删掉它们改用共享单连接+普通字段事务状态后，行为一点没变，DbUtil 从 521 行减到 371 行，"
        "Main 从 473 行减到 304 行，147 个测试照样全绿。架构要为真实场景服务，而不是为想象中的场景预付复杂度。",
        "跨平台工程治理是另一课：build.ps1/start.cmd 让 Windows 双击即可运行，双构建链强制 UTF-8 避免中文乱码；"
        ".gitattributes 统一行尾消除了 Mac↔Windows 协作时\"整文件每行都改了\"的假 diff；数据库改用 DELETE 日志模式后"
        "不再产生侧车文件，整目录拷贝即可换机。schema 无损迁移也经过实测：v2 老库（4账号/484题/2条记录）"
        "自动升级到 v4，数据一条不丢。分层和单例让五个人并行开发互不踩踏，增量提交让每个缺陷修复都有据可查。",
        "不足是控制台交互的容错还可以更细，后续想给菜单加输入历史与快捷键。",
    ],
    "杨雨鸿": [
        "密码存储这一课让我印象最深：原来我们用的 SHA-256 加盐虽然不落明文，但单轮哈希在 GPU 面前不堪一击。"
        "换成 PBKDF2 二十一万次迭代后，暴力破解的成本被抬高了五个数量级，而用户登录只多花几十毫秒。",
        "防枚举的细节也很有意思：\"用户不存在\"和\"密码错误\"两句提示看似友好，实则把账号库拱手送给攻击者。"
        "统一提示\"用户名或密码不正确，请重试。\"让两条失败路径无法区分，这才是把课本上的\"账号枚举\"真正挡住了。"
        "登录失败锁定属于联网服务防护范畴，本地单机课程作业不在演示范围，本轮已随精简一并移除。",
        "旧账号兼容让我体会到安全升级不能一刀切：透明升级让老用户无感迁移，比强制重置密码温和得多。"
        "注册流程也学会了把校验前置——输完密码立即校验长度（6–128 只校验长度），不合格马上提示，"
        "不必等填完考研信息才报错；考试年份只是可选资料字段，考试日期由用户在每日计划里手输，职责清晰。",
    ],
    "张艾嘉": [
        "策略模式和工厂模式在这次安全加固里经受了检验：填空题判分要支持逗号、冒号、转义引号和等价答案，"
        "改动全部关在 FillBlankGrading 一个类里，其余题型和 DAO 层一行没动——开闭原则不是口号，是改代码时的手感。",
        "手写 JsonUtil 替掉按逗号硬拆的做法后，我才意识到\"看起来能跑\"和\"正确\"之间隔着多少边界用例："
        "空串、嵌套引号、畸形 JSON，每一个都曾让旧实现悄悄判错分。",
        "把答题记录和错题本写入放进同一个事务后，\"答完一题但错题本没记上\"这类中间态彻底消失了。"
        "错题重做用 findByIds 单条 IN 查询批量取题，100 条错题不再发 100 次 SQL——性能问题往往藏在\"每条都查一次\"的习惯里。",
    ],
    "李冰鑫": [
        "错题本的 TOCTOU 竞态是这次最隐蔽的 bug：先查后写在单次调用下永远正确，重复写入一多就撞 UNIQUE 约束。"
        "换成 SQLite 原生 UPSERT 一条语句解决，40 次重复写入测试断言仍只有 1 行、错次精确累加，"
        "让我记住\"原子性要交给数据库，不要靠应用层自觉\"。",
        "复习功能这轮想明白了一件事：与其维护一套定时提醒的排期机器，不如把错题本本身做扎实——"
        "答错自动收录、掌握度 0–3 分级、标记已掌握后重做跳过、再答错重新计入，闭环短、状态少、每一步都有测试盯着。"
        "旧版提醒子系统连同它的后台线程一起下线后，我的模块反而更好讲、更好测了。",
        "连续打卡的语义修正让我学会区分指标：\"连续天数\"和\"累计天数\"是两个问题，混在一起展示就是误导用户。"
        "countStreak 在 DAO 层实现并有 4 项测试覆盖，界面入口暂未开放——把口径写清楚比把面板堆满更重要。"
        "三环境密码掩码输入也让我体会到\"任何情况下都不明文回显\"要落到每个运行环境去验证。",
    ],
    "胡娉睿": [
        "从 41 个用例补到 147 个的过程让我理解测试的价值不在数量而在\"敢不敢改代码\"：有了临时库集成测试，"
        "开发同学改 DAO 时几秒就知道有没有改坏事务和原子写入行为。本轮大精简（src 从 7707 行减到 6386 行）"
        "敢动手，正是因为 147 个用例在后面兜底。",
        "原子性测试的设计花了心思：应用已是单用户单线程，共享单连接不跨线程使用，旧的多线程测试没有真实对象，"
        "改成 40 次重复写入断言唯一性和计数准确，测的是 UPSERT 本身的语义而不是想象中的并发。"
        "shutdown 幂等与自动重连、死表清理与迁移到最新版本的回归测试，则把本轮精简的每个行为变化都固化成了永久防线。",
        "冒烟测试抓到的崩溃级缺陷（EOF 空转）是单元测试覆盖不到的——端到端跑一遍真实程序，"
        "永远值得花在交付前的最后半小时。老库 v2→v4 无损升级实测（4账号/484题/2条记录全保留）也让我确认："
        "迁移脚本写得再漂亮，不如拿真实旧库开一遍。",
    ],
}


def read_log(dirpath, fname, marker, limit):
    txt = gcd.strip_ansi(open(os.path.join(dirpath, fname), encoding="utf-8", errors="replace").read())
    lines = txt.split("\n")
    if marker:
        start = next((i for i, l in enumerate(lines) if marker in l), 0)
        lines = lines[max(0, start - 2):start + limit]
    elif limit:
        lines = lines[:limit]
    return "\n".join(lines)


def cover(doc, name):
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    gcd.set_run(p.add_run("《面向对象框架技术及应用》"), '黑体', Pt(22), bold=True)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    gcd.set_run(p.add_run("实验报告"), '黑体', Pt(22), bold=True)
    for _ in range(3):
        doc.add_paragraph()
    for label, val in [("学    号", gcd.SID[name]), ("姓    名", name),
                       ("班    级", gcd.CLASS_NAME),
                       ("实验名称", "MindFlow 考研备考复习系统设计与实现"),
                       ("指导老师", gcd.TEACHER)]:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        gcd.set_run(p.add_run(f"{label}：  {val}  "), '宋体', Pt(14))
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    gcd.set_run(p.add_run("2026 年 12 月 10 日"), '宋体', Pt(14))
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    gcd.set_run(p.add_run("湖北师范大学制"), '宋体', Pt(14), bold=True)
    doc.add_page_break()


def gen_personal(name, sections, commits):
    doc = gcd.new_doc()
    cover(doc, name)

    gcd.heading(doc, "一、实验目的", 1)
    gcd.body(doc, "通过 MindFlow 考研备考复习系统的开发，综合运用 Java SE 的面向对象分层、设计模式、"
                  "集合框架、异常处理与 JDBC 数据库编程，完成本人负责模块的设计、实现、加固与测试，"
                  "并经历完整的项目协作与版本管理流程。课程约束为纯 Java SE，不使用任何第三方框架。")

    gcd.heading(doc, "二、实验内容与分工", 1)
    gcd.body(doc, f"本人 {name}（{gcd.SID[name]}），在 G01 小组中担任{gcd.ROLE[name]}。")
    mods = [m for m, o in gcd.OWNER.items() if o == name]
    gcd.body(doc, "负责模块：" + "、".join(mods) + "。")
    gcd.body(doc, "以下提交记录按改动文件归属整理，列出本人参与的全部 git 提交"
                  "（含历史提交；已下线模块的文件按当时归属计入，不代表现存功能）：",
             indent=False)
    rows = [[h, s, "、".join(os.path.basename(f) for f in fs[:4]) + (" 等" if len(fs) > 4 else "")]
            for h, s, fs in commits]
    gcd.table(doc, ["提交", "说明", "本人涉及文件"], rows, widths=[1.8, 8.2, 6.0])

    gcd.heading(doc, "三、实验过程", 1)
    for title, logic, snip in sections:
        num = title.split(' ')[0]
        gcd.heading(doc, title, 2)
        gcd.heading(doc, f"{num}.1 业务逻辑和代码逻辑", 3)
        gcd.body(doc, logic)
        if name == "胡娉睿" and title.startswith("3.1"):
            gcd.table(doc, ["测试类", "用例数", "覆盖内容"], TEST_CLASS_TABLE, widths=[4.5, 1.8, 9.7])
        if snip:
            gcd.heading(doc, f"{num}.2 主要代码及说明", 3)
            gcd.code(doc, snip)

    gcd.heading(doc, "四、实验结果", 1)
    gcd.body(doc, "以下为本人负责功能在终端中的实际运行输出（当前版本程序在真实伪终端录制）与自动化测试结果。", indent=False)
    for title, dirpath, fname, marker, limit in RESULTS[name]:
        gcd.heading(doc, title, 2)
        gcd.code(doc, read_log(dirpath, fname, marker, limit))

    gcd.heading(doc, "五、实验心得", 1)
    for para in REFLECTIONS[name]:
        gcd.body(doc, para)

    fname = f"{gcd.SID[name]}{name}实验报告.docx"
    path = os.path.join(OUT_DIR, fname)
    doc.save(path)
    print(f"[OK] {fname}  ({os.path.getsize(path)} bytes, 提交 {len(commits)} 条)")


if __name__ == '__main__':
    commits = commits_by_member()
    lab_by_owner = {}
    for item in gcd.LAB:
        lab_by_owner.setdefault(item[1], []).append(item)
    for name in gcd.MEMBERS:
        if name == "何冠宇":
            sections = HE_SECTIONS
        elif name == "胡娉睿":
            sections = HU_SECTIONS
        else:
            sections = [(t, logic, snip) for t, o, logic, snip in lab_by_owner[name]]
        gen_personal(name, sections, commits[name])
    print("全部完成")
