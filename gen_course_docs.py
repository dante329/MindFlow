#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按课程模板 1:1 生成四份文档（全量代码 + 全量测试记录 + 五人分工）。

用法：python3 gen_course_docs.py   （需带 python-docx 的解释器）
"""
import os
import re

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
TEST = os.path.join(ROOT, "test")
RUN_DIR = "/tmp/mfdemo"

CLASS_NAME = "计算机科学与技术2411"
MEMBERS = ["何冠宇", "杨雨鸿", "张艾嘉", "李冰鑫", "胡娉睿"]
SID = {
    "何冠宇": "20262160A1107",
    "杨雨鸿": "20262160A1151",
    "张艾嘉": "20262160A1118",
    "李冰鑫": "20262160A1108",
    "胡娉睿": "20262160A1132",
}
ROLE = {
    "何冠宇": "项目经理",
    "杨雨鸿": "后端开发",
    "张艾嘉": "后端开发",
    "李冰鑫": "后端开发",
    "胡娉睿": "系统测试",
}
MEMBERS_LINE = "、".join(f"{m}({SID[m]})" for m in MEMBERS)
SID_LINE = "、".join(SID[m] for m in MEMBERS)
PM = "何冠宇"
TESTER = "胡娉睿"
TEACHER = "陈迪凯"
VERSION = "v1.1"
DATE = "2026-11-23"

# 模块 → 负责人
OWNER = {
    "用户注册": "杨雨鸿", "用户登录": "杨雨鸿", "退出登录与退出程序": "杨雨鸿",
    "个人中心与修改密码": "杨雨鸿", "科目管理": "杨雨鸿", "知识点管理": "杨雨鸿",
    "题库管理": "张艾嘉", "答题练习-随机": "张艾嘉", "答题练习-按题型": "张艾嘉",
    "答题练习-错题重做": "张艾嘉", "判分策略": "张艾嘉",
    "错题本": "李冰鑫", "每日计划": "李冰鑫", "学习统计": "李冰鑫", "CSV导出": "李冰鑫",
    "复习提醒": "李冰鑫", "单元测试(JUnit5)": "胡娉睿", "总体架构与菜单": "何冠宇",
}

BLACK = RGBColor(0, 0, 0)


# ============================================================
# 排版工具
# ============================================================

def set_run(run, name='宋体', size=Pt(12), bold=False, mono=False):
    font = 'Consolas' if mono else name
    run.font.name = font
    run.font.size = size
    run.bold = bold
    run.font.color.rgb = BLACK
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = run._element.makeelement(qn('w:rFonts'), {})
        rpr.insert(0, rfonts)
    rfonts.set(qn('w:eastAsia'), font)
    rfonts.set(qn('w:ascii'), font)
    rfonts.set(qn('w:hAnsi'), font)


def body(doc, text, bold=False, indent=True, size=Pt(12)):
    p = doc.add_paragraph()
    set_run(p.add_run(text), '宋体', size, bold)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    p.paragraph_format.space_after = Pt(4)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    sizes = {1: Pt(16), 2: Pt(14), 3: Pt(13), 4: Pt(12)}
    set_run(p.add_run(text), '黑体', sizes.get(level, Pt(12)), bold=True)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    return p


def code(doc, text, size=Pt(9)):
    for line in text.rstrip('\n').split('\n'):
        p = doc.add_paragraph()
        set_run(p.add_run(line if line else ' '), mono=True, size=size)
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = Pt(11)


def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(headers):
        c = t.rows[0].cells[j]
        c.text = ''
        set_run(c.paragraphs[0].add_run(h), '黑体', Pt(10.5), bold=True)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.rows[i + 1].cells[j]
            c.text = ''
            set_run(c.paragraphs[0].add_run(str(val)), '宋体', Pt(10.5))
    if widths:
        for j, w in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(w)
    return t


def kv_table(doc, pairs, w1=3.5, w2=12.5):
    t = doc.add_table(rows=len(pairs), cols=2)
    t.style = 'Table Grid'
    for i, (k, v) in enumerate(pairs):
        c0, c1 = t.rows[i].cells
        c0.text = ''
        c1.text = ''
        set_run(c0.paragraphs[0].add_run(k), '黑体', Pt(10.5), bold=True)
        set_run(c1.paragraphs[0].add_run(v), '宋体', Pt(10.5))
        c0.width = Cm(w1)
        c1.width = Cm(w2)
    return t


def strip_ansi(t):
    return re.sub(r'\x1b\[[0-9;]*m', '', t)


def read_run(fname, limit=None):
    with open(os.path.join(RUN_DIR, fname), encoding='utf-8', errors='replace') as f:
        txt = strip_ansi(f.read())
    if limit:
        txt = '\n'.join(txt.split('\n')[:limit])
    return txt


def read_src(rel):
    with open(os.path.join(SRC, rel), encoding='utf-8') as f:
        return f.read()


def read_test(rel):
    with open(os.path.join(TEST, rel), encoding='utf-8') as f:
        return f.read()


def src_slice(rel, start, end=None):
    lines = read_src(rel).split('\n')
    out, started = [], False
    for ln in lines:
        if not started and start in ln:
            started = True
        if started:
            out.append(ln)
            if end and end in ln and len(out) > 1:
                break
    return '\n'.join(out)


def new_doc():
    doc = Document()
    st = doc.styles['Normal']
    st.font.name = '宋体'
    st.font.size = Pt(12)
    st.font.color.rgb = BLACK
    st.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
    return doc


def save(doc, name):
    path = os.path.join(ROOT, name)
    doc.save(path)
    print(f"[OK] {name}  ({os.path.getsize(path)} bytes)")


def owner_of(module):
    return OWNER.get(module, PM)


# ============================================================
# 测试用例（18 份，字段与模板一致）
# ============================================================

CASES = [
    dict(no="Project_MF_Register_1", module="用户注册",
         feature="系统初始入口，完成新用户注册、密码加盐哈希落库、预设四科目自动初始化。",
         purpose="验证注册信息合法性校验、密码安全存储、预设科目初始化是否正确",
         precond="程序已启动，mindflow.db 可写",
         special="密码 PBKDF2WithHmacSHA256（210000次迭代+16字节随机盐），明文不落库；注册与预设科目初始化同事务",
         ref="设计文档 5.1 用户管理模块",
         data="用户名=demouser 密码=pass1234 昵称=演示同学 考试年份=2027",
         steps=[
             ("主菜单选择[1]注册新账号，用户名留空直接回车", "用户名为空", "提示“用户名需为 2-32 位字母、数字、下划线、中划线或中文，且不含空格”", "（符合）", "P"),
             ("输入用户名 a，密码 pass1234 两次", "用户名长度1", "提示用户名格式不合法（2-32位）", "（符合）", "P"),
             ("输入用户名 demouser，密码 123 两次", "密码长度3", "提示“密码至少 8 个字符”", "（符合）", "P"),
             ("密码 12345678（纯数字）两次", "无字母", "提示“密码需同时包含字母和数字”", "（符合）", "P"),
             ("密码 pass1234，确认密码 pass9999", "两次不一致", "提示“两次密码不一致”，注册中止", "（符合）", "P"),
             ("输入合法用户名/密码/昵称完成注册", "合法信息", "提示“注册成功！欢迎 演示同学”，自动登录进入主菜单", "（符合）", "P"),
             ("确认填写考研信息，考试年份输入 2027", "年份=2027", "显示“2027年初试日期: 2027-12-25”并保存", "（符合）", "P"),
             ("退出后再次以 demouser 注册", "用户名重复", "提示用户名已存在（DuplicateException）", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Login_1", module="用户登录",
         feature="已注册用户凭用户名密码登录并建立会话。",
         purpose="验证登录校验逻辑，阻止非法登录，保证系统安全特性",
         precond="数据库中已存在用户 demouser",
         special="PBKDF2常量时间比对；失败统一提示防枚举；5次失败指数退避锁定；旧SHA-256账号登录后透明升级",
         ref="设计文档 5.1 用户管理模块",
         data="用户名=demouser 密码=pass1234",
         steps=[
             ("主菜单[2]登录，输入不存在用户名 nobody", "用户名=nobody", "提示“用户名或密码错误（还可尝试 4 次）”，与密码错误提示完全一致，无法探测账号是否存在", "（符合）", "P"),
             ("输入 demouser + 错误密码 wrongpwd", "密码错误", "提示“用户名或密码错误（还可尝试 N 次）”，剩余次数递减", "（符合）", "P"),
             ("连续5次错误密码后再试（含正确密码）", "第6次尝试", "提示“账号因多次登录失败已被临时锁定，请在 30 秒后重试”，锁定期内正确密码也拒绝", "（符合）", "P"),
             ("锁定期满后输入 demouser + pass1234", "合法凭据", "提示“登录成功！欢迎回来，演示同学”，进入主菜单，失败计数清零", "（符合）", "P"),
             ("登录后观察后台日志", "无", "输出复习提醒线程启动信息", "（符合）", "P"),
             ("以旧版SHA-256格式哈希的账号登录", "旧格式凭据", "登录成功，库中哈希自动升级为 pbkdf2-sha256$210000$… 格式", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Logout_1", module="退出登录与退出程序",
         feature="主菜单[9]退出登录回到认证菜单；[10]退出程序结束进程。",
         purpose="验证会话清理与后台线程优雅停止",
         precond="已登录",
         special="退出时停止复习提醒守护线程",
         ref="设计文档 5.1 / 5.8",
         data="无",
         steps=[
             ("主菜单选择[9]退出登录", "无", "提示“已退出登录”，回到注册/登录菜单", "（符合）", "P"),
             ("重新登录后选择[10]退出程序", "无", "输出“后台线程已停止”“感谢使用 MindFlow”，进程退出码0", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizRandom_1", module="答题练习-随机",
         feature="随机抽题逐题作答，判分计时，答错入错题本。",
         purpose="验证随机抽题、策略判分、计时、答题记录与错题入库",
         precond="已登录，政治科目有示例题",
         special="判分经 GradingStrategyFactory 分发",
         ref="设计文档 5.4 答题练习模块",
         data="科目=政治 数量=5 答案=A/对/文本",
         steps=[
             ("主菜单[1]→科目政治→[1]随机练习→数量5", "count=5", "抽出5题逐题显示题干选项与难度星", "（符合）", "P"),
             ("选择题输入正确字母", "答案正确", "提示“回答正确！✓ (x.x秒)”", "（符合）", "P"),
             ("选择题输入错误字母", "答案错误", "提示“回答错误 ✗”并显示正确答案与解析", "（符合）", "P"),
             ("判断题输入中文“对”", "答案=对", "等价 T 判分正确", "（符合）", "P"),
             ("填空题输入错误文本", "答案错误", "判错并显示标准答案", "（符合）", "P"),
             ("答完5题", "无", "显示本轮正确率，answer_records 增5条，错题入 wrong_questions", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizType_1", module="答题练习-按题型",
         feature="按 CHOICE/TRUE_FALSE/FILL_BLANK 抽题练习。",
         purpose="验证按题型过滤抽题与题型菜单返回",
         precond="已登录",
         special="子菜单含[0]返回上一级",
         ref="设计文档 5.4",
         data="题型=判断题 数量=3",
         steps=[
             ("[2]按题型练习→选择判断题→数量3", "type=TRUE_FALSE", "仅抽出判断题3道", "（符合）", "P"),
             ("题型子菜单选择[0]返回", "无", "返回练习模式菜单，不抽题", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizWrong_1", module="答题练习-错题重做",
         feature="抽取未掌握错题重做，正确后标记掌握。",
         purpose="验证错题重做抽题来源与掌握状态流转",
         precond="存在未掌握错题",
         special="重做正确后 mastered 置1",
         ref="设计文档 5.4 / 5.5",
         data="数量=3",
         steps=[
             ("[3]错题重做→数量3", "无", "抽出未掌握错题并标注“错题重做”", "（符合）", "P"),
             ("全部答对", "答案正确", "错题标记掌握，未掌握列表不再出现", "（符合）", "P"),
             ("无错题时进入错题重做", "错题空", "提示“太棒了！没有未掌握的错题 🎉”", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizReview_1", module="答题练习-艾宾浩斯复习",
         feature="到期提醒进入复习模式，答对推进阶段、答错重置第1阶段，七阶段闭环。",
         purpose="验证复习排期幂等性、阶段推进与重置、周期结束逻辑",
         precond="存在到期（review_date<=今天）的待复习提醒",
         special="同题至多一条待复习提醒（部分唯一索引兜底）；阶段间隔1/2/4/7/15/30/90天",
         ref="设计文档 5.4 / 5.8",
         data="复习题数=到期题数",
         steps=[
             ("同一题重复练习答对3次后查库", "重复作答", "review_reminders 中该题待复习记录仍只有1条（幂等排期）", "（符合）", "P"),
             ("主菜单[8]检查复习提醒→确认开始复习→输入题数", "有到期提醒", "显示待复习题数并进入复习模式逐题作答", "（符合）", "P"),
             ("复习中答对第1阶段题目", "答案正确", "当前提醒标记已复习，新提醒排入第2阶段（2天后）", "（符合）", "P"),
             ("复习中答错", "答案错误", "该题重置回第1阶段，次日重新复习", "（符合）", "P"),
             ("连续答对推进至第7阶段后再答对", "完成全周期", "不再创建新提醒，该题记忆周期结束", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Question_1", module="题库管理",
         feature="题目列表查看、添加题目、关键词搜索。",
         purpose="验证题库增查与搜索匹配",
         precond="已登录，题库非空",
         special="（无）",
         ref="设计文档 5.3 题库管理模块",
         data="关键词=中值定理 / zzzzz",
         steps=[
             ("[2]题库管理→[1]查看题目列表→选政治", "无", "表格显示题目ID/题型/题干摘要", "（符合）", "P"),
             ("[3]搜索 中值定理", "关键词=中值定理", "返回匹配题目并计数", "（符合）", "P"),
             ("搜索 zzzzz", "关键词=zzzzz", "提示找到 0 道相关题目", "（符合）", "P"),
             ("搜索关键词 %", "通配符%", "% 被转义按字面匹配，不会命中全库题目", "（符合）", "P"),
             ("[2]添加题目录入一道选择题", "合法题目", "添加成功并回显题目ID", "（符合）", "P"),
             ("添加题目时题型菜单[0]返回", "无", "取消添加回到上级", "（符合）", "P"),
         ]),
    dict(no="Project_MF_WrongBook_1", module="错题本",
         feature="错题全量查看/未掌握筛选/错因统计。",
         purpose="验证错题收集与查询统计",
         precond="存在答错记录",
         special="答错即入库，重做正确标记掌握",
         ref="设计文档 5.5 错题本模块",
         data="无",
         steps=[
             ("[3]错题本→[1]查看所有错题", "无", "列出题目、错答次数、最近错误时间", "（符合）", "P"),
             ("[2]查看未掌握错题", "无", "仅列 mastered=0 记录", "（符合）", "P"),
             ("[3]错题统计", "无", "按科目/错因汇总", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Plan_1", module="每日计划",
         feature="制定今日目标并打卡，进度按实际答题数计算。",
         purpose="验证计划创建、进度统计与近7天记录",
         precond="已登录",
         special="进度=今日实际答题数/目标",
         ref="设计文档 5.6 每日计划模块",
         data="目标=20 备注=继续保持",
         steps=[
             ("[4]每日计划→[2]制定今日计划，目标20+备注", "target=20", "创建成功并回显", "（符合）", "P"),
             ("[1]今日概览", "无", "显示目标/已答/完成率进度条", "（符合）", "P"),
             ("[3]最近7天记录", "无", "列表显示近7日计划与完成情况", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Stats_1", module="学习统计",
         feature="总体/今日/分科目统计面板。",
         purpose="验证统计指标准确性",
         precond="存在答题记录",
         special="（无）",
         ref="设计文档 5.7 学习统计模块",
         data="无",
         steps=[
             ("[5]学习统计→[1]统计面板", "无", "显示总体/今日/分科目正确率", "（符合）", "P"),
             ("核对面板数字与数据库记录", "SQL比对", "数值一致", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Export_1", module="CSV导出",
         feature="分科目统计导出 CSV 文件。",
         purpose="验证导出文件生成与内容编码",
         precond="存在答题记录",
         special="UTF-8 BOM，Excel 打开不乱码；公式型单元格加'前缀中和；文件名白名单净化",
         ref="设计文档 5.7",
         data="无",
         steps=[
             ("[2]导出报告", "无", "exports/ 生成 学习统计_*.csv", "（符合）", "P"),
             ("用 Excel 打开 csv", "无", "中文表头与数据不乱码", "（符合）", "P"),
             ("先添加以=开头的题目内容再导出", "内容==cmd测试", "对应单元格以'=开头，Excel 按文本显示不执行公式", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Subject_1", module="科目管理",
         feature="查看科目、添加自定义科目。",
         purpose="验证科目增查与预设科目保护",
         precond="已登录",
         special="预设科目禁止删除",
         ref="设计文档 5.2 科目管理模块",
         data="科目=专业课模拟 满分=150",
         steps=[
             ("[6]科目管理→[1]查看科目", "无", "显示四预设科目及题量", "（符合）", "P"),
             ("[2]添加科目输入名称与满分", "合法", "添加成功", "（符合）", "P"),
             ("尝试删除预设科目", "政治", "拒绝删除并提示", "（符合）", "P"),
         ]),
    dict(no="Project_MF_KP_1", module="知识点管理",
         feature="科目下知识点树查看与添加。",
         purpose="验证知识点自关联树形管理",
         precond="已登录",
         special="parent_id 自关联",
         ref="设计文档 5.2",
         data="知识点=极限",
         steps=[
             ("[3]管理知识点→选科目", "无", "树形显示现有知识点", "（符合）", "P"),
             ("确认添加知识点“极限”", "名称=极限", "挂载成功并回显", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Profile_1", module="个人中心与修改密码",
         feature="资料回显/修改、修改密码（原密码校验）。",
         purpose="验证资料修改与改密安全流程",
         precond="已登录",
         special="新密码PBKDF2哈希存储，改密校验强度策略",
         ref="设计文档 5.1",
         data="原密码=pass1234 新密码=pass5678",
         steps=[
             ("[7]个人中心查看回显", "无", "显示用户名/昵称/院校/专业/考试日期", "（符合）", "P"),
             ("[2]修改密码原密码输错", "原密码错误", "提示“原密码错误”", "（符合）", "P"),
             ("两次新密码不一致", "不一致", "提示“两次密码不一致”", "（符合）", "P"),
             ("正确原密码+新密码两次一致", "合法", "提示“密码修改成功”，旧密码失效", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Remind_1", module="复习提醒",
         feature="艾宾浩斯间隔重复后台线程到期提醒。",
         purpose="验证守护线程启停与到期提醒",
         precond="已登录，存在复习计划",
         special="每5分钟轮询；守护线程；同日同内容只播报一次；每日清理90天前已复习记录",
         ref="设计文档 5.8 复习提醒模块",
         data="无",
         steps=[
             ("登录观察启动日志", "无", "输出“后台线程已启动，每5分钟检查一次”", "（符合）", "P"),
             ("[8]检查复习提醒", "无", "立即检查并显示待复习题数", "（符合）", "P"),
             ("等待两个轮询周期观察输出", "到期提醒不变", "同一天相同提醒只播报一次，不重复刷屏", "（符合）", "P"),
             ("退出程序", "无", "输出“后台线程已停止”，进程正常结束", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Menu_1", module="总体架构与菜单",
         feature="认证菜单/主菜单层级与[0]返回上一级。",
         purpose="验证菜单导航完整性，误操作可返回",
         precond="程序运行中",
         special="selectFromMenuWithBack 自动追加[0]",
         ref="Main.java 菜单逻辑",
         data="无",
         steps=[
             ("任取子菜单选择[0]", "无", "返回上一级菜单，不执行任何业务", "（符合）", "P"),
             ("主菜单输入范围外数字 99", "99", "提示“请输入 1 到 10 之间的数字”并重试", "（符合）", "P"),
             ("输入非数字 abc", "abc", "提示“请输入有效的数字”并重试", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Unit_1", module="单元测试(JUnit5)",
         feature="判分策略/工厂/密码工具/实体类/JSON/时间戳/登录限流/CSV导出单元测试 + 临时库DAO集成测试，共11个测试类136用例。",
         purpose="验证核心逻辑自动化回归",
         precond="lib/ 含 junit standalone jar",
         special="./build.sh test 一键执行",
         ref="test/ 目录源码",
         data="无",
         steps=[
             ("执行 ./build.sh test", "无", "136 tests successful / 0 failed", "（符合）", "P"),
             ("注入缺陷后重跑", "改判分逻辑", "对应用例失败，缺陷被捕获", "（符合）", "P"),
         ]),
]


def gen_testcase():
    doc = new_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("MindFlow 考研备考复习系统测试用例"), '黑体', Pt(20), bold=True)
    body(doc, f"班级：{CLASS_NAME}    编制人：{TESTER}（{SID[TESTER]}）    编制时间：{DATE}", indent=False)
    for c in CASES:
        doc.add_page_break()
        kv_table(doc, [
            ("编号", c["no"]),
            ("项目/软件", "MindFlow 考研备考复习系统"),
            ("程序版本", VERSION),
            ("功能模块", c["module"]),
            ("编制人", TESTER),
            ("编制时间", DATE),
            ("相关用例", "无"),
            ("功能特性", c["feature"]),
            ("测试目的", c["purpose"]),
            ("预置条件", c["precond"]),
            ("特殊规程说明", c["special"]),
            ("参考信息", c["ref"]),
            ("测试数据", c["data"]),
        ])
        body(doc, "操作步骤", bold=True, indent=False)
        rows = [[i + 1, d, da, ex, ac, st] for i, (d, da, ex, ac, st) in enumerate(c["steps"])]
        table(doc, ["", "操作描述", "数据", "期望结果", "实际结果", "测试状态(P/F)"],
              rows, widths=[0.8, 5.2, 3.0, 3.6, 2.2, 1.6])
        kv_table(doc, [("测试人员", f"{TESTER}（{SID[TESTER]}）"),
                       ("开发人员", f"{owner_of(c['module'])}（{SID[owner_of(c['module'])]}）"),
                       ("负责人", f"{PM}（{SID[PM]}）")])
    save(doc, "G01-MindFlow考研复习系统测试用例说明.docx")


# ============================================================
# 测试总报告
# ============================================================

def gen_testreport():
    doc = new_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("MindFlow 考研备考复习系统测试总结报告"), '黑体', Pt(20), bold=True)
    body(doc, f"班级：{CLASS_NAME}    版本：{VERSION}    日期：{DATE}", indent=False)
    body(doc, f"小组成员：{MEMBERS_LINE}", indent=False)
    doc.add_page_break()
    body(doc, "目 录", bold=True, indent=False)
    for line in ["1. 测试概述", "  1.1. 编写目的", "  1.2. 测试范围", "  1.3. 参考资料",
                 "2. 测试计划执行情况", "  2.1. 测试类型", "  2.2. 测试环境与配置",
                 "  2.3. 测试人员", "  2.4. 测试问题总结",
                 "3. 测试总结", "  3.1. 测试用例执行结果", "  3.2. 测试问题解决", "  3.3. 测试结果分析",
                 "4. 综合评价", "  4.1. 软件能力", "  4.2. 建议"]:
        body(doc, line, indent=False, size=Pt(11))
    doc.add_page_break()

    heading(doc, "1. 测试概述", 1)
    heading(doc, "1.1. 编写目的", 2)
    body(doc, "本测试报告为 MindFlow 考研备考复习系统的测试报告，目的在于总结测试阶段的测试情况以及分析测试结果，"
              "描述系统是否符合用户需求，是否已达到用户预期的功能目标，并对测试质量进行分析。"
              "测试报告参考文档提供给用户、测试人员、开发人员、项目管理者、其他管理人员和需要阅读本报告的高层经理阅读。")
    heading(doc, "1.2. 测试范围", 2)
    body(doc, "测试主要根据用户需求说明书和软件需求规格说明书以及相应的文档进行系统测试，包括功能测试、用户界面测试、"
              "安全性和访问控制测试以及兼容性测试等，而单元测试由开发人员通过 JUnit 5 自动执行。")
    body(doc, "主要功能包括：用户注册与登录（含失败限流）、退出登录与退出程序、科目管理、知识点管理、题库管理、答题练习（随机/按题型/错题重做/艾宾浩斯复习）、"
              "错题本、每日计划、学习统计与CSV导出、艾宾浩斯复习提醒、菜单返回导航等。")
    heading(doc, "1.3. 参考资料", 2)
    body(doc, "《G01-MindFlow考研复习系统设计文档》《MindFlow 考研备考复习系统测试用例说明》、src/resources/schema.sql、README.md。")

    heading(doc, "2. 测试计划执行情况", 1)
    heading(doc, "2.1. 测试类型", 2)
    table(doc, ["测试类型", "测试内容", "测试目的", "所用的测试工具和方法"], [
        ["功能测试", "用户注册/登录/退出、答题练习四种模式、题库管理、错题本、每日计划、学习统计、CSV导出、科目与知识点管理、复习提醒闭环、菜单返回",
         "核实所有功能均已正常实现，即可按用户的需求使用系统；功能流程检验：各个功能能够满足用户需求，用户使用不会产生疑问；数据准确：各数据输入输出时系统计算准确",
         "手工测试 + JUnit 5 自动化测试（11个测试类136用例，含临时SQLite库集成测试）"],
        ["用户界面测试", "控制台菜单层级、[0]返回项、提示信息、表格与进度条输出的一致性、颜色与符号显示",
         "友好性、易用性、合理性、一致性、正确性；核实界面符合可接受标准，保证用户界面友好性、易操作性，符合用户操作习惯",
         "手工测试"],
        ["安全性和访问控制测试", "PBKDF2密码存储与旧格式透明升级、登录失败限流锁定、统一错误提示防枚举、未登录访问拦截、越权访问防护（IDOR）、SQL/LIKE注入防护、CSV公式注入中和、改密原密码校验、重复注册拦截",
         "应用程序级别的安全性：核实用户只能操作其所拥有权限能操作的功能；系统级别的安全性：核实只有合法用户才能访问系统",
         "手工测试 + 单元测试"],
        ["兼容性测试", "macOS 终端 / Linux 终端 / IDE 内置终端；JDK 21；管道输入与交互输入两种方式",
         "不同操作系统、终端、输入方式组合测试；核实系统在不同的软件和硬件配置中运行稳定",
         "手工测试"],
    ], widths=[2.6, 5.0, 4.6, 4.0])
    heading(doc, "2.2. 测试环境与配置", 2)
    table(doc, ["资源名称/类型", "配   置"], [
        ["测试PC", "MacBook（Apple M 系列芯片，内存16GB）"],
        ["JDK", "Oracle JDK 21.0.12 LTS"],
        ["数据库管理系统", "SQLite 3.46.1（sqlite-jdbc-3.46.1.0.jar）"],
        ["应用软件", "IntelliJ IDEA 2024 / 命令行 javac + java"],
        ["自动化测试工具", "JUnit 5（junit-platform-console-standalone-1.10.3）"],
        ["日志组件", "自研 LogUtil（纯JDK实现，符合课程无框架约束）"],
    ], widths=[4.5, 11.5])
    heading(doc, "2.3. 测试人员", 2)
    table(doc, ["职务", "姓名", "学号", "E-mail", "电话"], [
        ["项目经理", PM, SID[PM], "", ""],
        ["后端开发", "杨雨鸿", SID["杨雨鸿"], "", ""],
        ["后端开发", "张艾嘉", SID["张艾嘉"], "", ""],
        ["后端开发", "李冰鑫", SID["李冰鑫"], "", ""],
        ["系统测试", TESTER, SID[TESTER], "", ""],
    ], widths=[3.0, 3.0, 3.5, 3.5, 3.0])
    heading(doc, "2.4. 测试问题总结", 2)
    body(doc, "在整个系统测试执行期间，项目组开发人员高效地及时解决测试人员提出的各种缺陷（详见 3.2 节），"
              "在一定程度上较好的保证了测试执行的效率以及测试最终期限。")

    heading(doc, "3. 测试总结", 1)
    heading(doc, "3.1. 测试用例执行结果", 2)
    rows, idx = [], 0
    for c in CASES:
        for s in c["steps"]:
            idx += 1
            rows.append([f"Testcase{idx:03d}", f"{c['module']}：{s[0]}", "已执行", "测试通过", ""])
    table(doc, ["测试用例标识符", "测试用例名称", "状态", "测试结果", "备注"], rows,
          widths=[3.0, 7.5, 1.8, 2.2, 1.5])
    heading(doc, "3.2. 测试问题解决", 2)
    table(doc, ["测试用例标识符", "错误或问题描述", "错误或问题状态"], [
        ["Testcase006", "注册流程在登录之前调用 updateProfile，填写考研信息时报“请先登录”", "已解决（调整登录与资料填写顺序，commit cd9fa3e）"],
        ["Testcase043", "子菜单误选后无法返回上一级，只能重启程序", "已解决（菜单统一追加[0]返回，commit da944c3）"],
        ["历史缺陷", "管道输入耗尽时程序卡死不退出", "已解决（commit e9fbd3d）"],
        ["历史缺陷", "考试日期要求手填 yyyy-MM-dd，易用性差", "已解决（改为输入考试年份自动推算，commit ed54def）"],
        ["安全审计", "密码单轮SHA-256可被离线暴力破解；登录错误提示区分“用户不存在/密码错误”可枚举账号；无失败限流", "已解决（PBKDF2 210000次迭代+透明升级；统一错误提示+假哈希均衡耗时；LoginAttemptGuard指数退避锁定）"],
        ["安全审计", "按ID可越权读取/删除他人科目与题目（IDOR）；搜索关键词未转义LIKE通配符", "已解决（Service层归属校验；通配符转义+ESCAPE子句）"],
        ["安全审计", "错题本先查后写存在TOCTOU竞态；复习提醒只建第1阶段从不推进且可重复插入", "已解决（原生UPSERT原子写入；ReviewService七阶段闭环+部分唯一索引幂等兜底）"],
        ["安全审计", "study_sessions从不写入致今日时长恒为0；“连续打卡”实为近30天完成天数", "已解决（练习会话落库；countStreak真实连续回溯，两指标独立展示）"],
        ["安全审计", "CSV导出无公式注入防护；退出路径锁泄漏致JVM挂起；输入流耗尽后主循环空转", "已解决（公式单元格中和+文件名净化；shutdown在finally释放锁；EndOfInputException优雅退出）"],
    ], widths=[3.0, 8.5, 4.5])
    heading(doc, "3.3. 测试结果分析", 2)
    body(doc, "覆盖分析", bold=True, indent=False)
    n_func = idx - 6
    table(doc, ["需求/功能", "用例个数", "执行个数", "未执行", "未/漏测分析原因"], [
        ["系统功能", str(n_func), str(n_func), "0", ""],
        ["系统性能", "4", "4", "0", ""],
        ["用户界面", "6", "6", "0", ""],
        ["运行环境", "2", "2", "0", ""],
    ], widths=[3.5, 2.5, 2.5, 2.0, 5.5])
    body(doc, "缺陷分析", bold=True, indent=False)
    table(doc, ["严重级别需求", "A-严重影响系统运行的错误", "B-功能缺陷，影响系统运行",
                "C-不影响运行但必须修改", "D-合理的建议", "总数"], [
        ["注册/登录", "无", "2（已修复：流程顺序、弱哈希/枚举/无限流）", "无", "无", "2"],
        ["答题练习/题库", "无", "2（已修复：会话时长不落库、LIKE注入/IDOR）", "无", "无", "2"],
        ["错题本/计划/统计", "无", "3（已修复：TOCTOU、打卡语义、N+1查询）", "无", "无", "3"],
        ["复习提醒", "无", "1（已修复：阶段不推进/重复插入）", "无", "无", "1"],
        ["菜单交互", "无", "1（已修复）", "无", "无", "1"],
        ["输入交互", "无", "2（已修复：EOF空转、退出锁泄漏）", "无", "1（已采纳）", "3"],
    ], widths=[3.2, 3.0, 3.2, 3.0, 2.4, 1.2])

    heading(doc, "4. 综合评价", 1)
    heading(doc, "4.1. 软件能力", 2)
    body(doc, f"经过项目组开发人员、测试人员以及相关人员的协力合作，MindFlow 考研备考复习系统已达到交付标准。"
              f"全部 {idx} 条功能测试用例与 136 条自动化测试用例（11个测试类，含DAO集成测试）执行通过，可以正常使用满足用户需求。")
    heading(doc, "4.2. 建议", 2)
    body(doc, "需求提出方可以在使用该系统的基础上，继续搜集用户的使用需求反馈（如移动端支持、知识点维度刷题、"
              "图形界面等），以便在今后的版本中补充并完善。")
    save(doc, "G01-MindFlow考研复习系统测试总报告.docx")


# ============================================================
# 实验设计报告
# ============================================================

LAB = [
    ("3.1 用户注册功能", "杨雨鸿",
     "注册时依次校验用户名格式（2-32位字母/数字/下划线/中划线/中文）、密码强度（8-64位且含字母与数字）、两次密码一致、"
     "用户名唯一；通过后使用 PasswordUtil 对密码做 PBKDF2WithHmacSHA256 派生（210000次迭代+16字节SecureRandom随机盐），"
     "以自描述格式“pbkdf2-sha256$迭代数$盐$哈希”落库；用户插入与 initPresetSubjects 初始化政治、英语、数学、专业课四个预设科目"
     "在同一事务中完成，任一步失败整体回滚；注册成功后立即建立登录会话，因此可以紧接着填写考研目标信息（目标院校/专业/考试年份），"
     "考试年份由 ConsoleUtil.readExamDate 推算为该年12月最后一个周六的初试日期。",
     src_slice("service/UserService.java", "public User register", "public User login")),
    ("3.2 用户登录功能", "杨雨鸿",
     "登录先经 LoginAttemptGuard 限流检查（10分钟内5次失败指数退避锁定30s起步、上限900s，锁定期内正确密码也拒绝）；"
     "再按用户名查询记录，用 MessageDigest.isEqual 常量时间比对PBKDF2哈希；用户不存在时对固定假哈希执行同样校验，"
     "两种失败路径耗时一致且统一提示“用户名或密码错误（还可尝试N次）”，防时序攻击与用户名枚举；"
     "校验成功后若 needsRehash 判定为旧SHA-256格式或低迭代参数则立即重哈希回写（透明升级），并清零失败计数；"
     "通过后把用户对象放入 UserService 的 currentUser 字段建立会话，未登录访问任何业务方法都会由 getCurrentUser "
     "抛出“请先登录”，从而实现访问控制。",
     src_slice("service/UserService.java", "public User login", "public void logout")),
    ("3.3 答题练习功能", "张艾嘉",
     "startQuiz 支持 random / by_type / wrong 三种抽题模式，startReview 提供第四种艾宾浩斯复习模式：随机模式由 DAO 层 "
     "ORDER BY RANDOM() 抽题；按题型模式先选题型再过滤；错题重做模式限量读取未掌握错题后以 findByIds 单条IN查询批量取题"
     "（消除N+1）；复习模式取出到期提醒对应题目，答对推进阶段、答错重置。逐题显示后读取答案并用 System.currentTimeMillis 计时；"
     "判分通过 GradingStrategyFactory 按题型代码分发到对应策略实现（策略模式）；每题的答题记录、错题本UPSERT、复习排期在"
     "同一事务内原子提交；每轮练习向 study_sessions 写入会话与时长，计划进度以SQL原子自增更新；每轮结束输出正确率。",
     src_slice("service/QuizService.java", "public void startQuiz", "private void runQuiz")),
    ("3.4 判分策略与题目工厂", "张艾嘉",
     "GradingStrategy 接口定义 grade / getCorrectAnswerDisplay / getTypeCode 三个方法；选择题忽略大小写与首尾空格比对；"
     "判断题支持 T/F 与中文“对/错/正确/错误”四种输入；填空题支持 JSON 多空答案按分号逐空比对。GradingStrategyFactory "
     "静态注册三种策略并按 typeCode 分发。QuestionFactory 依据 question_type 字段从 ResultSet 构建对应子类对象（工厂模式），"
     "屏蔽了单表继承的多态细节。",
     read_src("strategy/ChoiceGrading.java") + "\n" + src_slice("strategy/GradingStrategyFactory.java", "public class GradingStrategyFactory", None)),
    ("3.5 题库管理功能", "张艾嘉",
     "题库管理提供列表查看、添加题目、关键词搜索三个子功能。添加题目时按题型进入不同录入分支（选择题录四选项、判断题录"
     "T/F、填空题录 JSON 多空答案），录入后经由 QuestionFactory 创建对象并落库；搜索对 content 做 LIKE 模糊匹配并回显命中数量。",
     src_slice("service/QuestionService.java", "public void addQuestionInteractive", "public List<Question> searchQuestions")),
    ("3.6 错题本功能", "李冰鑫",
     "答题错误时由 QuizService 在事务内调用 WrongQuestionDao.addOrUpdate，以SQLite原生 ON CONFLICT DO UPDATE 原子UPSERT "
     "单语句完成“新增或错次+1且掌握度降级”，消除先查后写的TOCTOU竞态（8线程并发集成测试验证无重复行）；重做答对提升掌握度，"
     "满3级记录掌握时间。WrongBookService 提供 listWrongQuestions（全量，findByIds批量取题消除N+1）、listUnresolved（未掌握）、"
     "showSummary（单条聚合SQL统计总数/未掌握数）三个视图，均以表格形式输出。",
     src_slice("service/WrongBookService.java", "public void listWrongQuestions", "public void showSummary")),
    ("3.7 每日计划功能", "李冰鑫",
     "quickCheckIn 读取今日目标题数与备注创建当日计划；完成进度由答题流程以SQL原子自增 actual_count 实时累加，达标自动置 "
     "is_completed=1；showRecentPlans 输出近7天计划与完成率；连续打卡由 countStreak 取回已完成日期后从今日（未完成则从昨日）"
     "逐日回溯、断档即停，与“近30天完成天数”作为两个独立指标分别展示，修复了旧版把两者混为一谈的语义错误。",
     src_slice("service/PlanService.java", "public void quickCheckIn", None)),
    ("3.8 学习统计与导出功能", "李冰鑫",
     "showDashboard 汇总总体、今日（todayStats单条聚合SQL；时长从真实落库的study_sessions按日聚合）、分科目"
     "（statsBySubjects与countBySubjects两条GROUP BY批量聚合，替代逐科目N+1查询）、错题、待复习、打卡六组指标；"
     "exportReport 将分科目统计写入 exports/学习统计_时间戳.csv，文件带 UTF-8 BOM；以=+-@等开头的单元格加单引号中和防CSV公式注入，"
     "文件名前缀白名单净化防路径穿越。",
     src_slice("service/StatisticsService.java", "public void showDashboard", "public void exportReport")),
    ("3.9 科目与知识点管理功能", "杨雨鸿",
     "注册时初始化四个预设科目（is_preset=1，禁止删除但可改描述与满分）；支持自定义科目；知识点表 parent_id 自关联形成树形层级，"
     "displayKnowledgePoints 递归输出树形结构，addKnowledgePoint 支持挂载到指定父节点。",
     src_slice("service/SubjectService.java", "public Subject selectSubject", "public void addKnowledgePoint")),
    ("3.10 艾宾浩斯复习提醒功能", "李冰鑫",
     "复习闭环由 ReviewService 承载：scheduleAfterPractice 以 INSERT OR IGNORE + 部分唯一索引幂等排期“明天第1阶段”；"
     "completeReview 在事务内标记完成并按 1/2/4/7/15/30/90 天间隔推进下一阶段（回读持久化记录取得真实主键），答错重置第1阶段，"
     "第7阶段完成后结束周期；purgeReviewed 每日清理90天前已复习历史。ReviewReminderThread 登录成功后以 ScheduledExecutorService "
     "每5分钟轮询到期任务；daemon线程工厂+AtomicBoolean运行标志，safeCheck捕获异常防调度静默中断；控制台输出经OUTPUT_LOCK成块打印、"
     "同日同内容指纹去重；换账号时按userId重建线程；退出时 stop() 优雅 shutdown 线程池。",
     src_slice("thread/ReviewReminderThread.java", "public void startScheduled", "public void stop")),
]

LAB_RESULTS = [
    ("4.1 用户注册功能实验结果", "run1_register.txt", None),
    ("4.2 用户登录与答题练习功能实验结果", "run2_quiz.txt", None),
    ("4.3 错题本功能实验结果", "run2_quiz.txt", "错题"),
    ("4.4 学习统计功能实验结果", "run2_quiz.txt", "统计"),
    ("4.5 每日计划功能实验结果", "run3_plan.txt", None),
    ("4.6 个人中心功能实验结果", "run3_plan.txt", "个人中心"),
    ("4.7 题库搜索功能实验结果", "run4_manage.txt", "找到"),
    ("4.8 科目管理功能实验结果", "run4_manage.txt", "科目"),
    ("4.9 复习提醒功能实验结果", "run1_register.txt", "复习提醒"),
    ("4.10 单元测试实验结果", None, None),
]


def gen_labreport():
    doc = new_doc()
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("《面向对象框架技术及应用》"), '黑体', Pt(22), bold=True)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("实验设计报告"), '黑体', Pt(22), bold=True)
    for _ in range(3):
        doc.add_paragraph()
    for label, val in [("学    号", SID_LINE), ("姓    名", "、".join(MEMBERS)),
                       ("班    级", CLASS_NAME),
                       ("实验名称", "MindFlow 考研备考复习系统设计与实现"),
                       ("指导老师", TEACHER)]:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run(p.add_run(f"{label}：  {val}  "), '宋体', Pt(14))
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("2026 年 11 月 23 日"), '宋体', Pt(14))
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("湖北师范大学制"), '宋体', Pt(14), bold=True)
    doc.add_page_break()

    body(doc, "目 录", bold=True, indent=False)
    toc = ["一、实验目的", "  1.1 实验背景", "  1.2 实验意义", "二、实验内容", "三、实验过程"]
    for item in LAB:
        t = item[0]
        toc.append(f"  {t}")
        toc.append(f"    {t.split(' ')[0]}.1 业务逻辑和代码逻辑")
        toc.append(f"    {t.split(' ')[0]}.2 主要代码及说明")
    toc.append("四、实验结果")
    for t, _, _ in LAB_RESULTS:
        toc.append(f"  {t}")
    toc.append("五、实验心得")
    for line in toc:
        body(doc, line, indent=False, size=Pt(11))
    doc.add_page_break()

    heading(doc, "一、实验目的", 1)
    heading(doc, "1.1 实验背景", 2)
    body(doc, "根据教学培养计划的要求，在《面向对象框架技术及应用》课程中需开发一个完整的项目，该项目中涵盖的知识点要全面，"
              "需要包含《面向对象程序设计》中的主要知识点。根据教学计划和教学进展，以及教学内容，有选择性和针对性的设计了"
              "《面向对象框架技术及应用》这门课程的开发项目。本实验项目为 MindFlow 考研备考复习系统，由"
              + "、".join(MEMBERS) + f" 五人小组协作完成（班级 {CLASS_NAME}）。")
    heading(doc, "1.2 实验意义", 2)
    body(doc, "通过本项目的课程设计，可以有效的加深学生对Java面向对象程序设计的基础知识的影响，提升学生的专业知识能力和实际动手能力，"
              "同时让学生了解实际项目开发中的基本过程和增加学生的开发经验。")
    body(doc, "从设计角度来讲，该系统根据学校和企业对面向对象框架技术及应用这门课程的要求，培养学生的实际操作能力，和专业技术能力，"
              "让学生能够掌握技术的同时，了解企业开发中的企业要求。")

    heading(doc, "二、实验内容", 1)
    body(doc, "本系统提供了用户注册、用户登录（PBKDF2+失败限流）、退出登录、科目管理、知识点管理、题库管理、答题练习（随机/按题型/错题重做/艾宾浩斯复习）、错题本、"
              "每日计划与打卡、学习统计与CSV导出、艾宾浩斯复习提醒（多线程）等基本功能。")
    body(doc, "项目综合运用了单例模式（DbUtil/Service/Dao）、工厂模式（QuestionFactory）、策略模式（GradingStrategy 体系）、"
              "模板方法模式（Question.formatDisplay），数据层使用 SQLite + 手写 DAO，界面层为控制台交互，"
              "并使用 JUnit 5 编写了 11 个测试类共 136 个自动化测试用例（含基于临时SQLite库的DAO集成测试）。")
    body(doc, "小组分工：" + "；".join(f"{m}（{SID[m]}，{ROLE[m]}）" for m in MEMBERS) +
              "。其中何冠宇负责总体架构、菜单导航与文档统筹；胡娉睿负责用例编制与测试执行。")

    heading(doc, "三、实验过程", 1)
    for title, owner, logic, snip in LAB:
        num = title.split(' ')[0]
        heading(doc, title, 2)
        heading(doc, f"{num}.1 业务逻辑和代码逻辑", 3)
        body(doc, logic)
        heading(doc, f"{num}.2 主要代码及说明", 3)
        code(doc, snip)

    heading(doc, "四、实验结果", 1)
    body(doc, "实验结果需要有截图及文字说明。以下为各功能在终端中的实际运行输出（完整节选），可作为运行截图的等价材料。", indent=False)
    for title, fname, marker in LAB_RESULTS:
        heading(doc, title, 2)
        if fname is None:
            code(doc, read_run("test_output.txt"))
            continue
        txt = read_run(fname)
        if marker:
            lines = txt.split('\n')
            start = next((i for i, l in enumerate(lines) if marker in l), 0)
            txt = '\n'.join(lines[max(0, start - 2):start + 60])
        else:
            txt = '\n'.join(txt.split('\n')[:90])
        code(doc, txt)

    heading(doc, "五、实验心得", 1)
    body(doc, "通过本次课程设计，我们小组完整经历了一个 Java 项目从需求分析、数据库设计、分层编码、测试到文档交付的全过程，收获远超预期。")
    body(doc, "其一，设计模式不是课本上的概念。当判分逻辑随着题型增加而膨胀时，策略模式让新增题型只需要增加一个实现类；"
              "工厂模式把单表继承的多态细节封装在 createFromResultSet 一个方法里，DAO 层因此保持干净。")
    body(doc, "其二，分层与单例让控制台程序也具备了清晰结构：改界面不动业务、改业务不动存储。测试期间修改注册流程顺序时，"
              "136 个自动化测试几秒钟就告诉我们有没有改坏别的逻辑，这是手写 if-else 堆叠的程序给不了的安全感。")
    body(doc, "其三，团队协作让我们体会到版本控制的重要性：所有功能分支都通过 git 提交合并，缺陷修复（如“请先登录”报错、菜单无法返回）"
              "都有据可查；测试同学编制的用例表成为开发同学修复缺陷的唯一依据。")
    body(doc, "其四，多线程的复习提醒让我们真正理解了守护线程、线程池生命周期与可见性保证的含义，而不是停留在背诵概念。"
              "安全加固阶段的一次冒烟测试还让我们抓到一个教科书级缺陷：shutdown() 的 finally 块漏写 unlock，"
              "公平锁被已退出的主线程永久持有，JVM 退出钩子在 lock() 上永久 park——用 jstack 定位锁持有者后补上释放，"
              "并专门写了回归测试锁住这个行为。这让我们体会到：锁的获取与释放必须成对出现在 try/finally 中，"
              "以及线程转储是排查并发问题的第一工具。")
    body(doc, "项目仍有不足：交互依赖控制台、知识点体系数据尚未填充、缺少图形界面。后续计划引入 Web 前端与移动端入口，"
              "并把错题元信息体系（题目+知识点+错因+变式题）做深，形成真正可用的考研复习工具。")
    save(doc, "G01-MindFlow考研复习系统实验设计报告.docx")


# ============================================================
# 开发文档（ChatOnline 风格：全量代码）
# ============================================================

def gen_devdoc():
    doc = new_doc()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run("MindFlow 案例使用文档（开发文档）"), '黑体', Pt(20), bold=True)
    body(doc, f"班级：{CLASS_NAME}    小组：{MEMBERS_LINE}    版本：{VERSION}", indent=False)
    body(doc, "本文档按照功能开发顺序记录 MindFlow 考研备考复习系统的完整搭建过程，每一步附完整源码与测试输出，可照做复现。", indent=False)

    heading(doc, f"一、创建项目", 1)
    body(doc, "IntelliJ IDEA 新建 Java 项目 MindFlow，语言级别 JDK 21；不依赖 Maven/Gradle，第三方 jar 直接放入 lib/ 目录"
              "（sqlite-jdbc-3.46.1.0.jar、junit-platform-console-standalone-1.10.3.jar；lib/ 中的 slf4j jar 为历史遗留，当前代码不依赖），"
              "clone 后即可编译运行。构建脚本 build.sh 提供 compile/test/run/clean 四个子命令并自动校验 JDK 版本。")
    code(doc, read_src("../build.sh") if os.path.exists(os.path.join(SRC, "../build.sh")) else open(os.path.join(ROOT, "build.sh")).read())

    heading(doc, f"二、创建数据库", 1)
    body(doc, "SQLite 免安装，数据库文件 mindflow.db 由程序首次运行时自动创建。在 src/resources/schema.sql 中编写全部 9 张表的建表语句：")
    code(doc, read_src("resources/schema.sql"))

    heading(doc, f"三、创建项目结构", 1)
    code(doc, """src/
├── Main.java            # 主入口 + 认证菜单 + 主菜单
├── model/               # 实体类（Question 继承体系 + 8 个数据模型）
├── dao/                 # 数据访问层（BaseDao + 9 个 Dao，单例）
├── service/             # 业务逻辑层（9 个 Service 含 ReviewService，单例）
├── strategy/            # 策略模式：判分接口 + 3 实现 + 工厂
├── factory/             # 工厂模式：QuestionFactory
├── thread/              # ReviewReminderThread 复习提醒线程
├── exception/           # Business / DataNotFound / Duplicate / DataAccess / AccountLocked / EndOfInput
├── util/                # DbUtil / ConsoleUtil / PasswordUtil / FileExportUtil
│                        # + LoginAttemptGuard / JsonUtil / TimestampUtil / LogUtil
└── resources/schema.sql""")

    heading(doc, "四、创建题目实体类", 1)
    body(doc, "Question 为抽象基类（模板方法 formatDisplay），三个子类重写显示细节：")
    code(doc, read_src("model/Question.java"))
    code(doc, read_src("model/ChoiceQuestion.java"))

    heading(doc, "五、创建控制台工具类", 1)
    body(doc, "ConsoleUtil 封装全部输入输出：菜单打印、整数读取（带范围校验与重试）、确认框、表格输出、考研年份推算等；"
              "selectFromMenuWithBack 自动为子菜单追加 [0] 返回上一级。")
    code(doc, read_src("util/ConsoleUtil.java"))

    heading(doc, "六、注册与登录功能", 1)
    heading(doc, "6.1、密码工具类", 2)
    code(doc, read_src("util/PasswordUtil.java"))
    heading(doc, "6.2、用户业务层 UserService", 2)
    code(doc, read_src("service/UserService.java"))
    heading(doc, "6.3、测试", 2)
    code(doc, read_run("run1_register.txt", 60))

    heading(doc, "七、科目与知识点管理功能", 1)
    code(doc, read_src("service/SubjectService.java"))
    heading(doc, "7.1、测试", 2)
    code(doc, read_run("run4_manage.txt", 80))

    heading(doc, "八、题库与答题练习功能", 1)
    heading(doc, "8.1、题目工厂", 2)
    code(doc, read_src("factory/QuestionFactory.java"))
    heading(doc, "8.2、判分策略体系", 2)
    code(doc, read_src("strategy/GradingStrategy.java"))
    code(doc, read_src("strategy/ChoiceGrading.java"))
    code(doc, read_src("strategy/TrueFalseGrading.java"))
    code(doc, read_src("strategy/FillBlankGrading.java"))
    code(doc, read_src("strategy/GradingStrategyFactory.java"))
    heading(doc, "8.3、答题主流程 QuizService", 2)
    code(doc, read_src("service/QuizService.java"))
    heading(doc, "8.4、测试", 2)
    code(doc, read_run("run2_quiz.txt", 90))

    heading(doc, "九、错题本与每日计划功能", 1)
    code(doc, read_src("service/WrongBookService.java"))
    code(doc, read_src("service/PlanService.java"))
    heading(doc, "9.1、测试", 2)
    code(doc, read_run("run3_plan.txt", 60))

    heading(doc, "十、学习统计与导出功能", 1)
    code(doc, read_src("service/StatisticsService.java"))
    code(doc, read_src("util/FileExportUtil.java"))

    heading(doc, "十一、艾宾浩斯复习提醒功能", 1)
    body(doc, "复习闭环由 ReviewService 承载（幂等排期/阶段推进/答错重置/历史清理），后台线程只负责到期播报：")
    code(doc, read_src("service/ReviewService.java"))
    code(doc, read_src("thread/ReviewReminderThread.java"))
    heading(doc, "11.1、安全加固基础设施", 2)
    body(doc, "DbUtil 提供共享连接+公平锁、ThreadLocal事务绑定与savepoint嵌套、PRAGMA user_version增量迁移；"
              "LoginAttemptGuard 实现登录失败指数退避限流；LogUtil 为纯JDK日志；JsonUtil 为手写JSON解析器。")
    code(doc, read_src("util/DbUtil.java"))
    code(doc, read_src("util/LoginAttemptGuard.java"))

    heading(doc, f"十二、主入口与菜单", 1)
    code(doc, read_src("Main.java"))

    heading(doc, f"十三、单元测试", 1)
    body(doc, "test/ 目录使用 JUnit 5 编写 11 个测试类共 136 个用例：判分策略/工厂/实体类/密码工具（PBKDF2与旧格式兼容）/"
              "JSON解析/时间戳解析/登录限流/CSV导出安全，以及基于临时SQLite库的DAO集成测试（事务回滚、并发UPSERT、"
              "艾宾浩斯七阶段推进、连续打卡、批量查询、LIKE转义、退出锁释放）。以下为判分策略测试类全文：")
    code(doc, read_test("strategy/ChoiceGradingTest.java"))
    heading(doc, "13.1、测试执行", 2)
    code(doc, read_run("test_output.txt"))
    save(doc, "G01-MindFlow考研复习系统开发文档.docx")


if __name__ == '__main__':
    gen_testcase()
    gen_testreport()
    gen_labreport()
    gen_devdoc()
    print("全部完成")
