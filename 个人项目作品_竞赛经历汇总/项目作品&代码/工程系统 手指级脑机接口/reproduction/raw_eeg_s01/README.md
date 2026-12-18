# S01 原始 EEG 小规模重跑交付

## 实验范围

使用论文配套 Finger-BCI-Decoding 官方实现，对 S01 运动想象（MI）二分类进行流程验证：R01 训练/验证，R02 独立留出测试，EEGNet 模型。R01 原始 20 个试次筛选为两类共 10 个（每类 5 个）；R02 留出 10 个试次。训练输入为 1 s 窗口、128 点步进。

服务器运行时两张 RTX 4090 均接近满载，因此使用 TensorFlow CPU 版并限制线程数为 4。完整原始数据约 503 GB，服务器可用空间约 138 GB，故仅取 S01 小规模验证。原始 MATLAB 文件未随作业压缩包分发；需从论文数据仓库 DOI 10.1184/R1/29104040 获取，并按官方目录组织为 `data/raw/S01/` 与 `data/heldout/S01/`。文件名需匹配 `*Imagery*`，且 R02 留出文件目录须由官方数据集整理为供评估的独立目录。

## 结果与解读

本次 R02 窗口准确率 60.30%（199/330），按窗口概率均值聚合的试次级准确率 70%（7/10）；类 1 为 4/5，类 2 为 3/5。模型在第 81/300 轮早停，最佳验证窗口准确率 24.24%（第 50 轮）；训练准确率趋近 100%，显示过拟合迹象。此前一次运行记录为窗口准确率 58.18%、试次级准确率 80%、最佳验证准确率 68.18%。两次运行差异显著，不能只报告较高一次。

330 个重叠窗口来自 10 个试次，不是 330 个独立样本；有效测试单位主要是 10 个试次。单被试结果仅证明代码链路可执行，不可解释为模型群体泛化表现，也不是论文完整独立复现。应增加受试者与随机种子、按受试者划分数据，并报告试次/受试者层面的不确定性。

## 交付文件

- `code/`：官方算法文件及本次运行入口、独立 R02 评估脚本。
- `logs/`：本次训练、评估日志。
- `results/heldout_r02/`：指标 JSON、逐试次与逐窗口预测。
- `results/models/`：本次训练模型权重。
- `RUN_RECORD.md`：实验记录原文。

## 复跑步骤

安装对应环境（版本见 `requirements-lab.txt`），准备完整数据并设置数据路径。项目根目录指本目录 `reproduction/raw_eeg_s01/`。

```bash
cd reproduction/raw_eeg_s01
export BCI_PROJECT_ROOT="$PWD"
export BCI_DATA="$PWD/data/raw"
export BCI_MODELS="$PWD/results/models"
export CUDA_VISIBLE_DEVICES=-1
export OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=2
python code/run_s01_r01.py 1 1 2 MI Orig
BCI_DATA="$PWD/data/heldout" python code/evaluate_r02.py
```

Windows PowerShell 下先设置 `$env:BCI_PROJECT_ROOT=(Get-Location).Path`、`$env:BCI_DATA`、`$env:BCI_MODELS` 后执行相同 Python 参数。`run_s01_r01.py` 的默认数据/模型路径仍兼容实验室服务器；显式设置环境变量即可在其他机器运行。原始 EEG 文件未打包，因此直接复跑前必须先下载数据并检查目录结构。

## 来源与许可

模型实现来自论文作者公开仓库 Finger-BCI-Decoding，保留其 LICENSE 文件。公开数据 DOI：10.1184/R1/29104040。随作业提供的是该官方算法实现的必要文件副本、本次运行脚本与结果，不包含完整数据集。
