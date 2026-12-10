#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" redraw 程序结构图 v1.2 —— 依据 src/Main.java 真实代码，对齐课堂演示版精简后的架构。
v1.2：移除已下线的复习提醒子系统（ReviewService / ReviewReminderThread / src/thread），
主菜单改为当前 5+更多 形态，补密码掩码输入模块，DbUtil 口径为共享单连接 + 全局公平锁 + ThreadLocal 事务(SAVEPOINT) + v1→v3 迁移（与组员 V2.0 一致）。
用法：python3 draw_structure.py （需 Pillow）
"""
from PIL import Image, ImageDraw, ImageFont

VERSION = "v1.2"
OUT_NAME = f"程序结构图-{VERSION}.png"

W, H = 2200, 1760
BG = (232, 244, 232)
RED = (210, 30, 30)
BLUE = (30, 80, 200)
INK = (40, 40, 40)
GRAY = (95, 95, 95)
LINE = (70, 70, 70)

FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
def f(s):
    return ImageFont.truetype(FONT, s)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)


def text(x, y, s, size=22, color=INK, anchor="mm", bold=False):
    d.text((x, y), s, font=f(size), fill=color, anchor=anchor)


def box(x1, y1, x2, y2, lines, size=21, fill="white"):
    d.rectangle([x1, y1, x2, y2], fill=fill, outline=INK, width=2)
    cy = (y1 + y2) / 2
    n = len(lines)
    for i, ln in enumerate(lines):
        text((x1 + x2) / 2, cy + (i - (n - 1) / 2) * (size + 6), ln, size)


def dashed_rect(x1, y1, x2, y2, color=RED, w=3, dash=14):
    for (a, b, c, e) in [(x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)]:
        length = abs(c - a) + abs(e - b)
        n = int(length // dash)
        for i in range(0, n, 2):
            t0, t1 = i / n, min((i + 1) / n, 1)
            d.line([a + (c - a) * t0, b + (e - b) * t0, a + (c - a) * t1, b + (e - b) * t1], fill=color, width=w)


def arrow(pts, color=LINE, w=2, dashed=False, head=True):
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if dashed:
            length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
            n = max(int(length // 10), 1)
            for k in range(0, n, 2):
                t0, t1 = k / n, min((k + 1) / n, 1)
                d.line([a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0,
                        a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1], fill=color, width=w)
        else:
            d.line([a, b], fill=color, width=w)
    if head:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        import math
        ang = math.atan2(y1 - y0, x1 - x0)
        L = 13
        p1 = (x1 - L * math.cos(ang - 0.42), y1 - L * math.sin(ang - 0.42))
        p2 = (x1 - L * math.cos(ang + 0.42), y1 - L * math.sin(ang + 0.42))
        d.polygon([ (x1, y1), p1, p2 ], fill=color)


def diamond(cx, cy, hw, hh, label):
    d.polygon([(cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)], fill="white", outline=INK, width=2)
    text(cx, cy, label, 21)


def cylinder(cx, cy, w, h):
    x1, x2 = cx - w / 2, cx + w / 2
    y1, y2 = cy - h / 2, cy + h / 2
    ry = 26
    d.rectangle([x1, y1 + ry, x2, y2 - ry], fill="white", outline="white")
    d.line([x1, y1 + ry, x1, y2 - ry], fill=INK, width=2)
    d.line([x2, y1 + ry, x2, y2 - ry], fill=INK, width=2)
    d.ellipse([x1, y1, x2, y1 + 2 * ry], fill="white", outline=INK, width=2)
    d.arc([x1, y2 - 2 * ry, x2, y2], 0, 180, fill=INK, width=2)
    text(cx, cy - 24, "SQLite", 22)
    text(cx, cy + 4, "mindflow.db", 20)
    text(cx, cy + 30, "（9 张表）", 19)
    text(cx, cy + 54, "schema v3", 17)


# ---------- 标题 ----------
text(W / 2, 42, f"MindFlow 考研备考复习系统 · 程序结构图（依据 src/Main.java 真实代码绘制 · {VERSION} 修订）", 32)

# ---------- 分层边界 ----------
dashed_rect(150, 260, 960, 1440)
text(170, 292, "表现层（Main.java 控制台）", 26, RED, anchor="lm")
dashed_rect(1040, 330, 1500, 1280)
text(1270, 356, "业务逻辑层（Service 单例）", 26, RED)
dashed_rect(1580, 430, 1880, 1000)
text(1730, 458, "数据访问层 DAO", 26, RED)

# ---------- 用户 ----------
d.polygon([(30, 950), (60, 905), (120, 905), (150, 950), (120, 995), (60, 995)], fill="white", outline=INK, width=2)
text(90, 950, "用户", 24)

# ---------- 认证菜单 ----------
text(245, 400, "认证菜单", 24, BLUE, anchor="lm")
d.line([230, 210, 230, 1400], fill=LINE, width=2)
box(260, 470, 460, 540, ["注册新账号"])
box(260, 900, 460, 970, ["登录"])
box(260, 1330, 460, 1400, ["退出程序"])
for y in (505, 935, 1365):
    d.line([230, y, 260, y], fill=LINE, width=2)
arrow([(150, 950), (200, 950), (200, 935), (260, 935)])

# ---------- 注册判定 ----------
arrow([(360, 470), (360, 330), (470, 330)])
text(375, 400, "UserService.register()", 18, GRAY, anchor="lm")
diamond(560, 330, 90, 50, "注册成功")
arrow([(560, 280), (560, 210), (230, 210)], head=False)  # 否 → 认证菜单
text(585, 226, "否（回认证菜单）", 18, GRAY, anchor="lm")
arrow([(560, 380), (560, 410), (650, 410)])
text(575, 398, "是 / 自动登录", 18, GRAY, anchor="lm")

# ---------- 登录判定 ----------
arrow([(460, 935), (470, 935)])
diamond(560, 935, 90, 50, "登录成功")
text(560, 998, "UserService.login()", 18, GRAY)
text(560, 1019, "PBKDF2 校验", 18, GRAY)
arrow([(560, 885), (560, 850), (230, 850)], head=False)  # 否 → 认证菜单
text(400, 830, "否（回认证菜单）", 18, GRAY)
arrow([(650, 935), (650, 935)], head=False)
d.line([640, 935, 650, 935], fill=LINE, width=2)
text(640, 905, "是", 18, GRAY, anchor="rm")

# ---------- 主菜单（当前真实形态：5 项 + 更多子菜单） ----------
text(780, 412, "主菜单", 24, BLUE)
d.line([650, 410, 650, 1160], fill=LINE, width=2)
menus = ["刷题", "错题本", "每日计划", "学习统计", "更多·题库管理",
         "更多·科目管理", "更多·账号管理", "更多·导出报告", "更多·退出登录", "退出程序"]
centers = []
for i, m in enumerate(menus):
    y1 = 430 + i * 72
    box(660, y1, 900, y1 + 58, [m], 20)
    d.line([650, y1 + 29, 660, y1 + 29], fill=LINE, width=2)
    centers.append(y1 + 29)

# 退出登录 → 认证菜单（虚线回流）
arrow([(660, centers[8]), (230, centers[8])], dashed=True, head=True)
text(330, centers[8] + 25, "logout() 回认证菜单", 18, GRAY)

# ---------- 业务层 ----------
svc = [
    (375, 455, ["用户服务 UserService", "注册 / 登录 / 改密 / 资料"]),
    (485, 565, ["答题服务 QuizService", "随机·未做·题型·重做 判分(策略)"]),
    (595, 675, ["题库·科目服务", "Question / SubjectService"]),
    (705, 785, ["样本数据 SampleDataService", "空库首次登录导入 121 道示例题"]),
    (815, 895, ["每日计划 PlanService", "今日目标 / 进度 / 考试倒计时"]),
    (925, 1005, ["学习统计 StatisticsService", "面板 / 最近20条 / CSV 导出"]),
    (1035, 1115, ["错题本服务 WrongBookService", "查看 / 标记已掌握 / 重做跳过"]),
    (1145, 1245, ["密码安全输入 MaskedPassword", "+ PasswordDialog（util 工具）", "终端星号 / IDEA 弹框 / 无头报错"]),
]
for y1, y2, lines in svc:
    box(1080, y1, 1460, y2, lines, 20)

# 菜单 → 服务
routes = [
    (centers[0], 980, 525),   # 刷题 → Quiz
    (centers[1], 940, 1075),  # 错题本 → WrongBook
    (centers[2], 960, 855),   # 每日计划 → Plan
    (centers[3], 1020, 965),  # 学习统计 → Statistics
    (centers[4], 1000, 635),  # 更多▸题库 → Question/Subject
    (centers[5], 990, 650),   # 更多▸科目 → Subject
    (centers[6], 950, 425),   # 更多▸账号管理 → User
    (centers[7], 1030, 985),  # 更多▸导出报告 → Statistics.exportReport
]
for ym, xe, ys in routes:
    arrow([(900, ym), (xe, ym), (xe, ys), (1080, ys)])

# 注册 → UserService / SampleDataService（ trunk x1068 ）
arrow([(460, 505), (480, 505), (480, 250), (1068, 250), (1068, 395), (1080, 395)])
arrow([(1068, 250), (1068, 745), (1080, 745)], head=True)
text(1084, 691, "登录后导入", 13, GRAY, anchor="lm")

# 登录/注册 → 密码掩码输入（ConsoleUtil.readPassword 三环境自适应）
arrow([(650, 1160), (650, 1255), (1070, 1255), (1070, 1195), (1080, 1195)])
text(640, 1240, "readPassword() 掩码输入", 18, GRAY, anchor="rm")

# 错题本「重做错题」→ QuizService.redoWrongQuestions（跨服务调用，虚线，trunk x1048）
arrow([(1080, 1095), (1048, 1095), (1048, 545), (1080, 545)], dashed=True)
text(1075, 1130, "重做错题", 14, GRAY, anchor="lm")

# ---------- DAO ----------
box(1620, 490, 1840, 570, ["BaseDao 模板", "JDBC 通用流程"], 20)
box(1620, 640, 1840, 740, ["各实体 Dao", "User/Question/", "AnswerRecord…"], 19)
box(1600, 810, 1860, 910, ["DbUtil 共享连接+公平锁", "ThreadLocal 事务(SAVEPOINT)", "v1→v3 增量迁移"], 16)
arrow([(1730, 570), (1730, 640)])
arrow([(1730, 740), (1730, 810)])
arrow([(1500, 800), (1580, 800)])
text(1540, 780, "调用", 18, GRAY)
cylinder(2030, 800, 180, 210)
arrow([(1880, 800), (1940, 800)])
text(1910, 780, "读写", 18, GRAY)

# ---------- 退出路径 ----------
arrow([(780, 1136), (780, 1150), (930, 1150), (930, 1520), (1040, 1520)])
arrow([(360, 1400), (360, 1520), (930, 1520)], head=False)
box(1040, 1470, 1420, 1570, ["程序结束：main() finally", "无后台线程需要停止"], 21)
arrow([(1420, 1520), (1500, 1520)])
box(1500, 1470, 1930, 1570, ["DbUtil.shutdown()（幂等）", "关闭共享连接 / 再访问自动重连"], 20)

# ---------- 图例与修订说明 ----------
text(150, 1630, "图例：红色虚线框 = 分层边界（表现层 → 业务层 → 数据层，单向依赖）；菱形 = 条件判断；虚线箭头 = 退出登录回流 / 跨服务调用；圆柱 = 本地数据库", 20, GRAY, anchor="lm")
text(150, 1680, f"{VERSION} 修正：① 复习提醒子系统整体下线（ReviewService/守护线程已删），复习由错题本驱动：答错原子 UPSERT 累计错次、标记已掌握后重做跳过", 20, RED, anchor="lm")
text(150, 1716, "② 主菜单改为 5 项+更多；密码输入三环境自适应掩码  ③ 退出仅 main() finally 调 DbUtil.shutdown()（幂等）  ④ 答题记录与错题更新同一事务（QuizService→WrongQuestionDao.addOrUpdate）", 20, RED, anchor="lm")

img.save(OUT_NAME)
print(f"[OK] {OUT_NAME}", img.size)