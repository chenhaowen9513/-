# -*- coding: utf-8 -*-
"""产品策略介绍 PPT —— 14 页：模型介绍 1 页 + 模型细节 2 页"""
import sys, io
from pathlib import Path
ROOT = Path(r"C:\Users\35330\Desktop\量化大作业")
sys.path.insert(0, str(ROOT))
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    else:
        import io as _io
        sys.stdout = _io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
except Exception:
    pass
import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

OUT = ROOT / "final_project" / "output"
FIG = ROOT / "final_project" / "figures"
PPT = ROOT / "产品策略介绍_陈浩文.pptx"

DARK = RGBColor(0x1F, 0x3A, 0x5F)
RED = RGBColor(0xC0, 0x39, 0x2B)
GRAY = RGBColor(0x55, 0x55, 0x55)
LIGHT = RGBColor(0xEA, 0xEF, 0xF5)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "微软雅黑"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]

def add_slide(title, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid(); bar.fill.fore_color.rgb = DARK; bar.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.55), Inches(0.28), Inches(12.2), Inches(0.7))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = title
    for r in p.runs:
        r.font.size = Pt(25); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = DARK
    if subtitle:
        sb = s.shapes.add_textbox(Inches(0.58), Inches(0.95), Inches(12.2), Inches(0.35))
        tf = sb.text_frame; p = tf.paragraphs[0]; p.text = subtitle
        for r in p.runs:
            r.font.size = Pt(12); r.font.name = FONT; r.font.color.rgb = GRAY
    fb = s.shapes.add_textbox(Inches(0.55), Inches(7.08), Inches(9.5), Inches(0.28))
    p = fb.text_frame.paragraphs[0]; p.text = "小盘防御多因子策略（SDMF）｜量化交易技术理论与实践｜2026.12"
    for r in p.runs:
        r.font.size = Pt(8.5); r.font.name = FONT; r.font.color.rgb = GRAY
    pb = s.shapes.add_textbox(Inches(12.0), Inches(7.08), Inches(0.9), Inches(0.28))
    p = pb.text_frame.paragraphs[0]; p.text = f"{len(prs.slides):02d}"; p.alignment = PP_ALIGN.RIGHT
    for r in p.runs:
        r.font.size = Pt(8.5); r.font.name = FONT; r.font.color.rgb = GRAY
    return s

def bullets(s, items, left=0.7, top=1.45, width=12.0, height=5.2, size=16, space=10):
    tb = s.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = "▪ " + it
        p.space_after = Pt(space)
        for r in p.runs:
            r.font.size = Pt(size); r.font.name = FONT; r.font.color.rgb = DARK
    return tb

def pic(s, path, left, top, width=None, height=None):
    if width:
        s.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))
    else:
        s.shapes.add_picture(str(path), Inches(left), Inches(top), height=Inches(height))

def table(s, df, left, top, width, height, fontsize=11):
    rows, cols = len(df) + 1, len(df.columns)
    gt = s.shapes.add_table(rows, cols, Inches(left), Inches(top), Inches(width), Inches(height)).table
    data = [list(df.columns)] + df.values.tolist()
    for i in range(rows):
        for j in range(cols):
            cell = gt.cell(i, j)
            cell.text = str(data[i][j])
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(fontsize); r.font.name = FONT
                    r.font.color.rgb = WHITE if i == 0 else DARK
                    r.font.bold = (i == 0)
                p.alignment = PP_ALIGN.CENTER
            if i == 0:
                cell.fill.solid(); cell.fill.fore_color.rgb = DARK

def note(s, text, top=6.45, size=11.5):
    tb = s.shapes.add_textbox(Inches(0.65), Inches(top), Inches(12.1), Inches(0.6))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = text
    for r in p.runs:
        r.font.size = Pt(size); r.font.name = FONT; r.font.color.rgb = GRAY

def card(s, left, top, w, h, num, label, color=DARK):
    box = s.shapes.add_shape(1, Inches(left), Inches(top), Inches(w), Inches(h))
    box.fill.solid(); box.fill.fore_color.rgb = LIGHT; box.line.color.rgb = LIGHT
    tf = box.text_frame; tf.word_wrap = True; tf.margin_top = Pt(10)
    p = tf.paragraphs[0]; p.text = num; p.alignment = PP_ALIGN.CENTER
    for r in p.runs:
        r.font.size = Pt(28); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = color
    p2 = tf.add_paragraph(); p2.text = label; p2.alignment = PP_ALIGN.CENTER
    for r in p2.runs:
        r.font.size = Pt(11); r.font.name = FONT; r.font.color.rgb = GRAY

# ---------- 1 封面 ----------
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid(); bg.fill.fore_color.rgb = DARK; bg.line.fill.background()
tb = s.shapes.add_textbox(Inches(1.0), Inches(1.7), Inches(11.3), Inches(1.8))
tf = tb.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; p.text = "小盘防御型多因子量化策略"
for r in p.runs:
    r.font.size = Pt(46); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = WHITE
p2 = tf.add_paragraph(); p2.text = "一个 alpha + 四个风险平衡因子 + 一条仓位规则"
for r in p2.runs:
    r.font.size = Pt(19); r.font.name = FONT; r.font.color.rgb = RGBColor(0xC9, 0xD6, 0xE3)
tb = s.shapes.add_textbox(Inches(1.0), Inches(4.2), Inches(11.3), Inches(2.4))
tf = tb.text_frame
for i, line in enumerate([
    "产品策略介绍 · 投资委员会汇报材料",
    "角色定位：公募基金 · 混合型（灵活配置）· 主动量化",
    "小组成员：陈浩文 2024103316",
    "回测区间：2016 年 1 月 — 2025 年 12 月（月频）",
    "数据范围：沪市 A 股 2392 只，单边交易成本 0.15%",
]):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.text = line
    for r in p.runs:
        r.font.size = Pt(15 if i == 0 else 13.5); r.font.name = FONT
        r.font.color.rgb = WHITE if i == 0 else RGBColor(0xD5, 0xDE, 0xE8)
    p.space_after = Pt(7)

# ---------- 2 一页结论 ----------
s = add_slide("一页结论：四个数字", "研究模型（五因子 + 趋势仓位管理）2016–2025 年回测")
card(s, 0.65, 1.40, 2.95, 1.45, "16.37%", "年化收益（沪深300 为 2.18%）")
card(s, 3.85, 1.40, 2.95, 1.45, "−28.7%", "最大回撤（纯小市值 −47.9%）", RED)
card(s, 7.05, 1.40, 2.95, 1.45, "0.913", "夏普（纯小市值 0.535）")
card(s, 10.25, 1.40, 2.5, 1.45, "11.94%", "年化超额（vs 沪深300）", RED)
bullets(s, [
    "模型一句话：以“小市值”为唯一 alpha 来源，用四个防御因子控制风险，再用仓位规则压低极端回撤",
    "收益：年化 16.37%，十年累计约 4.5 倍；风险：最大回撤 −28.7%，夏普 0.913",
    "归因：风格收益（小市值+低波动）约 8.7pp/年，选股与再平衡约 9.7pp/年",
    "定位：小规模（0.5–1 亿元）、高风险偏好、追求长期超额的公募混合型量化产品",
], top=3.20, height=3.5, size=16)

# ---------- 3 模型介绍 ----------
s = add_slide("模型介绍：这是一个什么策略", "一句话：用“小市值”赚收益，用“四个防御因子 + 仓位规则”控回撤")
bullets(s, [
    "策略类型：公募混合型·主动量化；月频调仓，持仓 100 只等权（每只 1%），股票仓位 60%–100%",
    "收益来源：小市值因子（SIZE，权重 40%）——A 股长期规模效应，对应 Fama-French 的 SMB 因子",
    "风险平衡：低估值（BP 25%）、低波动（VOL 25%）、趋势确认（DIST 5%）、短期反转（REV 5%）",
    "仓位规则：组合过去 6 个月收益为负 → 下月仓位降至 60%，否则 100%（滞后一月执行）",
    "与基准模型的区别：基准模型 = 纯小市值单因子；研究模型 = 五因子打分 + 仓位管理",
], top=1.40, size=13.5, space=4)
fdf = pd.DataFrame([
    ["SIZE", "−ln(总市值)", "40%", "规模溢价（alpha）"],
    ["BP", "1/PB", "25%", "低估值防御"],
    ["VOL", "60 日波动（反向）", "25%", "低波动防御"],
    ["DIST", "收盘/252 日高点", "5%", "趋势确认"],
    ["REV", "−20 日收益", "5%", "短期反转"],
], columns=["因子", "定义", "权重", "作用"])
table(s, fdf, 0.7, 4.85, 12.0, 1.9, fontsize=10)

# ---------- 4 模型细节（1）：因子定义与有效性 ----------
s = add_slide("模型细节（1）：因子定义与有效性检验", "2016–2025 年，120 期月度横截面检验")
fdf = pd.DataFrame([
    ["SIZE", "−ln(总市值)", "0.009", "50.8%", "0.36% → 1.03%"],
    ["BP", "1/PB（PB>0）", "0.061", "61.7%", "0.03% → 0.80%"],
    ["VOL", "60 日年化波动（反向）", "0.094", "67.5%", "−0.30% → 0.66%"],
    ["DIST", "收盘/过去 252 日最高价", "0.002", "55.5%", "0.71% → 0.85%"],
    ["REV", "−过去 20 日收益率", "0.052", "62.5%", "−0.22% → 0.57%"],
], columns=["因子", "定义", "平均 Rank IC", "胜率", "五分组月均收益（G1→G5）"])
table(s, fdf, 0.6, 1.40, 12.2, 2.9, fontsize=10)
bullets(s, [
    "VOL、BP、REV 因子 IC 显著且分组单调，可作为有效的风险识别因子",
    "SIZE 收益集中于最小市值一档（G5 1.03%/月 vs G1 0.36%/月），小市值 alpha 呈非线性",
    "因子间最大相关仅 0.441，等权合成不会失真；VOL 与 REV 相关 0.005，保留为两个独立因子",
], top=4.45, height=2.2, size=12, space=6)

# ---------- 5 模型细节（2）：构建流程与两模型 ----------
s = add_slide("模型细节（2）：组合构建与两模型对比", "五步流程 + 基准模型 vs 研究模型")
bullets(s, [
    "① 股票池：剔除 ST、上市<1 年、无成交、流动性不足（月均约 1560 只）",
    "② 打分：0.40×SIZE + 0.25×BP + 0.25×VOL + 0.05×DIST + 0.05×REV（百分位标准化）",
    "③ 选股与权重：前 100 只等权（每只 1%），不按市值加权",
    "④ 仓位：过去 6 个月收益为负 → 下月 60%，否则 100%；⑤ 成本：单边 0.15%，月均换手 35.6%",
], top=1.40, size=13, space=6)
mdl = pd.DataFrame([
    ["选股规则", "小市值单因子前 100 只", "五因子打分前 100 只"],
    ["权重 / 仓位", "等权 / 始终 100%", "等权 / 趋势降仓 60%–100%"],
    ["调仓 / 成本", "月频 / 单边 0.15%", "月频 / 单边 0.15%"],
], columns=["项目", "基准模型", "研究模型"])
table(s, mdl, 0.7, 4.55, 12.0, 1.35, fontsize=10.5)
note(s, "模型边界：不叠加风格择时、不做行业中性化、不做市场中性对冲，保证收益来源清晰可归因。", top=6.15, size=11)

# ---------- 6 回测净值 ----------
s = add_slide("回测结果：净值曲线", "2016–2025 年，研究模型 vs 基准模型 vs 两大指数")
pic(s, FIG / "fig01_nav.png", 0.55, 1.25, width=12.2)
note(s, "研究模型十年累计约 4.5 倍，纯小市值约 3.9 倍，沪深 300 约 1.24 倍，中证 500 基本持平。")

# ---------- 7 绩效指标 ----------
s = add_slide("回测结果：绩效指标", "2016–2025 年，月频，单边成本 0.15%")
perf = pd.DataFrame([
    ["研究模型（含仓位）", "16.37%", "17.93%", "0.913", "−28.7%", "0.570", "11.94%", "0.657"],
    ["研究模型（满仓）", "16.88%", "20.54%", "0.822", "−38.5%", "0.439", "12.88%", "0.692"],
    ["基准模型（纯小市值）", "14.82%", "27.69%", "0.535", "−47.9%", "0.309", "11.70%", "0.495"],
    ["沪深 300", "2.18%", "18.63%", "0.117", "−39.9%", "0.055", "—", "—"],
    ["中证 500", "−0.20%", "21.84%", "−0.009", "−45.3%", "−0.004", "—", "—"],
], columns=["组合", "年化收益", "年化波动", "夏普", "最大回撤", "Calmar", "超额(vs沪深300)", "信息比率"])
table(s, perf, 0.4, 1.40, 12.5, 2.9, fontsize=9.5)
bullets(s, [
    "相对沪深 300：年化超额 11.94%，跟踪误差 18.17%，信息比率 0.657；相对中证 500 年化超额约 14.0%",
    "相对纯小市值：收益提高 1.55pp/年，最大回撤改善 19.2pp，夏普提升 70.7%",
], top=4.65, height=1.9, size=12.5, space=5)

# ---------- 8 分年度 ----------
s = add_slide("分年度收益：穿越不同市场环境", "下跌年份抗跌，上涨年份适度让渡弹性")
yr = pd.DataFrame([
    ["2016", "49.5", "19.8", "−11.3"], ["2017", "−9.1", "−25.1", "21.8"],
    ["2018", "−15.5", "−24.1", "−25.3"], ["2019", "10.2", "36.5", "36.1"],
    ["2020", "17.8", "8.3", "27.2"], ["2021", "32.6", "46.2", "−5.2"],
    ["2022", "24.5", "12.9", "−21.6"], ["2023", "20.9", "38.5", "−11.4"],
    ["2024", "−0.5", "−0.7", "14.7"], ["2025", "53.8", "74.1", "17.7"],
], columns=["年份", "研究模型", "纯小市值", "沪深300"])
table(s, yr, 1.7, 1.40, 9.8, 4.7, fontsize=10.5)
bullets(s, [
    "10 年中 7 年跑赢沪深 300、6 年跑赢纯小市值；样本内外：2016–2020 年化 8.7%（夏普 0.51），2021–2025 年化 27.5%（夏普 1.47）",
], top=6.30, height=0.8, size=11.5, space=2)

# ---------- 9 收益归因 ----------
s = add_slide("收益归因：风格与选股双驱动", "月度横截面回归分解（2016–2025 年，满仓研究模型）")
att = pd.DataFrame([
    ["截距项", "0.760", "9.51"], ["小市值（SIZE）", "0.360", "4.41"],
    ["低估值（BP）", "0.055", "0.66"], ["低波动（VOL）", "0.353", "4.32"],
    ["趋势确认（DIST）", "0.018", "0.21"], ["短期反转（REV）", "−0.006", "−0.07"],
    ["残差", "0.013", "0.15"], ["组合收益", "1.552", "20.30"],
], columns=["来源", "平均月贡献（%）", "年化贡献（%）"])
table(s, att, 0.6, 1.40, 4.3, 3.9, fontsize=10)
pic(s, FIG / "fig04_attribution.png", 5.2, 1.35, width=7.8)
bullets(s, [
    "风格收益（小市值+低波动）约 8.7pp/年；截距项（选股与再平衡）约 9.5pp/年——两条腿走路",
    "防御因子直接收益贡献小，但风险控制作用关键，体现“因子平衡风险”的定位",
], top=5.5, height=1.3, size=11.5, space=3)

# ---------- 10 回撤与压力测试 ----------
s = add_slide("回撤与压力测试：极端行情更抗跌", "最大回撤 −28.7%，四次极端行情损失均小于基准")
pic(s, FIG / "fig11_stress.png", 0.5, 1.25, width=12.3)
bullets(s, [
    "2018 熊市 −15.5%（中证500 −33.3%）；2020 疫情 −0.6%（沪深300 −10.0%）；2022 调整 −3.2%（中证500 −23.5%）；2024 微盘危机 −20.9%（纯小市值 −27.2%）",
    "主要回撤：2017.02–2018.10 −28.7%、2023.11–2024.06 −21.1%，两次均在 20 个月内修复",
], top=5.7, height=1.4, size=11.5, space=3)

# ---------- 11 风险控制 ----------
s = add_slide("风险控制体系：四层防线", "从选股、持仓、仓位到流动性")
bullets(s, [
    "第一层 因子防御：低估值、低波动、趋势确认、短期反转，事前剔除高风险特征股票",
    "第二层 分散持仓：100 只等权，单只权重 1%，不押注个股与单一行业",
    "第三层 仓位管理：趋势转负时降至 60% 仓位，平均仓位 88.8%，系统性回撤降低约 10pp",
    "第四层 流动性管理：20 日成交额≥1000 万门槛，规模控制在 0.5–1 亿元，避免冲击成本",
], top=1.55, size=15.5, space=13)

# ---------- 12 产品要素 ----------
s = add_slide("产品要素：费率、容量与客户", "公募混合型（灵活配置）产品设计")
fee = pd.DataFrame([
    ["产品类型", "公募混合型（灵活配置）", "股票仓位 60%–100%"],
    ["管理费 / 托管费", "1.2% / 0.2%（年）", "费后年化约 14.77%"],
    ["容量", "0.5–1 亿元", "10% 参与率中位约 0.87 亿（课件8 公式）"],
    ["调仓频率", "月频", "月均换手 35.6%，算法分批执行"],
    ["业绩基准", "沪深 300", "中证 500 作为风格参照"],
    ["目标客户", "高风险偏好投资者", "可承受约 30% 回撤"],
], columns=["要素", "设定", "说明"])
table(s, fee, 0.8, 1.40, 11.8, 3.6, fontsize=11)
bullets(s, [
    "费率透明：费后年化约 14.8%，长期复利仍显著；容量受小市值流动性限制，定位精品小规模产品",
], top=5.3, height=1.2, size=12.5, space=4)

# ---------- 13 风险提示与结论 ----------
s = add_slide("风险提示与结论", "")
bullets(s, [
    "回撤风险：历史最大回撤 −28.7%，2017–2018 年回撤持续约 20 个月；已通过四层防线控制，但无法消除",
    "风格风险：2017、2024 年小市值失灵，组合明显跑输大盘；建议作为组合中的卫星配置",
    "流动性风险：小票成交额低，大额赎回可能产生冲击成本；产品规模控制在 0.5–1 亿元",
    "结论：年化 16.37%、超额 11.94%、最大回撤 −28.7%、夏普 0.913，收益可解释、风险可控、规则可复现",
], top=1.55, size=15, space=12)

# ---------- 14 谢谢 ----------
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid(); bg.fill.fore_color.rgb = DARK; bg.line.fill.background()
tb = s.shapes.add_textbox(Inches(1.0), Inches(2.7), Inches(11.3), Inches(2.0))
tf = tb.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; p.text = "谢谢！敬请批评指正"
p.alignment = PP_ALIGN.CENTER
for r in p.runs:
    r.font.size = Pt(40); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = WHITE
p2 = tf.add_paragraph(); p2.text = "代码与数据可复现 ｜ 雪球模拟组合：https://www.xueqiu.com/P/ZH3694299"
p2.alignment = PP_ALIGN.CENTER
for r in p2.runs:
    r.font.size = Pt(16); r.font.name = FONT; r.font.color.rgb = RGBColor(0xC9, 0xD6, 0xE3)

try:
    prs.save(PPT)
    print("PPT 已生成:", PPT, "页数:", len(prs.slides))
except PermissionError:
    alt = PPT.with_name(PPT.stem + "_更新版" + PPT.suffix)
    prs.save(alt)
    print("原文件被占用，已另存为:", alt, "页数:", len(prs.slides))
