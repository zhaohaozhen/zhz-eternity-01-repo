# 从解码精度到系统可用性：手指级非侵入式脑机接口的二次分析与工程权衡

**课程**：系统思维与工程创新　**指导教师**：张会雄

**第 2 组**：赵好真　王秋果　李垣泽　王怡忱

本目录是小组作业的完整提交包：课程概念思维导图、论文（PDF + LaTeX 源码 + Word 可编辑稿）、
二次分析的全部代码、数据、中间结果与图件。所有数字均可由 `data/source_data.xlsx`
从零复现。

**课程理论来源**：万维钢《佛畏系统：用系统思维全面提升你的决策力》（新星出版社，2022）；
Stanley & Lehman, *Why Greatness Cannot Be Planned*（Springer, 2015）；Carse,
*Finite and Infinite Games*（Free Press, 1986）；Page, *The Model Thinker*（Basic Books, 2018）；
以及课堂讲授的系统工程（霍尔三维结构、良结构/不良结构、生命周期）与 TRIZ 方法。

---

## 1. 目录结构

```
bci_systems/
├── README.md                    本文件（运行说明）
├── requirements.txt             Python 依赖
├── data/
│   ├── source_data.xlsx         Nature 论文随文 Source Data（MOESM9，34 张工作表）
│   ├── online.csv               在线实验逐受试者准确率（MI/ME × 2/3 分类 × 5 会话 × 基座/微调）
│   ├── runs.csv                 在线运行级记录
│   ├── sessions.csv             跨会话学习曲线（按受试者）
│   ├── smoothing.csv            指数平滑前后逐试次结果
│   ├── offline.csv              离线各手指组合解码准确率
│   ├── channels.csv             通道数（21/32/64/128）消融
│   ├── bands.csv                频带（宽带/Alpha/Beta/Theta/Delta）消融
│   ├── class_metrics.csv        逐类别精确率/召回率（补充分析用）
│   └── trial_labels.csv         逐试次标签—预测序列（ITR 假设检验用）
├── code/
│   ├── prepare_data.py          ① 从 xlsx 抽取整洁 CSV
│   ├── analysis.py              ② 主分析：ITR、配对检验、自助法、FDR
│   ├── limitations_analysis.py  ③ 类别级指标与共同受试者复核
│   ├── robustness.py            ④ 稳健性：个体最优、尾部损失、重测信度、临界值
│   ├── figures.py               ⑤ 生成正文图 1–8
│   ├── figures_limitations.py   ⑥ 生成图 9–10
│   └── make_docx.py             ⑦ 由 report.tex 生成 Word 版
├── results/                     中间结果表 + summary.json + robustness.json
├── figures/                     fig1–fig11 的 PDF 与 PNG（300 dpi）
├── report/
│   ├── report.tex               论文 LaTeX 源码（ctexart，双栏，xelatex 编译）
│   ├── report.pdf               论文正式排版 PDF（12 页，提交用）
│   ├── report.docx              Word 可编辑稿（18 页）
│   └── report_word.pdf          Word 稿导出的 PDF
└── mindmap/
    ├── make_mindmap.py          思维导图生成脚本
    ├── mindmap.pdf / .png       课程概念思维导图（矢量 / 300 dpi）
    └── mindmap.svg              可编辑矢量版
```

## 2. 环境

- Python ≥ 3.10，依赖见 `requirements.txt`：`numpy pandas scipy openpyxl matplotlib python-docx`
- LaTeX：TeX Live（`xelatex` + `ctex` + `booktabs` + `tabularx` + `capt-of`），中文字体 Noto Serif/Sans CJK SC、Tinos
- Word 导出 PDF：LibreOffice（`soffice --headless --convert-to pdf`）

```bash
pip install -r requirements.txt
```

## 3. 复现步骤

在 `bci_systems/` 根目录依次执行（约 2 分钟）：

```bash
# ① 抽取数据：xlsx -> data/*.csv
python code/prepare_data.py

# ② 主分析：-> results/table_*.csv, results/summary.json
python code/analysis.py

# ③ 补充分析：类别级指标、共同受试者复核 -> 图 9–10
python code/limitations_analysis.py
python code/figures_limitations.py

# ④ 稳健性分析：个体最优、尾部损失、重测信度、筛选临界值 -> 图 11
python code/robustness.py

# ⑤ 生成正文图：-> figures/fig1..fig8 (.pdf/.png)
python code/figures.py

# ⑥ 编译论文
cd report && xelatex report.tex && xelatex report.tex && cd ..

# ⑦ 生成 Word 版及对应 PDF
cd report && python ../code/make_docx.py
soffice --headless --convert-to pdf --outdir . report.docx
cd ..

# ⑧ 概念思维导图：-> mindmap/mindmap.{pdf,png,svg}
cd mindmap && python make_mindmap.py && cd ..
```

> 第 ⑦ 步 LibreOffice 默认输出 `report.pdf`，会与 LaTeX 版同名；建议先备份 LaTeX 版，
> 或直接使用本包中已生成的 `report/report_word.pdf`。

## 4. 数据来源

- Ding K., et al. *EEG-based brain-computer interface enables real-time robotic hand
  control at individual finger level.* **Nature Communications** 16:5401 (2025).
  DOI: [10.1038/s41467-025-61064-x](https://doi.org/10.1038/s41467-025-61064-x)
- 随文 Source Data（`data/source_data.xlsx`）：出版社发布的逐受试者汇总值，
  34 张工作表分别对应各图面板，面板在工作表中并排排列，`prepare_data.py`
  按列区间显式切分。
- 原始试次级数据：Kilthub，DOI [10.1184/R1/29104040](https://doi.org/10.1184/R1/29104040)；
  代码仓库 <https://github.com/bfinl/Finger-BCI-Decoding>。

> 主体分析基于已发表汇总数据，范围为 21 名完成全部会话的受试者（MI/ME）与离线消融子集。另附 S01 原始 EEG 的 R01 训练/R02 留出评估小规模流程验证，结果单独报告，不与主体数据合并，也不作为群体泛化证据。复现代码、日志、模型和预测文件位于 `reproduction/raw_eeg_s01/`；原始 MATLAB EEG 文件未打包，下载来源与运行方法见该目录说明。论文第 6 节将相应限制写入“局限—影响—应对—残余风险”矩阵。

## 5. 分析口径（与论文对齐的关键约定）

| 项目 | 约定 |
|---|---|
| 在线试次时长 | T = 3 s（论文 3 s 试次，反馈 1–3 s） |
| ITR | Wolpaw 公式，K 分类、准确率 P（百分数先除以 100） |
| 机会水平 | 100/K %，图中以虚线标出 |
| 配对比较 | Wilcoxon 符号秩检验 + 10 000 次自助法 95% CI（`SEED=17`） |
| 多重比较 | Benjamini–Hochberg FDR（通道、频带两组各 12 次比较） |
| 重测信度 | 会话 1 与会话 2 的 Pearson/Spearman 相关与平均绝对变化 |
| 稳健性 | 个体最优组合、尾部损失（>5 pp）、筛选临界值、ITR 的 T 敏感性 |

## 6. 中间结果索引

| 文件 | 内容 | 正文位置 |
|---|---|---|
| `table_accuracy.csv` | 各任务/类别数/会话/模型的均值、SD、分位数、低分人数 | 2.1 节 |
| `table_itr.csv` | 组水平 ITR 及自助法 CI | 2.2 节、图 3 |
| `table_subject_itr.csv` | 逐受试者 2/3 分类 ITR 与更优类别 | 图 3 |
| `table_offline_pairs.csv` | 各手指组合离线准确率与 ITR、组内最优标记 | 表 2、图 4 |
| `table_finetune.csv` | 逐会话微调的配对增益、CI、p、改善/恶化人数 | 图 2、图 7 |
| `table_gain_vs_baseline.csv` | 增益—基线相关与斜率（回归到均值检验） | 3.2 节 |
| `table_channels*.csv` / `table_bands*.csv` | 通道与频带消融均值、相对参照的配对差、FDR q | 图 5 |
| `table_smoothing.csv` | 平滑对准确率、标签切换、全指全中比例的影响 | 图 6 |
| `table_sessions.csv` / `table_session_trend.csv` | 5 会话学习曲线与线性趋势、首末会话差 | 图 7 |
| `table_screening.csv` | 响应者筛选情景：全队列均值与 ITR | 图 8、4.7 节 |
| `class_metrics.csv` | 逐类别精确率/召回率、宏 F1、最差召回 | 表 3、图 9 |
| `table_robustness.csv` | 个体最优、尾部损失、重测信度、临界值、T 敏感性 | 4.9 节、图 11 |
| `summary.json` / `robustness.json` | 关键量的机器可读汇总 | — |

## 7. 思维导图

`mindmap/make_mindmap.py` 用 matplotlib 绘制：中心为“手指级非侵入式脑机接口系统”，
六个分支（边界与要素、结构与信息流、反馈与延迟、目标与评价、杠杆点与创新、生命周期）
各挂 5–6 个概念节点，红色虚线为 ③→① 的共适应反馈回路。
输出 `mindmap.pdf`（矢量，可放大打印）、`mindmap.png`（300 dpi）、`mindmap.svg`（可编辑）。

## 8. 可复现性说明

- 所有随机过程（自助法）固定 `SEED = 17`，重复运行结果逐位一致。
- `prepare_data.py` 运行时会打印与论文头条数字的逐项核对：
  MI 二分类 80.57%、三分类 60.62%；ME 二分类 81.10%、三分类 60.12%
  （会话 2，微调模型，n=21）。
- 图表中的中文依赖系统字体 `Noto Sans CJK SC`；缺失时 matplotlib 会回退并出现方框，
  安装 `fonts-noto-cjk` 即可。
- 论文中的 A/A⁻/B/C 证据等级、局限矩阵与外推边界均对应 `results/table_robustness.csv`
  与正文 4.9、6.1–6.3 节的具体数字。

---

*ClawsGO Science Agent 生成，2026-12*
