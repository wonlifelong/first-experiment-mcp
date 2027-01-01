# 小麦品种产量与区组效应 · Clewer wheat

在项目根目录按主 README 安装 Python 和 R 依赖后运行以下命令。第一条生成本地分析报告和独立复核结果，第二条执行与 CI 相同的断言。

```sh
uv run --locked python examples/wheat/run_case.py
uv run --locked python -m pytest -v examples/wheat/test_wheat.py
```

每次分析在本目录下的 runs 中创建独立工作区。程序只添加由行列确定的 plot 编号，保留所有原始小区。终端输出报告路径，旁边的 checks.json 记录独立复核结果。可把工作区设为 EXPERIMENT_ROOT，用 wheat.csv 和 [design.json](design.json) 调用 MCP 工具。

## 试验问题

标准品种 V1 和三个新品种的平均产量是否有差异？按教材的随机完全区组设计，每个区组内四个等面积小区各分配一个品种。区组用于控制疑似肥力梯度。实验单位为小区，每个品种三个独立小区。原随机化日志未提供，随机分配和小区独立性依据公开设计说明作为分析假设。

|产量 t/ha|V1|V2|V3|V4|
|---|---:|---:|---:|---:|
|B1|7.4|9.8|7.3|9.5|
|B2|6.5|6.8|6.1|8.0|
|B3|5.6|6.2|6.4|7.4|
|均值|6.5|7.6|6.6|8.3|

## 回归基准

- 固定区组加性模型 yield ~ block + gen。区组、品种、误差平方和为 9.78、6.63、2.40。品种 F(3,6) = 5.525，偏 η² = 0.7342。假设误差独立、近似正态、等方差。每格只有一个小区，无法单独估计品种与区组交互作用。
- 包文档示例注释写作 p = 0.036692。按原始记录和 F 分布重算为 0.0367303284。CI 用原始平方和、自由度和分布复核，不按注释调整阈值。
- 输出 T1–T4 对应 V1–V4。逐一核对 R emmeans 估计和六个 Tukey 校正 p 值。V4 比 V1 高 1.80 t/ha，校正 p = 0.04864，同时 95% 置信区间约为 0.012 至 3.588 t/ha。仅三个区组，不能外推到其他地点或年份。
- 在区组内独立等概率随机分配且所有小区均无处理效应的假设下，穷举 24³ 种分配。以品种平方和排序，包含并列的尾部为 648 / 13,824，精确 p = 0.046875。这是总体检验。
- 若忽略区组，p 变为 0.29869。该对照只用于教学。应依据试验设计确定模型。

## Source and attribution

[CRAN agridat](https://cran.r-project.org/package=agridat) 1.27, data/clewer.wheat.txt. The [original table](clewer.wheat.txt) is vendored byte-for-byte for offline tests. Copyright (c) 2025 agridat authors, [MIT](LICENSE). Original reference: Clewer, A. G. and Scarisbrick, D. H. (2001), *Practical Statistics and Experimental Design for Plant and Crop Science*, Wiley, example 10.1, table 10.1, p. 135. This is a published teaching example. The underlying field records were not independently audited.

Source tarball SHA-256: 572e6dc3da36c08d70c10eed6e117b5b5fc42eaa2e3810e7bcdc591d3ebc6017. The fixture SHA-256 is pinned in run_case.py. No network fetch is required during the test.
