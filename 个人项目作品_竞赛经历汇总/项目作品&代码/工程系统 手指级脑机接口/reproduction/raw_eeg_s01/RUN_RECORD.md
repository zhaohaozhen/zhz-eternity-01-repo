# S01 原始 EEG 小规模重跑交付

## 本次重跑范围

在实验室服务器 `/home/zhaohaozhen/BCI_EEG_Project` 使用论文配套官方 Finger-BCI-Decoding 代码及原始 EEG：S01、运动想象（MI）、2 类 EEGNet；R01 训练/验证，独立 R02 留出测试。服务器两张 RTX 4090 当时都约 99% 利用率，本次使用 TensorFlow CPU 版、最多 4 个线程；公开全量数据约 503 GB，而当时可用空间约 138 GB，因此只运行单被试的小型复现。

## 本次重跑结果

- R01：20 个原始试次中筛选出 10 个二分类试次（每类 5）。
- 训练：早停于第 81/300 轮；最佳验证窗口准确率 24.24%（第 50 轮）。
- R02：10 个独立留出试次、330 个窗口；窗口准确率 60.30%（199/330）。
- 试次级均值概率聚合：70%（7/10）；类 1 准确率 80%（4/5），类 2 准确率 60%（3/5）。
- 混淆矩阵（行是真实类，列是预测类）：类1→(类1:4, 类2:1)，类2→(类1:2, 类2:3)。

## 与前一次运行的差异

本次重跑与前一次输出不一致：前次 R02 窗口准确率为 58.18%、试次级为 80%，最佳验证准确率为 68.18%；本次分别为 60.30%、70%，最佳验证准确率为 24.24%。脚本虽设置了随机种子，但当前流程尚未确认能够逐次得到相同结果。请把这些结果作为两次单被试小样本运行记录，不要只挑较高的一次作为稳定性能；若写入报告，应说明这一差异并增加多随机种子/更多被试实验。

同一试次生成的窗口相互相关，10 个试次才是测试层级的有效样本量，因此 330 个窗口不能视作 330 个独立样本。训练准确率趋近 100% 而验证表现较弱，说明当前样本量下过拟合明显。这是流程验证，不是全论文复现或论文水平复现结论。

## 文件说明

- `results/heldout_r02/metrics.json`：本次重跑的测试指标。
- `results/models/S01_Sess01_MI_2class_Orig.h5`：本次重跑训练模型。
- `results/heldout_r02/trial_predictions.csv`、`window_predictions.csv`：试次级与窗口级预测。
- `logs/s01_r01_train.log`、`logs/s01_r02_eval.log`：训练及评估日志。
- `code/run_s01_r01.py`：官方训练脚本的运行入口，路径独立并固定随机种子。
- `code/evaluate_r02.py`：官方预处理下的独立留出评估脚本。
- `code/Functions.py`、`code/EEGModels_tf.py`：官方算法实现源码副本。
- `requirements-lab.txt`：环境关键包版本。

## 服务器重跑命令

```bash
cd ~/BCI_EEG_Project/code
CUDA_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=2 \
  ../envs/bci_tf_cpu/bin/python -u run_s01_r01.py 1 1 2 MI Orig
CUDA_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=2 \
  ../envs/bci_tf_cpu/bin/python -u evaluate_r02.py
```
