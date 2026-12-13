# -*- coding: utf-8 -*-
"""干燥终点参数敏感性龙卷风图。

只读取 final/sensitivity_analysis.json（各扰动工况严格终点相对基线的 Δt），
不调用求解器。风格与 paper/redraw_publication.py 保持一致：
衬线字体、四边全框内向刻度、点线网格、蓝/橙双横条。
输出：paper/figures/fig_sensitivity.pdf / .png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'paper' / 'figures'

plt.rcParams['font.family'] = ['Times New Roman', 'STZhongsong', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['mathtext.fontset'] = 'stix'

COL = {
    'blue': '#2C7FB8', 'orange': '#E8862D', 'ink': '#1C1C1C', 'grid': '#DEDED8',
}

data = json.loads((ROOT / 'final' / 'sensitivity_analysis.json').read_text(encoding='utf-8'))
cases = {c['label']: c for c in data['cases']}

# (行标签, case 前缀)；扰动幅度从各 case 字段读取
PARAMS = [
    ('续接风温', 'envT'),
    ('传质系数 hm', 'HM'),
    ('环境水分浓度', 'envC'),
    ('换热系数 h', 'H'),
]


def baseline_key(prefix):
    for k in cases:
        if k.startswith(prefix + '_'):
            c = cases[k]
            if c.get('H_scale', 1.0) == 1.0 and c.get('HM_scale', 1.0) == 1.0 \
               and c.get('env_T_end_scale', 1.0) == 1.0 and c.get('env_C_end_scale', 1.0) == 1.0:
                return k
    raise KeyError(prefix)


def perturb_key(prefix, low=True):
    """负向扰动取最小缩放比工况，正向取最大。"""
    scales = []
    for k, c in cases.items():
        if k.startswith(prefix + '_'):
            s = c.get(prefix + '_scale')
            if s is None:
                # envT/envC/HM/H 字段名与前缀对应
                s = c.get({'envT': 'env_T_end_scale', 'envC': 'env_C_end_scale',
                           'HM': 'HM_scale', 'H': 'H_scale'}[prefix])
            scales.append((s, k))
    scales.sort()
    return scales[0][1] if low else scales[-1][1]


rows = []
for label, prefix in PARAMS:
    bk = baseline_key(prefix)
    lk = perturb_key(prefix, low=True)
    hk = perturb_key(prefix, low=False)
    row = {'label': label}
    for q in ('Q23', 'Q4'):
        base = cases[bk][q]['strict_end_time_h']
        row[q] = (cases[lk][q]['strict_end_time_h'] - base,
                  cases[hk][q]['strict_end_time_h'] - base)
    rows.append(row)

# 按 Q23 摆幅降序（龙卷风顺序）
rows.sort(key=lambda r: max(abs(r['Q23'][0]), abs(r['Q23'][1])), reverse=True)

fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.95), sharey=True)
panels = [('Q23', '(a) Q23 固定半径'), ('Q4', '(b) Q4 移动边界')]

for ax, (q, title) in zip(axes, panels):
    ax.set_title(title, loc='left', pad=6, fontsize=9, fontweight='bold', color=COL['ink'])
    for i, row in enumerate(rows):
        dlow, dhigh = row[q]
        ax.barh(i - 0.19, dlow, height=0.32, color=COL['blue'],
                edgecolor=COL['ink'], linewidth=.4, zorder=3,
                label='负向扰动（−20%/−5%）' if i == 0 and q == 'Q23' else None)
        ax.barh(i + 0.19, dhigh, height=0.32, color=COL['orange'],
                edgecolor=COL['ink'], linewidth=.4, zorder=3,
                label='正向扰动（+20%/+5%）' if i == 0 and q == 'Q23' else None)
        for v, y in ((dlow, i - 0.19), (dhigh, i + 0.19)):
            ax.text(v + (0.08 if v >= 0 else -0.08), y, f'{v:+.2f}',
                    va='center', ha='left' if v >= 0 else 'right',
                    fontsize=7, color=COL['ink'])
    ax.axvline(0, color=COL['ink'], linewidth=.8, zorder=2)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r['label'] for r in rows], fontsize=8.5)
    ax.set_xlim(-5.8, 5.8)
    ax.set_xticks(range(-5, 6, 1))
    ax.set_ylim(-0.55, len(rows) - 0.45)
    ax.invert_yaxis()
    ax.tick_params(which='major', direction='in', pad=3, labelsize=8,
                   length=3.2, width=.8, top=True, right=True, colors=COL['ink'])
    ax.minorticks_on()
    ax.tick_params(which='minor', direction='in', length=1.6, width=.5, top=True, right=True)
    for s in ax.spines.values():
        s.set_visible(True); s.set_color(COL['ink']); s.set_linewidth(.8)
    ax.grid(axis='x', color=COL['grid'], linewidth=.55, linestyle=(0, (1, 2)))
    ax.set_axisbelow(True)
    ax.set_xlabel('$\\Delta t$ / h', fontsize=8.5)

handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc='upper center', ncol=2, fontsize=8,
           frameon=True, framealpha=1, fancybox=False, edgecolor=COL['grid'],
           borderpad=.4, labelspacing=.3, columnspacing=1.6,
           handlelength=1.4, handletextpad=.4, bbox_to_anchor=(0.5, 0.02))
fig.tight_layout(w_pad=1.6, rect=(0, 0.08, 1, 1))
fig.savefig(OUT / 'fig_sensitivity.pdf', bbox_inches='tight')
fig.savefig(OUT / 'fig_sensitivity.png', dpi=300, bbox_inches='tight')
print('saved:', OUT / 'fig_sensitivity.pdf')
for r in rows:
    print(r['label'], {q: tuple(round(v, 3) for v in r[q]) for q in ('Q23', 'Q4')})
