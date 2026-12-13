# -*- coding: utf-8 -*-
"""多因子打分选股权重网格：SIZE 为主 + A43/TURN/BP/VOL 组合，找"回撤更低、收益牺牲可接受"的权重"""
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

# 方向统一：分数越高越好（SIZE 小市值、A43 放量超跌、TURN 低换手、BP 高、VOL 低波动）
S = {"SIZE": size.rank(axis=1, pct=True), "A43": a43.rank(axis=1, pct=True),
     "TURN": 1 - turn.rank(axis=1, pct=True), "BP": bp.rank(axis=1, pct=True),
     "VOL": 1 - vol.rank(axis=1, pct=True)}

def score_weights(w_size, parts):
    """w_size 给 SIZE，其余权重平均分给 parts 里的因子"""
    w = {k: 0.0 for k in S}
    w["SIZE"] = w_size
    if parts:
        for k in parts:
            w[k] = (1 - w_size) / len(parts)
    return w

def build(w):
    sc = None
    for k, v in w.items():
        if v == 0: continue
        term = S[k] * v
        sc = term if sc is None else sc + term
    top = (sc.rank(axis=1, ascending=False) <= N) & sc.notna()
    ww = top.astype(float)
    return ww.div(ww.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)

def stat(w, name):
    r = calc_nav(returns.fillna(0), w, comsn=COMSN)
    nav, pnl = r["nav"], r["pnl"]; n = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / n) - 1; vola = pnl.std(ddof=1) * np.sqrt(12)
    dd = nav / nav.cummax() - 1
    return {"方案": name, "年化": ann, "波动": vola, "夏普": ann / vola,
            "最大回撤": dd.min(), "Calmar": ann / abs(dd.min()), "换手": r["turnover"].mean()}, nav

schemes = {"仅SIZE": [], "SIZE+A43": ["A43"], "SIZE+TURN": ["TURN"], "SIZE+BP": ["BP"],
           "SIZE+VOL": ["VOL"], "SIZE+A43+TURN": ["A43", "TURN"],
           "SIZE+A43+BP": ["A43", "BP"], "SIZE+A43+VOL": ["A43", "VOL"],
           "SIZE+TURN+BP": ["TURN", "BP"], "SIZE+TURN+VOL": ["TURN", "VOL"],
           "SIZE+BP+VOL": ["BP", "VOL"], "SIZE+四因子": ["A43", "TURN", "BP", "VOL"]}
rows = []
for name, parts in schemes.items():
    for ws in [0.5, 0.6, 0.7, 0.8, 0.9]:
        w = score_weights(ws, parts)
        s, _ = stat(build(w), f"{name} 权重SIZE={ws}")
        s["SIZE权重"] = ws; s["搭配"] = name; s["因子权重"] = (1 - ws) / len(parts) if parts else 0
        rows.append(s)
tab = pd.DataFrame(rows).set_index("方案")
tab.to_csv(OUT / "score_grid.csv", encoding="utf-8-sig")
print("===== 打分法权重网格（共 %d 组，N=100）=====" % len(tab))
print(tab[["年化", "夏普", "最大回撤", "Calmar", "换手", "SIZE权重", "搭配"]].round(4).to_string())
print("\n按最大回撤排序（前12）:")
print(tab.sort_values("最大回撤", ascending=False)[["年化", "夏普", "最大回撤", "Calmar", "SIZE权重", "搭配"]].head(12).round(4).to_string())
print("\n按 Calmar 排序（前8）:")
print(tab.sort_values("Calmar", ascending=False)[["年化", "夏普", "最大回撤", "Calmar", "SIZE权重", "搭配"]].head(8).round(4).to_string())
