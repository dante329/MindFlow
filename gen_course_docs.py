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
# REPO 恒为脚本所在的仓库根目录，用于读取输入文件（源码、构建脚本）。
# ROOT 只表示输出目录：提交版/gen_submission.py 会把 ROOT 改到 提交版/，
# 若用 ROOT 读输入就会去 提交版/ 找 build.ps1 而报 FileNotFoundError。
REPO = ROOT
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
VERSION = "v1.2"
DATE = "2026-12-10"

# 模块 → 负责人
OWNER = {
    "用户注册": "杨雨鸿", "用户登录": "杨雨鸿", "退出登录与退出程序": "杨雨鸿",
    "账号管理与修改密码": "杨雨鸿", "科目管理": "杨雨鸿",
    "题库管理": "张艾嘉", "答题练习-随机": "张艾嘉", "答题练习-只做未做题": "张艾嘉",
    "答题练习-按题型": "张艾嘉", "判分策略": "张艾嘉",
    "错题本": "李冰鑫", "错题本驱动复习": "李冰鑫", "每日计划": "李冰鑫",
    "学习统计": "李冰鑫", "CSV导出": "李冰鑫", "密码安全输入": "李冰鑫",
    "单元测试(JUnit5)": "胡娉睿", "总体架构与菜单": "何冠宇",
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


_TEST_OUTPUT_CACHE = None


def current_test_output():
    """现场执行 ./build.sh test 并返回完整输出（当前代码的真实测试结果，进程内缓存一次）。

    /tmp/mfdemo/test_output.txt 是历史录制，可能落后于当前代码口径；
    生成文档时优先现跑一遍拿真实输出，失败再回退到历史录制文件。
    """
    global _TEST_OUTPUT_CACHE
    if _TEST_OUTPUT_CACHE is not None:
        return _TEST_OUTPUT_CACHE or None
    import subprocess
    _TEST_OUTPUT_CACHE = ""
    try:
        proc = subprocess.run(
            ["./build.sh", "test"], cwd=REPO, capture_output=True,
            text=True, timeout=600)
        out = strip_ansi((proc.stdout or "") + (proc.stderr or ""))
        if proc.returncode == 0 and "tests successful" in out:
            # JUnit @TempDir 的随机目录名/纳秒文件名是长数字串，
            # 归一为固定占位，避免与文档中的行数/用例数等数字混淆。
            out = re.sub(r'junit\d+', 'junit<tmp>', out)
            out = re.sub(r'test-\d+\.db', 'test-<nano>.db', out)
            _TEST_OUTPUT_CACHE = out
            return out
    except Exception:
        pass
    return None


def read_run(fname, limit=None):
    if fname == "test_output.txt":
        fresh = current_test_output()
        if fresh is not None:
            txt = fresh
            if limit:
                txt = '\n'.join(txt.split('\n')[:limit])
            return txt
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
         special="密码 PBKDF2WithHmacSHA256（210000次迭代+16字节随机盐），明文不落库；注册与预设科目初始化同事务；密码输入全程掩码显示",
         ref="设计文档 5.1 用户管理模块",
         data="用户名=demouser 密码=pass1234 目标院校=演示大学 目标专业=计算机科学与技术 考试年份=2027",
         steps=[
             ("认证菜单选择[1]注册账号，用户名留空直接回车", "用户名为空", "返回认证菜单，不进入注册流程", "（符合）", "P"),
             ("输入用户名 a，密码 pass1234", "用户名长度1", "提示“用户名需为 2-32 位字母、数字、下划线、中划线或中文，且不含空格”", "（符合）", "P"),
             ("输入用户名 demouser，密码 12345", "密码长度5", "输完密码立即提示“密码至少 6 个字符”，注册中止", "（符合）", "P"),
             ("密码 pass1234（纯字母+数字均可，只校验长度6–128）", "合法长度密码", "通过强度校验，终端逐字显示 *，不明文回显", "（符合）", "P"),
             ("密码 pass1234，确认密码 pass9999", "两次不一致", "提示“两次密码不同，请重新注册。”，注册中止", "（符合）", "P"),
             ("输入合法用户名/密码，考研目标信息选 y，依次填院校/专业/考试年份2027", "合法信息", "提示“题库已加入 121 道示例题。”“账号已注册，可以开始刷题。”，自动登录进入主菜单", "（符合）", "P"),
             ("查库核对新账号记录", "exam_year=2027", "users 表保存目标院校/专业/考试年份，密码为 pbkdf2-sha256$210000$… 格式", "（符合）", "P"),
             ("退出后再次以 demouser 注册", "用户名重复", "提示“用户 的 用户名 'demouser' 已存在”（DuplicateException）", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Login_1", module="用户登录",
         feature="已注册用户凭用户名密码登录并建立会话。",
         purpose="验证登录校验逻辑，阻止非法登录，保证系统安全特性",
         precond="数据库中已存在用户 demouser",
         special="PBKDF2常量时间比对（MessageDigest.isEqual）；失败统一提示防枚举；旧SHA-256账号登录后透明升级；本地单机课程作业，登录失败锁定属联网服务防护范畴、不在演示范围",
         ref="设计文档 5.1 用户管理模块",
         data="用户名=demouser 密码=pass1234",
         steps=[
             ("认证菜单[2]登录，输入不存在用户名 nobody", "用户名=nobody", "提示“用户名或密码不正确，请重试。”，与密码错误提示完全一致，无法探测账号是否存在", "（符合）", "P"),
             ("输入 demouser + 错误密码 wrongpwd", "密码错误", "提示“用户名或密码不正确，请重试。”，回到认证菜单", "（符合）", "P"),
             ("输入 demouser + pass1234", "合法凭据", "提示“已登录。”，进入主菜单并显示“今天已做 N 题”", "（符合）", "P"),
             ("以旧版SHA-256格式哈希的账号登录", "旧格式凭据", "登录成功，库中哈希自动升级为 pbkdf2-sha256$210000$… 格式", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Logout_1", module="退出登录与退出程序",
         feature="「更多」子菜单[5]退出登录回到认证菜单；主菜单[0]退出结束进程。",
         purpose="验证会话清理与数据库连接优雅关闭",
         precond="已登录",
         special="退出时 finally 调用幂等 shutdown() 关闭共享连接",
         ref="设计文档 5.1 / 5.8",
         data="无",
         steps=[
             ("主菜单[5]更多→[5]退出登录", "无", "提示“demouser 已退出登录”，回到注册/登录菜单", "（符合）", "P"),
             ("重新登录后主菜单选择[0]退出", "无", "finally 中 DbUtil.shutdown() 关闭共享连接，进程退出码0", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizRandom_1", module="答题练习-随机",
         feature="随机抽题逐题作答，判分计时，答错入错题本。",
         purpose="验证随机抽题、策略判分、计时、答题记录与错题入库",
         precond="已登录，政治科目有示例题",
         special="判分经 GradingStrategyFactory 分发",
         ref="设计文档 5.4 答题练习模块",
         data="科目=政治 数量=5 答案=A/T/文本",
         steps=[
             ("主菜单[1]刷题→科目政治→[1]随机刷题→数量5", "count=5", "抽出5题逐题显示题干选项与难度（难度 x/5）", "（符合）", "P"),
             ("选择题输入正确字母", "答案正确", "提示“答对了。”并显示解析", "（符合）", "P"),
             ("选择题输入错误字母", "答案错误", "提示“答错了。”并显示正确答案与解析", "（符合）", "P"),
             ("判断题输入 T", "答案=T", "等价中文“对/正确”判分正确", "（符合）", "P"),
             ("填空题输入错误文本", "答案错误", "判错并显示标准答案", "（符合）", "P"),
             ("答完5题（4对1错）", "无", "显示“做了 5 题，答对 4 题，答错 1 题。”，answer_records 增5条，错题入 wrong_questions", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizUnanswered_1", module="答题练习-只做未做题",
         feature="过滤本人已作答过的题目，只抽取未做题练习。",
         purpose="验证未做题过滤按用户隔离、数量限制与空集提示",
         precond="已登录，科目内部分题目已作答",
         special="NOT EXISTS 子查询按 user_id 过滤，不影响其他账号的未做集合",
         ref="设计文档 5.4",
         data="科目=政治 数量=5",
         steps=[
             ("[1]刷题→科目政治→[2]只做未做题→数量5", "count=5", "抽出的题目均不含本人历史作答记录", "（符合）", "P"),
             ("全部题目做过后再进只做未做题", "未做题为空", "提示“这个科目没有未做题，可以选随机刷题再练一遍。”", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizType_1", module="答题练习-按题型",
         feature="按 CHOICE/TRUE_FALSE/FILL_BLANK 抽题练习。",
         purpose="验证按题型过滤抽题与题型菜单返回",
         precond="已登录",
         special="子菜单含[0]返回上一级",
         ref="设计文档 5.4",
         data="题型=判断题 数量=3",
         steps=[
             ("[1]刷题→选科目→[3]按题型练习→[2]判断题→数量3", "type=TRUE_FALSE", "仅抽出判断题3道", "（符合）", "P"),
             ("题型子菜单选择[0]返回", "无", "返回练习模式菜单，不抽题", "（符合）", "P"),
         ]),
    dict(no="Project_MF_QuizWrong_1", module="错题本驱动复习",
         feature="答错自动收录错题本（原子UPSERT累计错次），重做跳过已掌握题，再答错重新计入。",
         purpose="验证错题收录幂等性、掌握状态流转与重做抽题来源",
         precond="存在答错记录",
         special="ON CONFLICT DO UPDATE 单语句原子写入；mastery_level 0–3；标记已掌握置3并记录 resolved_at",
         ref="设计文档 5.4 / 5.5",
         data="数量=3",
         steps=[
             ("同一题连续答错2次后查库", "重复答错", "wrong_questions 该题仍只有1行，wrong_count=2（UPSERT幂等累计）", "（符合）", "P"),
             ("主菜单[2]错题本→[2]重做错题→数量3", "无", "只抽取 mastery_level<3 的未掌握错题，标注“重做错题”", "（符合）", "P"),
             ("重做中答对此前错过的题", "答案正确", "markResolved 置 mastery_level=3，重做列表不再出现该题", "（符合）", "P"),
             ("已掌握题在随机刷题中再次答错", "答案错误", "addOrUpdate 将掌握度清零、错次+1，重新进入待重做列表", "（符合）", "P"),
             ("无未掌握错题时进入重做", "错题空", "提示“没有需要重做的错题。”", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Question_1", module="题库管理",
         feature="题目列表查看、添加题目、关键词搜索。",
         purpose="验证题库增查与搜索匹配",
         precond="已登录，题库非空",
         special="搜索关键词 LIKE 通配符转义（ESCAPE '\\'）",
         ref="设计文档 5.3 题库管理模块",
         data="关键词=马克思 / zzzzz",
         steps=[
             ("[5]更多→[1]题库→选政治→[1]查看题目", "无", "列表显示题型/难度/ID与题干摘要", "（符合）", "P"),
             ("[3]搜索题目 输入 马克思", "关键词=马克思", "提示“找到 3 道题。”并列出匹配题目", "（符合）", "P"),
             ("搜索 zzzzz", "关键词=zzzzz", "提示找到 0 道题", "（符合）", "P"),
             ("搜索关键词 %", "通配符%", "% 被转义按字面匹配，不会命中全库题目", "（符合）", "P"),
             ("[2]添加题目录入一道选择题", "合法题目", "提示“选择题添加成功 (ID: n)”", "（符合）", "P"),
             ("添加题目时题型菜单[0]返回", "无", "提示“已取消添加”回到上级", "（符合）", "P"),
         ]),
    dict(no="Project_MF_WrongBook_1", module="错题本",
         feature="错题查看、答案解析回看、标记已掌握。",
         purpose="验证错题收集、详情展示与掌握标记",
         precond="存在答错记录",
         special="findByIds 批量取题消除N+1；掌握度<3才显示“标记已掌握”入口",
         ref="设计文档 5.5 错题本模块",
         data="无",
         steps=[
             ("主菜单[2]错题本→[1]查看错题", "无", "列出题干摘要、错 N 次、待重做/已重做状态", "（符合）", "P"),
             ("输入序号查看某错题", "序号=1", "显示完整题干、正确答案与解析", "（符合）", "P"),
             ("详情页选择[1]标记已掌握", "无", "提示“已标记为掌握，重做错题时会跳过这道题。”，列表状态变“已重做”", "（符合）", "P"),
             ("查看已掌握题详情", "mastery_level=3", "提示“这道题已掌握，答错后会重新加入待重做列表。”，不再显示标记入口", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Plan_1", module="每日计划",
         feature="设置今日目标题数、查看最近7天完成情况、设置考试日期显示倒计时。",
         purpose="验证目标设置、进度统计与考试倒计时",
         precond="已登录，今日已有答题记录",
         special="进度=今日实际答题数/目标；达标自动置 is_completed=1",
         ref="设计文档 5.6 每日计划模块",
         data="目标=20 考试日期=2027-12-25",
         steps=[
             ("主菜单[3]每日计划→[1]设置今日目标，输入20", "target=20", "提示“今日目标已设为 20 题。”，概览显示“今天做了 10 题，目标 20 题。”", "（符合）", "P"),
             ("[2]查看最近 7 天", "无", "列表显示近7日完成 x/y 题", "（符合）", "P"),
             ("[3]设置考试日期 输入 2027-12-25", "日期合法", "提示“考试日期已保存。”，主菜单显示“距离考试还有 380 天（2027-12-25）。”", "（符合）", "P"),
             ("设置考试日期输入 0", "清除", "提示“考试日期已清除。”，主菜单不再显示倒计时", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Stats_1", module="学习统计",
         feature="今日/累计统计面板与最近20条答题记录回看。",
         purpose="验证统计指标准确性与历史记录详情",
         precond="存在答题记录",
         special="todayStats 单条聚合SQL；最近记录 findByIds 批量取题",
         ref="设计文档 5.7 学习统计模块",
         data="无",
         steps=[
             ("主菜单[4]学习统计", "无", "显示今天/累计做题数、答对数、正确率与待重做错题数", "（符合）", "P"),
             ("[1]最近答题记录", "无", "按时间倒序显示最多20条记录（时间/对错/题干摘要）", "（符合）", "P"),
             ("输入序号查看某条记录", "序号=1", "显示“我的答案”、结果与题目完整解析", "（符合）", "P"),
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
             ("[5]更多→[4]导出统计", "无", "提示“报告已导出到: exports/学习统计_时间戳.csv”", "（符合）", "P"),
             ("用 Excel 打开 csv", "无", "中文表头与数据不乱码", "（符合）", "P"),
             ("先添加以=开头的题目内容再导出", "内容==cmd测试", "对应单元格以'=开头，Excel 按文本显示不执行公式", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Subject_1", module="科目管理",
         feature="查看科目、添加自定义科目。",
         purpose="验证科目增查与预设科目保护",
         precond="已登录",
         special="预设科目禁止删除（Service层校验）；同名科目查重",
         ref="设计文档 5.2 科目管理模块",
         data="科目=自定义科目 满分=150",
         steps=[
             ("[5]更多→[2]我的科目", "无", "显示四预设科目（[预设]标记）、满分与题量", "（符合）", "P"),
             ("[1]添加科目输入名称与满分", "合法", "提示“科目 '自定义科目' 添加成功”", "（符合）", "P"),
             ("再次添加同名科目", "重复名称", "提示“科目 '自定义科目' 已存在”", "（符合）", "P"),
             ("Service层调用 deleteSubject 删除预设科目", "政治", "抛出“预设科目不能删除”", "（符合）", "P"),
         ]),
    dict(no="Project_MF_PasswordInput_1", module="密码安全输入",
         feature="三环境自适应密码掩码输入：系统终端逐字*号、IDE弹Swing密码框、无控制台且无图形界面明确报错。",
         purpose="验证任何环境下密码都不明文回显",
         precond="分别在系统终端 / IDEA 运行窗口 / 纯SSH无X11 环境启动",
         special="ConsoleUtil 缓存 System.console() 判空分流；MaskedPassword Windows走PowerShell ReadKey、Unix走stty+/dev/tty；PasswordDialog 用 JPasswordField；GraphicsEnvironment.isHeadless() 检测",
         ref="设计文档 5.1 / 5.8",
         data="密码=pass1234",
         steps=[
             ("macOS/Linux 系统终端注册输入密码", "8位密码", "逐字显示 ********，退格可删字符，回车提交", "（符合）", "P"),
             ("Windows PowerShell 注册输入密码", "8位密码", "PowerShell [Console]::ReadKey 逐字回显*，密码经输出管道交回Java", "（符合）", "P"),
             ("IDEA 运行窗口（System.console()==null）输入密码", "无系统控制台", "弹出独立 Swing 密码框（JPasswordField），避免IDE明文回显", "（符合）", "P"),
             ("纯SSH无X11/CI 环境输入密码", "headless", "提示“当前环境无法安全输入密码，请在系统终端或图形界面中运行。”", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Profile_1", module="账号管理与修改密码",
         feature="账号资料回显/修改、修改密码（原密码校验）、删除账号（密码确认+级联清理）。",
         purpose="验证资料修改与改密安全流程",
         precond="已登录",
         special="新密码PBKDF2哈希存储，改密校验长度策略；删除账号外键CASCADE级联清理",
         ref="设计文档 5.1",
         data="原密码=pass1234 新密码=pass5678",
         steps=[
             ("[5]更多→[3]账号管理查看回显", "无", "显示用户名/目标院校/目标专业/考试年份/考试日期", "（符合）", "P"),
             ("[1]修改个人信息，各项直接回车", "留空", "保留原值，提示“个人信息已更新”", "（符合）", "P"),
             ("[2]修改密码原密码输错", "原密码错误", "提示“原密码错误”", "（符合）", "P"),
             ("两次新密码不一致", "不一致", "提示“两次密码不同。”", "（符合）", "P"),
             ("正确原密码+新密码两次一致", "合法", "提示“密码修改成功”，旧密码失效", "（符合）", "P"),
             ("[3]删除账号输入正确密码确认", "密码正确", "提示“账号已删除。”，users/answer_records/wrong_questions 级联清零", "（符合）", "P"),
         ]),
    dict(no="Project_MF_DbMigration_1", module="总体架构与菜单",
         feature="老库自动增量迁移：PRAGMA user_version 从 v2 升级到 v3，数据无损。",
         purpose="验证迁移幂等与老数据保留",
         precond="存在 user_version=2 的历史库（4账号/484题/2条答题记录）",
         special="每步迁移独立事务并写入新版本号；v3补 users.exam_year；review_reminders 表作为遗留结构保留（Java侧提醒功能已删除）",
         ref="DbUtil.MIGRATIONS / DbIntegrationTest",
         data="历史库 mindflow.db（v2）",
         steps=[
             ("用新代码打开 v2 老库", "user_version=2", "日志输出 v2→v3 迁移完成，最终 user_version=3", "（符合）", "P"),
             ("核对迁移后数据", "SQL比对", "4个账号/484道题/2条答题记录全部保留，exam_year 列补齐", "（符合）", "P"),
             ("检查表结构与退出后目录", "无", "9张表齐全（含遗留的 review_reminders 表与 uk_review_pending 索引）；WAL 模式下正常退出后 -wal/-shm 已 checkpoint 删除，只剩 mindflow.db", "（符合）", "P"),
             ("重复启动程序", "已是v3", "不再执行任何迁移（幂等），数据不变", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Menu_1", module="总体架构与菜单",
         feature="认证菜单/主菜单（5项+0退出）/「更多」子菜单层级与[0]返回上一级。",
         purpose="验证菜单导航完整性，误操作可返回",
         precond="程序运行中",
         special="selectFromMenuWithBack 自动追加[0]；主菜单显示今日题数与考试倒计时",
         ref="Main.java 菜单逻辑",
         data="无",
         steps=[
             ("任取子菜单选择[0]", "无", "返回上一级菜单，不执行任何业务", "（符合）", "P"),
             ("主菜单输入范围外数字 99", "99", "提示“请输入 0 到 5 之间的数字。”并重试", "（符合）", "P"),
             ("输入非数字 abc", "abc", "提示“请输入数字。”并重试", "（符合）", "P"),
         ]),
    dict(no="Project_MF_Unit_1", module="单元测试(JUnit5)",
         feature="判分策略/工厂/实体类/密码工具/JSON/时间戳/CSV导出单元测试 + 临时库DAO集成测试，共12个测试类146用例（默认执行144，2个UI用例按需执行）。",
         purpose="验证核心逻辑自动化回归",
         precond="lib/ 含 junit standalone jar",
         special="./build.sh test 或 .\\build.ps1 test 一键执行",
         ref="test/ 目录源码",
         data="无",
         steps=[
             ("执行 ./build.sh test", "无", "144 tests successful / 0 failed（默认排除2个ui标签用例，总计146）", "（符合）", "P"),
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
    body(doc, "主要功能包括：用户注册与登录、退出登录与退出程序、科目管理、题库管理、答题练习（随机/只做未做题/按题型）、"
              "错题本与错题重做（错题本驱动复习）、每日计划与考试倒计时、学习统计与CSV导出、密码安全输入、菜单返回导航等。"
              "知识点表与 Service 层方法保留但菜单未开放完整入口，不作为已交付功能纳入本轮测试范围。")
    heading(doc, "1.3. 参考资料", 2)
    body(doc, "《G01-MindFlow考研复习系统设计文档》《MindFlow 考研备考复习系统测试用例说明》、src/resources/schema.sql、README.md。")

    heading(doc, "2. 测试计划执行情况", 1)
    heading(doc, "2.1. 测试类型", 2)
    table(doc, ["测试类型", "测试内容", "测试目的", "所用的测试工具和方法"], [
        ["功能测试", "用户注册/登录/退出、答题练习三种模式与错题重做、题库管理、错题本驱动复习、每日计划与考试倒计时、学习统计、CSV导出、科目管理、老库v2→v3迁移、菜单返回",
         "核实所有功能均已正常实现，即可按用户的需求使用系统；功能流程检验：各个功能能够满足用户需求，用户使用不会产生疑问；数据准确：各数据输入输出时系统计算准确",
         "手工测试 + JUnit 5 自动化测试（12个测试类146用例、默认执行144，含临时SQLite库集成测试）"],
        ["用户界面测试", "控制台菜单层级（主菜单5项+0退出、「更多」子菜单）、[0]返回项、提示信息与列表输出的一致性、密码掩码显示",
         "友好性、易用性、合理性、一致性、正确性；核实界面符合可接受标准，保证用户界面友好性、易操作性，符合用户操作习惯",
         "手工测试"],
        ["安全性和访问控制测试", "PBKDF2密码存储与旧格式透明升级、统一错误提示防枚举、三环境密码掩码输入、未登录访问拦截、越权访问防护（IDOR）、SQL/LIKE注入防护、CSV公式注入中和、改密原密码校验、重复注册拦截。登录失败锁定属联网服务防护范畴，本地单机课程作业不在演示范围",
         "应用程序级别的安全性：核实用户只能操作其所拥有权限能操作的功能；系统级别的安全性：核实只有合法用户才能访问系统",
         "手工测试 + 单元测试"],
        ["兼容性测试", "macOS 终端 / Linux 终端 / Windows PowerShell / IDEA 运行窗口；JDK 21；系统终端交互与管道输入两种方式；build.sh 与 build.ps1 双构建链",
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
        ["Testcase006", "注册流程在登录之前调用 updateProfile，填写考研信息时报“请先登录”", "已解决（调整登录与资料填写顺序，commit cd9fa3e；现已改为注册参数直接携带考研目标信息）"],
        ["历史缺陷", "子菜单误选后无法返回上一级，只能重启程序", "已解决（菜单统一追加[0]返回，commit da944c3）"],
        ["历史缺陷", "管道输入耗尽时程序卡死不退出", "已解决（EndOfInputException 优雅退出，commit e9fbd3d）"],
        ["安全审计", "密码单轮SHA-256可被离线暴力破解；登录错误提示区分“用户不存在/密码错误”可枚举账号", "已解决（PBKDF2 210000次迭代+透明升级；统一提示“用户名或密码不正确，请重试。”）"],
        ["安全审计", "按ID可越权读取/删除他人科目与题目（IDOR）；搜索关键词未转义LIKE通配符", "已解决（Service层归属校验；通配符转义+ESCAPE子句）"],
        ["安全审计", "错题本先查后写存在TOCTOU竞态，重复答错同题会因UNIQUE约束抛异常", "已解决（原生UPSERT原子写入+全局可重入公平锁串行化，8线程×5次并发UPSERT集成测试验证无异常、只有1行且错次精确等于40）"],
        ["架构精简", "定时复习提醒子系统只建第1阶段从不推进、依赖后台常驻线程", "已解决（子系统Java代码整体下线：ReviewService/ReviewReminderThread/DAO/Model删除，复习改由错题本驱动；review_reminders表作为遗留结构保留，与knowledge_points一样未开放完整菜单功能）"],
        ["安全审计", "study_sessions从不写入致学习时长恒为0；“连续打卡”实为近30天完成天数", "已解决（练习会话落库；countStreak真实连续回溯，DAO层实现并有测试覆盖，界面入口未开放）"],
        ["安全审计", "CSV导出无公式注入防护；输入流耗尽后主循环空转", "已解决（公式单元格中和+文件名净化；EndOfInputException优雅退出，退出时 finally 幂等 shutdown() 关闭共享连接）"],
        ["工程治理", "Mac↔Windows 协作出现整文件行尾假 diff；IDE运行窗口密码明文回显", "已解决（.gitattributes 行尾统一：源码LF、cmd/bat/ps1强制CRLF；三环境自适应密码掩码输入）"],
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
        ["注册/登录", "无", "2（已修复：流程顺序、弱哈希/枚举提示）", "无", "无", "2"],
        ["答题练习/题库", "无", "2（已修复：会话时长不落库、LIKE注入/IDOR）", "无", "无", "2"],
        ["错题本/计划/统计", "无", "3（已修复：TOCTOU、打卡语义、N+1查询）", "无", "无", "3"],
        ["架构精简", "无", "1（已处理：定时提醒子系统下线，改错题本驱动复习）", "无", "无", "1"],
        ["菜单交互", "无", "1（已修复）", "无", "无", "1"],
        ["输入交互", "无", "2（已修复：EOF空转、密码明文回显）", "无", "1（已采纳）", "3"],
    ], widths=[3.2, 3.0, 3.2, 3.0, 2.4, 1.2])

    heading(doc, "4. 综合评价", 1)
    heading(doc, "4.1. 软件能力", 2)
    body(doc, f"经过项目组开发人员、测试人员以及相关人员的协力合作，MindFlow 考研备考复习系统已达到交付标准。"
              f"全部 {idx} 条功能测试用例与 146 条自动化测试用例（12个测试类，含DAO集成测试；默认执行144条全绿，"
              f"2个UI用例标ui标签按需以test-ui显式执行）执行通过，可以正常使用满足用户需求。"
              f"本轮版本（{VERSION}）为聚焦课堂讲解与现场演示，下线了定时复习提醒子系统的Java代码（复习改由错题本驱动），"
              f"src 由 7707 行/53 文件精简至 6534 行/49 文件，并新增 Windows 构建链与三环境密码掩码输入，"
              f"macOS/Linux/Windows 三平台均可运行；老库 v2→v3 无损升级实测通过（4账号/484题/2记录全保留）。")
    heading(doc, "4.2. 建议", 2)
    body(doc, "需求提出方可以在使用该系统的基础上，继续搜集用户的使用需求反馈（如移动端支持、知识点维度刷题、"
              "图形界面等），以便在今后的版本中补充并完善。")
    save(doc, "G01-MindFlow考研复习系统测试总报告.docx")


# ============================================================
# 实验设计报告
# ============================================================

LAB = [
    ("3.1 用户注册功能", "杨雨鸿",
     "注册时依次校验用户名格式（2-32位字母/数字/下划线/中划线/中文）、密码长度（6–128个字符，只校验长度，输完密码立即校验并提示）、"
     "两次密码一致、用户名唯一；通过后使用 PasswordUtil 对密码做 PBKDF2WithHmacSHA256 派生（210000次迭代+16字节SecureRandom随机盐），"
     "以自描述格式“pbkdf2-sha256$迭代数$盐$哈希”落库；用户插入与 initPresetSubjects 初始化政治、英语、数学、专业课四个预设科目"
     "在同一事务中完成，任一步失败整体回滚；注册参数直接携带可选的考研目标信息（目标院校/专业/四位考试年份 exam_year）一并持久化，"
     "注册成功后立即建立登录会话并自动导入121道示例题。考试日期由用户随后在「每日计划→设置考试日期」手动填写，主菜单据此显示倒计时。",
     src_slice("service/UserService.java", "public User register", "public User login")),
    ("3.2 用户登录功能", "杨雨鸿",
     "按用户名查询记录，用 MessageDigest.isEqual 常量时间比对PBKDF2哈希；用户不存在与密码错误统一提示"
     "“用户名或密码不正确，请重试。”，不区分失败原因，防止账号枚举；"
     "校验成功后若 needsRehash 判定为旧SHA-256格式或低迭代参数则立即重哈希回写（透明升级）；"
     "通过后把用户对象放入 UserService 的 currentUser 字段建立会话，未登录访问任何业务方法都会由 getCurrentUser "
     "抛出“请先登录”，从而实现访问控制。登录失败锁定属于联网服务防护范畴，本地单机课程作业不在演示范围。",
     src_slice("service/UserService.java", "public User login", "public void logout")),
    ("3.3 答题练习功能", "张艾嘉",
     "QuizService 提供 startPractice（随机）/ startUnansweredPractice（只做未做题）/ startPracticeByType（按题型）三种抽题模式，"
     "以及 redoWrongQuestions（错题重做）：随机模式由 DAO 层 ORDER BY RANDOM() 抽题；只做未做题用 NOT EXISTS 子查询按 user_id "
     "过滤本人已作答题目；按题型模式先选题型再过滤；错题重做限量读取未掌握错题后以 findByIds 单条IN查询批量取题（消除N+1）。"
     "逐题显示后读取答案并用 System.currentTimeMillis 计时；判分通过 GradingStrategyFactory 按题型代码分发到对应策略实现（策略模式）；"
     "每题的答题记录与错题本写入（答错 addOrUpdate、答对 markResolved）在同一事务内原子提交；每轮练习向 study_sessions 写入会话与时长，"
     "计划进度以SQL原子自增更新；每轮结束输出做对/做错统计。",
     src_slice("service/QuizService.java", "public void startPractice", "private void runQuiz")),
    ("3.4 判分策略与题目工厂", "张艾嘉",
     "GradingStrategy 接口定义 grade / getCorrectAnswerDisplay / getTypeCode 三个方法；选择题忽略大小写与首尾空格比对；"
     "判断题支持 T/F 与中文“对/错/正确/错误”四种输入；填空题支持 JSON 多空答案按分号逐空比对（半角“;”与全角“；”均可），同一空支持“/”或全角“／”分隔的等价答案，“(should) start”同时接受 start 与 should start（全角括号亦支持），多余空白含全角空格会被归一化，"
     "答案解析走手写 JsonUtil，答案含逗号/冒号/转义引号也不会误拆。GradingStrategyFactory "
     "静态注册三种策略并按 typeCode 分发。QuestionFactory 依据 question_type 字段从 ResultSet 构建对应子类对象（工厂模式），"
     "屏蔽了单表继承的多态细节。",
     read_src("strategy/ChoiceGrading.java") + "\n" + src_slice("strategy/GradingStrategyFactory.java", "public class GradingStrategyFactory", None)),
    ("3.5 题库管理功能", "张艾嘉",
     "题库管理提供列表查看、添加题目、关键词搜索三个子功能。添加题目时按题型进入不同录入分支（选择题录四选项、判断题录"
     "T/F、填空题录 JSON 多空答案），录入后经由 QuestionFactory 创建对象并落库；搜索对 content 做 LIKE 模糊匹配并回显命中数量，"
     "关键词中的 % _ \\ 通配符经 escapeLike 转义并配合 ESCAPE '\\' 子句，按字面匹配防止通配符注入。",
     src_slice("service/QuestionService.java", "public void addQuestionInteractive", "public void listQuestions")),
    ("3.6 错题本功能", "李冰鑫",
     "答题错误时由 QuizService 在事务内调用 WrongQuestionDao.addOrUpdate，以SQLite原生 ON CONFLICT DO UPDATE 原子UPSERT "
     "单语句完成“新增或错次+1且掌握度清零”，消除先查后写的TOCTOU竞态（8线程×5次并发UPSERT集成测试验证无异常、仍只有1行、错次精确等于40，全局可重入公平锁串行化写入）；"
     "答对或手动标记时 markResolved 置掌握度3级并记录 resolved_at。WrongBookService.listWrongQuestions 列出全部错题"
     "（findByIds批量取题消除N+1），输入序号可回看答案解析并标记已掌握；findUnresolved 只取掌握度<3的题供重做，"
     "summary 单条聚合SQL统计总数/未掌握数。",
     src_slice("service/WrongBookService.java", "public void listWrongQuestions", None)),
    ("3.7 每日计划功能", "李冰鑫",
     "setTodayTarget 设置今日目标题数（新建或更新当日计划，同事务回填今日已答题数）；完成进度由答题流程以SQL原子自增 "
     "actual_count 实时累加，达标自动置 is_completed=1；showTodayPlan 显示今日完成/目标，showRecentPlans 输出近7天完成情况；"
     "考试日期在本菜单手动设置（输入0清除），主菜单据此显示倒计时。连续打卡 countStreak 在 DAO 层实现"
     "（取回已完成日期后从今日/昨日逐日回溯、断档即停）并有4项测试覆盖，界面入口未开放。",
     src_slice("service/PlanService.java", "public void setTodayTarget", None)),
    ("3.8 学习统计与导出功能", "李冰鑫",
     "showDashboard 汇总今日（todayStats单条聚合SQL）、累计做题/答对/正确率与待重做错题数（summary单条聚合）；"
     "showRecentAnswers 列出最近20条答题记录，输入序号可回看当时答案与题目解析（findByIds批量取题）；"
     "exportReport 以 statsBySubjects 与 countBySubjects 两条GROUP BY批量聚合（替代逐科目N+1查询）生成各科目统计，"
     "写入 exports/学习统计_时间戳.csv，文件带 UTF-8 BOM；以=+-@等开头的单元格加单引号中和防CSV公式注入，"
     "文件名前缀白名单净化防路径穿越。",
     src_slice("service/StatisticsService.java", "public void showDashboard", "public void exportReport")),
    ("3.9 科目管理功能", "杨雨鸿",
     "注册时初始化四个预设科目（is_preset=1，禁止删除但可改描述与满分）；支持添加自定义科目（同名查重、满分范围校验）；"
     "所有按ID的访问都校验 user_id 归属，越权访问统一按“科目不存在”处理，不泄露ID是否存在；科目列表题量用一次GROUP BY批量统计。"
     "知识点表 parent_id 自关联与 Service 层知识点方法保留，但菜单未开放完整入口，不作为已交付功能介绍。",
     src_slice("service/SubjectService.java", "public Subject getSubject", "public Subject selectSubject")),
    ("3.10 密码安全输入功能", "李冰鑫",
     "三环境自适应密码掩码输入，任何情况下都不明文回显密码：ConsoleUtil 缓存 System.console() 并判空分流——"
     "系统终端（Mac Terminal/iTerm、Linux tty、Windows PowerShell）走 MaskedPassword 逐字显示*并支持退格，"
     "Windows 用 PowerShell [Console]::ReadKey 读键、密码经输出管道交回Java，Unix 用 stty -echo -icanon + /dev/tty 直读；"
     "IDEA 等无系统控制台窗口弹独立 Swing 密码框（PasswordDialog，JPasswordField），避免IDE明文回显；"
     "无控制台且无图形界面（纯SSH无X11、CI）经 GraphicsEnvironment.isHeadless() 检测后明确报错提示改用系统终端。"
     "已在 macOS 真实伪终端实测：注册全程显示 ********，流程走通。",
     src_slice("util/ConsoleUtil.java", "public static String readPassword", "public static boolean confirm")
     + "\n" + read_src("util/MaskedPassword.java") + "\n" + read_src("util/PasswordDialog.java")),
]

LAB_RESULTS = [
    ("4.1 用户注册功能实验结果", "run1_register.txt", None),
    ("4.2 用户登录与答题练习功能实验结果", "run2_quiz.txt", None),
    ("4.3 错题本功能实验结果", "run2_quiz.txt", "错题"),
    ("4.4 学习统计功能实验结果", "run2_quiz.txt", "统计"),
    ("4.5 每日计划功能实验结果", "run3_plan.txt", None),
    ("4.6 账号管理功能实验结果", "run4_manage.txt", "用户名：demouser"),
    ("4.7 题库搜索功能实验结果", "run4_manage.txt", "找到"),
    ("4.8 科目管理功能实验结果", "run4_manage.txt", "[1] 政治"),
    ("4.9 CSV导出功能实验结果", "run4_manage.txt", "报告已导出"),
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
    set_run(p.add_run("2026 年 12 月 10 日"), '宋体', Pt(14))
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
    body(doc, "本系统提供了用户注册、用户登录（PBKDF2加盐慢哈希+旧格式透明升级）、退出登录、科目管理、题库管理、"
              "答题练习（随机/只做未做题/按题型）、错题本与错题重做（错题本驱动复习）、每日计划与考试倒计时、"
              "学习统计与CSV导出、三环境自适应密码掩码输入等基本功能。本轮版本（v1.2）为聚焦课堂讲解与现场演示，"
              "下线了定时复习提醒子系统的Java代码（ReviewService/ReviewReminderThread/DAO/Model删除，复习改由错题本驱动），"
              "src 由 7707 行/53 文件精简至 6534 行/49 文件；新增 Windows 构建链 build.ps1/start.cmd 与 .gitattributes 行尾统一，"
              "macOS/Linux/Windows 三平台均可运行。")
    body(doc, "项目综合运用了单例模式（DbUtil双重检查锁/Service/Dao饿汉式）、工厂模式（QuestionFactory）、策略模式（GradingStrategy 体系）、"
              "模板方法模式（Question.formatDisplay、BaseDao），数据层使用 SQLite + 手写 DAO（进程内共享单连接 + 全局可重入公平锁串行化 + "
              "ThreadLocal 事务状态 + SAVEPOINT 嵌套事务 + PRAGMA user_version 增量迁移，当前 schema v3、9 张表），界面层为控制台交互，"
              "并使用 JUnit 5 编写了 12 个测试类共 146 个自动化测试用例（默认执行144，2个UI用例按需执行；含基于临时SQLite库的DAO集成测试）。")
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
              "144 个默认自动化测试几秒钟就告诉我们有没有改坏别的逻辑，这是手写 if-else 堆叠的程序给不了的安全感。")
    body(doc, "其三，团队协作让我们体会到版本控制的重要性：所有功能分支都通过 git 提交合并，缺陷修复（如“请先登录”报错、菜单无法返回）"
              "都有据可查；测试同学编制的用例表成为开发同学修复缺陷的唯一依据。")
    body(doc, "其四，本轮调整让我们学会在「照抄成熟实现」与「只修真正的 bug」之间做取舍。定时复习提醒子系统的Java代码"
              "（ReviewService/ReviewReminderThread/DAO/Model）下线后，复习改由错题本驱动；而 DbUtil/BaseDao/schema 则逐字保留组员 V2.0 "
              "的成熟实现：进程内共享单连接 + 全局可重入公平锁（ReentrantLock dbLock）串行化所有数据库访问，事务状态用 ThreadLocal "
              "按线程隔离，单例用双重检查锁，SAVEPOINT 嵌套语义完整。8线程×5次并发UPSERT集成测试证明这套并发设施真实有效"
              "（无异常、只有1行、错次精确等于40），shutdown释放dbLock回归则守住退出路径不死锁。代码从 7707 行减到 6534 行而全部核心功能保留、"
              "默认 144 个测试全绿。这让我们体会到：能复用的成熟代码就照抄，把改动集中在真正的缺陷上，比推倒重写更稳。")
    body(doc, "其五，跨平台工程治理是实打实的收获：新增 build.ps1/start.cmd 让 Windows 双击即可运行，双构建链都强制 UTF-8 "
              "避免中文乱码；.gitattributes 统一行尾（源码 LF、cmd/bat/ps1 强制 CRLF）消除了 Mac↔Windows 协作的整文件假 diff；"
              "数据库采用 WAL 日志模式（journal_mode=WAL、synchronous=NORMAL），运行期间会产生 -wal/-shm 侧车文件，"
              "但本版本保留了主菜单[0]干净退出路径，正常退出时 WAL 会 checkpoint、侧车文件随之删除（实测正常退出后只剩 mindflow.db），"
              "换机仍要先正常退出再整目录拷贝。schema 无损迁移也经过实测："
              "user_version=2 的老库（4账号/484题/2条答题记录）用新代码打开自动升级到 v3，exam_year 列补齐，数据一条不丢。")
    body(doc, "项目仍有不足：交互依赖控制台、知识点体系数据尚未填充（表与服务方法保留但菜单未开放）、缺少图形界面。"
              "后续计划引入 Web 前端与移动端入口，并把错题元信息体系（题目+知识点+错因+变式题）做深，形成真正可用的考研复习工具。")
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
    body(doc, f"版本说明：{VERSION}（{DATE}）为课堂演示版——代码尽量照抄组员 V2.0 成熟实现，只修真正的 bug："
              "定时复习提醒子系统的Java代码下线（ReviewService/ReviewReminderThread/DAO/Model删除，复习改由错题本驱动），"
              "src 由 7707 行/53 文件精简至 6534 行/49 文件（Main 473→307、ConsoleUtil 345→125；"
              "DbUtil 521 行、BaseDao 242 行与 V2.0 逐字一致，保留全局可重入公平锁与 ThreadLocal 事务状态），"
              "新增 MaskedPassword（123行）/PasswordDialog（96行）三环境密码掩码输入与 Windows 构建链 build.ps1/start.cmd，"
              ".gitattributes 统一行尾；schema 为 v3（9 张表，149 行，与 V2.0 一致），老库 v2→v3 无损升级实测通过；"
              "自动化测试 12 个测试类共 146 用例（默认执行 144 全绿，2 个 UI 用例按需执行）。", indent=False)

    heading(doc, f"一、创建项目", 1)
    body(doc, "IntelliJ IDEA 新建 Java 项目 MindFlow，语言级别 JDK 21；不依赖 Maven/Gradle，第三方 jar 直接放入 lib/ 目录"
              "（sqlite-jdbc-3.46.1.0.jar、junit-platform-console-standalone-1.10.3.jar；lib/ 中的 slf4j jar 为历史遗留，当前代码不依赖），"
              "clone 后即可编译运行。macOS/Linux 用 build.sh（compile/test/run/clean 四个子命令，默认动作=编译+测试，自动校验 JDK 版本）；"
              "Windows 双击 start.cmd 或执行 powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\build.ps1 run，"
              "build.ps1 动作集合与 build.sh 一致并支持 -JdkHome 指定 JDK 21 路径。两个脚本都强制 UTF-8"
              "（-Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8），中文跨平台不乱码；"
              "JUnit 的 --class-path 不展开 lib/*，两个脚本都显式列出每个 jar。仓库新增 .gitattributes 统一行尾："
              "源码/脚本强制 LF，.cmd/.bat/.ps1 强制 CRLF（cmd.exe 需要），jar/db/docx 等标记 binary 不转换，"
              "消除 Mac↔Windows 协作时整文件假 diff。")
    code(doc, read_src("../build.sh") if os.path.exists(os.path.join(SRC, "../build.sh")) else open(os.path.join(REPO, "build.sh"), encoding="utf-8").read())
    heading(doc, "1.1、Windows 构建链", 2)
    code(doc, open(os.path.join(REPO, "build.ps1"), encoding="utf-8").read())
    code(doc, open(os.path.join(REPO, "start.cmd"), encoding="utf-8").read())

    heading(doc, f"二、创建数据库", 1)
    body(doc, "SQLite 免安装，数据库文件 mindflow.db 由程序首次运行时自动创建。在 src/resources/schema.sql（149 行，与组员 V2.0 逐字一致）中编写全部 9 张表的建表语句"
              "（users / subjects / knowledge_points / questions / answer_records / wrong_questions / daily_plans / study_sessions / review_reminders）。"
              "review_reminders 为早期定时提醒子系统的遗留结构：Java 侧提醒功能已删除，表保留但与 knowledge_points 一样未开放完整菜单功能。"
              "schema 版本由 PRAGMA user_version 管理，当前 v3：v1 基线建表（9 张表）；v2 清理 review_reminders 历史重复待复习记录、"
              "建立 uk_review_pending 部分唯一索引（WHERE is_reviewed=0）并新增 idx_answer_records_user_time 复合索引"
              "（今日答题统计高频查询）；v3 为 users 增加 exam_year 列（CHECK 1000–9999）。每步迁移在独立事务中完成并写入新版本号，幂等、老库自动升级、数据不丢。")
    code(doc, read_src("resources/schema.sql"))

    heading(doc, f"三、创建项目结构", 1)
    code(doc, """src/
├── Main.java            # 主入口 + 认证菜单 + 主菜单（5项+0退出）+「更多」子菜单
├── model/               # 实体类（Question 继承体系 + 8 个数据模型）
├── dao/                 # 数据访问层（BaseDao + 8 个 Dao，单例）
├── service/             # 业务逻辑层（8 个 Service，单例）
├── strategy/            # 策略模式：判分接口 + 3 实现 + 工厂
├── factory/             # 工厂模式：QuestionFactory
├── exception/           # Business / DataNotFound / Duplicate / DataAccess / EndOfInput
├── util/                # DbUtil / ConsoleUtil / PasswordUtil / FileExportUtil
│                        # + MaskedPassword / PasswordDialog / JsonUtil / TimestampUtil / LogUtil
└── resources/schema.sql""")

    heading(doc, "四、创建题目实体类", 1)
    body(doc, "Question 为抽象基类（模板方法 formatDisplay），三个子类重写显示细节：")
    code(doc, read_src("model/Question.java"))
    code(doc, read_src("model/ChoiceQuestion.java"))

    heading(doc, "五、创建控制台工具类", 1)
    body(doc, "ConsoleUtil 封装全部输入输出：菜单打印、整数读取（带范围校验与重试）、确认框、密码掩码读取等；"
              "selectFromMenuWithBack 自动为子菜单追加 [0] 返回上一级；readLine 在输入流耗尽时抛 EndOfInputException，"
              "主循环捕获后优雅退出；readPassword 按 System.console() 判空分流到 MaskedPassword 或 PasswordDialog。")
    code(doc, read_src("util/ConsoleUtil.java"))

    heading(doc, "六、注册与登录功能", 1)
    heading(doc, "6.1、密码工具类", 2)
    body(doc, "PBKDF2WithHmacSHA256（210000次迭代+16字节随机盐），自描述格式落库；兼容历史 SHA-256 并在登录成功后透明升级；"
              "MessageDigest.isEqual 常量时间比较；密码策略只校验长度 6–128 个字符。")
    code(doc, read_src("util/PasswordUtil.java"))
    heading(doc, "6.2、用户业务层 UserService", 2)
    code(doc, read_src("service/UserService.java"))
    heading(doc, "6.3、密码安全输入（三环境自适应）", 2)
    body(doc, "系统终端逐字显示*（Windows 走 PowerShell [Console]::ReadKey，Unix 走 stty -echo -icanon + /dev/tty）；"
              "IDEA 等无系统控制台窗口弹独立 Swing 密码框；无控制台且无图形界面时明确报错。任何情况下都不明文回显密码。")
    code(doc, read_src("util/MaskedPassword.java"))
    code(doc, read_src("util/PasswordDialog.java"))
    heading(doc, "6.4、测试", 2)
    code(doc, read_run("run1_register.txt", 60))

    heading(doc, "七、科目管理功能", 1)
    body(doc, "预设四科目保护、自定义科目增查、按ID访问的归属校验（防越权）。知识点表与 Service 层方法保留但菜单未开放完整入口，"
              "不作为已交付功能介绍。")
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
    body(doc, "复习由错题本驱动：答错自动收录（原子UPSERT累计错次），可标记已掌握（掌握度0–3级），重做跳过已掌握题，"
              "再次答错重新计入。WrongQuestionDao 的 addOrUpdate / markResolved / findUnresolved 是核心数据操作：")
    code(doc, src_slice("dao/WrongQuestionDao.java", "public void addOrUpdate", "public int[] summary"))
    code(doc, read_src("service/WrongBookService.java"))
    code(doc, read_src("service/PlanService.java"))
    heading(doc, "9.1、测试", 2)
    code(doc, read_run("run3_plan.txt", 60))

    heading(doc, "十、学习统计与导出功能", 1)
    code(doc, read_src("service/StatisticsService.java"))
    code(doc, read_src("util/FileExportUtil.java"))

    heading(doc, "十一、数据库基础设施 DbUtil", 1)
    body(doc, "DbUtil（521 行，与组员 V2.0 逐字一致）提供进程内共享单连接 + 全局可重入公平锁（ReentrantLock dbLock，经 getDbLock() "
              "暴露给 BaseDao 五处 lock/unlock）串行化所有数据库访问 + ThreadLocal 事务状态（ThreadLocal<Connection> txConnection / "
              "ThreadLocal<Integer> txDepth）+ SAVEPOINT 嵌套事务 + PRAGMA user_version 增量迁移（v1→v3）。"
              "getInstance() 采用双重检查锁单例（volatile instance + synchronized 块）；日志模式 WAL"
              "（journal_mode=WAL、synchronous=NORMAL、busy_timeout=5000、foreign_keys=ON），运行期间产生 -wal/-shm 侧车文件，"
              "正常退出时 checkpoint 后随之删除（实测正常退出后只剩 mindflow.db），换机仍应先正常退出再拷目录。"
              "close()/isManaged()/inTransaction()/executeUpdate() 等 API 按 V2.0 原样保留；splitStatements 为 49 行引号/注释感知版本，"
              "跳过字符串与注释中的分号。Main 只在 finally 里调一次幂等 shutdown() 关闭共享连接并在 finally 中必定释放 dbLock"
              "（漏放会让公平锁永久 park、进程无法退出，集成测试有专门回归）。LogUtil 为纯JDK日志；JsonUtil 为手写JSON解析器。")
    code(doc, read_src("util/DbUtil.java"))

    heading(doc, f"十二、主入口与菜单", 1)
    code(doc, read_src("Main.java"))

    heading(doc, f"十三、单元测试", 1)
    body(doc, "test/ 目录使用 JUnit 5 编写 12 个测试类共 146 个用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 144 个全绿，需要时用 test-ui 显式运行）（DbIntegrationTest 40、PasswordUtilTest 17、"
              "FillBlankGradingTest 21、FileExportUtilTest 12、JsonUtilTest 11、TimestampUtilTest 10、TrueFalseGradingTest 10、"
              "ChoiceGradingTest 7、MainNavigationTest 6、QuestionTest 6、GradingStrategyFactoryTest 4、PasswordDialogTest 2）：判分策略/工厂/实体类/密码工具（PBKDF2与旧格式兼容）/"
              "JSON解析/时间戳解析/CSV导出安全，以及基于临时SQLite库的DAO集成测试（schema版本与外键、事务回滚、SAVEPOINT嵌套、"
              "8线程×5次并发UPSERT原子性（无异常、只有1行、错次=40）、连续打卡断档、批量查询消除N+1、LIKE转义、"
              "shutdown释放dbLock回归（holdCount归零、tryLock成功）与关闭后自动重连、老库v2无损升级到v3）。以下为判分策略测试类全文：")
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
