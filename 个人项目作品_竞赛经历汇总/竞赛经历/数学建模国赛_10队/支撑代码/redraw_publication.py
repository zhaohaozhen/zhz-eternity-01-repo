# -*- coding: utf-8 -*-
"""经典印刷期刊风格重绘论文五图。

只读取已核验的未舍入结果数组与题目附件，不调用求解器、不插补或平滑。
数据来源：
  - 附件1、附件2：support/reproduce/inputs
  - 图5 曲线：final/unrounded_statistics.json（Q3/Q4 series，材料坐标全节点统计）
  - 其余各图未舍入结果：support/runtime/**/outputs/result*_unrounded.npz
输出：paper/figures/fig1_inputs、fig2_profiles、fig_evolution、fig3_drying、fig4_shrinkage

风格约定：衬线字体（Times + 宋体系）、四边全框内向刻度、双向点线网格、
温度场用 magma 色图、水分场用 YlGnBu 色图、虚线叠加采用"深色衬底+白色芯"双层画法。
"""
import glob
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'paper' / 'figures'
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams['font.family'] = ['Times New Roman', 'STZhongsong', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['mathtext.fontset'] = 'stix'

COL = {
    'blue': '#2C7FB8', 'orange': '#E8862D', 'green': '#279E77',
    'red': '#D9432F', 'purple': '#7B5FC0', 'ink': '#1C1C1C', 'grid': '#DEDED8',
}
LW = 1.2

def new_axes(fig, pos, title):
    ax = fig.add_axes(pos)
    ax.set_title(title, loc='left', pad=7, fontsize=9, fontweight='bold', color=COL['ink'])
    ax.minorticks_on()
    ax.tick_params(which='major', direction='in', pad=3, labelsize=8, colors=COL['ink'],
                   length=3.2, width=.8, top=True, right=True)
    ax.tick_params(which='minor', direction='in', length=1.8, width=.5,
                   top=True, right=True)
    for s in ax.spines.values():
        s.set_visible(True); s.set_color(COL['ink']); s.set_linewidth(.8)
    ax.grid(color=COL['grid'], linewidth=.55, linestyle=(0, (1, 2)), alpha=.95)
    ax.set_axisbelow(True)
    ax.xaxis.label.set_size(8.5); ax.yaxis.label.set_size(8.5)
    return ax

def legend(ax, **kw):
    base = dict(frameon=True, fontsize=8, framealpha=1, fancybox=False,
                edgecolor=COL['grid'], borderpad=.35, labelspacing=.3,
                handlelength=1.7, handletextpad=.4, columnspacing=.9)
    base.update(kw)
    return ax.legend(**base)

def casing_axvline(ax, x, **kw):
    """虚线分隔线：深色衬底 + 白色芯，在明暗两段色图上都可读。"""
    ax.axvline(x, color=COL['ink'], lw=1.6, ls=(0, (3, 2)), alpha=.55, **kw)
    ax.axvline(x, color='white', lw=.7, ls=(0, (3, 2)), alpha=.95, **kw)

def casing_plot(ax, x, y, **kw):
    """移动边界线：深色衬底 + 白色芯。"""
    ax.plot(x, y, color=COL['ink'], lw=1.7, ls=(0, (3, 2)), alpha=.55, **kw)
    ax.plot(x, y, color='white', lw=.75, ls=(0, (3, 2)), alpha=.95, **kw)

def load_xlsx(path, cols):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb.active.iter_rows(values_only=True))
    wb.close()
    return np.asarray(rows[1:], dtype=float)[:, cols]

def load_npz(name):
    return np.load(glob.glob(str(ROOT / 'support' / 'runtime' / '**' / name), recursive=True)[0],
                   allow_pickle=False)

def save(fig, name):
    for ext, dpi in [('.pdf', 450), ('.png', 300)]:
        fig.savefig(OUT / (name + ext), dpi=dpi, facecolor='white', bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)
    print('saved', name)

def fig1():
    env = load_xlsx(ROOT / 'support/reproduce/inputs/附件1.xlsx', [0, 1, 2])
    rad = load_xlsx(ROOT / 'support/reproduce/inputs/附件2.xlsx', [0, 1])
    th, tr = env[:, 0] / 3600, rad[:, 0] / 3600
    fig = plt.figure(figsize=(160 / 25.4, 62 / 25.4))
    a = new_axes(fig, [.06, .16, .27, .72], 'a  温度')
    b = new_axes(fig, [.40, .16, .27, .72], 'b  环境水分浓度')
    c = new_axes(fig, [.735, .16, .25, .72], 'c  半径')
    a.plot(th, env[:, 1], color=COL['blue'], lw=1.25)
    b.plot(th, env[:, 2], color=COL['orange'], lw=1.25)
    c.plot(tr, rad[:, 1], color=COL['green'], lw=1.25)
    a.set(xlim=(0, 4), xticks=[0, 1, 2, 3, 4], ylim=(26, 53), yticks=[30, 40, 50],
          xlabel='时间 / h', ylabel='温度 / °C')
    b.set(xlim=(0, 4), xticks=[0, 1, 2, 3, 4], ylim=(.015, .054), yticks=[.02, .03, .04, .05],
          xlabel='时间 / h', ylabel='水分浓度 / (kg/kg)')
    c.set(xlim=(0, 72), xticks=[0, 24, 48, 72], ylim=(1.15, 2.05), yticks=[1.2, 1.6, 2.0],
          xlabel='时间 / h', ylabel='半径 / cm')
    return fig

def fig2():
    r1, r2 = load_npz('result1_unrounded.npz'), load_npz('result2_unrounded.npz')
    rr = np.linspace(0, 2, 21)
    q1 = [(100, '100 s', COL['blue']), (600, '600 s', COL['orange']), (1800, '1800 s', COL['green'])]
    q2 = [(1800, '0.5 h', COL['blue']), (5400, '1.5 h', COL['orange']), (10800, '3 h', COL['green'])]
    fig = plt.figure(figsize=(160 / 25.4, 62 / 25.4))
    a = new_axes(fig, [.07, .16, .375, .72], 'a  温度剖面')
    b = new_axes(fig, [.585, .16, .375, .72], 'b  含水率剖面')
    for ti, lb, co in q1:
        i = int(np.argmin(np.abs(r1['t'] - ti)))
        a.plot(rr, r1['T'][i], color=co, lw=LW, marker='o', ms=2.8, markevery=2,
               label=lb)
        b.plot(rr, r1['C'][i], color=co, lw=LW, marker='o', ms=2.8, markevery=2,
               label=lb)
    for ti, lb, co in q2:
        i = int(np.argmin(np.abs(r2['t'] - ti)))
        a.plot(rr, r2['T'][i], color=co, lw=LW, ls=(0, (4, 2)), marker='s', ms=2.4,
               markevery=2, markerfacecolor='white', markeredgewidth=.6, label=lb)
        b.plot(rr, r2['C'][i], color=co, lw=LW, ls=(0, (4, 2)), marker='s', ms=2.4,
               markevery=2, markerfacecolor='white', markeredgewidth=.6, label=lb)
    for ax in (a, b):
        ax.set(xlim=(0, 2), xticks=[0, .5, 1, 1.5, 2], xlabel='径向位置 / cm')
        legend(ax, ncol=2)
    a.set_ylabel('温度 / °C'); b.set_ylabel('含水率 / (kg/kg)')
    return fig

def fig3():
    stats = json.loads((ROOT / 'final' / 'unrounded_statistics.json').read_text(encoding='utf-8'))
    s3, s4 = stats['cases']['Q3']['series'], stats['cases']['Q4']['series']
    t3, mx3, wm3 = np.asarray(s3['t_s']) / 3600, np.asarray(s3['C_max']), np.asarray(s3['C_weighted_mean'])
    t4, mx4, wm4 = np.asarray(s4['t_s']) / 3600, np.asarray(s4['C_max']), np.asarray(s4['C_weighted_mean'])
    fig = plt.figure(figsize=(160 / 25.4, 78 / 25.4))
    c3, c4 = '#1F4E79', '#D9432F'
    a = new_axes(fig, [.07, .15, .355, .72], 'a  全域最大含水率')
    b = new_axes(fig, [.585, .15, .37, .72], 'b  加权平均含水率')
    a.fill_between(t3, mx3, .15, color=c3, alpha=.13, lw=0, edgecolor='none')
    a.fill_between(t4, mx4, np.interp(t4, t3, mx3), color=c4, alpha=.25, lw=0, edgecolor='none')
    b.fill_between(t3, wm3, .15, color=c3, alpha=.13, lw=0, edgecolor='none')
    b.fill_between(t4, wm4, np.interp(t4, t3, wm3), color=c4, alpha=.25, lw=0, edgecolor='none')
    a.plot(t3, mx3, color=c3, lw=1.25, label='Q3')
    a.plot(t4, mx4, color=c4, lw=1.25, label='Q4')
    b.plot(t3, wm3, color=c3, lw=1.25, label='Q3')
    b.plot(t4, wm4, color=c4, lw=1.25, label='Q4')
    for ax, y3, y4 in ((a, mx3[-1], mx4[-1]), (b, wm3[-1], wm4[-1])):
        ax.scatter([t3[-1], t4[-1]], [y3, y4], s=15, color=[c3, c4],
                   edgecolor='white', linewidths=.6, zorder=5)
        ax.axhline(.15, color=COL['ink'], lw=.8, ls=':')
        ax.text(1.2, .165, '阈值 0.15', fontsize=7.5, color=COL['ink'], ha='left', va='bottom')
        ax.set(xlim=(0, 60), xticks=[0, 20, 40, 60], xlabel='时间 / h')
        legend(ax, loc='upper right')
    a.text(58.8, .58, 'Q4 %.2f h' % t4[-1], fontsize=7.5, color=c4, ha='right', va='bottom')
    a.text(58.8, .40, 'Q3 %.2f h' % t3[-1], fontsize=7.5, color=c3, ha='right', va='bottom')
    a.set_ylim(.04, 2.62)
    a.set_ylabel('最大含水率 / (kg/kg)'); b.set_ylabel('加权平均含水率 / (kg/kg)')
    return fig

def fig4():
    r4 = load_npz('result4_unrounded.npz')
    t, rad = r4['t'] / 3600, r4['radius'] * 100
    rr = np.linspace(0, 2, 21)
    C = np.where(r4['C_valid'], r4['C'], np.nan)
    fig = plt.figure(figsize=(160 / 25.4, 132 / 25.4))
    a = new_axes(fig, [.08, .45, .90, .43], 'a  时空含水率')
    im = a.pcolormesh(t, rr, C.T, cmap='YlGnBu', shading='auto', rasterized=True,
                      norm=LogNorm(vmin=.15, vmax=2.6))
    casing_plot(a, t, rad)
    a.set(xlim=(0, 53), xticks=[0, 15, 30, 45], ylim=(0, 2.05), yticks=[0, .5, 1, 1.5, 2],
          xlabel='时间 / h', ylabel='径向位置 / cm')
    cb = fig.colorbar(im, ax=a, fraction=.025, pad=.01)
    cb.set_label('含水率 / (kg/kg)', fontsize=8)
    cb.set_ticks([.2, .3, .5, 1, 2]); cb.set_ticklabels(['0.2', '0.3', '0.5', '1', '2'])
    cb.ax.tick_params(labelsize=7.5)
    cb.outline.set_edgecolor(COL['ink']); cb.outline.set_linewidth(.6)
    b = new_axes(fig, [.08, .075, .34, .25], 'b  半径比')
    b.plot(t, rad / rad[0], color=COL['blue'], lw=1.35)
    b.set(xlim=(0, 53), xticks=[0, 20, 40], ylim=(.55, 1.02), yticks=[.6, .8, 1.0],
          xlabel='时间 / h', ylabel='$R(t)/R(0)$')
    c = new_axes(fig, [.56, .075, .42, .25], 'c  固定位置的材料坐标')
    for rf, co, ls in [(0.5, '#C2611A', (0, (4, 2))), (1.0, '#1E7A52', (0, (1, 1.4))),
                       (1.5, '#5B3E9E', (0, (2, 1, 2, 1)))]:
        xi = rf / rad; valid = xi <= 1.0
        c.plot(t[valid], xi[valid], color=co, lw=1.6, ls=ls)
        if valid[-1]:
            c.text(t[-1], xi[-1] + .035, '$r=%g$ cm' % rf, color=co, fontsize=8,
                   ha='right', va='bottom')
        else:
            c.text(t[valid][-1] + 1, 1.02, '$r=%g$ cm' % rf, color=co, fontsize=8,
                   ha='left', va='bottom')
    c.set(xlim=(0, 53), xticks=[0, 20, 40], ylim=(.15, 1.15), yticks=[.25, .5, .75, 1.0],
          xlabel='时间 / h', ylabel='$\\xi = r/R(t)$')
    return fig

def fig_evolution():
    r2 = load_npz('result2_unrounded.npz')
    t = r2['t'] / 3600.0
    rr = np.linspace(0, 2, r2['T'].shape[1])
    fig = plt.figure(figsize=(160 / 25.4, 60 / 25.4))
    a = new_axes(fig, [.065, .17, .315, .70], 'a  温度场')
    b = new_axes(fig, [.60, .17, .315, .70], 'b  含水率场')
    im_a = a.pcolormesh(t, rr, r2['T'].T, cmap='RdYlBu_r', shading='auto', rasterized=True,
                        vmin=26, vmax=54)
    im_b = b.pcolormesh(t, rr, r2['C'].T, cmap='GnBu', shading='auto', rasterized=True,
                        vmin=1.0, vmax=2.8)
    for ax, im, lab, tk in ((a, im_a, '温度 / °C', [30, 35, 40, 45, 50]),
                            (b, im_b, '含水率 / (kg/kg)', [1, 1.5, 2, 2.5])):
        for th in (.5, 1.5):
            casing_axvline(ax, th)
        cb = fig.colorbar(im, ax=ax, fraction=.05, pad=.02)
        cb.set_label(lab, fontsize=8); cb.set_ticks(tk); cb.ax.tick_params(labelsize=7.5)
        cb.outline.set_edgecolor(COL['ink']); cb.outline.set_linewidth(.6)
        ax.set(xlim=(0, 3), xticks=[0, 1, 2, 3], xlabel='时间 / h', ylabel='径向位置 / cm')
    return fig

if __name__ == '__main__':
    save(fig1(), 'fig1_inputs')
    save(fig2(), 'fig2_profiles')
    save(fig3(), 'fig3_drying')
    save(fig4(), 'fig4_shrinkage')
    save(fig_evolution(), 'fig_evolution')
    print('ALL DONE')
