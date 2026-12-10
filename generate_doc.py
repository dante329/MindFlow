#!/usr/bin/env python3
"""Generate MindFlow project design document based on template."""

import sys
import os

# Use bundled python-docx
sys.path.insert(0, '/Users/dante/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/lib/python3.12/site-packages')

from docx import Document
from docx.shared import Pt, Cm, Emu, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn, nsdecls
from docx.oxml import OxmlElement, parse_xml
from copy import deepcopy

TEMPLATE_PATH = '/Users/dante/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_qi4z1okexh7f19_f058/temp/drag/02 HiGo电子商务网站系统设计说明书(1).docx'
OUTPUT_PATH = '/Users/dante/Code/Java/MindFlow/G01-MindFlow考研复习系统设计文档.docx'
SRC_DIR = '/Users/dante/Code/Java/MindFlow/src'

# ============================================================
# Helper functions
# ============================================================

def set_run_font(run, font_name='宋体', font_size=Pt(10.5), bold=False):
    """Set both ASCII and eastAsia font for a run."""
    run.font.name = font_name
    run.font.size = font_size
    run.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = run._element.makeelement(qn('w:rFonts'), {})
        rpr.insert(0, rfonts)
    rfonts.set(qn('w:eastAsia'), font_name)
    rfonts.set(qn('w:ascii'), font_name)
    rfonts.set(qn('w:hAnsi'), font_name)


def add_body_paragraph(doc, text, bold=False, first_line_indent=True):
    """Add a paragraph using '我的正文' style with proper font."""
    p = doc.add_paragraph(style='我的正文')
    run = p.add_run(text)
    set_run_font(run, '宋体', Pt(12), bold=bold)
    if first_line_indent:
        pf = p.paragraph_format
        pf.first_line_indent = Cm(0.74)
    return p


def add_heading(doc, text, level=1):
    """Add a heading with proper eastAsia font."""
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0, 0, 0)
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.find(qn('w:rFonts'))
        if rfonts is None:
            rfonts = run._element.makeelement(qn('w:rFonts'), {})
            rpr.insert(0, rfonts)
        rfonts.set(qn('w:eastAsia'), '黑体')
    return h


def add_code_block(doc, code_text):
    """Add code as individual paragraphs with Consolas 10pt."""
    lines = code_text.split('\n')
    for line in lines:
        p = doc.add_paragraph()
        run = p.add_run(line if line else ' ')
        run.font.name = 'Consolas'
        run.font.size = Pt(9)
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.find(qn('w:rFonts'))
        if rfonts is None:
            rfonts = run._element.makeelement(qn('w:rFonts'), {})
            rpr.insert(0, rfonts)
        rfonts.set(qn('w:eastAsia'), 'Consolas')
        rfonts.set(qn('w:ascii'), 'Consolas')
        rfonts.set(qn('w:hAnsi'), 'Consolas')
        # Set spacing to tight
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = Pt(12)


def set_cell_border(cell, **kwargs):
    """Set borders on a table cell."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn('w:tcBorders'))
    if tcBorders is None:
        tcBorders = parse_xml(f'<w:tcBorders {nsdecls("w")}/>')
        tcPr.append(tcBorders)
    for edge, val in kwargs.items():
        element = tcBorders.find(qn(f'w:{edge}'))
        if element is None:
            element = parse_xml(f'<w:{edge} {nsdecls("w")}/>')
            tcBorders.append(element)
        for key, v in val.items():
            element.set(qn(f'w:{key}'), str(v))


def set_table_borders(table):
    """Set borders on all cells of a table."""
    border_args = {
        'top': {'val': 'single', 'sz': '4', 'space': '0', 'color': '000000'},
        'bottom': {'val': 'single', 'sz': '4', 'space': '0', 'color': '000000'},
        'start': {'val': 'single', 'sz': '4', 'space': '0', 'color': '000000'},
        'end': {'val': 'single', 'sz': '4', 'space': '0', 'color': '000000'},
    }
    for row in table.rows:
        for cell in row.cells:
            set_cell_border(cell, **border_args)


def add_table_with_data(doc, headers, rows, col_widths=None):
    """Add a formatted table with headers and data rows."""
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Normal Table'
    
    # Header row
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ''
        p = cell.paragraphs[0]
        run = p.add_run(header)
        set_run_font(run, '宋体', Pt(10.5), bold=True)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Data rows
    for r_idx, row_data in enumerate(rows):
        for c_idx, val in enumerate(row_data):
            cell = table.rows[r_idx + 1].cells[c_idx]
            cell.text = ''
            p = cell.paragraphs[0]
            run = p.add_run(str(val))
            set_run_font(run, '宋体', Pt(10.5))
    
    set_table_borders(table)
    return table


def add_toc(doc):
    """Insert a manual TOC with dot leaders and real page numbers.

    Page numbers come from toc_pagemap.json (built by a two-pass render:
    pass A writes placeholder numbers, the PDF render maps headings to pages,
    pass B writes the real numbers).
    """
    import json as _json
    import re as _re
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER

    here = os.path.dirname(os.path.abspath(__file__))
    map_path = os.path.join(here, 'toc_pagemap.json')
    pagemap = {}
    if os.path.exists(map_path):
        with open(map_path, encoding='utf-8') as f:
            pagemap = _json.load(f)

    with open(os.path.abspath(__file__), encoding='utf-8') as f:
        src = f.read()
    entries = [(m.group(1), int(m.group(2)))
               for m in _re.finditer(r"add_heading\(doc, '([^']+)', level=(\d)\)", src)]

    for text, level in entries:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0.74 * (level - 1))
        pf.space_after = Pt(2)
        pf.space_before = Pt(2)
        pf.tab_stops.add_tab_stop(Cm(15.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        run = p.add_run(text + '\t' + str(pagemap.get(text, 1)))
        set_run_font(run, '宋体', Pt(12) if level == 1 else Pt(10.5), bold=(level == 1))


def fix_headers_footers(doc):
    """Replace HiGo template branding in headers/footers and rebuild layout."""
    repl = [
        ('HiGo电子商务网站项目', 'MindFlow考研备考复习系统'),
        ('HiGo 电子商务网站项目', 'MindFlow 考研备考复习系统'),
        ('HiGo电子商务网站', 'MindFlow考研备考复习系统'),
        ('HiGo 电子商务网站', 'MindFlow 考研备考复习系统'),
        ('HiGo', 'MindFlow'),
        ('电子商务网站项目', '考研备考复习系统'),
        ('电子商务网站', '考研备考复习系统'),
    ]
    elements = []
    for s in doc.sections:
        for part in (s.header, s.footer, s.first_page_header,
                     s.first_page_footer, s.even_page_header, s.even_page_footer):
            elements.append(part._element)
    for el in elements:
        # walk runs in order, skipping PAGE/NUMPAGES field result runs,
        # because template branding text is split across many tiny runs
        state = 'text'
        plain_runs = []
        for r in el.iter(qn('w:r')):
            fc = r.find(qn('w:fldChar'))
            if fc is not None:
                ft = fc.get(qn('w:fldCharType'))
                if ft == 'begin':
                    state = 'code'
                elif ft == 'separate':
                    state = 'result'
                elif ft == 'end':
                    state = 'text'
                continue
            if state == 'result':
                continue
            if r.find(qn('w:t')) is not None:
                plain_runs.append(r)
        joined = ''.join((r.find(qn('w:t')).text or '') for r in plain_runs)
        if not any(k in joined for k in ('HiGo', '电子商务')):
            continue
        new = joined
        for a, b in repl:
            new = new.replace(a, b)
        for i, r in enumerate(plain_runs):
            t = r.find(qn('w:t'))
            t.text = new if i == 0 else ''

    # rebuild header paragraphs: left brand text + right-aligned tab + doc title
    from docx.shared import Emu as _Emu
    from docx.enum.text import WD_TAB_ALIGNMENT as _TAB_RIGHT

    def _set_right_tab(p_el, width_emu):
        """Clear the Header/Footer style's center+right tabs and install a
        single right tab at the text-width edge, so '\\t' lands flush right."""
        tw = int(width_emu / 635)
        pPr = p_el.find(qn('w:pPr'))
        if pPr is None:
            pPr = OxmlElement('w:pPr')
            p_el.insert(0, pPr)
        old = pPr.find(qn('w:tabs'))
        if old is not None:
            pPr.remove(old)
        tabs = OxmlElement('w:tabs')
        for val, pos in (('clear', 4153), ('clear', 8306), ('right', tw)):
            t = OxmlElement('w:tab')
            t.set(qn('w:val'), val)
            t.set(qn('w:pos'), str(pos))
            tabs.append(t)
        pPr.insert_element_before(
            tabs, 'w:suppressAutoHyphens', 'w:kinsoku', 'w:wordWrap',
            'w:overflowPunct', 'w:topLinePunct', 'w:autoSpaceDE', 'w:autoSpaceDN',
            'w:bidi', 'w:adjustRightInd', 'w:snapToGrid', 'w:spacing', 'w:ind',
            'w:contextualSpacing', 'w:mirrorIndents', 'w:suppressOverlap', 'w:jc',
            'w:textDirection', 'w:textAlignment', 'w:textboxTightWrap',
            'w:outlineLvl', 'w:divId', 'w:cnfStyle', 'w:rPr', 'w:sectPr', 'w:pPrChange')

    for s in doc.sections:
        width = s.page_width - s.left_margin - s.right_margin
        for part in (s.header, s.first_page_header, s.even_page_header):
            for para in part.paragraphs:
                if not para.text.strip():
                    continue
                for r in list(para._p.findall(qn('w:r'))):
                    para._p.remove(r)
                r1 = para.add_run('MindFlow考研备考复习系统')
                set_run_font(r1, '宋体', Pt(9))
                r2 = para.add_run('\t\t系统设计说明书')
                set_run_font(r2, '宋体', Pt(9))

    # rebuild footer paragraphs that carry PAGE/NUMPAGES fields so the
    # cached field results and separators stay consistent
    import json as _json
    total = 60
    map_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'toc_pagemap.json')
    if os.path.exists(map_path):
        with open(map_path, encoding='utf-8') as f:
            total = max(_json.load(f).values())

    def _mk_run(text):
        r = OxmlElement('w:r')
        t = OxmlElement('w:t')
        t.set(qn('xml:space'), 'preserve')
        t.text = text
        r.append(t)
        return r

    def _mk_field(instr, cached):
        out = []
        for kind, payload in (('begin', None), ('instr', instr), ('separate', None),
                              ('text', cached), ('end', None)):
            r = OxmlElement('w:r')
            if kind == 'instr':
                e = OxmlElement('w:instrText')
                e.set(qn('xml:space'), 'preserve')
                e.text = payload
            elif kind == 'text':
                e = OxmlElement('w:t')
                e.set(qn('xml:space'), 'preserve')
                e.text = payload
            else:
                e = OxmlElement('w:fldChar')
                e.set(qn('w:fldCharType'), kind)
            r.append(e)
            out.append(r)
        return out

    for s in doc.sections:
        for part in (s.footer, s.first_page_footer, s.even_page_footer):
            # drop leftover branding paragraphs (template keeps brand text
            # and page-number fields in separate paragraphs)
            for p in list(part._element.iter(qn('w:p'))):
                instrs = [it.text or '' for it in p.iter(qn('w:instrText'))]
                if any('PAGE' in x for x in instrs):
                    continue
                txt = ''.join(t.text or '' for t in p.iter(qn('w:t')))
                if txt.strip() and any(k in txt for k in ('MindFlow', 'HiGo', '电子商务')):
                    p.getparent().remove(p)
            for p in part._element.iter(qn('w:p')):
                instrs = [it.text or '' for it in p.iter(qn('w:instrText'))]
                if not any('PAGE' in x for x in instrs):
                    continue
                for r in list(p.findall(qn('w:r'))):
                    p.remove(r)
                p.append(_mk_run('\t\t第 '))
                for r in _mk_field(' PAGE ', '1'):
                    p.append(r)
                p.append(_mk_run(' 页 / 共 '))
                for r in _mk_field(' NUMPAGES ', str(total)):
                    p.append(r)
                p.append(_mk_run(' 页'))


def read_source(rel_path):
    """Read a Java source file."""
    full = os.path.join(SRC_DIR, rel_path)
    with open(full, 'r', encoding='utf-8') as f:
        return f.read()


# ============================================================
# Main generation
# ============================================================

def main():
    print("Loading template...")
    if os.path.exists(TEMPLATE_PATH):
        template = TEMPLATE_PATH
    elif os.path.exists(OUTPUT_PATH):
        # 原始模板缺失时，用上次生成的设计文档做模板：
        # 其样式表（我的正文/p0/标题）、页眉页脚与节属性和原模板一致
        template = OUTPUT_PATH
        print(f"原模板缺失，回退使用已有文档作为模板: {template}")
    else:
        raise FileNotFoundError("模板与既有文档均不存在，无法生成")
    doc = Document(template)

    # Remove/replace HiGo branding in headers & footers
    fix_headers_footers(doc)

    # Clear body but preserve sectPr
    body = doc.element.body
    sectPr = body.find(qn('w:sectPr'))
    children_to_remove = [child for child in body if child.tag != qn('w:sectPr')]
    for child in children_to_remove:
        body.remove(child)
    
    print("Template cleared. Building document...")
    
    # ========== COVER PAGE ==========
    # Title
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(120)
    run = p.add_run('MindFlow考研备考复习系统')
    set_run_font(run, '黑体', Pt(26), bold=True)
    
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run2 = p2.add_run('项目设计说明书')
    set_run_font(run2, '黑体', Pt(22), bold=True)
    
    # Blank lines
    for _ in range(6):
        doc.add_paragraph()
    
    # Info table on cover
    info_items = [
        ('项目名称', 'MindFlow考研备考复习系统'),
        ('文档编号', 'MF-DESIGN-001'),
        ('版本号', 'V1.2'),
        ('编写日期', '2026年12月'),
        ('编写人员', '何冠宇、杨雨鸿、张艾嘉、李冰鑫、胡娉睿'),
    ]
    for label, value in info_items:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f'{label}：{value}')
        set_run_font(run, '宋体', Pt(14))
    
    doc.add_page_break()
    
    # ========== TOC ==========
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('目    录')
    set_run_font(run, '黑体', Pt(16), bold=True)
    
    add_toc(doc)
    doc.add_page_break()
    
    # ========== CHAPTER 1: 引言 ==========
    add_heading(doc, '1 引言', level=1)
    
    add_heading(doc, '1.1 编写目的', level=2)
    add_body_paragraph(doc, '本文档是MindFlow考研备考复习系统的项目设计说明书，旨在详细描述系统的整体架构设计、功能模块设计、数据库设计以及安全设计等方面的内容。本文档面向的读者包括项目开发团队成员、测试人员、项目管理人员以及相关评审专家。通过阅读本文档，各方人员能够全面了解系统的技术实现方案，为后续的开发、测试和维护工作提供明确的技术指导和参考依据。')
    add_body_paragraph(doc, '本设计说明书基于需求分析阶段的成果，将用户需求转化为具体的技术方案，明确了各功能模块的接口定义、数据流转方式、核心算法逻辑以及数据库表结构设计。同时，文档中对系统采用的设计模式进行了详细说明，确保系统在可扩展性、可维护性和代码复用方面达到预期目标。')
    
    add_heading(doc, '1.2 背景', level=2)
    add_body_paragraph(doc, '随着考研竞争日益激烈，考生对高效、科学的备考工具需求不断增长。传统的纸质资料和简单的刷题App已难以满足考生个性化、系统化复习的需求。MindFlow考研备考复习系统正是在这一背景下开发的，它致力于为广大考研学子提供一个集题库管理、智能练习、错题追踪、每日计划和学习统计于一体的综合性备考平台。')
    add_body_paragraph(doc, '该系统采用Java语言开发，基于控制台交互界面，使用SQLite作为嵌入式数据库，具有部署简单、运行轻量、数据安全等特点，macOS、Linux、Windows三个平台均可运行。系统核心功能涵盖用户管理、科目管理、题库管理、答题练习、错题本、每日计划、学习统计七大模块，并运用了工厂模式、策略模式、模板方法模式等多种面向对象设计模式，确保了代码的高内聚低耦合。')
    add_body_paragraph(doc, 'MindFlow系统的复习由错题本驱动：答错的题目自动进入错题本并累计错误次数，用户可以随时重做未掌握的错题，也可以手动标记"已掌握"；重做时跳过已掌握题目，再次答错则重新计入待重做列表。整个系统为单用户命令行程序，没有任何后台线程或常驻调度线程；数据层保留进程内共享单连接与全局可重入公平锁，串行化所有数据库访问。为聚焦课堂讲解与现场演示，本版本下线了定时复习提醒子系统的Java代码（服务类、DAO、模型与后台线程包），复习改由错题本驱动。')
    
    add_heading(doc, '1.3 参考资料', level=2)
    refs = [
        '《软件工程导论》（第6版），张海藩，人民邮电出版社',
        '《Java核心技术》（第12版），Cay S. Horstmann，机械工业出版社',
        '《Head First设计模式》，Eric Freeman等，中国电力出版社',
        '《数据库系统概论》（第6版），王珊、萨师煊，高等教育出版社',
        'MindFlow考研备考复习系统需求规格说明书',
        'SQLite官方文档 (https://www.sqlite.org/docs.html)',
        'OWASP Password Storage Cheat Sheet（PBKDF2 参数建议）',
    ]
    for ref in refs:
        add_body_paragraph(doc, f'• {ref}', first_line_indent=False)
    
    add_heading(doc, '1.4 术语定义', level=2)
    terms = [
        ['MindFlow', '本系统的名称，寓意"思维流动"，代表高效流畅的学习体验'],
        ['科目', '考研考试科目，如政治、英语、数学、专业课等'],
        ['知识点', '科目下的知识单元，支持树形层级结构'],
        ['题型', '题目类型，包括选择题(CHOICE)、判断题(TRUE_FALSE)、填空题(FILL_BLANK)'],
        ['错题本', '记录用户答错题目的功能模块，包含错误次数和掌握程度'],
        ['掌握程度', '错题的熟练度等级：未掌握(0)、部分掌握(1)、基本掌握(2)、已掌握(3)'],
        ['错题重做', '复习的核心方式：从错题本取出未掌握题目重新作答，答对标记已掌握，答错重新计入'],
        ['学习会话', '一次连续的学习时间段记录，包含开始时间、结束时间和做题数量'],
        ['GradingStrategy', '判分策略接口，使用策略模式处理不同题型的评分逻辑'],
        ['QuestionFactory', '题目工厂类，使用工厂模式创建不同类型的题目对象'],
        ['DAO', 'Data Access Object，数据访问对象，封装数据库CRUD操作'],
        ['SQLite', '轻量级嵌入式关系数据库，无需独立服务器进程'],
    ]
    add_table_with_data(doc, ['术语', '定义'], terms)
    
    doc.add_page_break()
    
    # ========== CHAPTER 2: 设计概述 ==========
    add_heading(doc, '2 设计概述', level=1)
    
    add_heading(doc, '2.1 任务和目标', level=2)
    
    add_heading(doc, '2.1.1 需求概述', level=3)
    add_body_paragraph(doc, 'MindFlow考研备考复习系统需要满足以下核心需求：')
    add_body_paragraph(doc, '（1）用户管理需求：系统需要提供用户注册、登录、登出和个人信息管理功能。用户注册时需要校验用户名格式（2-32位字母、数字、下划线、中划线或中文）和密码强度（长度6-128个字符，只校验长度），输完密码立即校验并提示；密码采用PBKDF2WithHmacSHA256算法（210000次迭代+16字节随机盐）哈希存储。新用户注册后系统自动初始化政治、英语、数学、专业课四个考研预设科目。系统为本地单机课程作业，登录失败锁定等联网服务防护不在演示范围。')
    add_body_paragraph(doc, '（2）科目管理需求：用户可以查看和添加自定义科目。预设科目不允许删除但可以修改描述和总分。knowledge_points表与知识点方法保留但菜单未开放完整入口，不作为已交付功能介绍。')
    add_body_paragraph(doc, '（3）题库管理需求：系统支持选择题、判断题、填空题三种题型的增删改查操作。题目可以关联知识点，设置难度等级（1-5星），并提供解析信息。支持按关键词搜索题目。首次使用时自动导入121道课程演示用示例题（选择题70道+判断题36道+填空题15道），覆盖政治、英语、数学、专业课四科；示例题不是官方真题库、未经专业审核。')
    add_body_paragraph(doc, '（4）答题练习需求：提供随机刷题、只做未做题、按题型练习（选择/判断/填空）三种模式，另有错题本驱动的重做错题模式。答题过程实时计时，使用策略模式对不同题型进行判分。每道题作答完毕后立即显示结果和解析，并自动保存答题记录。')
    add_body_paragraph(doc, '（5）错题本需求：自动收集用户答错的题目，以原子UPSERT累计错误次数。支持查看全部错题、查看答案解析、标记已掌握（掌握度0-3级）。重做错题时跳过已掌握题目，再次答错重新计入待重做列表。')
    add_body_paragraph(doc, '（6）每日计划需求：用户可以设置今日目标题数，系统自动跟踪实际完成进度。支持设置考试日期（主菜单显示倒计时）、查看最近7天的计划历史。')
    add_body_paragraph(doc, '（7）学习统计需求：提供综合统计面板，展示今日数据、累计数据、正确率和待重做错题数；支持回看最近20条答题记录（含当时答案与解析）。支持将各科统计导出为CSV文件。')
    
    add_heading(doc, '2.1.2 系统开发环境概述', level=3)
    env_data = [
        ['开发语言', 'Java SE 21（仅标准库+原生JDBC，不使用任何框架）'],
        ['开发工具', 'IntelliJ IDEA / VS Code'],
        ['数据库', 'SQLite 3（嵌入式，sqlite-jdbc 3.46.1.0 原生JDBC驱动）'],
        ['构建工具', 'macOS/Linux：build.sh；Windows：build.ps1 + start.cmd（javac直接编译，不使用Maven/Gradle）'],
        ['运行环境', 'JDK 21+，支持 macOS/Linux/Windows 三平台'],
        ['设计模式', '工厂模式、策略模式、模板方法模式、单例模式、DAO模式'],
        ['密码算法', 'PBKDF2WithHmacSHA256（JDK SecretKeyFactory 实现）'],
        ['日志组件', '自研 LogUtil（纯JDK实现，支持级别与{}占位符）'],
        ['JSON解析', '自研 JsonUtil 轻量解析器（不引入Gson/Jackson）'],
        ['测试框架', 'JUnit 5（junit-platform-console-standalone 1.10.3），共146个用例（其中 PasswordDialogTest 的 2 个 UI 用例打了 ui 标签、默认排除，默认执行 144 个，需要时用 test-ui 显式运行）全部通过'],
        ['交互方式', '控制台命令行界面（Console UI），密码输入三环境自适应掩码'],
        ['字符编码', 'UTF-8（构建脚本强制 -Dfile.encoding/-Dstdout.encoding/-Dstderr.encoding=UTF-8）'],
    ]
    add_table_with_data(doc, ['项目', '说明'], env_data)

    add_body_paragraph(doc, '构建与跨平台说明：macOS/Linux下执行./build.sh run（或test/compile/clean，默认动作为编译+测试）；Windows下双击start.cmd即可启动，或执行powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\build.ps1 run，也可用-JdkHome参数指定JDK 21路径。build.ps1的动作集合与build.sh一致（all/compile/test/run/clean），会校验JDK版本不低于21、校验lib/依赖齐全，清理产物时防路径穿越与符号链接。两个脚本都强制UTF-8编码参数，中文跨平台不乱码；JUnit的--class-path不展开lib/*通配符，两个脚本都显式列出每个jar。依赖jar随仓库提供在lib/目录：sqlite-jdbc 3.46.1.0、slf4j-api 2.0.16、slf4j-nop 2.0.16、junit-platform-console-standalone 1.10.3；其中SLF4J jar为历史遗留，当前代码不依赖，日志走手写util/LogUtil。技术约束：只用Java SE 21标准库+原生JDBC，无Spring/MyBatis/连接池/Gson/jBCrypt/Maven/Gradle。')
    add_body_paragraph(doc, '仓库卫生与行尾统一：新增.gitattributes统一行尾——仓库内一律LF（* text=auto eol=lf），.java/.sql/.md/.txt/.py/.sh/.json/.xml/.iml强制LF，.cmd/.bat/.ps1强制CRLF（cmd.exe解析需要），jar/db/docx/pptx/png/zip标记binary不做转换，消除Mac与Windows协作时"整文件每行都改了"的假diff。mindflow.db及其-wal/-shm/-journal日志侧车文件、exports/、*.docx、提交版/均在.gitignore中。换机迁移：数据库采用WAL日志模式，运行期间会产生-wal/-shm侧车文件；本版本保留了主菜单[0]干净退出路径，正常退出时WAL会checkpoint、侧车文件随之删除（实测正常退出后目录里只剩mindflow.db），因此务必先正常退出再整目录拷贝（含mindflow.db）换机，Mac/Linux/Windows通用；打包发给他人时不要携带mindflow.db。')
    
    doc.add_page_break()
    
    # ========== CHAPTER 3: 系统详细需求分析 ==========
    add_heading(doc, '3 系统详细需求分析', level=1)
    add_body_paragraph(doc, '本章对MindFlow考研备考复习系统的各功能模块进行详细的需求分析，明确每个功能的输入、处理逻辑和输出要求。以下表格对各模块的功能需求进行了系统化的梳理和描述。')
    
    req_data = [
        ['用户管理', '用户注册', '用户名、密码、确认密码、可选考研目标信息', '校验用户名格式与密码长度（6-128，输完即时校验）；检查用户名唯一性；密码PBKDF2哈希加密；事务内写入users表并初始化4个预设科目', '返回User对象；控制台提示注册成功'],
        ['用户管理', '用户登录', '用户名、密码', '查询users表；常量时间验证密码哈希；旧格式透明升级；设置当前会话用户', '登录成功返回User对象；失败统一提示用户名或密码不正确'],
        ['用户管理', '修改密码', '原密码、新密码、确认新密码', '验证原密码正确性；校验新密码长度；更新users表password字段', '控制台提示修改成功'],
        ['用户管理', '更新个人信息', '目标院校、目标专业、考试年份、考试日期', '获取当前用户；更新对应字段（回车保留原值）；写入users表', '控制台提示更新成功'],
        ['用户管理', '删除账号', '当前密码', '验证密码；删除users表记录，外键级联清理题库与学习记录', '控制台提示账号已删除'],
        ['科目管理', '查看科目列表', '当前用户ID', '查询subjects表；GROUP BY批量统计每个科目的题目数量', '格式化显示科目列表含题目计数'],
        ['科目管理', '添加科目', '科目名、满分', '获取当前用户ID；同名查重；插入subjects表', '返回Subject对象'],
        ['题库管理', '添加题目', '科目ID、题型、难度、内容、选项/答案、解析', '通过QuestionFactory创建对应子类；插入questions表', '返回Question对象含自增ID'],
        ['题库管理', '查看题目列表', '科目ID', '查询questions表；格式化显示题型、难度、内容摘要', '控制台显示题目列表'],
        ['题库管理', '搜索题目', '科目ID、关键词', '转义LIKE通配符后模糊匹配content字段', '返回匹配的Question列表'],
        ['答题练习', '随机刷题', '科目ID、题目数量', '从questions表随机抽取指定数量题目', '进入逐题作答流程'],
        ['答题练习', '只做未做题', '科目ID、题目数量', 'NOT EXISTS子查询排除本人已答过的题目后随机抽取', '进入逐题作答流程'],
        ['答题练习', '按题型练习', '科目ID、题型、题目数量', '按题型随机抽取指定数量题目', '进入逐题作答流程'],
        ['答题练习', '重做错题', '题目数量', '查询wrong_questions表中未掌握的题目（跳过已掌握），批量取回题目详情', '进入错题重做流程'],
        ['答题练习', '判分处理', '题目对象、用户答案', '通过GradingStrategyFactory获取对应策略；执行grade方法', '返回布尔值表示是否正确'],
        ['答题练习', '答题记录', '用户ID、题目ID、答案、是否正确、用时', '同一事务内插入answer_records表、UPSERT错题本（答错累计错次，答对标记已掌握）', '本轮结束显示统计摘要'],
        ['错题本', '查看错题列表', '当前用户ID', '联查wrong_questions和questions表（批量IN查询）', '格式化显示错题信息和掌握状态'],
        ['错题本', '查看答案解析', '错题序号', '展示题目、正确答案与解析', '控制台输出错题详情'],
        ['错题本', '标记已掌握', '错题序号', 'mastery_level置3并记录resolved_at；重做时跳过', '控制台提示已标记为掌握'],
        ['每日计划', '设置今日目标', '目标题数', '事务内创建或更新当天daily_plans记录，回填今日已完成数', '控制台提示目标已设置'],
        ['每日计划', '查看今日计划', '当前用户ID', '查询当天计划；统计今日答题数', '显示完成进度与考试倒计时'],
        ['每日计划', '设置考试日期', '考试日期(yyyy-MM-dd)', '格式校验后写入users.exam_date；输入0清除', '主菜单显示倒计时'],
        ['学习统计', '综合面板', '当前用户ID', '聚合answer_records、wrong_questions数据', '显示今日/累计做题数、正确率、待重做错题数'],
        ['学习统计', '最近答题记录', '当前用户ID', '取最近20条answer_records，批量联查题目', '可逐条回看当时答案与解析'],
        ['学习统计', '导出报告', '当前用户ID', '批量聚合各科统计；CSV公式注入中和；文件名白名单净化后导出', '返回导出文件路径'],
    ]
    add_table_with_data(doc, ['模块', '功能', '输入', '处理逻辑', '输出'], req_data)
    
    doc.add_page_break()
    
    # ========== CHAPTER 4: 总体方案确认 ==========
    add_heading(doc, '4 总体方案确认', level=1)
    
    add_heading(doc, '4.1 系统总体结构确认', level=2)
    add_body_paragraph(doc, 'MindFlow考研备考复习系统采用经典的分层架构设计，将整个系统划分为表现层、业务逻辑层、数据访问层和数据存储层四个层次。这种分层架构使得各层职责清晰、相互解耦，便于独立开发、测试和维护。')
    add_body_paragraph(doc, '表现层（Console UI）：由Main.java中的菜单驱动循环构成，负责接收用户输入、调用业务服务、格式化输出结果。该层不包含任何业务逻辑，仅作为用户与系统交互的入口。')
    add_body_paragraph(doc, '业务逻辑层（Service）：包含UserService、SubjectService、QuestionService、QuizService、WrongBookService、PlanService、StatisticsService共7个核心服务类，以及SampleDataService辅助服务（首次使用自动导入121道示例题）。每个服务类采用单例模式（Singleton），通过getInstance()方法获取实例，确保全局状态一致性。业务逻辑层负责业务流程编排、数据校验、异常处理和跨模块协调。')
    add_body_paragraph(doc, '数据访问层（DAO）：包含UserDao、SubjectDao、QuestionDao、AnswerRecordDao、WrongQuestionDao、DailyPlanDao、StudySessionDao、KnowledgePointDao共8个DAO类，均继承自BaseDao基类。DAO层封装了所有SQL操作，对外提供面向对象的CRUD接口，屏蔽了底层数据库细节。')
    add_body_paragraph(doc, '数据存储层（SQLite）：使用SQLite嵌入式数据库，数据库文件存储在本地磁盘上，无需独立的数据库服务器进程。通过DbUtil工具类统一管理数据库连接：进程内共享单一Connection + 全局可重入公平锁（ReentrantLock dbLock）串行化所有数据库访问，事务状态用ThreadLocal<Connection> txConnection与ThreadLocal<Integer> txDepth按线程隔离；开启journal_mode=WAL、synchronous=NORMAL、busy_timeout=5000与外键约束；提供SAVEPOINT嵌套事务支持；并通过PRAGMA user_version实现schema增量迁移（当前v3）。Main只在finally里调用一次幂等的DbUtil.shutdown()释放连接并归还dbLock。')
    
    add_heading(doc, '4.2 系统架构及模块设计', level=2)
    
    add_heading(doc, '4.2.1 系统架构', level=3)
    add_body_paragraph(doc, '系统整体架构遵循MVC（Model-View-Controller）设计思想的控制台变体。Model层由model包下的实体类组成，包括User、Subject、Question及其子类（ChoiceQuestion、TrueFalseQuestion、FillBlankQuestion）、AnswerRecord、WrongQuestion、DailyPlan、StudySession、KnowledgePoint等。View层和Controller层合并为Main.java中的控制台交互逻辑，通过调用Service层的方法来完成业务处理。')
    add_body_paragraph(doc, '系统还包含了util工具包（ConsoleUtil、DbUtil、FileExportUtil、PasswordUtil、MaskedPassword、PasswordDialog、JsonUtil、TimestampUtil、LogUtil）、exception异常包（BusinessException、DataNotFoundException、DuplicateException、DataAccessException、EndOfInputException）、factory工厂包（QuestionFactory）和strategy策略包（GradingStrategy接口及其三个实现类与GradingStrategyFactory）。这些辅助模块为核心业务提供了基础设施支撑：MaskedPassword与PasswordDialog实现三环境自适应的密码掩码输入，JsonUtil提供不依赖第三方库的JSON解析，TimestampUtil提供多格式容错的时间解析，LogUtil为纯JDK日志实现，DataAccessException将SQL细节与用户提示隔离，EndOfInputException支撑输入流耗尽时的优雅退出。项目中没有任何后台线程或常驻调度线程。')
    
    add_heading(doc, '4.2.2 设计模式应用', level=3)
    add_body_paragraph(doc, 'MindFlow系统在多个关键场景中运用了经典的面向对象设计模式，以下逐一说明：')
    
    add_body_paragraph(doc, '（1）工厂模式（Factory Pattern）：QuestionFactory类作为题目创建的统一入口，提供了createChoice()、createTrueFalse()、createFillBlank()三个静态工厂方法，以及createFromResultSet()方法用于从数据库ResultSet构建多态对象。工厂模式将对象的创建逻辑集中管理，避免了在业务代码中直接使用new关键字创建具体子类，提高了代码的可扩展性——当需要新增题型时，只需在工厂类中添加对应的创建方法即可。', bold=False)
    
    add_body_paragraph(doc, '（2）策略模式（Strategy Pattern）：GradingStrategy接口定义了grade()、getCorrectAnswerDisplay()、getTypeCode()三个方法，分别对应判分逻辑、正确答案展示和题型标识。ChoiceGrading、TrueFalseGrading、FillBlankGrading三个实现类分别处理选择题的大小写不敏感比较、判断题的T/F匹配和填空题的多空JSON解析。GradingStrategyFactory根据题型代码返回对应的策略实例。策略模式使得判分逻辑与答题流程完全解耦，新增题型只需增加一个策略实现类。')
    
    add_body_paragraph(doc, '（3）模板方法模式（Template Method Pattern）：Question抽象基类定义了formatDisplay()方法作为题目展示的模板，其中包含题型标签、难度星级和内容显示的通用逻辑。ChoiceQuestion子类重写了该方法，在父类输出的基础上追加了A/B/C/D四个选项的显示。模板方法模式确保了所有题型的展示格式保持一致的基础框架，同时允许子类定制特定部分。')
    
    add_body_paragraph(doc, '（4）单例模式（Singleton Pattern）：Service类和DAO类采用饿汉式单例（private static final INSTANCE字段+getInstance()方法）；DbUtil因构造过程涉及数据库连接与迁移，采用双重检查锁（double-checked locking）懒加载单例——volatile instance字段+synchronized(DbUtil.class)块内二次判空，既保证多线程下只初始化一次，又让后续getInstance()调用无需加锁；并额外提供resetInstanceForTest()供集成测试注入临时库路径。单例模式确保全局只有一个服务实例，避免重复创建带来的资源浪费和状态不一致问题，特别适合管理共享数据库连接和用户会话状态。')
    
    add_body_paragraph(doc, '（5）DAO模式（Data Access Object Pattern）：BaseDao抽象基类以模板方法的方式封装JDBC通用流程——获取DbUtil托管连接（进程共享连接或事务绑定连接）、PreparedStatement参数绑定、ResultSet行映射（RowMapper函数式接口）、资源关闭与异常转译（SQLException统一包装为DataAccessException），对外提供queryList/queryOne/queryForList/update/insertAndReturnKey/queryCount/queryLong/queryGrouped等通用操作；各具体DAO类继承BaseDao，只提供SQL语句与行映射逻辑。BaseDao的五处通用操作（queryForList/update/insertAndReturnKey/queryLong/queryGrouped）均先持有DbUtil的全局可重入公平锁（getDbLock().lock()/unlock()），把对SQLite单写者模型的访问串行化，保证线程安全。DAO模式将数据访问逻辑与业务逻辑分离，业务层不关心SQL细节，将来更换数据库只需修改DAO层。')
    
    doc.add_page_break()
    
    # ========== CHAPTER 5: 功能模块详细设计 ==========
    add_heading(doc, '5 功能模块详细设计', level=1)
    add_body_paragraph(doc, '本章对MindFlow考研备考复习系统的七个核心功能模块进行详细设计说明。每个模块按照"模块概述→功能点说明→核心代码展示"的结构组织，代码来源于项目实际源码文件，确保设计与实现的一致性。')
    
    # ----- 5.1 用户管理模块 -----
    add_heading(doc, '5.1 用户管理模块', level=2)
    add_body_paragraph(doc, '用户管理模块是系统的基础模块，负责用户的注册、登录、登出和个人信息管理等核心功能。该模块通过UserService业务服务类和UserDao数据访问类协同工作，实现了完整的用户生命周期管理。用户注册时系统会在同一事务内为新用户初始化政治、英语、数学、专业课四个考研预设科目，确保用户首次登录后即可开始使用系统，且注册与科目初始化要么全部成功要么全部回滚。密码采用PBKDF2WithHmacSHA256算法（210000次迭代+16字节随机盐）哈希存储，存储格式为带版本号的"pbkdf2-sha256$迭代次数$盐$哈希"；对历史SHA-256格式账号保持兼容并在登录成功后透明升级。登录失败统一提示"用户名或密码不正确"；登录失败锁定属于联网服务防护范畴，本地单机课程作业不在演示范围。该模块涉及的数据表为users表和subjects表。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、用户注册功能：用户在控制台输入用户名和密码（掩码输入，逐字显示*）后，系统立即校验密码强度（长度6-128个字符，只校验长度，由PasswordUtil.checkPasswordPolicy()实现），不合格马上提示，不必等到填完考研信息才报错；随后要求再输一次密码确认一致。用户名格式校验为2-32位字母、数字、下划线、中划线或中文，不含空格与控制字符。之后询问是否填写考研目标信息（y则依次填目标院校、目标专业、四位考试年份）。系统查询users表检查用户名是否已被占用，若已存在则抛出DuplicateException异常；数据库UNIQUE约束作为兜底，冲突时同样转译为DuplicateException。校验通过后使用PasswordUtil.hashPassword()进行PBKDF2哈希处理。用户插入与initPresetSubjects()四个预设科目的批量插入在DbUtil.executeInTransaction()的同一事务中完成，任一步失败整体回滚，杜绝"有用户无科目"的中间态。')
    
    add_body_paragraph(doc, '2、用户登录功能：登录流程分为三步。（a）凭证校验：通过UserDao.findByUsername()查询用户，使用PasswordUtil.verifyPassword()以MessageDigest.isEqual常量时间比较哈希，防止时序攻击；用户不存在或密码错误统一提示"用户名或密码不正确，请重试"。（b）透明升级：校验成功后若PasswordUtil.needsRehash()判定存储哈希为旧SHA-256格式或迭代次数低于当前标准，则立即用当前参数重新哈希并回写users表，老账号无感完成算法升级。（c）建立会话：将User对象赋值给currentUser建立会话上下文。登录成功后SampleDataService.initIfEmpty()检查题库，为空则自动导入121道示例题。')
    
    add_body_paragraph(doc, '3、用户登出功能：将currentUser字段置为null，清除会话上下文。登出前会输出提示信息告知用户已成功退出。登出后再次调用需要登录的功能时会触发"请先登录"异常。')
    
    add_body_paragraph(doc, '4、修改密码功能：用户输入原密码、新密码和确认新密码（均为掩码输入）后，系统先验证原密码的正确性，再用checkPasswordPolicy()校验新密码长度，两次新密码不一致则提示重输。验证通过后使用PasswordUtil.hashPassword()对新密码进行PBKDF2哈希处理，调用UserDao.updatePassword()方法更新users表中的password字段，并同步内存态避免后续再次触发升级判断。')
    
    add_body_paragraph(doc, '5、更新个人信息功能：用户可以修改目标院校、目标专业、考试年份和考试日期四项个人信息（账号统一用用户名展示，不再维护独立昵称）。系统获取当前登录用户对象，更新对应字段后调用UserDao.update()方法将变更写入users表。各项直接回车保留原值；考试年份输入0清除，需为四位数字（1000-9999）；考试日期按yyyy-MM-dd格式校验。')

    add_body_paragraph(doc, '6、删除账号功能：控制台先提示删除后题库和学习记录也会删除且无法恢复，要求输入当前密码确认（直接回车取消）。密码验证通过后删除users表记录，答题记录、错题本等关联数据由外键ON DELETE CASCADE级联清理，最后清空会话。')

    add_body_paragraph(doc, '7、密码掩码输入功能：ConsoleUtil.readPassword()缓存System.console()并判空分流，实现三环境自适应——系统终端（Mac Terminal/iTerm、Linux tty、Windows PowerShell）下由MaskedPassword逐字显示*并支持退格：Windows走PowerShell [Console]::ReadKey子进程，Unix走stty -echo -icanon + /dev/tty；IDEA等无系统控制台窗口时由PasswordDialog弹出独立Swing密码框（JPasswordField），避免明文回显；无控制台且无图形界面（纯SSH无X11、CI）时通过GraphicsEnvironment.isHeadless()检测并明确报错提示改用系统终端。任何情况下都不明文回显密码，已在macOS真实伪终端下实测注册全程显示********。')
    
    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（UserService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/UserService.java'))
    
    doc.add_page_break()
    
    # ----- 5.2 科目管理模块 -----
    add_heading(doc, '5.2 科目管理模块', level=2)
    add_body_paragraph(doc, '科目管理模块负责考研科目的查看与添加。该模块通过SubjectService业务服务类和SubjectDao数据访问类协同工作。系统预设了政治、英语、数学、专业课四个标准考研科目，这些预设科目不允许删除但可以修改描述和总分。用户还可以根据自身情况添加自定义科目。knowledge_points表与SubjectService的知识点方法（getKnowledgePoints/addKnowledgePoint/displayKnowledgePoints）保留但菜单未开放完整入口，不作为已交付功能介绍。该模块涉及的数据表为subjects表（knowledge_points表保留备用）。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、查看科目列表功能：通过SubjectDao.findByUserId()方法查询当前用户的所有科目，然后调用QuestionDao.countBySubjects()以单条GROUP BY批量统计各科题目数量（消除逐科目COUNT的N+1查询）。输出时区分预设科目和自定义科目（预设科目带"[预设]"标记），并显示科目名称、总分和题目数量三项信息。')
    
    add_body_paragraph(doc, '2、添加自定义科目功能：获取当前用户ID，校验科目名称（1-32个字符）与满分（0-1000之间的正数），同一用户下同名查重后创建Subject对象（preset默认为false），调用SubjectDao.insert()方法写入subjects表。添加成功后控制台输出确认信息并返回带有自增ID的Subject对象。菜单入口为"更多→我的科目→添加科目"，输入科目名称与满分（默认150）。')
    
    add_body_paragraph(doc, '3、修改科目信息功能：对于预设科目，只允许修改描述和总分两个字段，名称保持不变；对于自定义科目，名称、描述和总分均可修改。修改后调用SubjectDao.update()方法更新subjects表对应记录。该方法在Service层保留，当前菜单未开放入口。')
    
    add_body_paragraph(doc, '4、删除科目功能：首先检查目标科目是否为预设科目，若是则直接拒绝删除并抛出异常。对于自定义科目，先统计其下的题目数量，若有题目则提示用户确认是否级联删除。用户确认后在事务内调用SubjectDao.delete()方法删除subjects表记录（关联的题目和知识点通过外键级联删除）。该方法在Service层保留，当前菜单未开放入口。')
    
    add_body_paragraph(doc, '5、选择科目功能：列出当前用户所有科目及其题目数量（批量统计），让用户通过数字编号选择一个科目，[0]返回上一级。该方法被答题练习、题库管理等其他模块调用，作为科目前置选择的统一入口。')
    
    add_body_paragraph(doc, '6、知识点方法（保留未开放）：SubjectService保留getKnowledgePoints()、addKnowledgePoint()、displayKnowledgePoints()三个方法，支持向指定科目添加知识点并以parentId形成树形层级结构，均带user_id归属校验；KnowledgePointDao提供findBySubjectId/findChildren/findById/insert/delete操作。当前菜单未开放完整入口，不作为已交付功能介绍。')
    
    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（SubjectService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/SubjectService.java'))
    
    doc.add_page_break()
    
    # ----- 5.3 题库管理模块 -----
    add_heading(doc, '5.3 题库管理模块', level=2)
    add_body_paragraph(doc, '题库管理模块是系统的核心数据管理模块，负责选择题、判断题、填空题三种题型的管理操作。该模块通过QuestionService业务服务类、QuestionFactory工厂类和QuestionDao数据访问类协同工作。QuestionFactory运用工厂模式统一创建不同类型的题目对象，并通过createFromResultSet()方法实现从数据库结果集到多态对象的映射。每道题目包含所属科目、关联知识点、难度等级（1-5星）、题目内容、答案和解析等信息。首次使用时SampleDataService自动导入121道课程演示用示例题（选择题70道+判断题36道+填空题15道），覆盖政治、英语、数学、专业课四科，全部INSERT包裹在单个事务中；示例题不是官方真题库、未经专业审核。当前菜单开放查看题目、添加题目、搜索题目三个入口。该模块涉及的数据表为questions表。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、添加选择题功能：接收科目ID、知识点ID、难度、题目内容、四个选项（A/B/C/D）、正确答案和解析参数。通过QuestionFactory.createChoice()创建ChoiceQuestion对象，设置知识点ID和解析后调用QuestionDao.insert()写入questions表。数据库中以question_type="CHOICE"标识，option_a/b/c/d字段存储四个选项内容。')
    
    add_body_paragraph(doc, '2、添加判断题功能：接收科目ID、知识点ID、难度、题目内容、答案（T/F）和解析参数。通过QuestionFactory.createTrueFalse()创建TrueFalseQuestion对象。数据库中question_type="TRUE_FALSE"，answer字段存储"T"或"F"。')
    
    add_body_paragraph(doc, '3、添加填空题功能：接收科目ID、知识点ID、难度、题目内容、答案和解析参数。填空题的答案支持两种格式：单个空直接填写答案文本，多个空使用JSON格式{"1":"答案1","2":"答案2"}。数据库中question_type="FILL_BLANK"。')
    
    add_body_paragraph(doc, '4、交互式添加题目功能：提供控制台引导式的题目添加流程。首先让用户选择题型，然后依次输入题目内容、难度（1-5，默认3）、解析等信息。对于选择题还需输入四个选项和正确答案（A/B/C/D），判断题输入T/F答案，填空题输入答案文本。整个过程有完善的输入校验和错误提示：题干非空且不超过2000字符，选项不超过500字符，选择题答案必须为A-D、判断题必须为T/F，填空题JSON答案入库前用JsonUtil预解析校验合法性，难度自动钳制到1-5。')
    
    add_body_paragraph(doc, '5、查看题目列表功能：通过QuestionDao.findBySubjectId()获取指定科目的所有题目，以编号列表形式展示每道题的题型、难度星级、ID和内容摘要（截取前60个字符）。')
    
    add_body_paragraph(doc, '6、搜索题目功能：通过QuestionDao.search()方法在指定科目范围内按关键词模糊搜索题目内容，关键词经escapeLike()转义%、_与反斜杠并配合ESCAPE子句，返回匹配的Question列表。')
    
    add_body_paragraph(doc, '7、删除题目功能：先通过QuestionDao.findById()确认题目存在，再经SubjectService.getSubject()校验题目所属科目归当前用户所有，然后提示用户确认操作，确认后在事务内调用QuestionDao.delete()删除questions表记录，关联答题记录与错题由外键CASCADE清理。该方法在Service层保留，当前菜单未开放入口。')
    
    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（QuestionService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/QuestionService.java'))
    add_body_paragraph(doc, '工厂类（QuestionFactory.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('factory/QuestionFactory.java'))
    
    doc.add_page_break()
    
    # ----- 5.4 答题练习模块 -----
    add_heading(doc, '5.4 答题练习模块', level=2)
    add_body_paragraph(doc, '答题练习模块是系统的核心业务模块，提供随机刷题、只做未做题、按题型练习三种刷题模式，以及错题本驱动的重做错题模式。该模块通过QuizService业务服务类协调QuestionDao、AnswerRecordDao、WrongQuestionDao、StudySessionDao、DailyPlanDao等多个数据访问类完成完整的答题流程。判分逻辑采用策略模式，通过GradingStrategyFactory根据题型动态获取对应的GradingStrategy实现类。每道题作答完毕后，系统在同一数据库事务中保存答题记录到answer_records表、以原子UPSERT更新错题本状态（答错累计错次并重置掌握度，答对标记已掌握），两者要么全部落库要么全部回滚；练习结束后写入study_sessions学习会话，并以SQL原子自增更新当日计划进度。该模块涉及的数据表包括questions表、answer_records表、wrong_questions表、study_sessions表和daily_plans表。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、随机刷题功能：用户指定科目和题目数量（0-100，默认5）后，通过QuestionDao.findRandom()方法从questions表中随机抽取指定数量的题目。进入逐题作答循环，每道题显示题目内容后等待用户输入答案，同时使用System.currentTimeMillis()记录答题用时；直接回车可提前结束本轮。')

    add_body_paragraph(doc, '2、只做未做题功能：通过QuestionDao.findUnanswered()以NOT EXISTS子查询排除当前用户已答过的题目后随机抽取，只练新题；没有未做题时提示可选随机刷题再练一遍。')
    
    add_body_paragraph(doc, '3、重做错题功能：通过WrongQuestionDao.findUnresolved(userId, limit)在SQL层限量获取当前用户未掌握的错题（跳过已掌握），再调用QuestionDao.findByIds()以单条IN(...)批量查询取回题目详情，消除旧版本逐题findById()的N+1查询问题。若没有需要重做的错题则给出提示。')
    
    add_body_paragraph(doc, '4、按题型练习功能：让用户选择题型（选择题/判断题/填空题），通过QuestionDao.findRandomByType()随机抽取指定科目下该题型的题目进入作答流程。')
    
    add_body_paragraph(doc, '5、策略模式判分功能：每道题作答后，通过GradingStrategyFactory.getStrategy(typeCode)获取对应的判分策略。选择题使用ChoiceGrading进行大小写不敏感的字母比较；判断题使用TrueFalseGrading进行T/F匹配（兼容"对/错、正确/错误"中文输入）；填空题使用FillBlankGrading基于自研JsonUtil解析多空答案——正确处理值中含逗号/冒号、转义引号等边界场景（旧实现按逗号裸拆JSON会误判），并支持以半角"/"或全角"／"分隔的等价答案（如"rains / should rain"任一匹配即判对）；标准答案写作"(should) start"时同时接受"start"与"should start"，半角()与全角（）括号均支持，而数学表达式中的括号（如"f(x):x>0"）不会被误当作可选词，有专门用例守护。用户多空答案用分号分隔，半角";"与全角"；"均可；比较前统一折叠多余空白（含全角空格\u3000）并按Locale.ROOT转小写，避免土耳其语等区域设置造成的大小写折叠差异。正确答案展示会列出该空全部等价写法并标注"任选一个"。判分结果以布尔值返回，答完立即显示对错、正确答案与解析。')
    
    add_body_paragraph(doc, '6、答题记录保存功能：每道题作答完毕后，recordAnswer()方法在DbUtil.executeInTransaction()开启的单个事务内完成两件事：创建AnswerRecord对象（用户ID、题目ID、用户答案、是否正确、用时毫秒数）写入answer_records表；联动更新错题本。事务保证了"有答题记录必有对应错题状态"的一致性，中途异常整体回滚。这些记录是学习统计和错题追踪的数据基础。')
    
    add_body_paragraph(doc, '7、错题本联动功能：答对时调用WrongQuestionDao.markResolved()将该题mastery_level置3并记录resolved_at（移出待重做列表）；答错时调用WrongQuestionDao.addOrUpdate()——该方法使用SQLite原生"INSERT ... ON CONFLICT(user_id,question_id) DO UPDATE"原子UPSERT，一条SQL完成"不存在则插入、存在则错次加1且掌握度清零"，消除了旧版本"先SELECT再INSERT/UPDATE"的TOCTOU竞态（并发下会因UNIQUE冲突抛异常或产生重复行）。再次答错已掌握的题会重新计入待重做列表。')
    
    add_body_paragraph(doc, '8、本轮统计展示功能：所有题目作答完毕后，汇总显示做了多少题、答对多少题、答错多少题。同时在收尾事务中调用DailyPlanDao.increaseActualCount()以"UPDATE ... SET actual_count = actual_count + ?"的SQL原子自增更新当日计划进度（替代旧版本读-改-写的竞态写法），达标时自动置is_completed=1。')

    add_body_paragraph(doc, '9、学习会话记录功能：每轮练习开始时向study_sessions表插入会话记录（用户ID、科目ID、开始时间），结束时回写结束时间、累计时长毫秒数与完成题数，修复了旧版本只建表不写入导致时长恒为0的缺陷。输入流意外结束（EOF）时练习循环立即中断并在finally中正常收尾会话，不会空转。')

    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（QuizService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/QuizService.java'))
    add_body_paragraph(doc, '策略接口（GradingStrategy.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('strategy/GradingStrategy.java'))
    add_body_paragraph(doc, '选择题判分策略（ChoiceGrading.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('strategy/ChoiceGrading.java'))
    
    doc.add_page_break()
    
    # ----- 5.5 错题本模块 -----
    add_heading(doc, '5.5 错题本模块', level=2)
    add_body_paragraph(doc, '错题本模块负责自动收集和管理用户答错的题目，是系统复习体系的核心——复习由错题本驱动。该模块通过WrongBookService业务服务类和WrongQuestionDao数据访问类协同工作。每当用户在答题练习中答错一道题，系统会自动将该题加入错题本或增加错误次数并重置掌握度；答对时标记已掌握。掌握程度分为四个等级：未掌握(0)、部分掌握(1)、基本掌握(2)、已掌握(3)，界面以"待重做/已重做"直观展示。该模块涉及的数据表为wrong_questions表和questions表（联查获取题目详情）。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、查看全部错题功能：通过WrongQuestionDao.findByUserId()获取当前用户的所有错题记录（按掌握度升序、错次降序排列），然后收集全部questionId调用QuestionDao.findByIds()以单条IN(...)查询批量取回题目详情，构建Map后逐条组装展示——将旧版本"每条错题一次findById"的N+1查询（100条错题101次SQL）优化为固定2次SQL。输出时显示序号、题目内容摘要（截取前50个字符）、错误次数和掌握状态（待重做/已重做）。若错题本为空则显示鼓励信息。')
    
    add_body_paragraph(doc, '2、查看答案解析功能：在错题列表输入序号即可查看该题详情——完整题目、正确答案与解析（复用QuestionService.showQuestionDetails()），帮助用户理解错因。输入0返回上一级。')
    
    add_body_paragraph(doc, '3、标记已掌握功能：查看未掌握错题详情时可选择"标记已掌握"，调用WrongQuestionDao.markResolved()将mastery_level置3并记录resolved_at时间戳；重做错题时会跳过这道题。已掌握的题再次答错会重新加入待重做列表。')
    
    add_body_paragraph(doc, '4、错题统计摘要功能：通过WrongQuestionDao.summary()以单条"SELECT COUNT(*), SUM(CASE WHEN mastery_level<3 THEN 1 ELSE 0 END)"聚合SQL同时取回错题总数与未掌握数（替代旧版本拉全量记录到内存逐条计数），学习统计面板据此显示待重做错题数。该功能为用户提供了错题管理的宏观视角，帮助用户评估自己的薄弱环节改善情况。')
    
    add_body_paragraph(doc, '5、错题本自动更新机制：该机制嵌入在QuizService的答题事务中。答错时调用WrongQuestionDao.addOrUpdate()，以SQLite原生UPSERT（ON CONFLICT(user_id,question_id) DO UPDATE SET wrong_count=wrong_count+1, mastery_level=0, resolved_at=NULL）单语句原子完成"新增或累计"，消除了旧版本"先SELECT再INSERT/UPDATE"的TOCTOU竞态写法（集成测试以8线程×5次并发UPSERT验证：无异常、同一用户同一题目始终只有一行、错次精确等于40，不丢不重——全局可重入锁把并发写入串行化）。答对时调用WrongQuestionDao.markResolved()，mastery_level置3并记录resolvedAt时间戳。')
    
    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（WrongBookService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/WrongBookService.java'))
    
    doc.add_page_break()
    
    # ----- 5.6 每日计划模块 -----
    add_heading(doc, '5.6 每日计划模块', level=2)
    add_body_paragraph(doc, '每日计划模块为用户提供学习目标制定和进度追踪功能，帮助考生养成规律学习的习惯。该模块通过PlanService业务服务类和DailyPlanDao、AnswerRecordDao数据访问类协同工作。用户可以设置今日目标题数，系统自动统计当日实际答题数量并展示完成进度。此外还支持设置考试日期（主菜单显示倒计时）与查看最近7天的计划历史。DAO层另实现真实语义的连续打卡天数（countStreak）与近30天完成天数（countCompletedDays）两项独立统计并有4项集成测试覆盖，但当前菜单没有展示入口，不作为已交付功能介绍。该模块涉及的数据表为daily_plans表、answer_records表和users表（考试日期）。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、设置今日目标功能：用户输入今天想做的题数（0-500，输入0返回），PlanService.setTodayTarget()在事务内查询当天计划：不存在则创建DailyPlan对象（userId、planDate、targetCount）插入daily_plans表并回填今日已完成数；已存在则更新目标值并按当前完成数重算is_completed。设置成功后控制台提示目标题数。')
    
    add_body_paragraph(doc, '2、查看今日计划功能：通过DailyPlanDao.findToday()获取当天的计划记录，调用AnswerRecordDao.countToday()统计今日答题数，显示"今天做了N题，目标M题"的进度信息；未设置目标时提示。进入每日计划菜单同时显示考试倒计时。')
    
    add_body_paragraph(doc, '3、查看近期计划功能：通过DailyPlanDao.findRecent()获取最近7天的计划记录，以列表形式展示每天的日期、完成题数和目标题数（完成N/M题）。')
    
    add_body_paragraph(doc, '4、设置考试日期功能：用户输入yyyy-MM-dd格式的考试日期（输入0清除，回车返回），UserService.setExamDate()做格式校验后写入users.exam_date。设置后主菜单与每日计划页显示"距离考试还有N天"倒计时；日期已过去或格式错误时给出相应提示。')
    
    add_body_paragraph(doc, '5、进度自动更新机制：在QuizService的答题流程结束后，调用DailyPlanDao.increaseActualCount()以SQL原子自增（actual_count=actual_count+?）累加当日计划的完成数，达到目标时同步置is_completed=1，避免了读-改-写竞态，确保计划进度与实际答题行为实时同步。')
    
    add_body_paragraph(doc, '6、连续打卡计算功能（DAO层已实现并有测试覆盖，界面入口未开放）：DailyPlanDao.countStreak()先用单条SQL取回近400天内所有is_completed=1的计划日期（findCompletedDates），再在内存中从今日（今日未完成则从昨日，避免"今天还没打卡就清零"的误判）向前逐日回溯：日期连续则计数加1，遇到断档立即停止。修复了旧版本直接把"近30天完成天数"当作"连续打卡天数"展示的语义错误——两者现在由countStreak()与countCompletedDays()分别计算，4项集成测试验证了连续、断档中断、今日未打卡不清零、无完成计划四种场景。当前菜单没有展示入口，不作为已交付功能介绍。')

    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（PlanService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/PlanService.java'))
    
    doc.add_page_break()
    
    # ----- 5.7 学习统计模块 -----
    add_heading(doc, '5.7 学习统计模块', level=2)
    add_body_paragraph(doc, '学习统计模块为用户提供学习数据分析功能，帮助考生量化学习效果、发现薄弱环节。该模块通过StatisticsService业务服务类聚合AnswerRecordDao、WrongQuestionDao、QuestionDao等多个数据源的信息，在控制台呈现统计面板与最近答题记录。此外还支持将各科统计数据导出为CSV文件，方便用户在Excel等工具中进行更深入的分析。该模块涉及的数据表包括answer_records表、wrong_questions表、questions表和subjects表。')
    add_body_paragraph(doc, '下面对其功能进行说明：')
    
    add_body_paragraph(doc, '1、综合统计面板功能：showDashboard()方法是统计模块的核心入口，展示今日数据（todayStats()单条聚合SQL取回当天答题数与正确数）、累计数据（总答题数、总正确数）、总体正确率百分比，以及待重做错题数（summary()单条SQL取回错题总数与未掌握数）。主菜单另显示"今天已做N题"与考试倒计时。')

    add_body_paragraph(doc, '2、最近答题记录功能：showRecentAnswers()方法通过AnswerRecordDao.findRecent(userId, 20)取回最近20条答题记录，批量联查题目后按"时间 | 答对/答错 | 内容摘要"列表展示；输入序号可回看该条详情——当时提交的答案、判分结果、完整题目、正确答案与解析。题目已删除时给出提示。')
    
    add_body_paragraph(doc, '3、导出学习报告功能：exportReport()方法汇总各科的题库题数、答题总数、正确数和正确率数据——AnswerRecordDao.statsBySubjects()以单条GROUP BY聚合取回全部科目的答题数/正确数，QuestionDao.countBySubjects()以单条GROUP BY取回各科题库量，两条SQL替代旧版本"每科目两次查询"的N+1模式。调用FileExportUtil.exportCsv()生成带BOM头的UTF-8编码CSV文件（BOM保证Excel正确识别中文）。文件名前缀经白名单净化（仅保留中英文、数字、下划线、连字符，去除路径分隔符与前导点号，防路径穿越），拼接时间戳后缀保存在exports目录下。CSV字段自动处理逗号和引号转义；对以=、+、-、@、制表符、回车开头的单元格统一加单引号前缀中和，防止CSV公式注入（恶意题目内容导出后在Excel中被当作公式执行）。')
    
    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '业务逻辑层（StatisticsService.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('service/StatisticsService.java'))
    add_body_paragraph(doc, '文件导出工具（FileExportUtil.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('util/FileExportUtil.java'))
    
    doc.add_page_break()
    
    # ----- 5.8 复习机制设计（错题本驱动） -----
    add_heading(doc, '5.8 复习机制设计（错题本驱动）', level=2)
    add_body_paragraph(doc, '系统的复习由错题本驱动，形成"答错自动收录→重做未掌握→答对标记已掌握→再次答错重新计入"的闭环。为聚焦课堂讲解与现场演示，早期版本的定时复习提醒子系统的Java代码整体下线：ReviewService、ReviewReminderThread、ReviewReminderDao、ReviewReminder模型与src/thread后台线程包全部删除。review_reminders表本身仍在schema中保留（与knowledge_points一样属"保留但未开放完整菜单功能"的遗留结构），v2迁移还会清理其历史重复待复习记录并建立uk_review_pending部分唯一索引。项目中没有任何后台线程或常驻调度线程，所有交互都发生在主线程的控制台菜单循环中。')
    add_body_paragraph(doc, '下面对当前复习机制进行说明：')
    
    add_body_paragraph(doc, '1、答错自动收录：任意练习模式下答错一道题，QuizService的答题事务即调用WrongQuestionDao.addOrUpdate()以原子UPSERT收录进错题本——不存在则插入（错次1、掌握度0），已存在则错次加1、掌握度清零并清除resolved_at。同一用户同一题目由UNIQUE(user_id,question_id)约束保证至多一行。')
    
    add_body_paragraph(doc, '2、重做未掌握：错题本菜单选择"重做错题"并指定题数后，WrongQuestionDao.findUnresolved(userId, limit)按错次降序、最近答错时间降序限量取出mastery_level<3的题目，已掌握的题自动跳过；QuestionDao.findByIds()批量取回题目详情后进入与刷题一致的作答流程。')
    
    add_body_paragraph(doc, '3、答对标记已掌握：重做（或任何练习）中答对错题时，markResolved()将mastery_level置3并记录resolved_at，该题移出待重做列表；用户也可以在错题详情里手动"标记已掌握"。')
    
    add_body_paragraph(doc, '4、再次答错重新计入：已掌握的题再次答错时，UPSERT将掌握度清零、错次继续累计，重新回到待重做列表，保证薄弱环节不会被遗漏。')

    add_body_paragraph(doc, '5、数据一致性：错题状态更新与答题记录写入在同一事务内完成，中途异常整体回滚；集成测试验证了错题UPSERT两次仍只有一行、答对标记掌握后未掌握数归零、以及8线程×5次并发UPSERT的原子性（无异常、同一用户同一题目始终只有一行、错次精确等于40），另有shutdown释放dbLock回归（断言holdCount归零、tryLock成功，防止退出钩子永久park）。端到端实测在临时库上跑通了完整业务链路（建库迁移到v3→注册→登录→导入121题→随机抽题判分→错题UPSERT→标记已掌握→事务回滚→嵌套SAVEPOINT→shutdown幂等重连→删除账号级联清零）。')

    add_body_paragraph(doc, '核心代码展示：')
    add_body_paragraph(doc, '错题数据访问（WrongQuestionDao.java）：', bold=True, first_line_indent=False)
    add_code_block(doc, read_source('dao/WrongQuestionDao.java'))
    
    doc.add_page_break()
    
    # ========== CHAPTER 6: 数据库设计 ==========
    add_heading(doc, '6 数据库设计', level=1)
    
    add_heading(doc, '6.1 概念设计', level=2)
    add_body_paragraph(doc, 'MindFlow考研备考复习系统的数据库采用SQLite嵌入式关系数据库，共设计了9张数据表。系统实体关系模型以用户(User)为核心实体，一个用户可以拥有多个科目(Subject)，每个科目下可以有多个知识点(KnowledgePoint)和多道题目(Question)。用户的每次答题行为产生答题记录(AnswerRecord)，答错的题目进入错题本(WrongQuestion)。用户每天可以制定学习计划(DailyPlan)，每次连续学习产生学习会话(StudySession)。另有review_reminders表作为早期定时提醒子系统的遗留结构保留（Java侧提醒功能已删除，该表与knowledge_points一样属"保留但未开放完整菜单功能"）。')
    add_body_paragraph(doc, '各实体之间的主要关系如下：User与Subject为一对多关系（user_id外键）；Subject与Question为一对多关系（subject_id外键）；Subject与KnowledgePoint为一对多关系（subject_id外键）；KnowledgePoint支持自引用实现树形结构（parent_id外键指向自身表的kp_id）；Question与KnowledgePoint为多对一关系（kp_id外键，可为NULL）；User与AnswerRecord为一对多关系；User与WrongQuestion为一对多关系；User与DailyPlan为一对多关系；User与StudySession为一对多关系；Question与AnswerRecord为一对多关系；Question与WrongQuestion为一对多关系；review_reminders表通过user_id与question_id外键关联User和Question（遗留结构，未开放菜单功能）。所有指向users的外键均为ON DELETE CASCADE，删除账号时级联清理其全部数据。')
    
    add_heading(doc, '6.2 表设计', level=2)
    add_body_paragraph(doc, '以下对各数据表的字段结构进行详细说明。每张表均包含必要的约束条件以保证数据的完整性和一致性。')
    
    # users表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('users表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    users_rows = [
        ['user_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '用户唯一标识'],
        ['username', 'TEXT', 'NOT NULL UNIQUE', '登录用户名（2-32位字母/数字/下划线/中划线/中文）'],
        ['password', 'TEXT', 'NOT NULL', 'PBKDF2哈希（pbkdf2-sha256$迭代数$盐$哈希），兼容旧SHA-256格式'],
        ['nickname', 'TEXT', 'NOT NULL', '历史遗留列，为兼容旧库保留；统一写入用户名，界面不再使用独立昵称'],
        ['target_school', 'TEXT', 'NULL', '目标报考院校'],
        ['target_major', 'TEXT', 'NULL', '目标报考专业'],
        ['exam_year', 'INTEGER', 'NULL CHECK(1000-9999)', '考研年份（v3迁移新增，注册时可选填写）'],
        ['exam_date', 'TEXT', 'NULL', '考试日期(yyyy-MM-dd)，用户在每日计划中手动设置'],
        ['created_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '注册时间'],
        ['updated_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '最后更新时间'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], users_rows)
    doc.add_paragraph()  # spacing
    
    # subjects表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('subjects表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    subjects_rows = [
        ['subject_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '科目唯一标识'],
        ['user_id', 'INTEGER', 'NOT NULL, FK→users.user_id (CASCADE)', '所属用户'],
        ['name', 'TEXT', 'NOT NULL', '科目名称'],
        ['description', 'TEXT', 'NULL', '科目描述'],
        ['total_score', 'REAL', 'DEFAULT 150.0', '科目满分分值（预设：政治100/英语100/数学150/专业课150）'],
        ['is_preset', 'INTEGER', 'DEFAULT 0', '是否为预设科目(0/1)'],
        ['created_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '创建时间'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], subjects_rows)
    doc.add_paragraph()
    
    # knowledge_points表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('knowledge_points表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    kp_rows = [
        ['kp_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '知识点唯一标识'],
        ['subject_id', 'INTEGER', 'NOT NULL, FK→subjects.subject_id (CASCADE)', '所属科目'],
        ['parent_id', 'INTEGER', 'NULL, FK→knowledge_points.kp_id (SET NULL)', '父知识点ID(NULL表示根节点)'],
        ['name', 'TEXT', 'NOT NULL', '知识点名称'],
        ['sort_order', 'INTEGER', 'DEFAULT 0', '排序序号'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], kp_rows)
    add_body_paragraph(doc, '注：knowledge_points表与SubjectService的知识点方法保留但菜单未开放完整入口，不作为已交付功能介绍。')
    doc.add_paragraph()
    
    # questions表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('questions表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    questions_rows = [
        ['question_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '题目唯一标识'],
        ['subject_id', 'INTEGER', 'NOT NULL, FK→subjects.subject_id (CASCADE)', '所属科目'],
        ['kp_id', 'INTEGER', 'NULL, FK→knowledge_points.kp_id (SET NULL)', '关联知识点'],
        ['question_type', 'TEXT', "NOT NULL CHECK(IN('CHOICE','TRUE_FALSE','FILL_BLANK'))", '题型(CHOICE/TRUE_FALSE/FILL_BLANK)'],
        ['difficulty', 'INTEGER', 'DEFAULT 3 CHECK(1-5)', '难度等级(1-5星)'],
        ['content', 'TEXT', 'NOT NULL', '题目内容'],
        ['option_a', 'TEXT', 'NULL', '选项A(仅选择题)'],
        ['option_b', 'TEXT', 'NULL', '选项B(仅选择题)'],
        ['option_c', 'TEXT', 'NULL', '选项C(仅选择题)'],
        ['option_d', 'TEXT', 'NULL', '选项D(仅选择题)'],
        ['answer', 'TEXT', 'NOT NULL', '正确答案（填空题多空用JSON格式）'],
        ['explanation', 'TEXT', 'NULL', '题目解析'],
        ['created_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '创建时间'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], questions_rows)
    doc.add_paragraph()
    
    # answer_records表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('answer_records表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    ar_rows = [
        ['record_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '记录唯一标识'],
        ['user_id', 'INTEGER', 'NOT NULL, FK→users.user_id (CASCADE)', '答题用户'],
        ['question_id', 'INTEGER', 'NOT NULL, FK→questions.question_id (CASCADE)', '所答题目'],
        ['user_answer', 'TEXT', 'NOT NULL', '用户提交的答案'],
        ['is_correct', 'INTEGER', 'NOT NULL', '是否正确(0/1)'],
        ['time_spent_ms', 'INTEGER', 'DEFAULT 0', '答题耗时(毫秒)'],
        ['answered_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '答题时间'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], ar_rows)
    doc.add_paragraph()
    
    # wrong_questions表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('wrong_questions表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    wq_rows = [
        ['wq_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '错题记录唯一标识'],
        ['user_id', 'INTEGER', 'NOT NULL, FK→users.user_id (CASCADE)', '所属用户'],
        ['question_id', 'INTEGER', 'NOT NULL, FK→questions.question_id (CASCADE)', '错题题目'],
        ['wrong_count', 'INTEGER', 'DEFAULT 1', '累计错误次数（UPSERT原子累加）'],
        ['mastery_level', 'INTEGER', 'DEFAULT 0 CHECK(0-3)', '掌握程度(0-3)，答错清零、答对置3'],
        ['last_wrong_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '最近一次答错时间'],
        ['resolved_at', 'TEXT', 'NULL', '掌握时间(mastery_level=3时记录)'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], wq_rows)
    add_body_paragraph(doc, '注：wrong_questions表另有UNIQUE(user_id, question_id)约束，配合原生UPSERT保证同一用户同一题目至多一行。')
    doc.add_paragraph()
    
    # daily_plans表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('daily_plans表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    dp_rows = [
        ['plan_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '计划唯一标识'],
        ['user_id', 'INTEGER', 'NOT NULL, FK→users.user_id (CASCADE)', '所属用户'],
        ['plan_date', 'TEXT', 'NOT NULL', '计划日期'],
        ['subject_id', 'INTEGER', 'NULL, FK→subjects.subject_id (SET NULL)', '关联科目(NULL表示全科)'],
        ['target_count', 'INTEGER', 'DEFAULT 20', '目标答题数量'],
        ['actual_count', 'INTEGER', 'DEFAULT 0', '实际完成数量（SQL原子自增）'],
        ['is_completed', 'INTEGER', 'DEFAULT 0', '是否完成(0/1)，达标自动置1'],
        ['study_minutes', 'INTEGER', 'DEFAULT 0', '学习时长(分钟)'],
        ['note', 'TEXT', 'NULL', '备注说明'],
        ['created_at', 'TEXT', "DEFAULT (datetime('now','localtime'))", '创建时间'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], dp_rows)
    doc.add_paragraph()
    
    # study_sessions表
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('study_sessions表')
    set_run_font(run, '宋体', Pt(12), bold=True)
    
    ss_rows = [
        ['session_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '会话唯一标识'],
        ['user_id', 'INTEGER', 'NOT NULL, FK→users.user_id (CASCADE)', '所属用户'],
        ['subject_id', 'INTEGER', 'NULL, FK→subjects.subject_id (SET NULL)', '学习科目'],
        ['start_time', 'TEXT', 'NOT NULL', '开始时间'],
        ['end_time', 'TEXT', 'NULL', '结束时间'],
        ['duration_ms', 'INTEGER', 'DEFAULT 0', '持续时长(毫秒)'],
        ['questions_done', 'INTEGER', 'DEFAULT 0', '完成题目数'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], ss_rows)
    doc.add_paragraph()

    # review_reminders表（遗留结构，保留未开放）
    p0 = doc.add_paragraph(style='p0')
    run = p0.add_run('review_reminders表')
    set_run_font(run, '宋体', Pt(12), bold=True)

    rr_rows = [
        ['reminder_id', 'INTEGER', 'PRIMARY KEY AUTOINCREMENT', '提醒记录唯一标识'],
        ['user_id', 'INTEGER', 'NOT NULL, FK→users.user_id (CASCADE)', '所属用户'],
        ['question_id', 'INTEGER', 'NOT NULL, FK→questions.question_id (CASCADE)', '关联题目'],
        ['review_date', 'TEXT', 'NOT NULL', '计划复习日期'],
        ['review_stage', 'INTEGER', 'DEFAULT 1', '复习阶段序号'],
        ['is_reviewed', 'INTEGER', 'DEFAULT 0', '是否已复习(0/1)'],
    ]
    add_table_with_data(doc, ['字段名', '数据类型', '约束', '说明'], rr_rows)
    add_body_paragraph(doc, '注：review_reminders表为早期定时复习提醒子系统的遗留结构。该子系统的Java代码（ReviewService/ReviewReminderThread/ReviewReminderDao/ReviewReminder模型）已删除，表本身在schema中保留，与knowledge_points一样属"保留但未开放完整菜单功能"，不作为已交付功能介绍。v2迁移会清理该表历史重复的待复习记录，并建立uk_review_pending部分唯一索引（WHERE is_reviewed=0），从库层面保证同一用户同一题目至多一条待复习记录。')
    doc.add_paragraph()

    add_heading(doc, '6.3 索引设计', level=2)
    add_body_paragraph(doc, '除各表主键与UNIQUE约束自动创建的索引外，系统针对高频查询路径显式建立了以下索引。其中idx_answer_records_user_time为v2迁移新增的复合索引，服务于"今日答题统计"这一高频查询（WHERE user_id=? AND date(answered_at)=今天）；uk_review_pending为v2迁移建立的部分唯一索引（WHERE is_reviewed=0），保证review_reminders表同一用户同一题目至多一条待复习记录；wrong_questions表的UNIQUE(user_id,question_id)约束索引配合原生UPSERT保证错题收录的幂等性。')
    idx_rows = [
        ['idx_questions_subject', 'questions(subject_id)', '普通索引', '按科目查询题目'],
        ['idx_questions_type', 'questions(question_type)', '普通索引', '按题型练习筛选'],
        ['idx_questions_kp', 'questions(kp_id)', '普通索引', '按知识点关联查询'],
        ['idx_answer_records_user', 'answer_records(user_id)', '普通索引', '用户答题记录查询'],
        ['idx_answer_records_question', 'answer_records(question_id)', '普通索引', '按题目聚合统计'],
        ['idx_answer_records_user_time', 'answer_records(user_id, answered_at)', '复合索引(v2新增)', '今日答题统计高频路径'],
        ['idx_wrong_questions_user', 'wrong_questions(user_id)', '普通索引', '错题本查询'],
        ['idx_daily_plans_user_date', 'daily_plans(user_id, plan_date)', '复合索引', '当日计划与打卡回溯'],
        ['idx_study_sessions_user', 'study_sessions(user_id)', '普通索引', '学习时长统计'],
        ['idx_review_reminders_user_date', 'review_reminders(user_id, review_date)', '复合索引', '遗留提醒表的用户/日期查询'],
        ['uk_review_pending', 'review_reminders(user_id, question_id) WHERE is_reviewed=0', '部分唯一索引(v2新增)', '同一用户同一题目至多一条待复习记录'],
    ]
    add_table_with_data(doc, ['索引名', '定义', '类型', '用途'], idx_rows)
    
    add_heading(doc, '6.4 版本迁移与运行参数', level=2)
    add_body_paragraph(doc, '系统通过SQLite的PRAGMA user_version实现schema版本管理，当前目标版本为v3。DbUtil中定义BASELINE_VERSION=1（对应schema.sql基线建表脚本），MIGRATIONS数组按序存放两级增量迁移SQL（v1→v2、v2→v3），SCHEMA_VERSION=BASELINE_VERSION+迁移数量。启动时initDatabase()先执行幂等的建表脚本（全部IF NOT EXISTS），再将全新库标记为基线版本，随后migrate()按"当前版本→目标版本"逐步应用迁移：每一步在独立事务中执行SQL并写入新的user_version，中途失败只影响当前步骤，重启后可从断点继续。')
    mig_rows = [
        ['v1', 'schema.sql基线建表（9张表+基础索引）'],
        ['v2', '清理review_reminders历史重复待复习记录；建立uk_review_pending部分唯一索引（WHERE is_reviewed=0）；新增idx_answer_records_user_time复合索引（今日答题统计高频查询）'],
        ['v3', 'users增加exam_year列（CHECK 1000-9999），注册时可选填写考研年份'],
    ]
    add_table_with_data(doc, ['版本', '变更内容'], mig_rows)
    add_body_paragraph(doc, '迁移脚本全部幂等（IF NOT EXISTS/幂等DELETE），可重复执行；老版本mindflow.db文件首次用新版程序打开时自动补齐，无需手工操作，用户数据无损。schema.sql同步包含v2的idx_answer_records_user_time与uk_review_pending索引，且基线即建review_reminders表，保证全新安装与迁移升级两条路径得到完全一致的库结构。旧库升级实测：user_version=2、4个账号、484道题、2条答题记录的库，用新代码打开后自动迁移到v3，exam_year列补齐，4个账号/484道题/2条记录全部保留。')
    add_body_paragraph(doc, '连接层运行参数：journal_mode=WAL（写前日志模式，读写并发更好、崩溃可恢复）；synchronous=NORMAL（WAL下的推荐折中，兼顾性能与可靠）；busy_timeout=5000（外部工具占用库文件时等待5秒而非立即抛SQLITE_BUSY）；foreign_keys=ON（SQLite默认关闭外键enforcement，显式开启后删账号/删科目/删题目的级联清理才真正生效）。WAL运行期间会产生-wal/-shm侧车文件；本版本保留了主菜单[0]干净退出路径，正常退出时WAL会checkpoint、侧车文件随之删除（实测正常退出后目录里只剩mindflow.db），换机仍应先正常退出再整目录拷贝。进程内共享单一Connection，getConnection()在事务中返回事务绑定连接；所有数据库访问由全局可重入公平锁（ReentrantLock dbLock，经getDbLock()暴露给BaseDao）串行化，事务状态用ThreadLocal<Connection> txConnection与ThreadLocal<Integer> txDepth按线程隔离。事务通过executeInTransaction(TxAction)/runInTransaction(TxVoid)提供，嵌套事务以SAVEPOINT实现，内层失败仅回滚到保存点、外层照常提交（已实测验证）。Main只在finally里调用一次DbUtil.shutdown()，该方法幂等可重复调用，finally中必定释放dbLock（漏放会让公平锁永久持有许可、后续lock()永久park），关闭后再次访问会自动重连。')
    
    doc.add_page_break()
    
    # ========== CHAPTER 7: 系统安全设计 ==========
    add_heading(doc, '7 系统安全设计', level=1)
    
    add_heading(doc, '7.1 安全设计说明', level=2)
    add_body_paragraph(doc, 'MindFlow考研备考复习系统虽然是一个控制台应用程序，但在安全设计方面遵循纵深防御原则，覆盖凭证安全、访问控制、注入防护、事务正确性与健壮性五个层面。由于系统采用本地部署、嵌入式数据库的架构，不涉及网络通信和Web服务，安全设计的重点是数据存储安全、多用户数据隔离与输入边界防护。登录失败锁定属于联网服务防护范畴，本地单机课程作业不在演示范围。')
    add_body_paragraph(doc, '系统的安全威胁模型包括：密码泄露（明文存储或单轮快哈希可被离线暴力破解）、密码明文回显（IDE运行窗口或终端回滚缓冲泄露密码）、时序侧信道（哈希比较耗时差异泄露信息）、越权访问（构造他人ID读取/删除其他用户数据，即IDOR）、SQL注入与LIKE通配符注入、CSV公式注入（导出的报表在Excel中执行恶意公式）、导出路径穿越（文件名中携带../写到目录之外）、数据写入竞态（错题本TOCTOU重复行）、以及异常输入导致的崩溃或死循环（非法输入、输入流耗尽）。针对这些威胁，系统采取了以下防护措施。')
    
    add_heading(doc, '7.2 安全设计方案', level=2)
    
    add_body_paragraph(doc, '（1）密码存储安全：PasswordUtil使用JDK内置的SecretKeyFactory实现PBKDF2WithHmacSHA256密钥派生算法，210000次迭代、16字节SecureRandom随机盐、256位派生密钥，存储格式为自描述的"pbkdf2-sha256$迭代次数$Base64盐$Base64哈希"。相比旧版本的单轮SHA-256，PBKDF2的高迭代成本使离线暴力破解的代价提高五个数量级；随机盐保证相同密码产生不同哈希，抵御彩虹表。版本号与迭代次数内嵌于存储格式，未来调整参数无需改表结构。对历史SHA-256格式（salt:hash）账号，verifyPassword()自动识别并按旧算法校验，登录成功后needsRehash()判定需要升级则立即以当前参数重哈希回写，实现无感透明迁移；低迭代次数的PBKDF2哈希同样触发升级。注册与改密入口执行密码长度策略：6-128个字符，只校验长度（上限防止DoS型超长输入），注册时输完密码立即校验并提示。密码输入采用三环境自适应掩码方案（详见第7条），任何情况下都不明文回显。')
    
    add_body_paragraph(doc, '（2）登录与会话管理：登录失败统一提示"用户名或密码不正确，请重试"，不区分"用户不存在"与"密码错误"；哈希比较使用MessageDigest.isEqual常量时间比较，消除时序侧信道。会话采用内存级管理，currentUser保存在UserService单例中，登出即置null；所有需鉴权的业务方法先经getCurrentUser()检查，未登录抛BusinessException。删除账号需输入当前密码确认，防止误操作与会话被冒用删除。登录失败锁定/限流属于联网服务防护范畴，本地单机课程作业不在演示范围。')
    
    add_body_paragraph(doc, '（3）输入校验与注入防护：注册校验用户名格式（2-32位字母/数字/下划线/中划线/中文）与密码长度；添加题目校验内容/选项/答案的长度与格式（选择题答案必须为A-D、判断题必须为T/F、填空题JSON答案入库前预解析校验合法性），难度自动钳制到1-5；修改密码校验长度策略；考试年份校验1000-9999、考试日期校验yyyy-MM-dd格式。DAO层SQL全部使用PreparedStatement参数化查询，从根本上防止SQL注入；关键词搜索额外对LIKE通配符%、_及转义符\\进行转义并配合ESCAPE子句，使通配符按字面字符匹配，防止"搜%匹配全库"式的LIKE注入与全表扫描。JSON解析由自研JsonUtil完成，正确处理引号内逗号/冒号与转义序列，畸形输入返回空结果而非抛异常。')
    
    add_body_paragraph(doc, '（4）数据隔离与越权防护：每个用户的数据通过user_id外键隔离，列表类查询一律以userId为必传参数。针对按ID直查的入口（如getSubject(subjectId)、删除题目），Service层先取回记录再校验其user_id归属是否等于当前登录用户，不匹配即统一按"不存在"处理（不泄露该ID是否真实存在）——修复了旧版本仅凭ID即可读取/删除他人科目与题目的IDOR越权漏洞。删除科目/题目在事务内级联清理答题记录、错题等关联数据，删除账号由外键CASCADE级联清零全部数据，配合foreign_keys=ON保证引用完整性。')
    
    add_body_paragraph(doc, '（5）事务与数据一致性：进程内共享单一SQLite连接，全局可重入公平锁（ReentrantLock dbLock）串行化所有数据库访问，事务状态用ThreadLocal<Connection> txConnection与ThreadLocal<Integer> txDepth按线程隔离。事务以SAVEPOINT支持嵌套，内层失败只回滚到保存点、外层照常提交；答题记录与错题本状态在同一事务内原子提交。错题本写入使用原生UPSERT单语句原子完成，消除TOCTOU竞态（集成测试以8线程×5次并发UPSERT验证：无异常、同一题目始终只有一行、错次精确等于40）；计划进度用SQL原子自增替代读-改-写。程序退出路径统一走Main的finally块调用一次幂等的DbUtil.shutdown()释放连接并归还dbLock（集成测试断言shutdown后holdCount归零、tryLock成功，防止退出钩子永久park），关闭后再次访问自动重连。输入流耗尽（EOF）由EndOfInputException统一处理并优雅退出，杜绝空转死循环。')
    
    add_body_paragraph(doc, '（6）异常处理与信息隔离：异常体系包含BusinessException（业务错误基类）、DataNotFoundException、DuplicateException、DataAccessException（数据访问错误）、EndOfInputException（输入流结束）。DAO层将SQLException统一转译为DataAccessException：面向用户的提示只含操作语义（如"查询失败，请稍后重试"），SQL语句与底层错误细节仅写入日志（自研LogUtil，纯JDK实现），完整堆栈保留供排查，杜绝向控制台泄漏表结构与实现细节。全链路无空catch块：菜单输入错误就地提示重试，不中断会话；练习中EOF在finally中正常收尾学习会话。')
    
    add_body_paragraph(doc, '（7）密码输入与文件安全：密码输入三环境自适应——系统终端下MaskedPassword逐字显示*并支持退格（Windows走PowerShell [Console]::ReadKey子进程，Unix走stty -echo -icanon + /dev/tty，读完恢复终端模式）；IDEA等无系统控制台窗口时PasswordDialog弹出独立Swing密码框（JPasswordField，读取后清零char数组）；无控制台且无图形界面时明确报错提示改用系统终端。任何情况下都不明文回显密码，避免明文出现在终端回滚缓冲或IDE运行窗口中。CSV导出对以=、+、-、@、制表符、回车开头的单元格加单引号前缀中和，防止题目内容中携带的公式在Excel打开时被执行（CSV公式注入）；文件名前缀经白名单正则净化（仅保留中英文、数字、下划线、连字符），去除路径分隔符与前导点号并限长，杜绝../路径穿越写出exports目录；输出统一UTF-8带BOM，兼顾Excel中文兼容。导出目录不存在时自动创建，写文件使用try-with-resources确保句柄释放。')
    
    add_body_paragraph(doc, '（8）部署与数据安全：数据库文件受操作系统权限保护，部署时建议将mindflow.db权限设为仅所有者可读写（chmod 600）；journal_mode=WAL运行期间会产生-wal/-shm侧车文件，本版本保留主菜单[0]干净退出路径，正常退出时WAL会checkpoint、侧车文件随之删除（实测正常退出后只剩mindflow.db），换机务必先正常退出再整目录拷贝，打包发给他人时不要携带mindflow.db。删除账号、删除科目、删除题目等破坏性操作均设密码确认或二次确认，防止误操作。构建脚本build.ps1清理产物时校验目标路径防路径穿越与符号链接，.gitattributes统一行尾避免跨平台协作假diff。')
    
    # ========== SAVE ==========
    print("Saving document...")
    doc.save(OUTPUT_PATH)
    print(f"Document saved to: {OUTPUT_PATH}")
    
    # Verify
    print("\nVerifying...")
    vdoc = Document(OUTPUT_PATH)
    para_count = len(vdoc.paragraphs)
    table_count = len(vdoc.tables)
    heading_count = sum(1 for p in vdoc.paragraphs if p.style.name.startswith('Heading'))
    print(f"Paragraphs: {para_count}")
    print(f"Tables: {table_count}")
    print(f"Headings: {heading_count}")


if __name__ == '__main__':
    main()
