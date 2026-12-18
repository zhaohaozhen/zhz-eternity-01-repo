# -*- coding: utf-8 -*-
"""Build the editable Word version of the report from report.tex.

Run from the report/ directory:  python ../code/make_docx.py
Output: report.docx (and report_word.pdf is produced separately by LibreOffice)
"""
from pathlib import Path
import re
import sys

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"
TEX = REPORT / "report.tex"
OUT = REPORT / "report.docx"

CITE = {"ding2025": 1, "wolpaw2002": 2, "wolpaw2000": 3, "ramoser2000": 4,
        "lawhern2018": 5, "lotte2018": 6, "qian1990": 7, "meadows2008": 8,
        "perdikis2020": 9, "vidaurre2010": 10, "altshuller1999": 11, "he2015": 12,
        "wan2022": 13, "stanley2015": 14, "carse1986": 15, "page2018": 16,
        "hall1962": 17, "rittel1973": 18}
REF = {"fig:system": 1, "fig:finetune": 2, "fig:itr": 3, "fig:pairs": 4,
       "fig:hardware": 5, "fig:smoothing": 6, "fig:sessions": 7, "fig:screening": 8,
       "fig:sysmetric": 9, "fig:common": 10, "fig:robust": 11,
       "tab:stakeholder": 1, "tab:combo": 2, "tab:levers": 4, "tab:sys": 3,
       "tab:evidence": 5, "tab:limits": 6}

# map LaTeX labels to the TABLES dict index (content), which follows the
# order the tables appear in the Word document
TABLE_REF = {"tab:stakeholder": 1, "tab:combo": 2, "tab:levers": 3, "tab:sys": 4,
             "tab:evidence": 5, "tab:limits": 6}

FIG = {1: ("fig1_system.png", 15.8), 2: ("fig2_finetune.png", 15.8),
       3: ("fig3_itr.png", 15.6), 4: ("fig4_pairs.png", 14.6),
       5: ("fig5_channels_bands.png", 15.8), 6: ("fig6_smoothing.png", 15.8),
       7: ("fig7_sessions.png", 13.2), 8: ("fig8_screening.png", 9.4),
       9: ("fig9_system_metrics.png", 15.8), 10: ("fig10_common_subjects.png", 15.8),
       11: ("fig11_robustness.png", 15.8)}

TABLES = {
    1: (["利益相关者", "核心诉求", "对系统的约束"], [
        ["佩戴者", "低误判、佩戴舒适、少训练", "低误判率、少导联、短校准"],
        ["照护者", "指令可靠、响应及时", "置信度可追溯、延迟可接受"],
        ["设备厂商", "低成本、低退货率", "通道与算力受限、可量产"],
        ["康复机构", "数据可回溯、可复评", "事件记录、模型版本留存"],
        ["算法研究者", "指标先进、可复现", "公开数据与代码、口径一致"]]),
    2: (["任务", "手指数", "最优组合", "准确率/%", "ITR"], [
        ["MI", "2", "拇指—小指", "77.58", "5.28"],
        ["MI", "3", "拇指—中指—小指", "56.46", "4.05"],
        ["MI", "4", "全部", "43.61", "2.97"],
        ["ME", "2", "拇指—小指", "75.65", "4.21"],
        ["ME", "3", "拇指—中指—小指", "54.21", "2.92"],
        ["ME", "4", "全部", "42.17", "2.29"]]),
    3: (["杠杆", "配置", "Δ", "主要代价 / 收益"], [
        ["微调", "冻结前四层", "+6.6", "每会话校准；低基线者收益大"],
        ["通道", "128→21 导", "−2.0†", "佩戴与硬件成本下降"],
        ["频带", "宽带→Alpha", "−0.03†", "采样率与算力下降"],
        ["平滑", "指数平滑", "+0.8†", "标签切换 −64%；延迟增加"]]),
    4: (["任务/配置", "准确率/%", "ITR", "宏F1", "最差召回/%", "误动作/%", "全程无误/%"], [
        ["MI 2", "80.57", "7.22", "0.81", "75", "19.4", "61.9"],
        ["MI 3", "60.62", "5.48", "0.59", "40", "39.4", "40.7"],
        ["ME 2", "81.10", "7.37", "0.81", "74", "18.9", "54.8"],
        ["ME 3", "60.12", "5.26", "0.60", "43", "39.9", "30.4"]]),
    5: (["主要结论", "等级", "主要依据", "适用边界"], [
        ["三分类 ITR 低于二分类", "A", "21 人逐人 ITR，配对差 −1.74 bit/min，p=0.007", "本数据集、T=3 s、微调模型"],
        ["拇指—小指群体最优，但个体不唯一", "A−", "群体相对次优 +4.60 pp（p=0.029）；个体最优仅 15/21", "可作群体默认值；个体需实测"],
        ["21 导/Alpha 平均近无损", "B", "均值差 −2.0/−0.03 pp 不显著；6/21 与 4/21 降幅 >5 pp", "先验导联子集；上线需复验"],
        ["微调提升 6.6~10.8 pp", "B", "配对增益显著，但含向均值回归成分", "会话 2；不作因果解释"],
        ["平滑改善稳定性而不损精度", "A−", "16/16 人改善，p<0.001", "16 人平滑子集"],
        ["筛选使全队列降至 66.5%~75.7%", "C", "情景假设；临界值 62.1% 对应 70%", "被排除者真实分布未知"]]),
    6: (["局限", "对结论的影响", "已采取的应对", "残余风险"], [
        ["无原始 EEG 试次", "不能重训、交叉验证或检验试次时序", "只用公开的逐人汇总、逐类别与逐试次标签；定位为二次分析", "无法排除原模型过拟合"],
        ["ITR 假设：等概率、独立、固定 T", "绝对吞吐量不可跨研究比较", "检验类别均衡；并列宏 F1 与最差召回；说明排序对 T 稳健", "序列相关无法从汇总数据估计"],
        ["49 入组、21 分析、16 五会话", "均值可能高估总体；跨节样本不重合", "情景分析与临界值；共同 16 人复核；混合效应模型", "排除者与退出者分布未知"],
        ["单中心、健康受试者、3 秒、128 导", "不能外推到患者、家庭与长期佩戴", "明确三条边界；设计建议采用“默认 + 回退”", "信任、疲劳与维护未测量"],
        ["以准确率/ITR 为主", "忽略误动作代价、满意度与依从性", "引入有限/无限游戏框架；并列覆盖率与校准成本", "缺少主观量表与纵向数据"],
        ["观察性二次分析", "不能声称微调或通道缩减的因果效应", "仅用受试者内配对与设计比较，避免因果措辞", "基线、顺序与练习效应混杂"]]),
}

CAPTIONS = {
    1: "表1  利益相关者诉求与系统约束",
    2: "表2  各手指数下的最优组合与信息率（离线，n=21；MI 为运动想象，ME 为实际运动，ITR 单位 bit/min）",
    3: "表4  四类工程杠杆的代价—收益（会话2，运动想象二分类；Δ 单位 pp）。† 变化不显著。",
    4: "表3  系统指标并列（会话2，微调模型）。ITR 为逐受试者计算后取均值；全程无误率来自 16 人平滑子集。",
    5: "表5  主要结论的证据分级与适用边界",
    6: "表6  局限—影响—应对—残余风险矩阵",
}


# ---------------------------------------------------------------- inline
def clean(text):
    text = re.sub(r"\\cite\{([^}]*)\}",
                  lambda m: "[" + ",".join(str(CITE[k.strip()]) for k in m.group(1).split(",") if k.strip() in CITE) + "]",
                  text)
    text = text.replace(r"\eqref{eq:itr}", "（1）").replace(r"\eqref{eq:ret}", "（2）")
    text = re.sub(r"\\ref\{([^}]*)\}", lambda m: str(REF.get(m.group(1), "?")), text)
    text = re.sub(r"\\label\{[^}]*\}", "", text)
    text = text.replace(r"\%", "%").replace(r"\textasciitilde", "～")
    text = text.replace("$^{-}$", "⁻").replace("$^{+}$", "⁺")
    text = text.replace(r"\sim", "～").replace(r"\dagger", "†")
    for a, b in [(r'\"u', "ü"), (r'\"a', "ä"), (r'\"o', "ö"),
                 (r"\'a", "á"), (r"\'e", "é"), (r"\'i", "í"),
                 (r"\'o", "ó"), (r"\'u", "ú")]:
        text = text.replace(a, b)
    text = re.sub(r"\\textit\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\textbf\{([^{}]*)\}", r"\1", text)
    text = text.replace(r"\quad", "　").replace(r"\,", "")
    text = text.replace(r"\dots", "…").replace(r"\ldots", "…")
    text = text.replace(r"\rightarrow", "→").replace(r"\to", "→")
    text = text.replace(r"\geq", "≥").replace(r"\leq", "≤").replace(r"\approx", "≈")
    text = text.replace(r"\pm", "±").replace(r"\times", "×").replace(r"\cdot", "·")
    text = text.replace(r"\alpha", "α").replace(r"\rho", "ρ").replace(r"\Delta", "Δ")
    text = text.replace(r"\kappa", "κ").replace(r"\mu", "μ")
    text = text.replace(r"\log_2", "log₂").replace(r"\mathrm", "")
    text = text.replace(r"\bar P", "P̄")
    text = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", text)
    text = text.replace("---", "—").replace("--", "–")
    text = text.replace("{", "").replace("}", "")
    text = text.replace("$", "")
    text = text.replace("\\ ", " ").replace("\\", "")
    return re.sub(r"[ \t]+", " ", text).strip()


def add_runs(par, text, size=10.5, bold_all=False):
    """Add text to a paragraph, honouring \\textbf{} and \\textit{}."""
    text = clean(text)
    # after clean() the braces are gone; re-split on markers left? simpler: parse before clean
    par.add_run(text)


def write_rich(par, raw, size=10.5):
    """Add text to a paragraph, honouring \\textbf{} and \\textit{} with nesting."""
    i = 0
    while i < len(raw):
        m = re.search(r"\\(textbf|textit)\{", raw[i:])
        if not m:
            txt = clean(raw[i:])
            if txt:
                run = par.add_run(txt)
                run.font.size = Pt(size)
            break
        if m.start() > 0:
            txt = clean(raw[i:i + m.start()])
            if txt:
                run = par.add_run(txt)
                run.font.size = Pt(size)
        j = i + m.start() + len(m.group(0))
        depth, k = 1, j
        while k < len(raw) and depth:
            if raw[k] == "{":
                depth += 1
            elif raw[k] == "}":
                depth -= 1
            k += 1
        content = raw[j:k - 1]
        run = par.add_run(clean(content))
        run.font.size = Pt(size)
        run.bold = (m.group(1) == "textbf")
        run.italic = (m.group(1) == "textit")
        i = k
    return par


# ---------------------------------------------------------------- docx setup
def set_font(run, size=10.5, bold=None, east="宋体", latin="Times New Roman"):
    run.font.size = Pt(size)
    run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), east)
    if bold is not None:
        run.bold = bold


def body_par(doc, first_indent=True):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.32
    pf.space_before = Pt(0)
    pf.space_after = Pt(2)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if first_indent:
        pf.first_line_indent = Pt(21)
    return p


def heading(doc, text, level):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else 10)
    pf.space_after = Pt(5 if level == 1 else 3)
    pf.keep_with_next = True
    run = p.add_run(text)
    set_font(run, 14 if level == 1 else 12, bold=True, east="黑体", latin="Times New Roman")
    return p


def add_caption(doc, text, before=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(6 if before else 3)
    pf.space_after = Pt(6 if before else 8)
    pf.keep_with_next = before
    run = p.add_run(clean(text))
    set_font(run, 9, east="宋体")
    run.bold = False


def add_table(doc, idx):
    header, rows = TABLES[idx]
    add_caption(doc, CAPTIONS[idx], before=True)
    table = doc.add_table(rows=len(rows) + 1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        cell = table.rows[0].cells[j]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(h)
        set_font(run, 8.5, bold=True, east="黑体")
    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            cell = table.rows[i].cells[j]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j != len(header) - 1 or idx != 3 else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(val)
            set_font(run, 8.5)
    # keep the table on one page and repeat the header row
    for i, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit"); trPr.append(cant)
        if i == 0:
            hdr = OxmlElement("w:tblHeader"); trPr.append(hdr)
        if i < len(table.rows) - 1:
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.paragraph_format.keep_with_next = True

    # spacer
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(6)
    sp.paragraph_format.line_spacing = 1.0


def add_figure(doc, num, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(ROOT / "figures" / FIG[num][0]), width=Cm(FIG[num][1]))
    add_caption(doc, caption, before=False)


def add_equation(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    set_font(run, 10.5, east="宋体")


# ---------------------------------------------------------------- parse tex
def brace(text, start):
    """Return content of the brace group starting at text[start]=='{'."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
    return "", len(text)


def main():
    tex = TEX.read_text(encoding="utf-8")
    body = tex[tex.index(r"\section{引言}"):tex.index(r"\begin{thebibliography}")]

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    sec.left_margin = sec.right_margin = Cm(2.4)

    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    # ------------------------------------------------ front matter
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    for line in ["从解码精度到系统可用性：", "手指级非侵入式脑机接口的二次分析与工程权衡"]:
        run = p.add_run(line)
        set_font(run, 18, bold=True, east="黑体")
        if line.endswith("："):
            p.add_run().add_break()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("——基于 Ding 等（2025）公开数据的系统思维研究")
    set_font(run, 12, east="宋体")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("第 2 组　赵好真，王秋果，李垣泽，王怡忱")
    set_font(run, 10.5, east="宋体")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("课程：系统思维与工程创新　指导教师：张会雄")
    set_font(run, 9, east="宋体")
    p.paragraph_format.space_after = Pt(10)

    # abstract zh
    _zh0 = tex.index(r"\noindent\textbf{摘\quad 要}：") + len(r"\noindent\textbf{摘\quad 要}：")
    abs_zh = tex[_zh0:tex.index(r"\vspace{4pt}", _zh0)]
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.25
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = p.add_run("摘　要：")
    set_font(run, 9, bold=True, east="黑体")
    write_rich(p, abs_zh, size=9)

    kw_start = tex.index(r"\noindent\textbf{关键词}：") + len(r"\noindent\textbf{关键词}：")
    kw_zh = tex[kw_start:tex.index("\n", kw_start)]
    p = doc.add_paragraph()
    run = p.add_run("关键词：")
    set_font(run, 9, bold=True, east="黑体")
    run = p.add_run(clean(kw_zh))
    set_font(run, 9)

    p = doc.add_paragraph()
    run = p.add_run("中图分类号：TP391　文献标志码：A")
    set_font(run, 9)
    p.paragraph_format.space_after = Pt(8)

    # abstract en
    en_start = tex.index(r"\noindent\textbf{Abstract}: ") + len(r"\noindent\textbf{Abstract}: ")
    en_end = tex.index(r"\vspace{3pt}", en_start)
    abs_en = tex[en_start:en_end]
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = p.add_run("Abstract: ")
    set_font(run, 9, bold=True)
    run = p.add_run(clean(abs_en))
    set_font(run, 9)

    kw_start = tex.index(r"\noindent\textbf{Keywords}: ") + len(r"\noindent\textbf{Keywords}: ")
    kw_en = tex[kw_start:tex.index("\n", kw_start)]
    p = doc.add_paragraph()
    run = p.add_run("Keywords: ")
    set_font(run, 9, bold=True)
    run = p.add_run(clean(kw_en.strip()))
    set_font(run, 9)
    p.paragraph_format.space_after = Pt(10)

    # ------------------------------------------------ body
    token_re = re.compile(
        r"(\\begin\{figure\*?\}.*?\\end\{figure\*?\}"
        r"|\\begin\{table\*?\}.*?\\end\{table\*?\}"
        r"|\\begin\{center\}.*?\\end\{center\}"
        r"|\\begin\{equation\}.*?\\end\{equation\}"
        r"|\\begin\{enumerate\}.*?\\end\{enumerate\}"
        r"|\\section\{[^{}]*\}|\\subsection\{[^{}]*\}|\\subsubsection\{[^{}]*\})",
        re.S)

    fig_no = 0
    sec_no = [0]
    sub_no = [0]
    for chunk in token_re.split(body):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.startswith(r"\section{"):
            if chunk[9:-1].strip() != "参考文献":
                sec_no[0] += 1
                sub_no[0] = 0
                heading(doc, f"{sec_no[0]}  {clean(chunk[9:-1])}", 1)
            else:
                heading(doc, "参考文献", 1)
        elif chunk.startswith(r"\subsection{"):
            sub_no[0] += 1
            heading(doc, f"{sec_no[0]}.{sub_no[0]}  {clean(chunk[12:-1])}", 2)
        elif chunk.startswith(r"\subsubsection{"):
            heading(doc, clean(chunk[15:-1]), 3)
        elif chunk.startswith(r"\begin{figure"):
            fig_no += 1
            cap = ""
            m = re.search(r"\\caption\{", chunk)
            if m:
                cap, _ = brace(chunk, m.end() - 1)
            add_figure(doc, fig_no, f"图{fig_no}　{cap}")
        elif chunk.startswith(r"\begin{table"):
            lab = re.search(r"\\label\{(tab:[^}]*)\}", chunk)
            idx = TABLE_REF.get(lab.group(1), 0) if lab else 0
            if idx:
                add_table(doc, idx)
        elif chunk.startswith(r"\begin{center}"):
            if "captionof{table}" in chunk:
                add_table(doc, 3)
        elif chunk.startswith(r"\begin{equation}"):
            if "eq:itr" in chunk:
                add_equation(doc, "ITR = (60/T) [ log₂K + P log₂P + (1−P) log₂((1−P)/(K−1)) ]　　　（1）")
            else:
                add_equation(doc, "R = P̄_intervention / P̄_reference × 100%　　　（2）")
        elif chunk.startswith(r"\begin{enumerate}"):
            items = re.findall(r"\\item\s*(.*?)(?=\\item|\\end\{enumerate\})", chunk, re.S)
            for i, it in enumerate(items, 1):
                p = body_par(doc)
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.left_indent = Pt(21)
                run = p.add_run(f"{i}. ")
                set_font(run, 10.5)
                write_rich(p, " ".join(it.split()), size=10.5)
        else:
            for para in re.split(r"\n\s*\n", chunk):
                para = " ".join(para.split())
                if not para:
                    continue
                if para.startswith(r"\noindent"):
                    para = para[len(r"\noindent"):]
                p = body_par(doc)
                write_rich(p, para, size=10.5)

    # ------------------------------------------------ references
    heading(doc, "参考文献", 1)
    bib = tex[tex.index(r"\begin{thebibliography}"):tex.index(r"\end{thebibliography}")]
    items = re.findall(r"\\bibitem\{([^}]*)\}\s*(.*?)(?=\\bibitem|$)", bib, re.S)
    for key, text in items:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Pt(21)
        pf.first_line_indent = Pt(-21)
        pf.line_spacing = 1.15
        pf.space_after = Pt(1)
        run = p.add_run(f"[{CITE[key]}] ")
        set_font(run, 8.5)
        run = p.add_run(clean(" ".join(text.split())))
        set_font(run, 8.5)

    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run()
    set_font(run, 9)
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1); run._r.append(instr); run._r.append(fld2)

    cp = doc.core_properties
    cp.title = "从解码精度到系统可用性：手指级非侵入式脑机接口的二次分析与工程权衡"
    cp.author = "第2组 赵好真 王秋果 李垣泽 王怡忱"
    cp.subject = "系统思维与工程创新课程作业"
    doc.save(OUT)
    print("saved", OUT, "figures:", fig_no)


if __name__ == "__main__":
    main()
