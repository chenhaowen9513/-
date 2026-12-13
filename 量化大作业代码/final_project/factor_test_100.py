# -*- coding: utf-8 -*-
"""
期末项目 · 第一步：因子检验（月频，小市值池）
因子：SIZE(小市值) / A43(Alpha#43 方案A) / TURN(换手率) / BP(估值) / EP(稳健性对照)
输出：IC 统计、五分组收益与风险、因子相关矩阵
运行：python final_project/factor_test_100.py
"""
import sys, io
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    else:
        import io as _io
        sys.stdout = _io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

from data_io import load_data
from utils.data_standardize import preprocess
from utils.utils import industry_neutral
from utils.FactorTest import factor_test

OUT = ROOT / "final_project" / "output"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------- 1. 数据 ----------------
START, END = "2015-01-01", "2025-12-31"
FIELDS = ["close", "adj_factor", "pb", "pe_ttm", "total_mv", "vol",
          "amount", "is_st", "turnover_rate"]
daily = {f: load_data(f, START, END) for f in FIELDS}
price = daily["close"] * daily["adj_factor"]
close, adj = daily["close"], daily["adj_factor"]
cal = price.index
dates = pd.DatetimeIndex(pd.Series(cal).groupby(cal.to_period("M")).max())
print("交易日:", len(cal), "| 月末数:", len(dates))

# ---------------- 2. 股票池 ----------------
tradable = ((close > 0) & (daily["vol"] > 0) & (daily["amount"] >= 10000)
            & (daily["is_st"] == 0))
trad_end = tradable.reindex(dates)
mv = daily["total_mv"].reindex(dates)
first = close.apply(lambda s: s.first_valid_index())
listed_days = pd.DataFrame(
    {c: (dates - pd.Timestamp(first[c])).days if pd.notna(first[c]) else np.nan
     for c in close.columns}, index=dates)
pool = trad_end & (listed_days >= 120) & (mv > 0)
print("池内股票数(月末,均值):", int(pool.sum(axis=1).mean()))

# ---------------- 3. 日频因子（Alpha#43 方案A） ----------------
adv20 = daily["amount"].rolling(20).mean()
vol_ratio = daily["vol"] / adv20
ts_rank_vol = vol_ratio.rolling(20).rank(pct=True)          # ts_rank(volume/adv20, 20)
dclose7 = price - price.shift(7)
ts_rank_rev = (-dclose7).rolling(8).rank(pct=True)          # ts_rank(-delta(close,7), 8)
a43_daily = ts_rank_vol * ts_rank_rev

# 月内日均值（方案A）：只用当月及之前的数据
a43_month = a43_daily.groupby(a43_daily.index.to_period("M")).mean()
a43_month.index = dates

# ---------------- 4. 月频因子 ----------------
size = np.log(mv.where(mv > 0))
turn = daily["turnover_rate"].rolling(20).mean().reindex(dates)
bp_raw = (1 / daily["pb"].where(daily["pb"] > 0)).reindex(dates)
ep_raw = (1 / daily["pe_ttm"].where(daily["pe_ttm"] > 0)).reindex(dates)

# BP/EP 行业中性化（申万一级，按当日有效行业）
neutralizer = industry_neutral("l1_code")
bp_ind = neutralizer(bp_raw, standardize=False)
ep_ind = neutralizer(ep_raw, standardize=False)

facs = {
    "SIZE": -size,          # 市值越小得分越高（alpha 主逻辑）
    "A43": a43_month,       # 放量超跌反转
    "TURN": -turn,          # 低换手得高分（风险）
    "BP": bp_ind,           # 高 BP 得高分（风险/估值）
    "EP": ep_ind,           # 稳健性对照
}
facs = {k: v.where(pool) for k, v in facs.items()}

returns = price.reindex(dates).pct_change(fill_method=None)
print("因子覆盖(月末均值, 池内):")
for k, v in facs.items():
    print(f"  {k}: {v.notna().sum(axis=1).mean():.0f} 只")

# ---------------- 5. IC / 分组检验 ----------------
rows = []
group_stats = []
for name, f in facs.items():
    r = factor_test(f, returns, NumOfGroup=5, DispFlag=False, PlotFlag=False, name=name)
    for tag, key in [("Normal IC", "Normal_IC"), ("Rank IC", "Rank_IC")]:
        s = pd.Series(r[key][1:], index=dates[1:]).dropna()
        rows.append({"因子": name, "指标": tag, "平均IC": s.mean(),
                     "IC标准差": s.std(ddof=1), "ICIR": s.mean() / s.std(ddof=1),
                     "胜率": (s > 0).mean(), "样本月数": len(s)})
    # 五分组：下月收益 + 每组年化波动/最大回撤
    gr = pd.DataFrame(r["GroupRtn"][1:], index=dates[1:])
    for g in range(5):
        x = gr.iloc[:, g].dropna()
        nav = (1 + x).cumprod()
        dd = (nav / nav.cummax() - 1).min()
        group_stats.append({"因子": name, "组": f"G{g+1}", "月均收益": x.mean(),
                            "年化波动": x.std(ddof=1) * np.sqrt(12),
                            "最大回撤": dd, "多空(G5-G1)": np.nan})
    # 多空
    ls = gr.iloc[:, -1] - gr.iloc[:, 0]
    nav_ls = (1 + ls).cumprod()
    group_stats.append({"因子": name, "组": "多空", "月均收益": ls.mean(),
                        "年化波动": ls.std(ddof=1) * np.sqrt(12),
                        "最大回撤": (nav_ls / nav_ls.cummax() - 1).min(),
                        "多空(G5-G1)": np.nan})
    print(f"[{name}] 平均RankIC={rows[-1]['平均IC']:.4f} ICIR={rows[-1]['ICIR']:.2f} 胜率={rows[-1]['胜率']:.1%}")

ic_df = pd.DataFrame(rows)
group_df = pd.DataFrame(group_stats)
ic_df.to_csv(OUT / "factor_ic.csv", index=False, encoding="utf-8-sig")
group_df.to_csv(OUT / "factor_groups.csv", index=False, encoding="utf-8-sig")

# ---------------- 6. 因子相关矩阵（月均截面 Spearman） ----------------
codes_all = close.columns
corr_mats = []
for dt in dates:
    sub = pd.DataFrame({k: v.loc[dt].reindex(codes_all) for k, v in facs.items()}).dropna()
    if len(sub) > 30:
        corr_mats.append(sub.rank().corr(method="pearson"))
corr = pd.concat(corr_mats).groupby(level=0).mean()
corr.round(3).to_csv(OUT / "factor_corr.csv", encoding="utf-8-sig")

# ---------------- 7. 控制台汇总 ----------------
print("\n===== IC 汇总 =====")
print(ic_df.round(4).to_string(index=False))
print("\n===== 因子相关矩阵（月均截面秩相关）=====")
print(corr.round(3).to_string())
print("\n===== 五分组（月均收益）=====")
piv = group_df.pivot_table(index="因子", columns="组", values="月均收益")
print((piv * 100).round(2).to_string())
print("\n===== 五分组（最大回撤）=====")
piv2 = group_df.pivot_table(index="因子", columns="组", values="最大回撤")
print((piv2 * 100).round(1).to_string())

print("\n结果已保存到:", OUT)
