# -*- coding: utf-8 -*-
"""修正版压力测试（课件9）：分阶段子区间收益 + 对比图"""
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
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from data_io import load_data
from utils.utils import calc_nav

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
OUT = ROOT / "final_project" / "output"
FIG = ROOT / "final_project" / "figures"
COMSN, N = 0.0015, 100
F = ["close", "adj_factor", "pb", "pe_ttm", "total_mv", "vol", "amount", "is_st", "turnover_rate"]
d = {f: load_data(f, "2015-01-01", "2025-12-31") for f in F}
close = d["close"]; price = close * d["adj_factor"]
dates = pd.DatetimeIndex(pd.Series(price.index).groupby(price.index.to_period("M")).max())
dates = dates[dates >= "2015-12-31"]
ret_d = price.pct_change(fill_method=None)
returns = price.reindex(dates).pct_change(fill_method=None)
tradable = (close > 0) & (d["vol"] > 0) & (d["amount"] >= 10000) & (d["is_st"] == 0)
pool = tradable.reindex(dates) & (d["total_mv"].reindex(dates) > 0)
first = close.apply(lambda s: s.first_valid_index())
listed = pd.DataFrame({c: (dates - pd.Timestamp(first[c])).days if pd.notna(first[c]) else np.nan
                       for c in close.columns}, index=dates)
pool &= (listed >= 252)
hs = pd.read_csv(ROOT / "data" / "benchmark_hs300.csv", index_col=0, parse_dates=True)["close"]
zz = pd.read_csv(ROOT / "data" / "benchmark_zz500.csv", index_col=0, parse_dates=True)["close"]
hs_m = hs.reindex(dates).ffill(); zz_m = zz.reindex(dates).ffill()
mv = d["total_mv"].reindex(dates)
size = (-np.log(mv.where(mv > 0))).where(pool)
bp = (1 / d["pb"].where(d["pb"] > 0)).reindex(dates).where(pool)
vol60 = (ret_d.rolling(60).std() * np.sqrt(252)).reindex(dates).where(pool)
dist = (price / price.rolling(252, min_periods=252).max()).reindex(dates).where(pool)
rev20 = (-(price / price.shift(20) - 1)).reindex(dates).where(pool)
S = {"SIZE": size.rank(axis=1, pct=True), "BP": bp.rank(axis=1, pct=True),
     "VOL": 1 - vol60.rank(axis=1, pct=True), "DIST": dist.rank(axis=1, pct=True),
     "REV": rev20.rank(axis=1, pct=True)}
W5 = {"SIZE": 0.40, "BP": 0.25, "VOL": 0.25, "DIST": 0.05, "REV": 0.05}
SC = sum(S[k] * w for k, w in W5.items())
top = (SC.rank(axis=1, ascending=False) <= N) & SC.notna()
w_eq = top.astype(float); w_eq = w_eq.div(w_eq.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
nav_eq_full = calc_nav(returns.fillna(0), w_eq, comsn=COMSN)["nav"]
t6 = nav_eq_full.pct_change(6, fill_method=None)
sig = pd.Series(np.where(t6 < 0, 0.6, 1.0), index=dates).shift(1).fillna(1.0)
nav_final = calc_nav(returns.fillna(0), w_eq.mul(sig, axis=0), comsn=COMSN)["nav"]
w_base = (S["SIZE"].rank(axis=1, ascending=False) <= N).astype(float)
w_base = w_base.div(w_base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
nav_base = calc_nav(returns.fillna(0), w_base, comsn=COMSN)["nav"]
nav_hs = (1 + hs_m.pct_change(fill_method=None).fillna(0)).cumprod()
nav_zz = (1 + zz_m.pct_change(fill_method=None).fillna(0)).cumprod()

periods = {
    "2018 熊市": ("2017-12-29", "2018-12-28"),
    "2020 疫情": ("2019-12-31", "2020-03-31"),
    "2022 调整": ("2021-12-31", "2022-04-29"),
    "2024 微盘股危机": ("2023-12-29", "2024-06-28"),
}
rows = []
for name, (a, b) in periods.items():
    def pr(nav):
        sub = nav.loc[a:b]
        return (sub.iloc[-1] / sub.iloc[0] - 1) * 100 if len(sub) > 1 else np.nan
    rows.append({"阶段": name, "研究模型(含仓位)": pr(nav_final), "纯小市值基准": pr(nav_base),
                 "沪深300": pr(nav_hs), "中证500": pr(nav_zz)})
st = pd.DataFrame(rows).set_index("阶段")
st.to_csv(OUT / "stress_test.csv", encoding="utf-8-sig")
print("===== 压力测试（区间累计收益，%）=====")
print(st.round(1).to_string())

# 图
fig, ax = plt.subplots(figsize=(10.5, 4.8))
x = np.arange(len(st)); w = 0.2
for i, col in enumerate(st.columns):
    ax.bar(x + (i - 1.5) * w, st[col], width=w, label=col,
           color=["#c0392b", "#7f8c8d", "#95a5a6", "#b8860b"][i])
ax.set_xticks(x); ax.set_xticklabels(st.index, fontsize=10)
ax.axhline(0, color="gray", lw=.8)
ax.set_ylabel("区间累计收益（%）"); ax.grid(axis="y", alpha=.25)
ax.legend(fontsize=9, ncol=4, loc="upper left")
ax.set_title("压力测试：历次极端行情下的收益对比（课件9 方法）", fontsize=12)
fig.tight_layout(); fig.savefig(FIG / "fig11_stress.png", dpi=180)
print("图已保存:", FIG / "fig11_stress.png")
