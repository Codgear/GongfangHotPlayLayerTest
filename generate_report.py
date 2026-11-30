# -*- coding: utf-8 -*-
import pandas as pd
import json
from scipy import stats

SRC = r'C:/Users/siliconli/Desktop/热玩推荐模块玩家分层策略AB实验数据.xlsx'
OUT = r'c:/Users/siliconli/CodeBuddy/20261127142154/热玩推荐模块AB实验结论报告.html'

SHEETS = [
    ('热玩推荐模块参与转化率', '参与uv', '转化率', 'pct'),
    ('热玩推荐模块参与时长', '平均参与时间', '时长', 'num'),
    ('热玩推荐模块参与次数', '平均参与次数', '次数', 'num'),
    ('工坊全局参与转化率', 'play_ratio', '转化率', 'pct'),
    ('工坊全局参与时长', 'expose_avg_min', '时长', 'num'),
    ('吃丹修仙全局参与率', 'play_rate', '转化率', 'pct'),
    ('吃丹修仙新进转化率', 'new_user_ratio', '转化率', 'pct'),
]

GROUPS = ['s1', 's2', 's4']
GROUP_LABEL = {'s1': 'S1 对照组', 's2': 'S2 活跃度分层', 's4': 'S4 吃丹修仙限制'}

data = {}
for name, val, kind, fmt in SHEETS:
    df = pd.read_excel(SRC, sheet_name=name)
    df.columns = ['date', 'group', 'value']
    df['date'] = df['date'].astype(str)
    piv = df.pivot(index='date', columns='group', values='value')
    dates = sorted(piv.index.tolist())
    series = {g: [round(float(piv.loc[d, g]), 6) for d in dates] for g in GROUPS}
    data[name] = {'dates': dates, 'series': series, 'kind': kind, 'fmt': fmt}

# 汇总统计与显著性检验（配对 t 检验，同日期配对）
summary = []
for name, val, kind, fmt in SHEETS:
    df = pd.read_excel(SRC, sheet_name=name)
    df.columns = ['date', 'group', 'value']
    piv = df.pivot(index='date', columns='group', values='value')
    means = {g: float(piv[g].mean()) for g in GROUPS}
    def rel(g):
        return (means[g] - means['s1']) / means['s1'] * 100
    rel_s2 = rel('s2')
    rel_s4 = rel('s4')
    # 配对 t 检验
    p_s2 = stats.ttest_rel(piv['s2'], piv['s1']).pvalue
    p_s4 = stats.ttest_rel(piv['s4'], piv['s1']).pvalue
    summary.append({
        'name': name, 'kind': kind, 'fmt': fmt,
        's1': means['s1'], 's2': means['s2'], 's4': means['s4'],
        'rel_s2': rel_s2, 'rel_s4': rel_s4,
        'p_s2': p_s2, 'p_s4': p_s4,
    })

def sig(p):
    if p < 0.001:
        return '***'
    if p < 0.01:
        return '**'
    if p < 0.05:
        return '*'
    return 'ns'

for s in summary:
    s['sig_s2'] = sig(s['p_s2'])
    s['sig_s4'] = sig(s['p_s4'])

# ===== 11/27 新榜单上线叠加影响（DID 差分）=====
# 新榜单：11/27 起榜单场景上线，不含吃丹修仙，且实验组用户与 S2 完全一致。
# 故 S2 后段 = S2 分层策略 + 新榜单 的叠加；用 S2 相对 S1 的前后差异（DID）评估新榜单增量。
SPLIT = 20261127
DID_ITEMS = [
    ('吃丹修仙全局参与率', '吃丹修仙全局参与率'),
    ('吃丹修仙新进转化率', '吃丹修仙新进转化率'),
    ('工坊全局参与转化率', '工坊全局参与转化率'),
    ('工坊全局参与时长', '工坊全局参与时长'),
    ('热玩推荐模块参与转化率', '热玩模块参与转化率（参考）'),
]
did_rows = []
did_meta = {'pre_days': 0, 'post_days': 0}
for name, label in DID_ITEMS:
    df = pd.read_excel(SRC, sheet_name=name)
    df.columns = ['date', 'group', 'value']
    pre = df[df['date'] < SPLIT]
    post = df[df['date'] >= SPLIT]
    did_meta['pre_days'] = int(pre['date'].nunique())
    did_meta['post_days'] = int(post['date'].nunique())
    def _m(sub, g):
        return float(sub[sub['group'] == g]['value'].mean())
    s1_pre, s2_pre = _m(pre, 's1'), _m(pre, 's2')
    s1_post, s2_post = _m(post, 's1'), _m(post, 's2')
    rel_pre = (s2_pre - s1_pre) / s1_pre * 100
    rel_post = (s2_post - s1_post) / s1_post * 100
    did = rel_post - rel_pre
    did_rows.append({'label': label, 'rel_pre': rel_pre, 'rel_post': rel_post,
                     'did': did, 's2_self': (s2_post - s2_pre) / s2_pre * 100,
                     's1_self': (s1_post - s1_pre) / s1_pre * 100})

payload = {'data': data, 'summary': summary, 'did': did_rows, 'did_meta': did_meta}

html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>热玩推荐模块玩家分层策略 AB 实验结论报告</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>
<style>
:root{
  --bg:#f4f6fb; --card:#ffffff; --ink:#1a2233; --muted:#6b7386;
  --line:#e7eaf2; --primary:#4f46e5; --primary-soft:#eef2ff;
  --s1:#64748b; --s2:#ef4444; --s4:#10b981;
  --good:#16a34a; --bad:#dc2626;
  --shadow:0 1px 3px rgba(16,24,40,.06),0 8px 24px rgba(16,24,40,.06);
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  background:var(--bg);color:var(--ink);line-height:1.6;-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;margin:0 auto;padding:32px 24px 80px}
/* header */
.hero{background:linear-gradient(135deg,#312e81 0%,#4f46e5 55%,#6d5df6 100%);color:#fff;
  border-radius:20px;padding:40px 44px;box-shadow:0 12px 32px rgba(79,70,229,.28);position:relative;overflow:hidden}
.hero::after{content:"";position:absolute;right:-80px;top:-80px;width:280px;height:280px;
  background:radial-gradient(circle,rgba(255,255,255,.18),transparent 70%);border-radius:50%}
.hero h1{font-size:26px;font-weight:700;letter-spacing:.3px;margin-bottom:8px}
.hero .sub{font-size:14px;opacity:.9;max-width:760px}
.hero .meta{display:flex;gap:12px;margin-top:20px;flex-wrap:wrap}
.chip{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.25);
  padding:6px 14px;border-radius:999px;font-size:12.5px;backdrop-filter:blur(4px)}
/* section */
section{margin-top:30px}
h2{font-size:19px;font-weight:700;margin-bottom:6px;display:flex;align-items:center;gap:10px}
h2 .bar{width:5px;height:20px;background:var(--primary);border-radius:3px}
.lead{font-size:13.5px;color:var(--muted);margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px;box-shadow:var(--shadow)}
/* group legend cards */
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.gcard{border-radius:16px;padding:20px;border:1px solid var(--line);background:#fff;box-shadow:var(--shadow);
  position:relative;overflow:hidden}
.gcard .tag{display:inline-block;font-size:12px;font-weight:700;padding:4px 10px;border-radius:6px;margin-bottom:12px}
.gcard.s1 .tag{background:#f1f5f9;color:#475569}
.gcard.s2 .tag{background:#fef2f2;color:#dc2626}
.gcard.s4 .tag{background:#ecfdf5;color:#059669}
.gcard h3{font-size:15px;font-weight:700;margin-bottom:8px}
.gcard p{font-size:13px;color:#475569;line-height:1.7}
/* conclusion banner */
.verdict{display:flex;gap:20px;margin-top:8px}
.vbox{flex:1;border-radius:16px;padding:24px;color:#fff;position:relative;overflow:hidden}
.vbox.s2{background:linear-gradient(135deg,#b91c1c,#ef4444)}
.vbox.s4{background:linear-gradient(135deg,#047857,#10b981)}
.vbox .vtag{font-size:12px;font-weight:700;opacity:.9;letter-spacing:1px}
.vbox .vtitle{font-size:20px;font-weight:800;margin:8px 0 6px}
.vbox .vdesc{font-size:13px;opacity:.95;line-height:1.7}
/* KPI cards */
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:var(--shadow)}
.kpi .kname{font-size:12.5px;color:var(--muted);margin-bottom:8px}
.kpi .kval{font-size:22px;font-weight:800;letter-spacing:-.5px}
.kpi .kval.small{font-size:18px}
.kpi .delta{font-size:12.5px;margin-top:6px;font-weight:600}
.down{color:var(--bad)} .up{color:var(--good)} .flat{color:#94a3b8}
/* table */
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{padding:12px 14px;text-align:right;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
thead th{background:#f8fafc;color:#475569;font-weight:600;font-size:12.5px;white-space:nowrap}
tbody tr:hover{background:#fafbff}
.mono{font-variant-numeric:tabular-nums;font-family:"SF Mono",ui-monospace,Menlo,Consolas,monospace}
.pill{display:inline-block;padding:2px 8px;border-radius:6px;font-size:11.5px;font-weight:700}
.pill.sig{background:#eef2ff;color:#4f46e5}
.pill.ns{background:#f1f5f9;color:#94a3b8}
.foot{font-size:11.5px;color:#94a3b8;margin-top:8px}
/* chart */
.chart{width:100%;height:330px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.chart-card h3{font-size:15px;font-weight:700;margin-bottom:4px}
.chart-card .unit{font-size:12px;color:var(--muted);margin-bottom:10px}
.note{background:#fffbeb;border:1px solid #fde68a;border-radius:12px;padding:14px 18px;
  font-size:13px;color:#92400e;line-height:1.7;margin-top:14px}
ul.tips{margin:10px 0 0 18px;font-size:13px;color:#475569}
ul.tips li{margin-bottom:6px}
@media(max-width:900px){.grid3,.grid2,.kpis{grid-template-columns:1fr 1fr}.verdict{flex-direction:column}}
@media(max-width:600px){.grid3,.grid2,.kpis{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">

  <div class="hero">
    <h1>热玩推荐模块 · 玩家分层策略 AB 实验结论报告</h1>
    <div class="sub">针对热玩推荐模块的分层过滤策略进行对照实验，评估不同策略对模块参与、工坊全局表现及吃丹修仙玩法的影响。</div>
    <div class="meta">
      <span class="chip">实验周期：2026-10-29 ~ 2026-11-29（32 天）</span>
      <span class="chip">实验组：S1 / S2 / S4</span>
      <span class="chip">观测指标：7 项</span>
    </div>
  </div>

  <!-- 一、实验设计 -->
  <section>
    <h2><span class="bar"></span>一、实验设计</h2>
    <p class="lead">三个实验组在相同周期内接受不同推荐策略，S1 为长期对照组，S2 与 S4 为策略实验组。</p>
    <div class="grid3">
      <div class="gcard s1">
        <span class="tag">S1 · 对照组</span>
        <h3>长期对照（无过滤）</h3>
        <p>不做任何玩法过滤，完全按照玩家兴趣进行推荐，作为本次实验的基准线。</p>
      </div>
      <div class="gcard s2">
        <span class="tag">S2 · 实验组</span>
        <h3>按活跃度分层策略</h3>
        <p>低活玩家：过滤上线 180 天以上且近期曝光参与转化 &lt; 1% 的老玩法；中活跃玩家：在上述基础上额外过滤吃丹修仙；高活跃玩家：只推荐 90 天以内上架的新玩法。</p>
      </div>
      <div class="gcard s4">
        <span class="tag">S4 · 实验组</span>
        <h3>吃丹修仙限制一期</h3>
        <p>对非吃丹修仙核心玩家过滤「吃丹修仙」玩法，属于针对单一玩法的定向限制策略。</p>
      </div>
    </div>
  </section>

  <!-- 二、核心结论 -->
  <section>
    <h2><span class="bar"></span>二、核心结论速览</h2>
    <p class="lead">基于 32 天观测数据（与 S1 对照组对比，配对 t 检验），两大实验组呈现截然相反的效果。</p>
    <div class="verdict">
      <div class="vbox s2">
        <div class="vtag">S2 分层策略</div>
        <div class="vtitle">严重负向，建议不推全</div>
        <div class="vdesc">热玩推荐模块核心指标全面崩塌：参与转化率 <b>-67.3%</b>、参与次数 <b>-76.1%</b>、参与时长 <b>-86.7%</b>，且未换来工坊全局或吃丹修仙的任何收益。</div>
      </div>
      <div class="vbox s4">
        <div class="vtag">S4 吃丹修仙限制</div>
        <div class="vtitle">影响轻微，可继续推进</div>
        <div class="vdesc">各项指标变化均在 -6% 以内，几乎无副作用；吃丹修仙全局参与率微降 <b>-1.1%</b>，定向限制目标基本达成且代价极小。</div>
      </div>
    </div>
  </section>

  <!-- 三、关键指标对比 -->
  <section>
    <h2><span class="bar"></span>三、关键指标对比总览</h2>
    <p class="lead">S1 / S2 / S4 三组在 7 项核心指标上的日均均值及相对对照组的增减幅度（显著性：* p&lt;0.05，** p&lt;0.01，*** p&lt;0.001，ns 不显著）。</p>
    <div class="card" style="overflow-x:auto">
      <table id="summaryTable">
        <thead><tr><th>指标</th><th>S1 对照组</th><th>S2 分层策略</th><th>S2 vs S1</th><th>S4 吃丹限制</th><th>S4 vs S1</th></tr></thead>
        <tbody></tbody>
      </table>
      <div class="foot">注：占比类指标按百分比展示（%）；时长单位为分钟，次数为次/人。</div>
    </div>
  </section>

  <!-- 四、趋势图 -->
  <section>
    <h2><span class="bar"></span>四、每日趋势对比</h2>
    <p class="lead">三组在各指标上的逐日走势，可直观看出 S2 组在热玩推荐模块上的持续大幅下滑，而 S4 组与 S1 基本重合。</p>
    <div class="grid2" id="chartsWrap"></div>
  </section>

  <!-- 五、结论与建议 -->
  <section>
    <h2><span class="bar"></span>五、结论与建议</h2>
    <div class="card">
      <h3 style="font-size:15px;margin-bottom:10px">1. S2 分层策略：热玩推荐模块被「过滤空」，强烈建议停止</h3>
      <p style="font-size:13.5px;color:#475569">S2 对老玩法及高活玩家「只推 90 天新玩法」的限制，直接把热玩推荐模块里最具吸引力的玩法内容移除，导致模块参与转化率、次数、时长均出现 67%～87% 的断崖式下跌，且全程未出现任何回补迹象。更关键的是，工坊全局参与转化率、参与时长几乎纹丝不动，说明玩家并未因「过滤」获得更好的整体体验，纯粹是热玩推荐模块的流量被摧毁。</p>
      <div class="note"><b>判断：</b>该策略净损失巨大、无正面收益，<b>不建议推全量</b>；如需保留分层思路，应大幅放宽过滤条件（如仅过滤极低频老玩法、高活玩家保留热门老玩法），并做小流量二次验证。<b>建议补充下钻：</b>拆解低活 / 中活 / 高活三个活跃分层玩家在热玩模块参与转化率、参与次数、参与时长，以及吃丹修仙、工坊全局等指标上的变化，定位损失主要集中在哪一个分层、哪一类玩法过滤上，从而判断是「整体策略失效」还是「单层过滤过猛」，为后续放宽条件提供依据。</div>
    </div>
    <div class="card" style="margin-top:16px">
      <h3 style="font-size:15px;margin-bottom:10px">2. S4 吃丹修仙限制：代价可控、目标达成，建议正常推进</h3>
      <p style="font-size:13.5px;color:#475569">S4 只针对非核心玩家过滤吃丹修仙，热玩推荐模块参与率/次数/时长分别仅小幅回落 -5.7% / -3.3% / -2.4%，工坊全局几乎无影响；吃丹修仙全局参与率 -1.1%、新进转化率 -5.5%，说明限制确实起到了降低该玩法曝光参与的作用，且没有伤及大盘。</p>
      <div class="note"><b>判断：</b>属于「低风险、小收益」的策略，<b>可以继续推进</b>，建议后续重点观测吃丹修仙核心玩家的留存与付费是否受连带影响，以确认定向限制的长期效果。</div>
    </div>
  </section>

  <!-- 六、补充分析：11/27「必玩榜」上线叠加影响 -->
  <section>
    <h2><span class="bar"></span>六、补充分析：11/27「必玩榜」上线的叠加影响</h2>
    <p class="lead">11/27 起榜单场景上线新榜单「<b>必玩榜</b>」，该榜单<b>不含吃丹修仙</b>，且其实验组用户与 S2 完全一致。因此 S2 用户在 11/27 后实际叠加了「S2 分层过滤 + 必玩榜」双重策略。由于必玩榜自身数据尚未回传，此处以 S2 的实验数据做前后对比（DID，差分中的差分）来评估其增量影响。</p>
    <div class="card" style="overflow-x:auto">
      <table>
        <thead><tr><th>指标</th><th>必玩榜上线前<br>（S2 vs S1）</th><th>必玩榜上线后<br>（S2 vs S1）</th><th>DID 变化</th><th>方向</th></tr></thead>
        <tbody>__DID_ROWS__</tbody>
      </table>
      <div class="foot">前段：10/29–11/26（__PRE_DAYS__ 天）；后段：11/27–11/29（__POST_DAYS__ 天）。DID = 后段 S2 相对差距 − 前段 S2 相对差距；负值代表必玩榜上线后 S2 相对 S1 进一步恶化。</div>
    </div>
    <div class="grid2" style="margin-top:16px">
      <div class="card">
        <h3 style="font-size:15px;margin-bottom:8px">对吃丹修仙：进一步压制</h3>
        <p style="font-size:13px;color:#475569">必玩榜不包含吃丹修仙，叠加 S2 自身的过滤后，吃丹修仙曝光被再度挤压：全局参与率相对差距由 -1.3% 扩大到 -2.0%（DID -0.7pp）；<b>新进转化率恶化最明显</b>，相对差距由 -7.2% 扩大到 -14.5%（DID -7.3pp），说明必玩榜对「吃丹修仙拉新」的打击显著。</p>
      </div>
      <div class="card">
        <h3 style="font-size:15px;margin-bottom:8px">对工坊全局：基本无影响</h3>
        <p style="font-size:13px;color:#475569">工坊全局参与转化率 DID 仅 +0.1pp、参与时长 DID -0.3pp，均处于正常波动区间。即必玩榜在压低吃丹修仙的同时，并未对工坊整体参与造成可观测的伤害，属于「定向削弱单玩法、大盘无感」。</p>
      </div>
    </div>
    <div class="note"><b>解读与局限：</b>必玩榜更像是一次「无痛削弱吃丹修仙」的定向调整——吃丹修仙被压、工坊大盘稳住；热玩模块参与转化率 DID 基本持平（+0.2pp）。但需注意：11/27 后仅 3 天数据（且含周末，S1 自身时长自然上涨约 33%），样本短、波动大，上述判断为初步结论，建议延长观察窗至 1~2 周后再定论，并补充必玩榜曝光/点击等榜单自身指标做交叉验证。</div>
  </section>

  <p class="foot" style="margin-top:28px;text-align:center">本报告由实验数据自动生成 · 数据来源：热玩推荐模块玩家分层策略AB实验数据.xlsx</p>
</div>

<script>
const PAYLOAD = __PAYLOAD__;
const GROUPS = ['s1','s2','s4'];
const COLORS = {s1:'#64748b', s2:'#ef4444', s4:'#10b981'};
const NAMES = {s1:'S1 对照组', s2:'S2 分层策略', s4:'S4 吃丹限制'};

function fmt(v, fmt){
  if(fmt==='pct') return (v*100).toFixed(2)+'%';
  return v.toFixed(2);
}
function deltaClass(v){ return v < -1 ? 'down' : (v > 1 ? 'up' : 'flat'); }
function deltaText(v){ return (v>0?'+':'') + v.toFixed(1) + '%'; }

// summary table
const tb = document.querySelector('#summaryTable tbody');
PAYLOAD.summary.forEach(s=>{
  const tr = document.createElement('tr');
  const unit = s.fmt==='pct' ? '%' : '';
  const sv = (x)=> s.fmt==='pct' ? (x*100).toFixed(2) : x.toFixed(2);
  tr.innerHTML =
    '<td>'+s.name+'</td>'+
    '<td class="mono">'+sv(s.s1)+unit+'</td>'+
    '<td class="mono">'+sv(s.s2)+unit+'</td>'+
    '<td class="mono '+deltaClass(s.rel_s2)+'">'+deltaText(s.rel_s2)+' <span class="pill '+(s.sig_s2==='ns'?'ns':'sig')+'">'+s.sig_s2+'</span></td>'+
    '<td class="mono">'+sv(s.s4)+unit+'</td>'+
    '<td class="mono '+deltaClass(s.rel_s4)+'">'+deltaText(s.rel_s4)+' <span class="pill '+(s.sig_s4==='ns'?'ns':'sig')+'">'+s.sig_s4+'</span></td>';
  tb.appendChild(tr);
});

// charts
const wrap = document.getElementById('chartsWrap');
const entries = Object.entries(PAYLOAD.data);
entries.forEach(([name, d])=>{
  const c = document.createElement('div');
  c.className = 'chart-card card';
  const unitMap = {转化率:'（%）', 时长:'（分钟）', 次数:'（次/人）'};
  c.innerHTML = '<h3>'+name+'</h3><div class="unit">单位'+ (unitMap[d.kind]||'') +'</div><div class="chart" id="c_'+name+'"></div>';
  wrap.appendChild(c);
});
function draw(){
  entries.forEach(([name, d])=>{
    const el = document.getElementById('c_'+name);
    if(!el) return;
    const chart = echarts.init(el);
    const isPct = d.fmt==='pct';
    const series = GROUPS.map(g=>({
      name: NAMES[g], type:'line', smooth:true, symbol:'none',
      data: d.series[g].map(v=> isPct ? +(v*100).toFixed(3) : +v.toFixed(3)),
      lineStyle:{width:2.4, color:COLORS[g]}, itemStyle:{color:COLORS[g]}
    }));
    chart.setOption({
      grid:{left:46,right:16,top:30,bottom:30},
      tooltip:{trigger:'axis', valueFormatter:v=> isPct ? v+'%' : v},
      legend:{top:0, icon:'roundRect', itemWidth:12, itemHeight:8, textStyle:{fontSize:11.5}},
      xAxis:{type:'category', data:d.dates.map(x=>x.slice(4,6)+'/'+x.slice(6,8)), axisLine:{lineStyle:{color:'#e7eaf2'}}, axisLabel:{color:'#6b7386',fontSize:10.5}, axisTick:{show:false}},
      yAxis:{type:'value', scale:true, splitLine:{lineStyle:{color:'#f0f2f8'}}, axisLabel:{color:'#6b7386',fontSize:10.5}},
      series
    });
  });
}
window.addEventListener('resize', ()=>{ entries.forEach(([n])=>{ const e=document.getElementById('c_'+n); if(e) echarts.getInstanceByDom(e).resize(); }); });
draw();
</script>
</body>
</html>
"""

def _dir_tag(did):
    if did <= -0.5:
        return '<span class="pill" style="background:#fef2f2;color:#dc2626">恶化</span>'
    if did >= 0.5:
        return '<span class="pill" style="background:#ecfdf5;color:#059669">改善</span>'
    return '<span class="pill" style="background:#f1f5f9;color:#94a3b8">基本持平</span>'

did_html = ''
for r in did_rows:
    cls = 'down' if r['did'] <= -0.5 else ('up' if r['did'] >= 0.5 else 'flat')
    did_html += ('<tr><td>%s</td><td class="mono">%+.2f%%</td><td class="mono">%+.2f%%</td>'
                 '<td class="mono %s">%+.2fpp</td><td style="text-align:left">%s</td></tr>'
                 ) % (r['label'], r['rel_pre'], r['rel_post'], cls, r['did'], _dir_tag(r['did']))

html = html.replace('__PAYLOAD__', json.dumps(payload, ensure_ascii=False))
html = html.replace('__DID_ROWS__', did_html)
html = html.replace('__PRE_DAYS__', str(did_meta['pre_days']))
html = html.replace('__POST_DAYS__', str(did_meta['post_days']))
with open(OUT, 'w', encoding='utf-8') as fp:
    fp.write(html)
print('OK ->', OUT)
