# -*- coding: utf-8 -*-
"""MindFlow 考研复习系统答辩 PPT 生成器（16:9，学术答辩风格）"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.oxml.ns import qn

ROOT = os.path.dirname(os.path.abspath(__file__))

PRIMARY = RGBColor(0x1F, 0x4E, 0x79)
ACCENT = RGBColor(0x2E, 0x75, 0xB6)
LIGHT = RGBColor(0xEA, 0xF1, 0xF8)
GRAY = RGBColor(0xF2, 0xF2, 0xF2)
TEXT = RGBColor(0x33, 0x33, 0x33)
MUTED = RGBColor(0x7F, 0x7F, 0x7F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
FONT = '微软雅黑'

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = 13.333, 7.5


def set_font(run, size, bold=False, color=TEXT, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = rPr.makeelement(qn('a:ea'), {})
        rPr.append(ea)
    ea.set('typeface', name)


def textbox(slide, x, y, w, h, lines, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    """lines: [(text, size, bold, color), ...] 每项一段"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, (t, size, bold, color) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(4)
        r = p.add_run()
        r.text = t
        set_font(r, size, bold, color)
    return tb


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sp.fill.solid()
    sp.fill.fore_color.rgb = fill
    if line is None:
        sp.line.fill.background()
    else:
        sp.line.color.rgb = line
        sp.line.width = Pt(1)
    sp.shadow.inherit = False
    return sp


def shape_text(sp, lines, align=PP_ALIGN.CENTER):
    tf = sp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for i, (t, size, bold, color) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(2)
        r = p.add_run(); r.text = t
        set_font(r, size, bold, color)


def new_slide(title=None, subtitle=None):
    slide = prs.slides.add_slide(BLANK)
    rect(slide, 0, 0, SW, 0.06, PRIMARY)
    if title:
        rect(slide, 0.55, 0.42, 0.09, 0.52, ACCENT)
        textbox(slide, 0.78, 0.36, 11.5, 0.7, [(title, 27, True, PRIMARY)])
        if subtitle:
            textbox(slide, 0.80, 1.02, 11.5, 0.4, [(subtitle, 13, False, MUTED)])
    return slide


def footer(slide, idx):
    textbox(slide, 0.55, 7.08, 8, 0.35,
            [("G01 · MindFlow 考研复习系统 · 面向对象框架技术及应用", 10, False, MUTED)])
    textbox(slide, 12.3, 7.08, 0.6, 0.35, [(str(idx), 10, False, MUTED)], align=PP_ALIGN.RIGHT)


def bullets(slide, x, y, w, h, items, size=16, gap=6):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        if isinstance(item, tuple):
            head, rest = item
            r = p.add_run(); r.text = "▸ " + head
            set_font(r, size, True, PRIMARY)
            r2 = p.add_run(); r2.text = rest
            set_font(r2, size, False, TEXT)
        else:
            r = p.add_run(); r.text = "▸ " + item
            set_font(r, size, False, TEXT)
    return tb


def card(slide, x, y, w, h, title, body, tsize=15, bsize=12.5):
    sp = rect(slide, x, y, w, h, LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    shape_text(sp, [(title, tsize, True, PRIMARY), (body, bsize, False, TEXT)])
    return sp


# ================= 1 封面 =================
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, SW, SH, PRIMARY)
rect(s, 0, 5.9, SW, 0.05, ACCENT)
textbox(s, 1.2, 1.5, 11, 1.0, [("MindFlow 考研复习系统", 44, True, WHITE)])
textbox(s, 1.25, 2.55, 11, 0.6, [("—— 基于 Java SE 的备考刷题与错题本驱动复习", 20, False, RGBColor(0xBD, 0xD7, 0xEE))])
textbox(s, 1.25, 3.5, 11, 0.5, [("《面向对象框架技术及应用》课程项目答辩", 18, False, WHITE)])
textbox(s, 1.25, 4.35, 11, 1.2, [
    ("答辩小组：G01", 15, True, WHITE),
    ("何冠宇 20262160A1107　杨雨鸿 20262160A1151　张艾嘉 20262160A1118", 13, False, RGBColor(0xBD, 0xD7, 0xEE)),
    ("李冰鑫 20262160A1108　胡娉睿 20262160A1132", 13, False, RGBColor(0xBD, 0xD7, 0xEE)),
    ("指导老师：陈迪凯　　2026 年 11 月", 13, False, RGBColor(0xBD, 0xD7, 0xEE)),
])

# ================= 2 目录 =================
s = new_slide("目录")
items = ["01　项目概述与课程约束", "02　总体架构与设计模式", "03　数据库设计",
         "04　核心功能：四种练习模式与错题本复习", "05　安全加固与事务保障",
         "06　测试体系与团队协作", "07　成果总结与展望"]
for i, it in enumerate(items):
    y = 1.55 + i * 0.74
    sp = rect(s, 1.0, y, 11.3, 0.6, LIGHT if i % 2 == 0 else GRAY, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    shape_text(sp, [(it, 17, i in (4, 5), PRIMARY if i in (4, 5) else TEXT)], align=PP_ALIGN.LEFT)
footer(s, 2)

# ================= 3 项目概述 =================
s = new_slide("项目概述", "做什么 · 给谁用 · 课程硬约束")
bullets(s, 0.7, 1.5, 6.2, 4.6, [
    ("定位：", "考研备考刷题 + 错题本驱动复习的一体化控制台系统"),
    ("用户：", "注册登录、设定目标院校与考试年份，按科目刷题"),
    ("闭环：", "答题 → 错题本 → 重做巩固 → 统计复盘 → 每日计划"),
    ("数据：", "内置 121 道课程演示示例题（选择70+判断36+填空15，覆盖四科）"),
    ("平台：", "macOS / Linux / Windows 三平台可运行，中文全程 UTF-8"),
], size=16)
sp = rect(s, 7.2, 1.5, 5.5, 4.7, LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [
    ("课程硬约束", 17, True, PRIMARY),
    ("", 6, False, TEXT),
    ("纯 Java SE 21，禁用任何框架", 15, True, TEXT),
    ("Spring / MyBatis / Maven 一律不用", 13, False, MUTED),
    ("", 6, False, TEXT),
    ("控制台交互，不做前端", 15, True, TEXT),
    ("主菜单 5 项 + [0] 统一返回上一级", 13, False, MUTED),
    ("", 6, False, TEXT),
    ("必须用数据库，提供 SQL 脚本", 15, True, TEXT),
    ("", 6, False, TEXT),
    ("日志 / JSON / 密码哈希全部自研", 15, True, TEXT),
    ("仅依赖 sqlite-jdbc 与 JUnit", 13, False, MUTED),
], align=PP_ALIGN.LEFT)
footer(s, 3)

# ================= 4 要求对照 =================
s = new_slide("课程要求 → 落地实现")
rows = [
    ("面向对象分层", "Main 只做菜单转发（307 行）；8 Service + 8 DAO，单一职责"),
    ("设计模式", "单例 / 工厂 / 策略 / 模板方法，全部有真实落点"),
    ("集合框架", "List 存题目、Map 做统计聚合与批量查询消除 N+1"),
    ("异常处理", "5 类异常分层隔离；无空 catch；非法输入重试不崩溃"),
    ("并发保障", "共享单连接 + 全局可重入公平锁串行化数据库访问，贴合 SQLite 单写者语义"),
    ("数据库", "SQLite + 手写 JDBC DAO，schema.sql 随源码提供"),
    ("代码规范", "阿里手册命名 + JavaDoc；29 次 git 增量提交"),
]
y = 1.5
for i, (k, v) in enumerate(rows):
    bg = LIGHT if i % 2 == 0 else GRAY
    sp = rect(s, 0.7, y, 2.6, 0.66, PRIMARY)
    shape_text(sp, [(k, 14, True, WHITE)])
    sp2 = rect(s, 3.3, y, 9.3, 0.66, bg)
    shape_text(sp2, [(v, 13.5, False, TEXT)], align=PP_ALIGN.LEFT)
    y += 0.72
footer(s, 4)

# ================= 5 总体架构 =================
s = new_slide("总体架构", "四层单向依赖 + 横切基础设施")
layers = [
    ("界面层", "Main 菜单导航 · ConsoleUtil 输入输出 · 三环境密码掩码", 1.55),
    ("业务层", "UserService · QuizService · WrongBookService 等 8 个单例 Service", 2.65),
    ("数据层", "BaseDao 模板方法 + 8 个 DAO · 手写 JDBC · 事务绑定", 3.75),
    ("存储层", "SQLite（WAL 日志）· schema.sql · user_version 增量迁移 v1→v3", 4.85),
]
for name, desc, y in layers:
    sp = rect(s, 0.9, y, 2.2, 0.85, PRIMARY)
    shape_text(sp, [(name, 16, True, WHITE)])
    sp2 = rect(s, 3.2, y, 6.6, 0.85, LIGHT)
    shape_text(sp2, [(desc, 13, False, TEXT)], align=PP_ALIGN.LEFT)
    if y < 4.85:
        ar = rect(s, 1.85, y + 0.85, 0.3, 0.25, ACCENT, shape=MSO_SHAPE.DOWN_ARROW)
sp = rect(s, 10.1, 1.55, 2.6, 4.15, GRAY, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [
    ("横切组件", 15, True, PRIMARY),
    ("", 5, False, TEXT),
    ("strategy 判分策略", 12.5, False, TEXT),
    ("factory 题目工厂", 12.5, False, TEXT),
    ("exception 异常体系", 12.5, False, TEXT),
    ("util 基础设施", 12.5, False, TEXT),
    ("DbUtil 连接/事务/迁移", 12.5, False, TEXT),
    ("全局公平锁串行化访问", 12.5, False, TEXT),
])
textbox(s, 0.9, 6.0, 11.8, 0.6,
        [("依赖方向自上而下，业务不碰 SQL 细节、界面不碰业务逻辑——改一层不动其他层", 13, False, MUTED)])
footer(s, 5)

# ================= 6 设计模式 =================
s = new_slide("设计模式落地", "不是贴标签，每个模式解决一个真实问题")
cards = [
    ("单例模式", "DbUtil / Service / DAO\nDbUtil 双重检查锁懒加载\n进程内唯一实例"),
    ("工厂模式", "QuestionFactory\n按 question_type 从 ResultSet\n构建子类，屏蔽单表继承"),
    ("策略模式", "GradingStrategy × 3\n选择/判断/填空判分各自封装\n新增题型只加一个实现类"),
    ("模板方法", "Question.formatDisplay\n骨架固定，子类重写显示细节"),
    ("事务模板", "executeInTransaction\n共享连接绑定 + SAVEPOINT\n业务只写 lambda"),
]
pos = [(0.7, 1.6), (5.0, 1.6), (9.3, 1.6), (2.8, 4.0), (7.1, 4.0)]
for (title, body), (x, y) in zip(cards, pos):
    card(s, x, y, 3.7, 2.1, title, body)
footer(s, 6)

# ================= 7 数据库设计 =================
s = new_slide("数据库设计", "9 张表 · 关键约束 · 版本迁移 v1→v3")
rows = [
    ("users", "用户，密码 PBKDF2 自描述格式；exam_year 由迁移补齐"),
    ("subjects / knowledge_points", "科目 + 自关联知识点树（保留，菜单未开放完整入口）"),
    ("questions", "单表继承三题型，难度/解析/知识点"),
    ("answer_records / study_sessions", "答题明细 + 练习会话时长"),
    ("wrong_questions", "错题，(user,question) 唯一 + UPSERT，掌握度 0–3"),
    ("daily_plans / review_reminders", "每日计划；提醒表保留但未开放完整菜单功能"),
]
y = 1.5
for i, (k, v) in enumerate(rows):
    sp = rect(s, 0.7, y, 3.6, 0.6, ACCENT if i % 2 == 0 else PRIMARY)
    shape_text(sp, [(k, 12.5, True, WHITE)])
    sp2 = rect(s, 4.3, y, 8.3, 0.6, LIGHT if i % 2 == 0 else GRAY)
    shape_text(sp2, [(v, 12.5, False, TEXT)], align=PP_ALIGN.LEFT)
    y += 0.66
sp = rect(s, 0.7, 6.25, 11.9, 0.62, LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [("迁移：user_version v1→v3 每步独立事务——v2 清理提醒重复+建 uk_review_pending 部分唯一索引与答题复合索引 · v3 加 exam_year；老库无损升级（实测 4 账号/484 题/2 记录全保留）", 12.5, True, PRIMARY)])
footer(s, 7)

# ================= 8 核心功能 =================
s = new_slide("核心功能", "四种练习模式 + 错题本驱动复习闭环")
modes = [("随机刷题", "ORDER BY RANDOM 抽题"), ("只做未做题", "排除本人已作答的题"),
         ("按题型练习", "选择/判断/填空专项"), ("错题重做", "跳过已掌握，限量重练")]
for i, (t, d) in enumerate(modes):
    card(s, 0.7 + i * 3.1, 1.55, 2.9, 1.5, t, d, tsize=14, bsize=11.5)
textbox(s, 0.7, 3.35, 12, 0.4, [("错题本驱动复习（答错自动收录 · 掌握度 0–3 级 · 标记已掌握后重做跳过 · 再答错重新计入）", 14, True, PRIMARY)])
stages = [("答错", "自动进错题本"), ("累计", "UPSERT 错次+1"), ("查看", "答案与解析"),
          ("标记", "已掌握(3级)"), ("重做", "跳过已掌握"), ("再错", "清零重计入"), ("巩固", "直至全掌握")]
for i, (n, d) in enumerate(stages):
    x = 0.7 + i * 1.73
    sp = rect(s, x, 3.95, 1.66, 1.0, PRIMARY if i < 6 else GREEN, shape=MSO_SHAPE.CHEVRON)
    sp.adjustments[0] = 0.22
    shape_text(sp, [(n, 12, True, WHITE), (d, 10.5, False, WHITE)])
bullets(s, 0.7, 5.3, 12, 1.5, [
    ("原子收录：", "错题 ON CONFLICT DO UPDATE 一条 SQL 累计错次并清零掌握度，同题永远只有一行"),
    ("真实统计：", "今日时长来自 study_sessions 落库；考试日期在每日计划手输（0 清除），主菜单显示倒计时"),
], size=14)
footer(s, 8)

# ================= 9 安全加固 =================
s = new_slide("安全加固（本轮重点）", "审计发现 → 修复 → 回归测试锁死")
rows = [
    ("弱哈希", "单轮 SHA-256", "PBKDF2-HMAC-SHA256 21万次迭代+16字节盐，旧账号登录透明升级"),
    ("账号枚举", "区分“用户不存在/密码错误”", "统一提示“用户名或密码不正确” + 常量时间比对"),
    ("密码回显", "IDEA 等环境明文显示密码", "三环境自适应掩码：终端星号 / Swing 密码框 / 无头明确报错"),
    ("越权/注入", "按 ID 可读他人数据；LIKE 通配", "Service 归属校验；全量 PreparedStatement + LIKE 转义 ESCAPE"),
    ("导出注入", "CSV 单元格可执行公式", "=+-@ 开头加 ' 中和；文件名白名单净化防路径穿越"),
]
sp = rect(s, 0.7, 1.5, 2.0, 0.55, PRIMARY); shape_text(sp, [("风险", 13, True, WHITE)])
sp = rect(s, 2.7, 1.5, 3.9, 0.55, MUTED); shape_text(sp, [("修复前", 13, True, WHITE)])
sp = rect(s, 6.6, 1.5, 6.0, 0.55, GREEN); shape_text(sp, [("修复后", 13, True, WHITE)])
y = 2.1
for i, (a, b, c) in enumerate(rows):
    sp = rect(s, 0.7, y, 2.0, 0.78, LIGHT); shape_text(sp, [(a, 12.5, True, PRIMARY)])
    sp = rect(s, 2.7, y, 3.9, 0.78, GRAY); shape_text(sp, [(b, 11.5, False, TEXT)], align=PP_ALIGN.LEFT)
    sp = rect(s, 6.6, y, 6.0, 0.78, LIGHT); shape_text(sp, [(c, 11.5, False, TEXT)], align=PP_ALIGN.LEFT)
    y += 0.84
textbox(s, 0.7, 6.35, 11.9, 0.55, [
    ("密码策略：长度 6–128 只校验长度，注册输完立即校验提示；登录失败锁定属联网服务防护范畴，本地单机课程作业不在演示范围", 12, False, MUTED)])
footer(s, 9)

# ================= 10 事务与工程治理 =================
s = new_slide("事务保障与工程治理", "单连接 · SAVEPOINT · 跨平台 · 无损迁移")
bullets(s, 0.7, 1.5, 6.3, 4.8, [
    ("共享单连接 + 全局公平锁：", "进程内共享单个 SQLite 连接，可重入公平锁串行化数据库访问"),
    ("ThreadLocal 事务状态：", "txConnection/txDepth 按线程绑定，同一事务多步共用一个连接"),
    ("SAVEPOINT 嵌套事务：", "内层失败只回滚到保存点，外层照常提交，语义完整保留并实测"),
    ("原子 UPSERT：", "错题本 ON CONFLICT DO UPDATE 一条语句，杜绝先查后写的 TOCTOU 隐患"),
    ("WAL 日志模式：", "读写并发更好；主菜单 [0] 干净退出触发 checkpoint，侧车随之删除（实测只剩 mindflow.db），换机前先正常退出再拷目录"),
    ("幂等收尾：", "Main 只在 finally 调一次 shutdown()，可重复调用、再访问自动重连"),
], size=15)
sp = rect(s, 7.3, 1.5, 5.3, 4.9, RGBColor(0xFD, 0xF2, 0xE9), shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [
    ("本轮亮点：三平台 + 掩码输入", 16, True, RGBColor(0xC0, 0x50, 0x00)),
    ("", 5, False, TEXT),
    ("macOS / Linux / Windows 均可跑", 13, True, TEXT),
    ("build.sh 与 build.ps1/start.cmd", 13, False, TEXT),
    ("双构建链，均强制 UTF-8 不乱码", 13, False, TEXT),
    ("", 4, False, TEXT),
    ("密码三环境自适应掩码：", 13, True, TEXT),
    ("终端星号（Win ReadKey / Unix stty）", 12.5, False, TEXT),
    ("IDEA 弹 Swing 密码框；无头报错", 12.5, False, TEXT),
    ("", 4, False, TEXT),
    (".gitattributes 统一行尾除假 diff", 13, True, GREEN),
    ("老库 v1→v3 无损升级：4 账号/", 12.5, False, MUTED),
    ("484 题/2 记录实测全保留", 12.5, False, MUTED),
], align=PP_ALIGN.LEFT)
footer(s, 10)

# ================= 11 测试体系 =================
s = new_slide("测试体系", "146 个用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 144 个，需要时用 test-ui 显式运行） · 12 个测试类 · 单元 + 集成双层")
chart_data = CategoryChartData()
chart_data.categories = ['DAO集成', '填空判分', '密码', 'CSV导出', 'JSON', '判断判分', '时间戳', '选择判分', '主导航', '实体', '策略工厂', '密码弹框']
chart_data.add_series('用例数', (40, 21, 17, 12, 11, 10, 10, 7, 6, 6, 4, 2))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(1.5), Inches(7.2), Inches(5.3), chart_data)
chart = gf.chart
chart.has_legend = False
chart.has_title = False
plot = chart.plots[0]
plot.has_data_labels = True
plot.data_labels.font.size = Pt(10)
chart.category_axis.tick_labels.font.size = Pt(10)
chart.value_axis.tick_labels.font.size = Pt(9)
ser = plot.series[0]
ser.format.fill.solid()
ser.format.fill.fore_color.rgb = ACCENT
bullets(s, 8.1, 1.6, 4.7, 5.0, [
    ("集成测试：", "@TempDir 临时库，不污染真实数据"),
    ("并发原子性：", "8 线程 × 5 次并发 UPSERT，断言仍只有 1 行、错次精确累加到 40"),
    ("事务验证：", "异常整体回滚 / SAVEPOINT 局部回滚"),
    ("导航回归：", "真子进程驱动 CLI，验证 0 退出 / 子菜单返回 / 空输入重提示"),
    ("判分健壮性：", "全角；／（）、(should) 可选词、空白归一，数学括号不误伤"),
    ("锁与迁移回归：", "shutdown 释放 dbLock（holdCount 归零、tryLock 成功）；老库升级不丢数据"),
    ("冒烟：", "端到端全链路实测跑通（注册→刷题→统计→删号级联）"),
], size=13.5, gap=8)
footer(s, 11)

# ================= 12 团队协作 =================
s = new_slide("团队协作", "分工明确 · 29 次增量提交 · 文档齐全")
rows = [
    ("何冠宇", "项目经理", "架构/DbUtil/菜单/跨平台构建/精简治理", "22 次相关提交"),
    ("杨雨鸿", "后端开发", "实体模型/注册登录/密码安全", "2 次相关提交"),
    ("张艾嘉", "后端开发", "DAO/判分策略/题库扩充/JSON", "2 次相关提交"),
    ("李冰鑫", "后端开发", "错题本/计划/统计/答题用时", "2 次相关提交"),
    ("胡娉睿", "系统测试", "146 用例/集成测试/冒烟/报告", "1 次相关提交"),
]
sp = rect(s, 0.7, 1.5, 1.7, 0.55, PRIMARY); shape_text(sp, [("成员", 13, True, WHITE)])
sp = rect(s, 2.4, 1.5, 1.8, 0.55, PRIMARY); shape_text(sp, [("角色", 13, True, WHITE)])
sp = rect(s, 4.2, 1.5, 5.6, 0.55, PRIMARY); shape_text(sp, [("负责模块", 13, True, WHITE)])
sp = rect(s, 9.8, 1.5, 2.8, 0.55, PRIMARY); shape_text(sp, [("提交记录", 13, True, WHITE)])
y = 2.1
for i, (a, b, c, d) in enumerate(rows):
    bg = LIGHT if i % 2 == 0 else GRAY
    for x, w, t, bold in [(0.7, 1.7, a, True), (2.4, 1.8, b, False), (4.2, 5.6, c, False), (9.8, 2.8, d, False)]:
        sp = rect(s, x, y, w, 0.62, bg)
        shape_text(sp, [(t, 12.5, bold, PRIMARY if bold else TEXT)],
                   align=PP_ALIGN.CENTER if w < 3 else PP_ALIGN.LEFT)
    y += 0.68
sp = rect(s, 0.7, 5.7, 11.9, 1.0, LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [
    ("交付物：设计文档 V1.1 · 开发文档 · 测试用例 18 份 · 测试总报告 · 5 份个人实验报告 · 答辩 PPT", 13.5, True, PRIMARY),
    (".gitattributes 统一行尾消除跨平台假 diff；lib/ 依赖随仓库提供，clone 即可三平台构建运行", 12.5, False, TEXT),
])
footer(s, 12)

# ================= 13 成果与不足 =================
s = new_slide("成果与不足", "为聚焦课堂讲解与现场演示：定时提醒子系统下线、登录锁定移除、菜单重构、ConsoleUtil 瘦身")
sp = rect(s, 0.7, 1.5, 6.0, 5.0, LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [
    ("已达成", 17, True, GREEN),
    ("", 5, False, TEXT),
    ("课程全部技术要求落地", 14, False, TEXT),
    ("默认 144/144 自动化测试全绿（总 146）", 14, False, TEXT),
    ("三平台可跑 + 密码掩码输入", 14, False, TEXT),
    ("老库 v1→v3 无损升级实测通过", 14, False, TEXT),
    ("聚焦演示精简：src 7707→6534 行、53→49 文件", 13.5, False, TEXT),
    ("Main 473→307 · ConsoleUtil 345→125 · FillBlankGrading 131→159", 12.5, False, TEXT),
    ("五份文档 + 个人报告齐全", 14, False, TEXT),
    ("29 次增量提交可追溯", 14, False, TEXT),
], align=PP_ALIGN.LEFT)
sp = rect(s, 7.0, 1.5, 5.6, 5.0, GRAY, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
shape_text(sp, [
    ("不足与改进方向", 17, True, RGBColor(0xC0, 0x50, 0x00)),
    ("", 5, False, TEXT),
    ("控制台交互，无图形界面", 14, False, TEXT),
    ("知识点/连续打卡：DAO 已实现有测试，界面未开放", 13, False, TEXT),
    ("单机 SQLite，无多端同步", 14, False, TEXT),
    ("示例题为演示用，非官方真题库", 14, False, TEXT),
    ("", 5, False, TEXT),
    ("展望：Web/移动端入口", 14, True, TEXT),
    ("错题元信息做深（错因+变式题）", 14, True, TEXT),
], align=PP_ALIGN.LEFT)
footer(s, 13)

# ================= 14 致谢 =================
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, SW, SH, PRIMARY)
textbox(s, 1.2, 2.6, 11, 1.0, [("请各位老师批评指正", 40, True, WHITE)], align=PP_ALIGN.CENTER)
textbox(s, 1.2, 3.8, 11, 0.6, [("谢谢！", 24, False, RGBColor(0xBD, 0xD7, 0xEE))], align=PP_ALIGN.CENTER)
textbox(s, 1.2, 5.0, 11, 0.8, [
    ("G01 · MindFlow 考研复习系统", 15, False, RGBColor(0xBD, 0xD7, 0xEE)),
    ("github.com/dante329/MindFlow", 13, False, RGBColor(0xBD, 0xD7, 0xEE)),
], align=PP_ALIGN.CENTER)

out = os.path.join(ROOT, "G01-MindFlow考研复习系统答辩PPT.pptx")
prs.save(out)
print(f"[OK] {out}  ({os.path.getsize(out)} bytes, {len(prs.slides._sldIdLst)} slides)")
