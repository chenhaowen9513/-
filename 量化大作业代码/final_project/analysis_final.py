# -*- coding: utf-8 -*-
"""期末项目：最终模型分析（A 方案）
- 基准模型：纯小市值 100 只等权
- 研究模型：防御C 五因子打分（SIZE.40/BP.25/VOL.25/DIST.05/REV.05）+ 趋势6月→60% 仓位
输出：指标表、分年度、归因、风险、容量、费率、图表、最新持仓
"""
import sys, io, json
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
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from data_io import load_data
from utils.utils import calc_nav

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUT = ROOT / "final_project" / "output"
FIG = ROOT / "final_project" / "figures"
OUT.mkdir(parents=True, exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)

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
bench = {"沪深300": hs_m.pct_change(fill_method=None), "中证500": zz_m.pct_change(fill_method=None)}
mv = d["total_mv"].reindex(dates)

# ---------------- 因子 ----------------
size = (-np.log(mv.where(mv > 0))).where(pool)
bp = (1 / d["pb"].where(d["pb"] > 0)).reindex(dates).where(pool)
vol60 = (ret_d.rolling(60).std() * np.sqrt(252)).reindex(dates).where(pool)
dist = (price / price.rolling(252, min_periods=252).max()).reindex(dates).where(pool)
rev20 = (-(price / price.shift(20) - 1)).reindex(dates).where(pool)
SIZE = size.rank(axis=1, pct=True)
BP = bp.rank(axis=1, pct=True)
VOL = 1 - vol60.rank(axis=1, pct=True)
DIST = dist.rank(axis=1, pct=True)
REV = rev20.rank(axis=1, pct=True)
W = {"SIZE": 0.40, "BP": 0.25, "VOL": 0.25, "DIST": 0.05, "REV": 0.05}
SC = SIZE * W["SIZE"] + BP * W["BP"] + VOL * W["VOL"] + DIST * W["DIST"] + REV * W["REV"]

def weights_top(score, n=N):
    top = (score.rank(axis=1, ascending=False) <= n) & score.notna()
    w = top.astype(float)
    return w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)

w_base = weights_top(SIZE)            # 基准模型
w_res = weights_top(SC)               # 研究模型满仓
nav_base = calc_nav(returns.fillna(0), w_base, comsn=COMSN)["nav"]
nav_res_full = calc_nav(returns.fillna(0), w_res, comsn=COMSN)["nav"]

def trend_signal(nav, win=6, pos=0.6):
    t = nav.pct_change(win, fill_method=None)
    return pd.Series(np.where(t < 0, pos, 1.0), index=nav.index).shift(1).fillna(1.0)

sig = trend_signal(nav_res_full, 6, 0.6)
w_final = w_res.mul(sig, axis=0)
r_final = calc_nav(returns.fillna(0), w_final, comsn=COMSN)
nav_final = r_final["nav"]
avg_pos = sig.mean()

def perf(nav, pnl, bm=None):
    n = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / n) - 1
    vol = pnl.std(ddof=1) * np.sqrt(12)
    dd = nav / nav.cummax() - 1
    out = {"累计收益": nav.iloc[-1] - 1, "年化收益": ann, "年化波动": vol,
           "夏普": ann / vol, "最大回撤": dd.min(), "回撤日期": dd.idxmin().date(),
           "Calmar": ann / abs(dd.min())}
    if bm is not None:
        ex = pnl - bm.reindex(pnl.index).fillna(0)
        te = ex.std(ddof=1) * np.sqrt(12)
        excess_ann = (1 + ex).prod() ** (12 / n) - 1
        out.update({"超额年化": excess_ann, "跟踪误差": te,
                    "信息比率": excess_ann / te if te > 0 else np.nan})
    return out

rows = {}
rows["基准模型(纯小市值)"] = perf(nav_base, calc_nav(returns.fillna(0), w_base, comsn=COMSN)["pnl"], bench["沪深300"])
rows["研究模型(满仓)"] = perf(nav_res_full, calc_nav(returns.fillna(0), w_res, comsn=COMSN)["pnl"], bench["沪深300"])
rows["研究模型(含仓位管理)"] = perf(nav_final, r_final["pnl"], bench["沪深300"])
rows["沪深300"] = perf((1 + bench["沪深300"].fillna(0)).cumprod(), bench["沪深300"], None)
rows["中证500"] = perf((1 + bench["中证500"].fillna(0)).cumprod(), bench["中证500"], None)
metrics = pd.DataFrame(rows).T
metrics.loc["研究模型(含仓位管理)", "相对中证500超额"] = (
    (1 + (r_final["pnl"] - bench["中证500"].reindex(r_final["pnl"].index).fillna(0))).prod() ** (12 / (len(nav_final) - 1)) - 1)
metrics.loc["研究模型(含仓位管理)", "月均换手"] = r_final["turnover"].mean()
metrics.loc["研究模型(含仓位管理)", "平均仓位"] = avg_pos
metrics.loc["基准模型(纯小市值)", "月均换手"] = calc_nav(returns.fillna(0), w_base, comsn=COMSN)["turnover"].mean()
metrics.to_csv(OUT / "final_metrics.csv", encoding="utf-8-sig")

# 分年度
navs = {"基准模型": nav_base, "研究模型(满仓)": nav_res_full, "研究模型(含仓位)": nav_final,
        "沪深300": (1 + bench["沪深300"].fillna(0)).cumprod(), "中证500": (1 + bench["中证500"].fillna(0)).cumprod()}
yr = pd.DataFrame({k: v.pct_change(fill_method=None) for k, v in navs.items()})
yearly = yr.groupby(yr.index.year).apply(lambda x: (1 + x).prod() - 1)
yearly.to_csv(OUT / "final_yearly.csv", encoding="utf-8-sig")

# ---------------- 因子有效性（Rank IC + 五分组） ----------------
fac_panels = {"SIZE": SIZE, "BP": BP, "VOL": VOL, "DIST": DIST, "REV": REV}
ic_rows, grp_rows = [], []
for name, f in fac_panels.items():
    ics = []
    grp = {i: [] for i in range(5)}
    for i, dt in enumerate(dates[:-1]):
        y = returns.iloc[i + 1]
        sub = pd.concat([f.loc[dt].rename("f"), y.rename("r")], axis=1).dropna()
        if len(sub) < 50: continue
        ics.append(sub["f"].corr(sub["r"], method="spearman"))
        q = pd.qcut(sub["f"], 5, labels=False, duplicates="drop")
        for g in range(5):
            v = sub.loc[q == g, "r"].mean()
            if pd.notna(v): grp[g].append(v)
    s = pd.Series(ics).dropna()
    ic_rows.append({"因子": name, "平均IC": s.mean(), "IC标准差": s.std(ddof=1),
                    "ICIR": s.mean() / s.std(ddof=1), "胜率": (s > 0).mean(), "月数": len(s),
                    "G1月均": np.mean(grp[0]), "G2月均": np.mean(grp[1]), "G3月均": np.mean(grp[2]),
                    "G4月均": np.mean(grp[3]), "G5月均": np.mean(grp[4]),
                    "多空月均": np.mean(grp[4]) - np.mean(grp[0])})
ic_tab = pd.DataFrame(ic_rows).set_index("因子")
ic_tab.to_csv(OUT / "final_factor_ic.csv", encoding="utf-8-sig")

# ---------------- 收益归因（满仓研究模型） ----------------
# 每月横截面回归：r_{i,t+1} = a_t + Σ z_{i,k,t} f_{k,t} + u
z = {}
for name, f in fac_panels.items():
    z[name] = f.sub(f.mean(axis=1), axis=0).div(f.std(axis=1).replace(0, np.nan), axis=0)
attr_rows, port_rows = [], []
for i, dt in enumerate(dates[:-1]):
    y = returns.iloc[i + 1]
    X = pd.DataFrame({k: z[k].loc[dt] for k in z}).dropna()
    y = y.reindex(X.index).dropna(); X = X.reindex(y.index)
    if len(y) < 50: continue
    Xm = np.column_stack([np.ones(len(X)), X.values])
    beta, *_ = np.linalg.lstsq(Xm, y.values, rcond=None)
    a, fk = beta[0], beta[1:]
    resid = y.values - Xm @ beta
    attr_rows.append({"date": dt, "a": a, **{k: fk[j] for j, k in enumerate(z)}})
    # 组合暴露与贡献
    w = w_res.loc[dt]; w = w[w > 0]
    if len(w) == 0: continue
    expo = {k: float((w * z[k].loc[dt].reindex(w.index)).sum()) for k in z}
    contrib = {k: expo[k] * fk[j] for j, k in enumerate(z)}
    res_p = float((w * pd.Series(resid, index=y.index)).sum())
    ret_p = float((w * y).sum())
    port_rows.append({"date": dt, "截距": a, **{f"{k}贡献": contrib[k] for k in z},
                      "残差": res_p, "组合收益": ret_p})
attr_f = pd.DataFrame(attr_rows).set_index("date")
attrib = pd.DataFrame(port_rows).set_index("date")
attrib["校验差异"] = attrib[["截距", "SIZE贡献", "BP贡献", "VOL贡献", "DIST贡献", "REV贡献", "残差"]].sum(axis=1) - attrib["组合收益"]
attrib.to_csv(OUT / "final_attribution.csv", encoding="utf-8-sig")
attr_f.to_csv(OUT / "final_factor_returns.csv", encoding="utf-8-sig")
attr_mean = attrib[["截距", "SIZE贡献", "BP贡献", "VOL贡献", "DIST贡献", "REV贡献", "残差", "组合收益"]].mean()
attr_ann = (1 + attr_mean) ** 12 - 1

# ---------------- 风格暴露 ----------------
expo_rows = []
for dt in dates:
    w = w_final.loc[dt]; w = w[w > 0]
    if len(w) == 0: continue
    row = {"date": dt}
    for k in z:
        row[k] = float((w * z[k].loc[dt].reindex(w.index)).sum() / w.sum()) if w.sum() > 0 else np.nan
    expo_rows.append(row)
expo = pd.DataFrame(expo_rows).set_index("date")
expo.to_csv(OUT / "final_exposure.csv", encoding="utf-8-sig")

# ---------------- 回撤事件 ----------------
navf = nav_final
peak = navf.cummax(); ddser = navf / peak - 1
# 找出前5大回撤区间
dd_events = []
cur = None
for dt, v in ddser.items():
    if v < -0.01 and cur is None:
        cur = {"start_peak": navf.loc[:dt].idxmax(), "start": dt, "trough": dt, "dd": v}
    elif cur is not None:
        if v < cur["dd"]:
            cur["dd"] = v; cur["trough"] = dt
        if v >= -0.005:
            cur["end"] = dt; dd_events.append(cur); cur = None
if cur: cur["end"] = ddser.index[-1]; dd_events.append(cur)
dd_events = sorted(dd_events, key=lambda x: x["dd"])[:5]

# ---------------- 行业暴露 ----------------
from utils.utils import _get_industries, _industry_on_date
industry = _get_industries("l1_code")
ind_rows = []
for dt in dates:
    w = w_final.loc[dt]; w = w[w > 0]
    if len(w) == 0: continue
    ind = _industry_on_date(industry, dt)["l1_code"].reindex(w.index).fillna("未知")
    ind_w = w.groupby(ind).sum()
    ind_rows.append(ind_w)
ind_exp = pd.DataFrame(ind_rows).fillna(0)
ind_avg = ind_exp.mean().sort_values(ascending=False)
ind_exp.to_csv(OUT / "final_industry_exposure.csv", encoding="utf-8-sig")

# ---------------- 容量估算 ----------------
adv20 = d["amount"].rolling(20).mean()   # 千元
cap_rows = []
for dt in dates:
    w = w_final.loc[dt]; w = w[w > 0]
    if len(w) == 0: continue
    adv = adv20.loc[dt, w.index] * 1000   # 元
    for part in [0.05, 0.10]:
        # 单只最多持有 part×ADV，权重 w_i => 总规模 = sum(part*ADV_i)（因为 w_i 归一）
        cap_rows.append({"date": dt, "participation": part,
                         "capacity_yi": (part * adv).sum() / 1e8})
cap_df = pd.DataFrame(cap_rows)
cap_summary = cap_df.groupby("participation")["capacity_yi"].agg(["mean", "median", "min", "max"])

# ---------------- 费率情景 ----------------
gross = nav_final.pct_change(fill_method=None).dropna()
n = len(gross)
fee_rates = {"管理费1.2%+托管0.2%": 0.014, "管理费0.8%+托管0.2%": 0.010, "管理费1.2%+托管0.2%+业绩提成20%(超额部分)": 0.014}
fee_rows = []
for name, fr in fee_rates.items():
    net = gross.copy()
    if "业绩提成" in name:
        ex = gross - bench["沪深300"].reindex(gross.index).fillna(0)
        net = gross.copy()
        # 简化：对超额为正的月份计提 20%
        net = net - np.where(ex > 0, 0.2 * ex, 0)
        net = net - fr / 12
    else:
        net = gross - fr / 12
    nav_net = (1 + net).cumprod()
    ann = nav_net.iloc[-1] ** (12 / n) - 1
    fee_rows.append({"费率情景": name, "费后年化": ann, "费后累计": nav_net.iloc[-1] - 1})
fees = pd.DataFrame(fee_rows).set_index("费率情景")
fees.to_csv(OUT / "final_fees.csv", encoding="utf-8-sig")

# ---------------- 最新持仓（雪球建仓） ----------------
last = dates[-1]
wl = w_final.loc[last]; wl = wl[wl > 0].sort_values(ascending=False)
holdings = pd.DataFrame({
    "code": wl.index, "weight": wl.values,
    "market_cap_yi": (mv.loc[last, wl.index] / 10000).values,
    "pb": d["pb"].loc[last, wl.index].values,
    "turnover_20d": d["turnover_rate"].rolling(20).mean().loc[last, wl.index].values,
}).sort_values("weight", ascending=False)
holdings.to_csv(OUT / "latest_holdings.csv", index=False, encoding="utf-8-sig")
snow = holdings.head(20).copy()
snow["weight"] = snow["weight"] / snow["weight"].sum()
snow.to_csv(OUT / "xueqiu_top20.csv", index=False, encoding="utf-8-sig")

# ---------------- 图表 ----------------
# 1 净值
fig, ax = plt.subplots(figsize=(11, 5.6))
colors = {"基准模型": "#7f8c8d", "研究模型(满仓)": "#2c7fb8", "研究模型(含仓位)": "#c0392b",
          "沪深300": "#95a5a6", "中证500": "#b8860b"}
for k, nav in navs.items():
    ax.plot(nav.index, nav.values, label=k, lw=1.6, color=colors[k])
ax.set(ylabel="净值（初始=1）", xlabel="")
ax.grid(alpha=.25); ax.legend(loc="upper left")
fig.tight_layout(); fig.savefig(FIG / "fig01_nav.png", dpi=170); plt.close(fig)

# 2 回撤
fig, ax = plt.subplots(figsize=(11, 3.6))
for k in ["基准模型", "研究模型(满仓)", "研究模型(含仓位)"]:
    nav = navs[k]; dd = nav / nav.cummax() - 1
    ax.plot(dd.index, dd.values * 100, label=k, lw=1.2, color=colors[k])
ax.set(ylabel="回撤（%）", xlabel=""); ax.grid(alpha=.25); ax.legend(loc="lower left")
fig.tight_layout(); fig.savefig(FIG / "fig02_drawdown.png", dpi=170); plt.close(fig)

# 3 分年度柱状
fig, ax = plt.subplots(figsize=(11, 4.6))
yearly[["基准模型", "研究模型(含仓位)", "沪深300", "中证500"]].mul(100).plot(
    kind="bar", ax=ax, color=["#7f8c8d", "#c0392b", "#95a5a6", "#b8860b"])
ax.set(ylabel="年度收益（%）", xlabel=""); ax.grid(axis="y", alpha=.25)
ax.legend(loc="upper left", fontsize=9)
fig.tight_layout(); fig.savefig(FIG / "fig03_yearly.png", dpi=170); plt.close(fig)

# 4 归因：平均贡献 vs 实际
fig, ax = plt.subplots(figsize=(8, 4.2))
comps = ["截距", "SIZE贡献", "BP贡献", "VOL贡献", "DIST贡献", "REV贡献", "残差"]
vals = (attr_mean[comps] * 100)
bars = ax.bar(comps, vals.values, color=["#c0392b"] + ["#2c7fb8"] * 5 + ["#7f8c8d"])
ax.axhline(0, color="gray", lw=.8); ax.set(ylabel="平均月收益贡献（百分点）")
ax.grid(axis="y", alpha=.25)
ax.set_xticklabels(comps, rotation=20, fontsize=9)
fig.tight_layout(); fig.savefig(FIG / "fig04_attribution.png", dpi=170); plt.close(fig)

# 5 因子收益累计
fig, ax = plt.subplots(figsize=(11, 4.4))
for k in ["SIZE", "BP", "VOL", "DIST", "REV"]:
    ax.plot(attr_f.index, attr_f[k].cumsum().values * 100, label=f"{k} 因子收益累计", lw=1.3)
ax.axhline(0, color="gray", lw=.8); ax.set(ylabel="累计因子收益（%）"); ax.grid(alpha=.25)
ax.legend(fontsize=9)
fig.tight_layout(); fig.savefig(FIG / "fig05_factor_returns.png", dpi=170); plt.close(fig)

# 6 风格暴露
fig, ax = plt.subplots(figsize=(11, 4.2))
for k in z:
    ax.plot(expo.index, expo[k].rolling(3).mean(), label=k, lw=1.2)
ax.set(ylabel="组合平均暴露（z 分数，3 月平滑）"); ax.grid(alpha=.25); ax.legend(ncol=5, fontsize=9)
fig.tight_layout(); fig.savefig(FIG / "fig06_exposure.png", dpi=170); plt.close(fig)

# 7 行业暴露
fig, ax = plt.subplots(figsize=(11, 4.4))
top_ind = ind_avg.head(12)
ax.bar(top_ind.index, top_ind.values * 100, color="#2c7fb8")
ax.set(ylabel="平均权重（%）"); ax.set_xticklabels(top_ind.index, rotation=35, ha="right", fontsize=9)
ax.grid(axis="y", alpha=.25)
fig.tight_layout(); fig.savefig(FIG / "fig07_industry.png", dpi=170); plt.close(fig)

# 8 仓位曲线
fig, ax = plt.subplots(figsize=(11, 3.2))
ax.plot(sig.index, sig.values * 100, color="#c0392b", lw=1.2)
ax.set(ylabel="股票仓位（%）", xlabel=""); ax.set_ylim(0, 105); ax.grid(alpha=.25)
fig.tight_layout(); fig.savefig(FIG / "fig08_position.png", dpi=170); plt.close(fig)

# 9 容量
fig, ax = plt.subplots(figsize=(9, 4.2))
for part, g in cap_df.groupby("participation"):
    ax.plot(g["date"], g["capacity_yi"], lw=1.3, label=f"单日参与率 {int(part*100)}%")
ax.set(ylabel="估算容量（亿元）", xlabel=""); ax.grid(alpha=.25); ax.legend()
fig.tight_layout(); fig.savefig(FIG / "fig09_capacity.png", dpi=170); plt.close(fig)

# ---------------- 汇总 ----------------
summary = {
    "样本": {"start": str(dates[0].date()), "end": str(dates[-1].date()), "months": len(dates) - 1,
             "pool_mean": float(pool.sum(axis=1).mean())},
    "指标": {k: {kk: (float(vv) if isinstance(vv, (int, float, np.floating)) else str(vv))
                 for kk, vv in row.items()} for k, row in metrics.to_dict(orient="index").items()},
    "归因平均月贡献(%)": {k: float(attr_mean[k] * 100) for k in attr_mean.index},
    "归因年化(%)": {k: float(attr_ann[k] * 100) for k in attr_ann.index},
    "平均仓位": float(avg_pos),
    "回撤事件": [{"峰值日": str(e["start_peak"].date()), "谷底日": str(e["trough"].date()),
                  "回撤%": float(e["dd"] * 100), "恢复日": str(e["end"].date())} for e in dd_events],
    "行业平均权重前10": {str(k): float(v * 100) for k, v in ind_avg.head(10).items()},
    "行业HHI": float((ind_exp ** 2).sum(axis=1).mean()),
    "最大行业权重%": float(ind_exp.max(axis=1).mean() * 100),
    "容量(亿元)": {f"参与率{int(p*100)}%": {k: float(v) for k, v in cap_summary.loc[p].items()}
                   for p in cap_summary.index},
    "费率": {k: {"费后年化%": float(v["费后年化"] * 100), "费后累计%": float(v["费后累计"] * 100)}
             for k, v in fees.iterrows()},
    "最新持仓月份": str(last.date()),
}
(OUT / "final_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

print("指标表:")
print(metrics.round(4).to_string())
print("\n分年度:")
print((yearly * 100).round(1).to_string())
print("\n因子 IC:")
print(ic_tab.round(4).to_string())
print("\n归因平均月贡献(%):")
print((attr_mean * 100).round(3).to_string())
print("\n归因年化(%):")
print((attr_ann * 100).round(2).to_string())
print("\n回撤事件:", dd_events)
print("\n行业 HHI:", summary["行业HHI"], "最大行业权重均值:", summary["最大行业权重%"])
print("\n容量:", summary["容量(亿元)"])
print("\n费率:", summary["费率"])
print("\n最新持仓月份:", last.date(), "持股数:", len(wl))
print("完成，输出目录:", OUT, "图片:", FIG)
