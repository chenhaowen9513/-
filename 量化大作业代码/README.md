# 小盘防御多因子策略（SDMF）· 期末项目代码

> 量化交易技术理论与实践 · 期末考核
> 角色定位：公募基金 · 混合型（灵活配置）· 主动量化
> 回测区间：2016-01 ~ 2025-12（月频）

## 1. 策略概述

- **alpha 来源**：小市值（SIZE，权重 40%）
- **风险平衡因子**：低估值 BP 25%、低波动 VOL 25%、趋势确认 DIST 5%、短期反转 REV 5%
- **选股**：五因子打分取前 100 只，等权
- **仓位规则**：组合过去 6 个月收益为负 → 下月仓位降至 60%，否则满仓
- **回测结果**（2016–2025，单边成本 0.15%）：年化 16.37%、夏普 0.913、最大回撤 −28.7%、
  相对沪深 300 年化超额 11.94%、信息比率 0.657

## 2. 目录结构

```
├── README.md
├── requirements.txt
├── data/                        # 数据放置目录（不包含原始数据，见 data/数据说明.md）
├── data_io/                     # 课程提供的数据读取框架
├── utils/                       # 课程提供的因子检验/选股/净值工具
└── final_project/
    ├── factor_test_100.py       # 因子构建与月频 IC/五分组检验
    ├── analysis_final.py        # 【主程序】回测、归因、风险、容量、图表
    ├── factor_corr.py           # 因子相关矩阵
    ├── sensitivity.py           # 参数敏感性（N/趋势窗口/仓位）
    ├── stress_fixed.py          # 压力测试（极端行情分段）
    ├── capacity_course.py       # 容量估算（课件8 参与率公式）
    ├── build_report.py          # 生成书面技术报告（docx）
    ├── build_ppt.py             # 生成产品策略介绍（pptx）
    ├── score_grid.py            # 稳健性检验：打分权重网格
    ├── factor_improve_final.py  # 稳健性检验：因子改良 × 平滑 × 趋势
    ├── drawdown_control_sweep.py# 稳健性检验：回撤控制方案
    ├── dd_below30.py            # 稳健性检验：MDD < 30% 的仓位方案
    ├── turnover_control5.py     # 稳健性检验：换手控制
    ├── dynamic_weights.py       # 稳健性检验：IC/ICIR 动态权重
    ├── figures/                 # 报告图表（已生成）
    └── output/                  # 回测结果（运行后生成）
```

## 3. 运行环境

Python 3.12；依赖见 `requirements.txt`。

## 4. 数据

将课程数据集的下列文件放入 `data/` 目录（详见 `data/数据说明.md`）：

`close_sh.csv`、`adj_factor_sh.csv`、`pb_sh.csv`、`pe_ttm_sh.csv`、`total_mv_sh.csv`、
`vol_sh.csv`、`amount_sh.csv`、`is_st_sh.csv`、`turnover_rate_sh.csv`、
`benchmark_hs300.csv`、`benchmark_zz500.csv`、`stk_company_info.csv`、`sse_stock_basic.csv`。

## 5. 复现步骤

```bash
python final_project/factor_test_100.py    # 因子检验
python final_project/analysis_final.py     # 主回测 + 归因 + 风险 + 容量 + 图表
python final_project/factor_corr.py        # 因子相关矩阵
python final_project/sensitivity.py        # 参数敏感性
python final_project/stress_fixed.py       # 压力测试
python final_project/capacity_course.py    # 容量估算（课件8公式）
python final_project/build_report.py       # 生成技术报告
python final_project/build_ppt.py          # 生成路演 PPT
```

## 6. 说明与局限

- 股票池仅含沪市（课程数据限制），深市缺失；
- 无财务数据、无股指期货/融券数据，故无质量因子、无市场中性对冲；
- 因子权重、趋势窗口（6 个月）、仓位阈值（60%）为人工设定，未做严格样本外寻优；
- 月频回测会低估月内真实回撤；
- 报告中对以上局限均有讨论。

## 7. 参考

- Fama & French (1993), *Common risk factors in the returns on stocks and bonds*, JFE.
- Kakushadze (2016), *101 Formulaic Alphas*, Wilmott Magazine.
- 课程讲义：《量化交易技术理论与实践》Lecture 01–09、11。
- 课程代码框架：`data_io`、`utils`（FactorTest / stockselection / data_standardize / industry_neutral）。
