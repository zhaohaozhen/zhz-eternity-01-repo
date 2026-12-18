# -*- coding: utf-8 -*-
"""Concept mind map for the course project (two-column tree layout).

Run: python make_mindmap.py
Output: mindmap.pdf / mindmap.png / mindmap.svg in this directory.
"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Ellipse, PathPatch
from matplotlib.path import Path as MPath

HERE = Path(__file__).resolve().parent

plt.rcParams.update({
    "font.family": "Noto Sans CJK SC",
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
})

BRANCHES = [
    # (title, color, side, y, leaves)
    ("① 边界与要素", "#2b6cb0", "R", 3.45, [
        "佩戴者 / 患者", "128 导采集硬件", "EEGNet 解码器",
        "决策与人机接口", "机械手执行器", "照护者与机构"]),
    ("② 结构与信息流", "#2c7a7b", "R", 0.0, [
        "六层前向链路", "时空特征提取", "置信度与门控",
        "执行与反馈", "模块间耦合"]),
    ("③ 反馈与延迟", "#b83232", "R", -3.45, [
        "共适应反馈", "校准调节回路", "脑电漂移",
        "会话间延迟", "学习平台期"]),
    ("④ 目标与评价", "#b7791f", "L", 3.45, [
        "准确率", "信息传输率 ITR", "机会水平校正",
        "覆盖率与可及性", "校准成本"]),
    ("⑤ 杠杆点与创新", "#6b46c1", "L", 0.0, [
        "任务粒度（2/3/4 指）", "手指组合选择", "通道与频带缩减",
        "微调与平滑", "分级共享控制", "TRIZ 矛盾消解"]),
    ("⑥ 生命周期", "#2f855a", "L", -3.45, [
        "需求定义", "架构设计", "集成实现",
        "测试验证", "运行维护", "退役更换"]),
]

BX = 3.25          # branch column x
PX = 6.45          # pill column x
DY = 0.58          # pill vertical pitch


def main():
    fig, ax = plt.subplots(figsize=(16, 11))
    ax.set_xlim(-10.6, 10.6)
    ax.set_ylim(-6.2, 6.2)
    ax.set_aspect("equal")
    ax.axis("off")

    # ------------------------------------------------ center node
    ax.add_patch(Ellipse((0, 0), 2.65, 1.65, facecolor="#1a202c",
                         edgecolor="#1a202c", zorder=6))
    ax.text(0, 0.30, "手指级非侵入式", ha="center", va="center",
            fontsize=14.5, color="white", fontweight="bold", zorder=7)
    ax.text(0, -0.14, "脑机接口系统", ha="center", va="center",
            fontsize=14.5, color="white", fontweight="bold", zorder=7)
    ax.text(0, -0.56, "Ding et al., 2025", ha="center", va="center",
            fontsize=8.5, color="#cbd5e0", style="italic", zorder=7)

    for title, color, side, by, leaves in BRANCHES:
        bx = BX if side == "R" else -BX
        s = 1 if side == "R" else -1

        # center -> branch (curved)
        ax.add_patch(FancyArrowPatch((0.92 * s, by * 0.30),
                                     (bx - 0.95 * s, by),
                                     arrowstyle="-|>", mutation_scale=15,
                                     color=color, lw=2.8, alpha=0.9,
                                     shrinkA=0, shrinkB=0, zorder=3,
                                     connectionstyle=f"arc3,rad={-0.10*s:.2f}"))

        # branch header pill
        ax.text(bx, by, title, ha="center", va="center", fontsize=11,
                color="white", fontweight="bold", zorder=6,
                bbox=dict(boxstyle="round,pad=0.42,rounding_size=0.12",
                          facecolor=color, edgecolor=color, linewidth=1.2))

        n = len(leaves)
        ys = [by - (i - (n - 1) / 2) * DY for i in range(n)]
        for y, leaf in zip(ys, leaves):
            ax.add_patch(FancyArrowPatch((bx + 0.95 * s, by + 0.10 * np.sign(y - by or 1)),
                                         (PX * s - 0.12 * s, y),
                                         arrowstyle="-", color=color, lw=1.0,
                                         alpha=0.55, shrinkA=0, shrinkB=0,
                                         connectionstyle=f"arc3,rad={-0.05*s:.2f}",
                                         zorder=2))
            ax.text(PX * s, y, leaf, ha="left" if side == "R" else "right",
                    va="center", fontsize=8.6, color="#1a202c", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.30,rounding_size=0.10",
                              facecolor="white", edgecolor=color,
                              linewidth=0.85, alpha=0.97))

    # ------------------------------------------------ co-adaptation loop (③ -> ①)
    verts = [(BX, -4.15), (BX, -5.45), (BX, -5.75), (BX + 0.45, -5.75),
             (9.45, -5.75), (9.95, -5.75), (9.95, -5.20),
             (9.95, 5.20), (9.95, 5.75), (9.45, 5.75),
             (BX + 0.45, 5.75), (BX, 5.75), (BX, 5.45), (BX, 4.15)]
    codes = [MPath.MOVETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO]
    loop = FancyArrowPatch(path=MPath(verts, codes), arrowstyle="-|>",
                           mutation_scale=16, color="#b83232", lw=1.5,
                           linestyle=(0, (5, 3)), alpha=0.9, zorder=4)
    ax.add_patch(loop)
    ax.text(10.42, 0.0, "共适应反馈回路：用户学习 ↔ 模型追踪脑电漂移",
            rotation=90, ha="center", va="center", fontsize=8.6,
            color="#b83232")

    # ------------------------------------------------ titles
    fig.text(0.5, 0.968, "系统思维与工程创新 · 概念思维导图",
             ha="center", va="top", fontsize=20, fontweight="bold", color="#1a202c")
    fig.text(0.5, 0.922, "从解码精度到系统可用性：手指级脑机接口的二次分析与工程权衡",
             ha="center", va="top", fontsize=11.5, color="#4a5568")
    fig.text(0.985, 0.972, "第 2 组", ha="right", va="top",
             fontsize=10.5, color="#4a5568")
    fig.text(0.5, 0.040,
             "注：实线为构成与前向关系；红色虚线为 ③→① 的共适应反馈；六种颜色对应六个分析维度。",
             ha="center", va="bottom", fontsize=8.4, color="#718096")
    fig.text(0.5, 0.012,
             "理论来源：万维钢《佛畏系统》· Stanley & Lehman《为什么伟大不能被计划》· "
             "Carse《有限与无限的游戏》· Page《模型思维》· 霍尔三维结构 · TRIZ",
             ha="center", va="bottom", fontsize=7.6, color="#a0aec0")

    fig.subplots_adjust(left=0.005, right=0.995, top=0.885, bottom=0.035)
    fig.savefig(HERE / "mindmap.pdf")
    fig.savefig(HERE / "mindmap.png", dpi=300)
    fig.savefig(HERE / "mindmap.svg")
    plt.close(fig)
    print("saved mindmap.pdf/.png/.svg")


if __name__ == "__main__":
    main()
