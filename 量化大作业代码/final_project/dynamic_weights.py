# -*- coding: utf-8 -*-
"""动态打分权重：用过去 N 个月的 IC / ICIR 决定每月因子权重（严格无前视）
对照：固定权重（SIZE 0.6 + BP 0.2 + VOL 0.2）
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
import numpy as np, pandas as pd
from data_io import load_data
from utils.utils import calc_nav

OUT = ROOT / "final_project" / "output"
COMSN, N = 0.0015, 100
F = ["close", "adj_factor", "pb", "total_mv", "vol", "amount", "is_st", "turnover_rate"]
d = {f: load_data(f, "2015-01-01", "2025-12-31") for f in F}
close = d["close"]; price = close * d["adj_factor"]
dates = pd.DatetimeIndex(pd.Series(price.index).groupby(price.index.to_period("M")).max())
ret_d = price.pct_change(fill_method=None)
returns = price.reindex(dates).pct_change(fill_method=None)
tradable = (close > 0) & (d["vol"] > 0) & (d["amount"] >= 10000) & (d["is_st"] == 0)
pool = tradable.reindex(dates) & (d["total_mv"].reindex(dates) > 0)
first = close.apply(lambda s: s.first_valid_index())
listed = pd.DataFrame({c: (dates - pd.Timestamp(first[c])).days if pd.notna(first[c]) else np.nan
                       for c in close.columns}, index=dates)
pool &= (listed >= 120)

mv = d["total_mv"].reindex(dates)
size = (-np.log(mv.where(mv > 0))).where(pool)
adv20 = d["amount"].rolling(20).mean()
a43 = ((d["vol"] / adv20).rolling(20).rank(pct=True)
       * (-(price - price.shift(7))).rolling(8).rank(pct=True)).groupby(
       (d["vol"] / adv20).index.to_period("M")).mean(); a43.index = dates
turn = d["turnover_rate"].rolling(20).mean().reindex(dates).where(pool)
bp = (1 / d["pb"].where(d["pb"] > 0)).reindex(dates).where(pool)
vol = (ret_d.rolling(60).std().reindex(dates) * np.sqrt(252)).where(pool)

FACS = {"SIZE": size.rank(axis=1, pct=True), "A43": a43.rank(axis=1, pct=True),
        "TURN": 1 - turn.rank(axis=1, pct=True), "BP": bp.rank(axis=1, pct=True),
        "VOL": 1 - vol.rank(axis=1, pct=True)}

# ---- 月度 Rank IC（IC[t] 用 F[t] 与 returns[t+1]）----
ic = {}
for k, f in FACS.items():
    vals = []
    for i, dt in enumerate(dates[:-1]):
        x = f.loc[dt].reindex(close.columns)
        y = returns.iloc[i + 1] if i + 1 < len(dates) else None
        if y is None: continue
        sub = pd.concat([x.rename("f"), y.rename("r")], axis=1).dropna()
        vals.append(sub["f"].corr(sub["r"], method="spearman") if len(sub) > 30 else np.nan)
    ic[k] = pd.Series(vals + [np.nan], index=dates)
ic_df = pd.DataFrame(ic)

def build(w_scheme, **kw):
    """w_scheme: callable(ic_df, **kw) -> DataFrame(dates×factors) of weights"""
    W = w_scheme(ic_df, **kw)
    W = W.div(W.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    score = None
    for k in ["SIZE", "A43", "TURN", "BP", "VOL"]:
        term = FACS[k].mul(W[k], axis=0)
        score = term if score is None else score + term
    score = score.where(score.notna())
    top = (score.rank(axis=1, ascending=False) <= N) & score.notna()
    ww = top.astype(float)
    return ww.div(ww.sum(axis=1).replace(0, np.nan), axis=0).fillna(0), W

def fixed(ic_df, **kw):
    W = pd.DataFrame(0.0, index=dates, columns=["SIZE", "A43", "TURN", "BP", "VOL"])
    W["SIZE"], W["BP"], W["VOL"] = 0.6, 0.2, 0.2
    return W

def ic_weighted(ic_df, window, size_share=0.6):
    hist = ic_df.shift(1).rolling(window).mean()          # 只用 t-1 及之前
    pos = hist.clip(lower=0).fillna(0)
    risk = pos[["A43", "TURN", "BP", "VOL"]].sum(axis=1).replace(0, np.nan)
    W = pd.DataFrame(0.0, index=dates, columns=["SIZE", "A43", "TURN", "BP", "VOL"])
    W["SIZE"] = size_share
    for k in ["A43", "TURN", "BP", "VOL"]:
        W[k] = (1 - size_share) * pos[k] / risk
    W = W.fillna({"A43": 0, "TURN": 0, "BP": 0, "VOL": 0})
    # 兜底：若风险因子全负，则权重给 BP
    empty = W[["A43", "TURN", "BP", "VOL"]].sum(axis=1) == 0
    W.loc[empty, "BP"] = 1 - size_share
    W.loc[empty, "SIZE"] = size_share
    return W

def icir_weighted(ic_df, window, size_floor=0.3):
    hist = ic_df.shift(1).rolling(window)
    mean, sd = hist.mean(), hist.std(ddof=1)
    icir = (mean / sd).clip(lower=0).fillna(0)
    W = icir.div(icir.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    W["SIZE"] = W["SIZE"].clip(lower=size_floor)
    return W.div(W.sum(axis=1), axis=0)

def stat(w, name):
    r = calc_nav(returns.fillna(0), w, comsn=COMSN)
    nav, pnl = r["nav"], r["pnl"]; n = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / n) - 1; vola = pnl.std(ddof=1) * np.sqrt(12)
    dd = nav / nav.cummax() - 1
    return {"方案": name, "年化": ann, "波动": vola, "夏普": ann / vola,
            "最大回撤": dd.min(), "Calmar": ann / abs(dd.min()), "换手": r["turnover"].mean()}, nav

variants = {
    "固定权重 SIZE.6+BP.2+VOL.2": (fixed, dict()),
    "IC加权(6月, SIZE0.6)": (ic_weighted, dict(window=6, size_share=0.6)),
    "IC加权(12月, SIZE0.6)": (ic_weighted, dict(window=12, size_share=0.6)),
    "IC加权(24月, SIZE0.6)": (ic_weighted, dict(window=24, size_share=0.6)),
    "IC加权(12月, SIZE0.4)": (ic_weighted, dict(window=12, size_share=0.4)),
    "ICIR加权(12月, SIZE≥0.3)": (icir_weighted, dict(window=12, size_floor=0.3)),
    "ICIR加权(24月, SIZE≥0.3)": (icir_weighted, dict(window=24, size_floor=0.3)),
}
rows, navs, Ws = [], {}, {}
for name, (fn, kw) in variants.items():
    w, W = build(fn, **kw)
    s, nav = stat(w, name); rows.append(s); navs[name] = nav; Ws[name] = W
tab = pd.DataFrame(rows).set_index("方案")
tab.to_csv(OUT / "dynamic_weights.csv", encoding="utf-8-sig")
print("===== 动态打分权重测试（N=100，月频，单边0.15%）=====")
print(tab.round(4).to_string())

print("\n===== 动态权重的时间特征（均值±标准差）=====")
for name in tab.index:
    if name.startswith("固定"): continue
    W = Ws[name].dropna()
    print(f"  {name}: " + ", ".join(f"{k}={W[k].mean():.2f}±{W[k].std():.2f}" for k in W.columns))

def sub(nav, lo, hi):
    x = nav.loc[lo:hi]; r = x.pct_change(fill_method=None).dropna(); n = len(r)
    ann = (1 + r).prod() ** (12 / n) - 1; v = r.std(ddof=1) * np.sqrt(12)
    return ann, ann / v, (x / x.cummax() - 1).min()

print("\n===== 样本内外 =====")
for name in tab.index:
    a = sub(navs[name], "2016-01-01", "2020-12-31"); b = sub(navs[name], "2021-01-01", "2025-12-31")
    print(f"  {name:26s} 2016-2020: 年化{a[0]*100:5.1f}% 夏普{a[1]:.2f} MDD{a[2]*100:6.1f}% | "
          f"2021-2025: 年化{b[0]*100:5.1f}% 夏普{b[1]:.2f} MDD{b[2]*100:6.1f}%")
