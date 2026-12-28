# -*- coding: utf-8 -*-
"""按优秀案例的“选题—问题—方法—智能体—结果—严格结果—总结”思路
生成终期汇报 PPT（蓝色模板，公式使用原生 OMML）。
"""
import os
import shutil
import sys
from xml.sax.saxutils import escape

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.environ.get("PPT_TEMPLATE",
                     os.path.join(HERE, "templates", "blue_template.pptx"))
OUT = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(HERE, "slides", "终期汇报_易腐品库存MDP.pptx"))
FIG = os.path.join(HERE, "figures")

BLUE = RGBColor(0x5B, 0x9B, 0xD5)
DARK = RGBColor(0x37, 0x46, 0x5D)
GREY = RGBColor(0x6B, 0x7A, 0x8D)
LIGHT = RGBColor(0xEA, 0xF2, 0xFA)
LINE = RGBColor(0xD6, 0xE4, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PANEL = RGBColor(0xF5, 0xF9, 0xFD)

FONT = "微软雅黑"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
A14 = "http://schemas.microsoft.com/office/drawing/2010/main"

shutil.copyfile(TPL, OUT)
prs = Presentation(OUT)
W, H = prs.slide_width / 914400, prs.slide_height / 914400


def set_font(run, size=18, bold=False, color=DARK, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    rPr.set("spc", "0")
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", name)


# ---------------- OMML 构造 ----------------
def r(t):
    return f'<m:r><m:t xml:space="preserve">{escape(t)}</m:t></m:r>'


def sub(base, s):
    return f'<m:sSub><m:e>{base}</m:e><m:sub>{s}</m:sub></m:sSub>'


def sup(base, s):
    return f'<m:sSup><m:e>{base}</m:e><m:sup>{s}</m:sup></m:sSup>'


def frac(num, den):
    return f'<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>'


def delim(inner, beg="(", end=")"):
    return (f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/>'
            f'</m:dPr><m:e>{inner}</m:e></m:d>')


def limlow(base, lim):
    return (f'<m:limLow><m:e>{r(base)}</m:e><m:lim>{r(lim)}</m:lim>'
            f'</m:limLow>')


def nary_sum(inner):
    return ('<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/>'
            '<m:subHide m:val="1"/><m:supHide m:val="1"/></m:naryPr>'
            f'<m:sub/><m:sup/><m:e>{inner}</m:e></m:nary>')


def math_el(inner):
    xml = (f'<a14:m xmlns:a14="{A14}" xmlns:m="{M}"><m:oMathPara>'
           f'<m:oMath>{inner}</m:oMath></m:oMathPara></a14:m>')
    return etree.fromstring(xml.encode("utf-8"))


def value_eq():
    return (sub(r("V"), r("t")) + r("(x) = ") + limlow("min", "y") + r(" ")
            + delim(r("E[") + sub(r("C"), r("t")) + r("] + ")
                    + sub(r("CVaR"), r("α")) + r("(")
                    + sub(r("V"), r("t+1")) + r("(x'))"), "{", "}"))


def cvar_eq():
    return (sub(r("CVaR"), r("α")) + r("(Z) = ") + limlow("min", "η")
            + r(" ") + delim(r("η + ") + frac(r("1"), r("1-α"))
                             + r(" E[") + sup(delim(r("Z-η")), r("+"))
                             + r("]"), "{", "}"))


def weak_eq():
    return (sup(r("y"), r("*")) + r("(x+") + sub(r("e"), r("i"))
            + r(") ≤ ") + sup(r("y"), r("*")) + r("(x)"))


def strong_eq():
    return (sup(r("y"), r("*")) + r("(x) = max(0, S − ")
            + nary_sum(r("x")) + r(")"))


def newsvendor_eq():
    return (sub(r("F"), r("D")) + r("(") + sup(r("y"), r("*"))
            + r(") ≥ ") + frac(r("b − c"), r("b + v")))


def prop4_eq():
    return (r("S = min{ M : ") + sub(r("F"), r("D")) + r("(M) ≥ ")
            + frac(r("b − c"), r("b + h")) + r(" }"))


def state_eq():
    return (r("x = (") + sub(r("x"), r("1")) + r(", …, ") + sub(r("x"), r("L"))
            + r("),   Σ") + sub(r("x"), r("i")) + r(" ≤ N,   ")
            + sub(r("x"), r("1")) + r(" ≡ 0"))


def action_eq():
    return r("y ∈ {0, 1, …, N − Σ") + sub(r("x"), r("i")) + r("}")


def cost_eq():
    return (sub(r("C"), r("t")) + r(" = c y + b ") + sub(r("s"), r("t"))
            + r(" + h ") + sub(r("i"), r("t")) + r(" + v ")
            + sub(r("w"), r("t")))


def boundary_eq():
    return sub(r("V"), r("T")) + r("(x) ≡ 0")


def bellman_eq():
    return (sub(r("V"), r("t")) + r("(x) = ") + limlow("min", "y") + r(" ")
            + delim(r("E[") + sub(r("C"), r("t")) + r("(x, y)] + ")
                    + sub(r("CVaR"), r("α")) + r("(") + sub(r("V"), r("t+1"))
                    + r("(X'))"), "{", "}"))


def q_eq():
    return (sub(r("Q"), r("t")) + r("(x, y) = E[") + sub(r("C"), r("t"))
            + r("(x, y)] + ") + sub(r("CVaR"), r("α")) + r("(")
            + sub(r("V"), r("t+1")) + r("(X'))"))


def argmin_eq():
    return (sup(r("y"), r("*")) + r("(x) = ") + limlow("arg min", "y") + r(" ")
            + sub(r("Q"), r("t")) + r("(x, y),    ")
            + sub(r("V"), r("t")) + r("(x) = ") + limlow("min", "y")
            + r(" ") + sub(r("Q"), r("t")) + r("(x, y)"))


def statecount_eq():
    return r("C(N + L − 1, L − 1)")


def actionrange_eq():
    return r("0 ≤ y ≤ N − Σ") + sub(r("x"), r("i"))


def cex_prob_eq():
    return r("P(D=0) = P(D=2) = P(D=4) = P(D=6) = 1/4")


def cex_par_eq():
    return r("p=(1/50, 1/2, 1), c=1, h=1, b=5, v=2, α=0")


# ---------------- 通用元素 ----------------
def rect(s, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE):
    shp = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(0.75)
    return shp


def textbox(s, x, y, w, h):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    return tb, tf


def bullets(s, items, x, y, w, h, size=17, space=10, color=DARK):
    tb, tf = textbox(s, x, y, w, h)
    first = True
    for it in items:
        text, lvl = it if isinstance(it, tuple) else (it, 0)
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(space)
        p.line_spacing = 1.15
        run = p.add_run()
        run.text = ("• " if lvl == 0 else "– ") + text
        set_font(run, size if lvl == 0 else size - 2,
                 lvl == 0, color if lvl == 0 else GREY)


def note(s, text, x, y, w, h, size=13):
    box = rect(s, x, y, w, h, LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.15)
    tf.margin_right = Inches(0.15)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    set_font(run, size, True, DARK)


def picture(s, name, x, y, w):
    s.shapes.add_picture(os.path.join(FIG, name), Inches(x), Inches(y),
                         width=Inches(w))


def table(s, headers, rows, x, y, w, h, widths=None, size=11, row_h=None):
    shape = s.shapes.add_table(len(rows) + 1, len(headers), Inches(x),
                               Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    for i, hd in enumerate(headers):
        c = tbl.cell(0, i)
        c.text = ""
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = hd
        set_font(run, size + 0.5, True, WHITE)
        c.fill.solid()
        c.fill.fore_color.rgb = DARK
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            c = tbl.cell(ri + 1, ci)
            c.text = ""
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            run = p.add_run()
            run.text = str(val)
            set_font(run, size, False, DARK)
            c.fill.solid()
            c.fill.fore_color.rgb = WHITE if ri % 2 == 0 else LIGHT
    if widths:
        for i, cw in enumerate(widths):
            tbl.columns[i].width = Inches(cw)
    if row_h:
        tbl.rows[0].height = Inches(row_h[0])
        for i in range(1, len(rows) + 1):
            tbl.rows[i].height = Inches(row_h[1])


def math_line(s, x, y, w, h, items, size=17):
    """items: [(label, omml_or_None), ...]，每项一段，标签加粗。"""
    tb, tf = textbox(s, x, y, w, h)
    first = True
    for label, eq in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.font.size = Pt(size)
        p.space_after = Pt(3)
        p.line_spacing = 1.1
        if label:
            run = p.add_run()
            run.text = label
            set_font(run, size - 2, True, DARK)
        if eq is not None:
            p._p.append(math_el(eq))


# ---------------- 删除模板中间页 ----------------
sld_ids = prs.slides._sldIdLst
ids = list(sld_ids)
for el in ids[1:-1]:
    rId = el.get("{http://schemas.openxmlformats.org/officeDocument/2006/"
                 "relationships}id")
    prs.part.drop_rel(rId)
    sld_ids.remove(el)

cover = prs.slides[0]
ending = prs.slides[1]

# ---------------- 封面 ----------------
for sh in cover.shapes:
    if not sh.has_text_frame:
        continue
    t = sh.text_frame.text.strip()
    if t == "蓝色简约PPT模板":
        sh.left, sh.top = Inches(2.3), Inches(3.35)
        sh.width, sh.height = Inches(10.6), Inches(1.55)
        tf = sh.text_frame
        tf.word_wrap = True
        for p in list(tf.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        p = tf.paragraphs[0]
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "CVaR 风险惩罚下年龄依赖易腐品库存 MDP\n最优补货结构研究"
        set_font(run, 27, True, DARK)
        p.line_spacing = 1.15
    elif t.startswith("The world's fastest"):
        sh.left, sh.top = Inches(2.52), Inches(5.02)
        sh.width, sh.height = Inches(8.5), Inches(0.45)
        p = sh.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "《人工智能与数学》终期汇报"
        set_font(run, 15, False, DARK)
    elif t.replace("/", "") == "案例计划总结汇报":
        sh.left, sh.top = Inches(2.52), Inches(5.85)
        sh.width, sh.height = Inches(9.0), Inches(0.4)
        p = sh.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "姓名：__________     学号：__________     2026 年 12 月"
        set_font(run, 13, False, GREY)

tb, tf = textbox(cover, 2.52, 5.47, 9.6, 0.28)
p = tf.paragraphs[0]
p.alignment = PP_ALIGN.LEFT
run = p.add_run()
run.text = "CVaR＝条件风险价值；MDP＝马尔可夫决策过程；FIFO＝先进先出"
set_font(run, 10.5, False, GREY)

# ---------------- 内容页骨架 ----------------
NAV = ["选题", "研究问题", "模型", "求解方法", "求解器与代码", "智能体", "结果与证明", "总结"]
NAV_BY_PAGE = {2: 0, 3: 1, 4: 2, 5: 3, 6: 4, 7: 5, 8: 5, 9: 6, 10: 6, 11: 7}


def new_slide(title_text, page, nav_idx=None):
    s = prs.slides.add_slide(prs.slide_layouts[11])
    rect(s, 0, 0, 13.33, 0.62, DARK)
    rect(s, 0, 0.59, 13.33, 0.03, BLUE)
    n = len(NAV)
    idx = NAV_BY_PAGE.get(page, nav_idx if nav_idx is not None else 0)
    margin = 0.22
    cw = (13.33 - 2 * margin) / n
    for i, label in enumerate(NAV):
        x = margin + i * cw
        if i == idx:
            rect(s, x + 0.04, 0.09, cw - 0.08, 0.44, BLUE)
            tb, tf = textbox(s, x, 0.14, cw, 0.36)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            run = p.add_run()
            run.text = label
            set_font(run, 18, True, WHITE)
        else:
            tb, tf = textbox(s, x, 0.14, cw, 0.36)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            run = p.add_run()
            run.text = label
            set_font(run, 18, False, RGBColor(0xC9, 0xD6, 0xE6))

    tb, tf = textbox(s, 0.8, 0.85, 11.8, 0.65)
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = title_text
    set_font(run, 23, True, DARK)

    rect(s, 0.8, 1.53, 2.2, 0.045, BLUE)
    rect(s, 0, 7.42, 13.33, 0.02, LINE)

    tb, tf = textbox(s, 12.2, 7.05, 0.8, 0.3)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    run = p.add_run()
    run.text = str(page)
    set_font(run, 10, False, BLUE)
    return s


# ================= 2 选题背景 =================
s = new_slide("一、选题背景：易腐品库存与风险", 2)
bullets(s, [
    "对象与问题：有限货架期商品（生鲜、药品、血液制品）；每期订多少货，权衡缺货、持有与变质损失",
    "文献一（Nahmias 1982 等）：年龄依赖随机变质库存 MDP，多在期望成本下做数值研究，较少系统回答策略结构",
    "文献二（Rockafellar 与 Uryasev 2000 等）：CVaR 度量最坏 (1−α) 比例情景的平均损失；但多针对固定货架期或非易腐品",
    "缺口：在本文检索范围内，年龄依赖变质 + 嵌套 CVaR 同时存在时，最优补货是否保持单一水位结构，尚缺少系统判定",
    "数据：全部由参数化模型精确求解生成（截断泊松需求、年龄依赖伯努利变质），不使用企业或公开数据",
], 0.85, 1.92, 11.7, 3.6, size=14.2, space=12)
tb, tf = textbox(s, 0.85, 5.62, 11.7, 0.5)
p = tf.paragraphs[0]
p.line_spacing = 1.15
run = p.add_run()
run.text = ("代表性文献：Scarf（1960）；Nahmias（1982）；Puterman（1994）；Zipkin（2000）；"
            "Rockafellar 与 Uryasev（2000）；Ruszczyński（2010）")
set_font(run, 10.5, False, GREY)
note(s, "本文：判定结构是否保留，给出数值证据、一个精确反例与若干可证边界",
     0.85, 6.3, 11.6, 0.62, 13)

# ================= 3 研究问题 =================
s = new_slide("二、研究问题：本课题解决什么，为什么是 Q1–Q3", 3)
rect(s, 0.85, 1.8, 11.6, 0.8, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 1.0, 1.86, 11.3, 0.7)
tf.word_wrap = True
for i, (txt, sz, bold) in enumerate([
        ("本课题要解决的问题：在年龄依赖随机变质 + 嵌套 CVaR 下，经典单一水位结构 y*(x)=max(0,S−Σx) 是否仍成立？", 11.2, True),
        ("问题拆解：主问题记为 Q2；先查它的必要条件 Q1；若 Q2 被否定，再追问失效区域与 α（Q3）", 10.8, False)]):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.line_spacing = 1.03
    ru = p.add_run()
    ru.text = txt
    set_font(ru, sz, bold, DARK)

# 两个判据并列：Q1 必要条件 / Q2 主问题
rect(s, 0.85, 2.78, 5.65, 2.0, LIGHT, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 1.02, 2.86, 5.3, 0.32)
p = tf.paragraphs[0]
ru = p.add_run()
ru.text = "Q1  弱单调（Q2 的必要条件）"
set_font(ru, 13.4, True, DARK)
math_line(s, 1.02, 3.27, 5.25, 0.5, [("", weak_eq())], size=16.0)
tb, tf = textbox(s, 1.02, 3.9, 5.3, 0.72)
p = tf.paragraphs[0]
p.line_spacing = 1.06
ru = p.add_run()
ru.text = "来源：强 base-stock 必推出弱单调，故先检此必要条件。问题：是否对所有参数、所有状态成立？"
set_font(ru, 11.0, False, DARK)

rect(s, 6.75, 2.78, 5.7, 2.0, LIGHT, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 6.92, 2.86, 5.35, 0.32)
p = tf.paragraphs[0]
ru = p.add_run()
ru.text = "Q2  强 base-stock（本课题主问题）"
set_font(ru, 13.4, True, DARK)
math_line(s, 6.92, 3.27, 5.3, 0.5, [("", strong_eq())], size=16.0)
tb, tf = textbox(s, 6.92, 3.9, 5.42, 0.72)
for i, line in enumerate([
        "来源：Scarf（1960）单一水位在年龄依赖变质 + 嵌套 CVaR 下是否仍成立？",
        "即：是否存在与年龄无关的单一水位 S？"]):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.line_spacing = 1.06
    ru = p.add_run()
    ru.text = line
    set_font(ru, 10.8, False, DARK)

# Q3：若 Q2 被否定后的追问
rect(s, 0.85, 5.0, 11.6, 0.78, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 1.02, 5.08, 11.25, 0.64)
p = tf.paragraphs[0]
p.line_spacing = 1.05
r1 = p.add_run()
r1.text = "Q3（若 Q2 被否定）："
set_font(r1, 12.0, True, DARK)
r2 = p.add_run()
r2.text = "失效出现在哪些参数区域（λ、b、v、变质曲线）？风险水平 α 起什么作用？"
set_font(r2, 11.4, False, DARK)

note(s, "AI 参与：读两类文献摘要，提出若干可检验候选猜想；人工筛选出 Q2 作为主问题（完整记录见报告 §4.4 与 终期/证据/AI候选猜想.md）",
     0.85, 6.02, 11.6, 0.4, 10.2)
note(s, "eᵢ 为第 i 个年龄分量的单位向量；S 超过库存上限 N 时取 S=min(S,N)；两条判据均可逐状态自动检验，一个反例即可否定强判据",
     0.85, 6.62, 11.6, 0.42, 10.5)

# ================= 4 数学问题（模型） =================
s = new_slide("三、数学问题：模型、成本与目标", 4)
tb, tf = textbox(s, 0.85, 1.8, 11.7, 0.26)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "一个决策期的顺序（事件顺序）；主实验取 L=3、N=10、T=8，c=h=1"
set_font(run, 12.5, True, DARK)
rect(s, 0.85, 2.08, 11.6, 1.24, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
bullets(s, [
    "① 期初 x：各年龄库存件数，x₁=0（上期新货若存活已为年龄 2），Σxᵢ≤N",
    "② 订货 y∈{0,…,N−Σx}：以年龄 1 到货，参与本期需求",
    "③ 需求 D ~ 截断泊松(λ)（0…N+10，尾部并入末点）；按 FIFO 先卖旧货，未满足计缺货",
    "④ 期末：年龄 i<L 每件独立以概率 pᵢ 变质（实验中 p 随年龄不降），年龄 L 全到期；存活者年龄 +1",
], 1.0, 2.13, 11.3, 1.16, size=11.2, space=2)
rect(s, 0.85, 3.42, 11.6, 0.84, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
math_line(s, 1.05, 3.48, 11.2, 0.74, [
    ("状态与约束：  ", state_eq()),
    ("可行订货量：  ", action_eq()),
], size=15)
rect(s, 0.85, 4.36, 11.6, 1.34, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
math_line(s, 1.05, 4.42, 11.2, 1.24, [
    ("单期成本：      ", cost_eq()),
    ("嵌套 CVaR 目标：  ", value_eq()),
    ("CVaR 表示：      ", cvar_eq()),
], size=14.5)
tb, tf = textbox(s, 0.85, 5.78, 11.7, 0.52)
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.1
run = p.add_run()
run.text = ("符号：xᵢ 年龄 i 库存；y 订货；c/h/b/v 订货/持有/缺货/变质单价；"
            "sₜ/iₜ/wₜ 缺货/期末存活/变质或到期；D 需求；Z 续期价值；α 风险水平（0=中性）")
set_font(run, 10.8, False, DARK)
tb, tf = textbox(s, 0.85, 6.44, 11.85, 0.5)
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.06
run = p.add_run()
run.text = ("为何嵌套：逐期复合在续期价值上，保证时间一致（Ruszczyński 2010）；"
            "“期望 + 单期 CVaR 罚项”会时间不一致。")
set_font(run, 10.4, False, DARK)

# ================= 5 数学方法与框架 =================
s = new_slide("四、数学方法与框架：有限期 MDP + 后向动态规划", 5)
rect(s, 0.85, 1.84, 11.6, 1.02, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
math_line(s, 1.05, 1.9, 11.2, 0.92, [
    ("边界条件：  ", boundary_eq()),
    ("Bellman 递归：  ", bellman_eq()),
], size=15.5)
bullets(s, [
    "框架与最优性：有限期离散 MDP（Puterman 1994）；存在确定性马尔可夫最优策略，从 V_T≡0 后向归纳得全局最优，不是近似",
    "状态转移：给定 x、y，需求与各年龄存活数（独立二项）联合确定下期；逐情景精确枚举，不采样",
    "后向归纳五步：① V_T≡0；② 期数 T−1→0；③ 每个状态 × 可行 y，算期望单期成本与下期分布；"
    "④ 算续期 CVaR 得 Q，取最小者为 y*；⑤ 汇总各期得策略",
    "CVaR 精确计算：Rockafellar–Uryasev 表示；有限情景下最优 η 取某情景值，排序枚举取最小，无需优化求解器",
    "校验：L=1 退化为报童（b=8、v=5、c=1，λ=2/4/6 → y*=2/4/6）；α=0 退化为期望 MDP；三套实现一致",
], 0.85, 2.95, 11.8, 2.9, size=13.2, space=8)
note(s, "方法取舍：不用强化学习（近似误差难与反例区分）；不用整数/线性规划（规模小、DP 已可精确求解，通用求解器多为浮点）；"
        "不用蒙特卡洛（采样误差会掩盖 0.08 量级 Q 差）",
     0.85, 5.98, 11.62, 0.72, 11.5)
note(s, "高精度复核：Fraction 反例可逐位复算；50 位十进制确认 α=0.95 的策略偏离可复现，并非浮点误差",
     0.85, 6.78, 11.62, 0.44, 11.5)

# ================= 6 求解器 + 代码框架 =================
s = new_slide("五、求解器与代码架构", 6)
rect(s, 0.7, 1.9, 5.75, 4.75, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 0.92, 1.96, 5.4, 0.32)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "求解器：有限期动态规划（后向归纳）精确求解器"
set_font(run, 14.5, True, DARK)
bullets(s, [
    "求解对象：有限期 MDP 的动态规划过程——按 Bellman 递归从终止期回推，求各状态 Vₜ(x) 与最优订货 y*(x)",
    "类型：问题专用、确定性精确 DP 求解器；不调用线性/整数规划求解器，也不是强化学习训练器",
    "核心递推（t=T−1→0，逐状态枚举可行 y）：",
], 0.95, 2.4, 5.1, 1.2, size=10.4, space=4)
rect(s, 0.92, 3.62, 5.3, 0.72, LIGHT, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
math_line(s, 1.05, 3.66, 5.1, 0.66, [
    ("", q_eq()),
    ("", argmin_eq()),
], size=11.5)
bullets(s, [
    "输入 10 个参数（L、N、T、λ、p、c、h、b、v、α）；输出 V₀、各期 y*、判据与水位 S",
    "三套实现：浮点 573 组 / Fraction 48 组精确反例 / 50 位十进制高 α 复核",
    "校验：L=1 报童解析、α=0 期望退化、三套实现逐点一致；claim_id 可由 verify_claim.py 重算",
], 0.95, 4.44, 5.1, 1.55, size=10.4, space=4)
tb, tf = textbox(s, 1.0, 6.08, 5.35, 0.44)
p = tf.paragraphs[0]
p.line_spacing = 1.05
run = p.add_run()
run.text = ("状态数推导：x₁≡0，其余 L−1 个分量之和 ≤ N；L=2、N=10 为 11 个状态，"
            "L=3、N=10 为 66 个；单次求解（T=8）约 0.2 秒")
set_font(run, 9.3, False, GREY)

tb, tf = textbox(s, 6.75, 1.9, 5.9, 0.32)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "代码架构：三层模块、依赖单向"
set_font(run, 15, True, DARK)
chips = [("智能体层", "agent/graph_agent.py"),
         ("工具层", "agent/tools · research"),
         ("数值内核", "model / solver / structure")]
for i, (t1, t2) in enumerate(chips):
    cx = 6.72 + i * (1.72 + 0.395)
    rect(s, cx, 2.32, 1.72, 0.66, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
    tb, tf = textbox(s, cx, 2.37, 1.72, 0.58)
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = t1
    set_font(r1, 11.2, True, DARK)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = t2
    set_font(r2, 9.0, False, GREY)
    if i < 2:
        tb, tf = textbox(s, cx + 1.72, 2.44, 0.395, 0.34)
        pp = tf.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = "→"
        set_font(rr, 14, True, BLUE)
tb, tf = textbox(s, 6.72, 3.14, 5.95, 0.4)
p = tf.paragraphs[0]
p.line_spacing = 1.05
run = p.add_run()
run.text = "依赖方向：graph_agent → tools / research → 数值内核；内核不依赖大模型，换 LLM 或编排方式不改数值结果"
set_font(run, 10.1, False, GREY)
picture(s, "shot_code_framework.png", 6.72, 3.55, 5.95)
note(s, "代码结构截图：三层模块；solver.py 的后向 DP 是求解核心；智能体只通过工具调用求解器",
     6.72, 6.36, 5.95, 0.4, 9.6)

# ================= 7 智能体（一） =================
s = new_slide("六、智能体（1）：智能体架构、行为准则与 failed_path", 7)
picture(s, "shot_agent_core.png", 0.55, 1.85, 6.25)
tb, tf = textbox(s, 0.55, 5.72, 6.3, 0.52)
tf.word_wrap = True
for i, line in enumerate([
        "代码截图（agent/graph_agent.py 节选）：基于 LangGraph StateGraph，行为准则写入系统提示",
        "运行证据与对话记录见 终期/证据/"]):
    pp = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    pp.line_spacing = 1.05
    rr = pp.add_run()
    rr.text = line
    set_font(rr, 10.0, False, GREY)
tb, tf = textbox(s, 7.0, 1.88, 5.7, 0.3)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "总体思路：基于开源 LangGraph 改造的研究智能体"
set_font(run, 13.6, True, DARK)
rect(s, 7.0, 2.22, 5.65, 0.68, LIGHT, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 7.12, 2.27, 5.42, 0.6)
p = tf.paragraphs[0]
p.line_spacing = 1.02
run = p.add_run()
run.text = "行为准则改为“推进一个可判定对象”，新增“工具取数 → claim_id → 数字对账 → 带边界结论”证据链"
set_font(run, 10.2, True, DARK)
bullets(s, [
    "失败收尾：failed_path 写清 ① 卡在哪一步 ② 错误信息 ③ 障碍类别 ④ 下一步怎么绕开，不静默重试",
    "每轮产出：回答（结论—证据—claim_id—边界）+ 轨迹 results/traces/*.jsonl + failed_path（若有）；数值判定只说测试范围内",
    "双模式：DeepSeek 规划 / 规则兜底，共用同一工具与求解器",
], 7.0, 3.05, 5.7, 1.9, size=12.0, space=8)
tb, tf = textbox(s, 7.0, 4.64, 5.65, 0.26)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "智能体架构：LangGraph StateGraph 四节点，条件边决定继续或收尾"
set_font(run, 10.2, True, DARK)
nodes7 = [("planner", "选工具 / 定参数"),
          ("tool_executor", "调 skill / 求解器"),
          ("verifier", "校验 claim_id / 数字"),
          ("reporter", "结论 + 边界 + 轨迹")]
for i, (n1, n2) in enumerate(nodes7):
    bx = 7.0 + i * (1.24 + 0.23)
    rect(s, bx, 4.94, 1.24, 0.64, LIGHT, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
    tb, tf = textbox(s, bx, 4.99, 1.24, 0.56)
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    rn = p1.add_run()
    rn.text = n1
    set_font(rn, 9.2, True, DARK)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    rn2 = p2.add_run()
    rn2.text = n2
    set_font(rn2, 7.4, False, GREY)
    if i < 3:
        tb, tf = textbox(s, bx + 1.24, 5.06, 0.23, 0.3)
        pp = tf.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = "→"
        set_font(rr, 11, True, BLUE)
tb, tf = textbox(s, 7.0, 5.64, 5.65, 0.3)
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.0
run = p.add_run()
run.text = "条件边：planner→tool_executor 或 reporter；verifier→planner（≤ MAX_STEPS=6）或 reporter"
set_font(run, 8.2, False, GREY)
tb, tf = textbox(s, 7.0, 5.96, 5.65, 0.28)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "运行：python -m agent.graph_agent --no-llm --demo"
set_font(run, 9.4, False, GREY)
rect(s, 0.55, 6.36, 12.25, 0.78, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 0.72, 6.42, 11.95, 0.68)
p = tf.paragraphs[0]
p.line_spacing = 1.05
run = p.add_run()
run.text = ("智能体工作流：① 读文献、归纳缺口 → ② 人工确定主问题 Q2 → ③ planner 选工具 → "
            "④ 求解器精确计算 → ⑤ verifier 校验 claim_id 与数字 → ⑥ reporter 输出带边界结论")
set_font(run, 10.2, False, DARK)

# ================= 8 智能体（二） =================
s = new_slide("六、智能体（2）：能干什么——五类任务与 9 个工具", 8)
picture(s, "shot_skill_specs.png", 0.55, 1.85, 5.95)
note(s, "代码截图（agent/research.py 的 RESEARCH_TOOL_SPECS）：4 个研究型 skill 的名称、描述与参数定义",
     0.55, 5.3, 6.2, 0.42, 10.1)
chips8 = [("4 个研究 skill", "结构 / 反例 / 最小反例 / 自动研究"),
          ("5 个基础工具", "求解 / 策略表 / α 对比 / 扫描 / 解释"),
          ("claim_id + 轨迹", "可复算 · failed_path")]
for i, (t1, t2) in enumerate(chips8):
    cx = 0.55 + i * (1.95 + 0.18)
    rect(s, cx, 5.8, 1.95, 0.72, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
    tb, tf = textbox(s, cx, 5.85, 1.95, 0.62)
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = t1
    set_font(r1, 10.0, True, DARK)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = t2
    set_font(r2, 8.3, False, GREY)
tb, tf = textbox(s, 6.95, 1.88, 5.7, 0.3)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "智能体能干的五类任务（括号内为对应工具）"
set_font(run, 12.6, True, DARK)
bullets(s, [
    "结构判定：给定参数 → 弱/强判据是否成立、水位 S、V₀（structure_check）",
    "找反例：找同总库存、不同最优订货的状态对，判断总库存是否充分统计量（counterexample_search）",
    "压缩反例：按 T、N 递增找最小反例规模，换曲线重试并记录失败（minimize_counterexample）",
    "自动研究：批量网格 → 求解 → 统计失效清单与首个反例（auto_research）",
    "基础取数：求解 / 策略表 / α 对比 / 参数扫描 / 术语解释（solve_model 等 5 个）",
], 6.98, 2.28, 5.7, 1.95, size=10.8, space=4)
tb, tf = textbox(s, 6.98, 4.28, 5.7, 0.24)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "可信机制与边界"
set_font(run, 11.5, True, DARK)
bullets(s, [
    "每个工具输出带 claim_id，可由 verify_claim.py 重算；回答数字与工具输出对账",
    "失败写 failed_path（步骤 / 错误 / 类别 / 绕开方式）；每轮轨迹落盘 results/traces/*.jsonl",
    "结论带边界：数值判定只说“测试范围内”，不冒充定理",
    "改造点：LangGraph StateGraph 四节点 + 4 个研究 skill；接入 claim_id 与 failed_path",
], 6.98, 4.56, 5.7, 1.4, size=10.1, space=2, color=GREY)
note(s, "所有数值均由求解器产生，智能体不自行计算结果",
     6.98, 6.02, 5.7, 0.45, 10.2)

# ================= 9 数值结果 =================
s = new_slide("七、数值结果：用 621 组算例回答 Q1–Q3", 9)
table(s, ["实验（对应问题）", "规模", "关键结果"],
      [["大网格（Q1、Q2）", "405 组（L=2 共 243，L=3 共 162）", "弱单调 0 违例；强判据总体 86.0% / 91.4%（L=2 / L=3）；α=0.9 时 96.3% / 98.1%"],
       ["失效区域（Q3）", "108 组（L=3，3 曲线 × 3 b × 3 v × 4 α）", "弱 108/108；强 105/108，3 个失效全在 α=0、b=5"],
       ["α 细扫（Q3）", "60 组（3 组典型参数 × 20 个 α）", "典型失效在 α=0.2 恢复；偏保守在 α=0.95 再次失效"],
       ["精确反例族（Q2）", "48 组（Fraction，无浮点）", "4/48 = 8.3% 失效"]],
      0.75, 1.92, 11.75, 2.42, [1.85, 3.45, 6.45], size=11.3)
tb, tf = textbox(s, 0.75, 4.4, 11.75, 0.4)
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.05
run = p.add_run()
run.text = ("621 组 = 573 组浮点（405+108+60）+ 48 组有理数。主实验：N=10、T=8、c=h=1，λ∈{2,4,6}、b∈{2,5,8}、v∈{1,2,5}；"
            "大网格：L=2 三曲线 / L=3 两曲线，α∈{0,0.5,0.9}；"
            "失效区域：L=3，p∈{(0.01,0.03,0.08), (0.02,0.10,0.30), (0.02,0.30,0.80)}，α∈{0,0.3,0.6,0.9}；"
            "α 细扫：20 个 α（0–0.95，步长 0.05）；精确反例族：N=6、T=2/3，有理离散需求")
set_font(run, 10.0, False, GREY)
picture(s, "fig_ppt_overview.png", 0.55, 4.9, 6.25)
bullets(s, [
    "Q1 弱单调：573 组浮点算例无违例；一般情形目前仅有数值证据",
    "Q2 强 base-stock：不普遍成立；测试范围内提高 α 通常使策略趋于单一水位",
    "Q3 失效区域：失效集中在 α=0、b=5；α 作用非单调——偏保守组 α=0.95 时仅状态 (0,5,0) 偏离，Q 差 0.084541（50 位复核），属边缘现象",
    "反例规模：48 组有理数 4 组失效；T=1、N≤6 无失效，T=2、N=6 首次出现，T=3、N=5 即出现",
], 7.05, 4.9, 5.5, 2.4, size=10.8, space=5)

# ================= 10 严格结果 =================
s = new_slide("八、严格结果：否定 Q2，并界定 Q1 与 Q3 的边界", 10)
rect(s, 0.65, 1.8, 12.0, 0.56, LIGHT, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 0.82, 1.85, 11.7, 0.48)
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.04
run = p.add_run()
run.text = ("怎么得到：数值实验发现失效集中在 α=0、b=5 → 最小反例搜索在 L=3、N=6、T=3 找到“同库存、不同订货”状态对 → "
            "改用 Fraction 有理数精确 DP 固定为可逐位复算的反例")
set_font(run, 10.2, True, DARK)

rect(s, 0.65, 2.48, 6.05, 3.3, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 0.85, 2.54, 5.7, 0.32)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "回答 Q2：强 base-stock 不普遍成立（精确反例）"
set_font(run, 13.8, True, DARK)
bullets(s, [
    "模型：L=3、N=6、T=3；c=1、h=1、b=5、v=2、α=0",
    "需求：P(D=0)=P(D=2)=P(D=4)=P(D=6)=1/4；p=(1/50, 1/2, 1)",
], 0.85, 2.94, 5.65, 0.6, size=11.2, space=2)
table(s, ["状态", "总库存", "最优订货 y*"],
      [["(0, 2, 1)", "3", "2"],
       ["(0, 3, 0)", "3", "1"]],
      0.88, 3.56, 5.55, 0.96, [2.1, 1.5, 1.95], size=12)
bullets(s, [
    "总库存同为 3，但年龄构成不同、最优订货不同 ⇒ 总库存不是充分统计量，强判据不成立",
], 0.85, 4.64, 5.65, 0.52, size=11.8, space=2)
note(s, "全程 Fraction 有理数、无浮点、无采样；策略表本身即证书；claim_id：555c322d594444a4",
     0.85, 5.22, 5.6, 0.46, 9.4)

rect(s, 6.9, 2.48, 5.75, 3.3, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 7.1, 2.54, 5.35, 0.32)
p = tf.paragraphs[0]
run = p.add_run()
run.text = "回答 Q1 / Q3：成立边界与反例的结构条件"
set_font(run, 13.0, True, DARK)
bullets(s, [
    "Q1：T=1 且 p₁=0（新货本期不变质）时，弱单调与强判据同时成立",
], 7.1, 2.94, 5.35, 0.3, size=11.3, space=2)
bullets(s, [
    "此时最优订货仍是单一水位：S 由需求分布与成本按报童临界分位数确定（取最小整数水位），只依赖需求与成本，与年龄构成无关",
    "于是 y*(x)=max(0,S−Σx)；S 超过 N 时取 N",
    "Q3：反例必须 T≥2 或 p₁>0 ⇒ 失效只出现在多期或新货会坏的参数区；失效区域与 α 作用见第 9 页",
], 7.1, 3.36, 5.35, 1.42, size=10.9, space=3)
note(s, "证明思路：新货不坏且 FIFO 下新货最后被卖 ⇒ 变质损失只与 x 有关，成本可写成 c·y + H(m+y) + G(x)",
     7.1, 4.9, 5.4, 0.66, 9.8)

rect(s, 0.65, 5.9, 12.0, 0.82, PANEL, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
tb, tf = textbox(s, 0.85, 5.97, 11.65, 0.7)
tf.word_wrap = True
p = tf.paragraphs[0]
p.line_spacing = 1.05
run = p.add_run()
run.text = "求解器校验：L=1 退化为报童、α=0 退化为期望 MDP 均已通过（报告 §6 命题 1、2），保证计算口径正确。"
set_font(run, 10.4, False, DARK)
p2 = tf.add_paragraph()
p2.line_spacing = 1.05
run2 = p2.add_run()
run2.text = "边界：弱单调一般情形未证明（仅数值证据）；高 α 失效幅度小，按边缘现象。完整证明见终期报告 §6。"
set_font(run2, 10.4, False, DARK)

# ================= 11 总结与局限 =================
s = new_slide("九、结论与局限", 11)
bullets(s, [
    ("主要结论", 0),
    ("Q1 弱单调：573 组无违例，数值稳健；单期且新货不变质已严格证明，一般多期未证明", 1),
    ("Q2 强 base-stock：不普遍成立，有精确反例（L=3、N=6、T=3）；α=0.9 时通过率 96.3% / 98.1%", 1),
    ("Q3 失效与 α：失效集中在 α=0、b=5；典型 α=0.2 恢复，偏保守组 α=0.95 再失效", 1),
], 0.75, 1.95, 5.85, 3.0, size=12.6, space=8)
bullets(s, [
    ("局限", 0),
    ("弱单调多期一般情形未证明，仅数值证据", 1),
    ("规模：L≤3、N≤10、T≤8；主实验截断泊松，精确反例族为有理离散分布", 1),
    ("成立边界只覆盖 T=1、p₁=0，并非反例完整刻画", 1),
    ("文献仅对比 6 条代表性工作；智能体基于 LangGraph 1.3.4（MIT）改造四节点图，未改造第三方智能体应用", 1),
], 6.85, 1.95, 6.1, 3.0, size=12.6, space=8)
note(s, "结论概要：在年龄依赖变质与嵌套 CVaR 下，强 base-stock 不普遍成立（有精确反例）；"
        "弱单调在 573 组算例中稳健，但一般情形仍未证明",
     0.75, 5.25, 11.9, 0.85, 12.5)
note(s, "交付物：终期报告、严格结果与证明、621 组数据与图、终期-代码（MIT，含智能体与复现脚本）",
     0.75, 6.5, 11.9, 0.55, 12)

# ---------------- 结束页 ----------------
for sh in ending.shapes:
    if not sh.has_text_frame:
        continue
    t = sh.text_frame.text.strip()
    if t.startswith("感谢您的观看"):
        p = sh.text_frame.paragraphs[0]
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "谢谢"
        set_font(run, 52, True, DARK)
    elif t.startswith("The world's fastest"):
        sh.width = Inches(8.0)
        p = sh.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "请老师批评指正"
        set_font(run, 16, False, DARK)
    elif t == "时间：":
        sh.width = Inches(4.5)
        p = sh.text_frame.paragraphs[0]
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "时间：2026 年 12 月"
        set_font(run, 18, False, DARK)
    elif t == "汇报人：":
        sh.width = Inches(4.5)
        p = sh.text_frame.paragraphs[0]
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        run = p.add_run()
        run.text = "汇报人：__________"
        set_font(run, 18, False, DARK)

ids = list(prs.slides._sldIdLst)
end_el = ids[1]
prs.slides._sldIdLst.remove(end_el)
prs.slides._sldIdLst.append(end_el)

prs.save(OUT)
print("saved:", OUT, "slides:", len(prs.slides))
