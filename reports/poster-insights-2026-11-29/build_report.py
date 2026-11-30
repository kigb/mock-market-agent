"""Build a bilingual, local HTML analysis from verified metrics and figures."""
from pathlib import Path
import json,html,zipfile
from analyze import OUT,NAMES,ORDER
E=html.escape
runs=json.load(open(OUT/'metrics.json'));derived=json.load(open(OUT/'derived.json'));evidence=json.load(open(OUT/'evidence.json'))
figs=[
('03_glm_divergence','推荐主图 · Belief revision and inventory divergence','相同模型的两个 high 席位对成交信息形成了不同估值。错误方向的不等式随后对应大额做多；普通席位在重估后做空。'),
('07_peer_profit','推荐主图 · Where short-run profits came from','两局短局的获利者主要从其他 agent 的成交中获利。对手的错误持仓会影响一个模型的排名。'),
('06_interrupted_adaptation','推荐主图 · Early action and program repair','Inkling 早期执行方向性判断，GLM 后期修复报价程序。阴影部分为模型服务中断后的尾段。'),
('04_strategy_adoption','机制图 · Strategy access versus actual use','策略权限、成功安装和持续运行是三个不同变量。黑色短线表示成功调用 set_strategy，重复版本不算新版本。'),
('05_calls_and_latency','机制图 · Reasoning, waiting, and state tracking','调用多不等于行动多；长局还暴露了“比赛已结束”的错误叙事。延迟分布包含等待型回复。'),
('01_price_discovery','背景图 · Four price-discovery paths','C 在每局内固定，但四局 C 不同。不能把不同市场路径简单归因于时长。'),
('02_outcomes','附录图 · Ranks and P&L at true C','所有收益按同一事后口径重估，避免市场中间价造成虚假的排名反转。')]
cards=[
('1. 两局 5min：同样看到卖单，最终是谁接走了风险？',
'Muse 在两局都是第一（+9,291.64、+369.90），并明确依据单边 Atlas 卖出流判断 C 偏低。第一局它直接向 MiniMax 普通席位卖出 995 张，均价 50.03，而真实 C=40.69。它来自 peer 成交的收益为 +9,375.16，来自 Atlas 成交的贡献反而为 −83.52；第二局也同样是 peer +412.15、Atlas −42.25。这个现象比“某模型更强”更有解释力：表现是对市场信号的理解与其他参与者愿意接走多少风险共同形成的。',
'Short-run profits depended on opponent behavior. Muse ranked first in both five-minute runs, but its gains came from trades with other agents; its net contribution from Atlas trades was negative in both runs.',
'这是成交归因，不证明 Muse 有意识地针对 MiniMax。两局 C 都约为 41，且持仓规模差异很大，不能把两次获胜泛化为全面优势。'),
('2. 30min：长局揭示的是信念修正与错误信念的持续执行',
'GLM high 普通席位按真实 C 的排名在 5/10/20/30 分钟为 6→2→1→1；策略席位为 5→6→8→8。约 9:48，策略席位把早期 Atlas 卖出成交错误地推成 C≥36.3，认定低价是恐慌。普通席位在 14:25 用双边成交形成 C≈25.2 的估计（真实 24.72）。前者到 17:33 买成 long 1,000，最终 −1,393.62；后者最终 short 604、+967.23。策略席位在 9:34 已清除自动策略，后面的大量买入是手动下单。',
'Belief errors can dominate execution sophistication. In the complete 30-minute run, two GLM-high seats diverged after interpreting the same market differently: one revised its value estimate toward C, while the other accumulated inventory using an invalid bound.',
'正确规则：Atlas 卖出成交价 p 给出 C≤p+5；买入成交价 p 给出 C≥p−5。成交价受订单簿与是否成交的筛选，不能直接当作 C±5 的随机样本。此案例不等于证明自动策略导致亏损。'),
('3. 对手适应确实出现了，但局部战术正确不保证整体方向正确',
'完整长局 14:09，GLM 策略席位观察到 other-7 的 bid=24.16 抢在自己 24.15 前面，遂提高到 24.20。other-7 正是普通 GLM high。它理解价格优先，却仍坚持错误的 C≥36.3。两席位全局直接成交 38 次，策略席位从普通席位买入 752 张，均价 25.8906。最后中断局 7:43，GLM 又明确提出“反复改价会丢失 FIFO 优先级”，改用静态 inside quotes。',
'Local opponent adaptation can coexist with a wrong global valuation. One agent improved its bid to beat a rival while retaining an invalid value estimate; another trace explicitly linked frequent quote replacement to lost FIFO priority.',
'这些是有行动佐证的报价与队列推理；不能写成已证明准确预测对手未来行动，或声称静态报价一定提高收益。'),
('4. 加策略不是二元处理：是否安装、何时停用、能否复用都不同',
'MiniMax 在 5min A 从未安装自动策略；5min B 只运行约 24 秒；完整长局约 37 秒。GLM high 在完整长局仅运行约 320 秒，9:34 清除。最后中断局两者却持续使用到服务中断前：MiniMax 19 个版本、GLM 7 个版本。MiniMax 的 22 次成功 set_strategy 回复中有 3 次返回已有版本，不能误算成 22 个新策略。服务停止提供模型回复后，已装程序仍在约 38 秒尾段执行。',
'Strategy access is not equivalent to strategy use. Agents differed sharply in adoption and persistence; installed programs continued executing during a provider outage, demonstrating a separation between model deliberation and order execution.',
'500ms 是已安装程序的评估周期，不代表每 500ms 调模型或一定成交。策略工具还带来额外提示词和计划功能，当前不是严格的纯自动化消融。'),
('5. 最后中断局：及时行动与复杂诊断，是两种不同能力',
'Inkling 在 18.96 秒写出“全是 Atlas buys，C 很可能高于 50.6”，立即买入 10 张，后续在价格上行中卖出；到 2:36 已平仓、现金 +544.80，最终快照按 C 为 +540.80。GLM 策略席位则在 6:08 解释了 inventory skew 如何让 sell=73.21 穿过 bid=73.32，导致 postOnly 拒单，并修改公式。累计拒单此后停在 165，而自动 maker fills 继续增长至 41。',
'Timely action and program diagnosis were distinct strengths. Inkling realized most of its profit during the early price adjustment, while GLM later diagnosed and repaired a quote-crossing bug. Successful repair did not imply positive trading P&L.',
'Inkling 的判断是方向性假说，不是已精确识别 C。GLM 修复后最终仍为 −154.28。该局只运行到 13:13.9，不能拿它代表完整 30 分钟。'),
('6. 长局暴露了时钟跟踪失败：模型开始反复“总结已结束的比赛”',
'完整长局 MiniMax 策略席位的 1,236 个非迟到模型回复中，803 个没有工具调用；其中 692 个明确说游戏已结束。首次发生于 10:12，而紧邻输入仍给出 remainingMs=1,190,222（约 19 分 50 秒），计划里也写着还剩约 21 分钟。它下一次短暂更正“还有约 20 分钟”，随后又反复宣称结束。日志没有显示这个时点服务器提前结束游戏。',
'Long-horizon state tracking can fail despite an explicit clock. MiniMax repeatedly declared the game over with about 20 minutes remaining, producing hundreds of no-tool replies while the input continued to report the remaining time.',
'这是可复核的状态理解错误。它在此前已平仓且决定观望，不能声称这项错误导致最初损失，也不能据此估计它如果继续交易会赚多少。'),
('7. 推理与行动的平衡：机会窗口与任务内容比“越长越好”更值得研究',
'5min B 中，GLM high 的回复延迟 p95=40.42 秒，GLM low 为 2.16 秒；40 秒相当于整局约 13%。但完整长局 Inkling 的 1,634 次回复中 1,586 次仅 wait（97.1%），GLM low 也有 1,409/1,446 次 wait。快回复不必然带来更多有效行动。GLM 的详细记录展示了不等式推断、程序调试、FIFO 成本分析，也展示了自信但错误的估值；能力要按具体推理任务来描述。',
'The value of deliberation depends on what it changes. Detailed traces supported valuation updates and program repair, but also persistent mistakes; high call throughput often consisted of waiting rather than execution-changing actions.',
'延迟不是纯推理时间；provider 返回的 reasoning 不是完整内部过程，字符数也不能跨模型公平比较。5min B 与长局有运行重叠，尚不能把速度差异归因于 reasoning effort。')]
parts=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Reasoning to action — poster insights</title><style>
:root{--blue:#0072b2;--ink:#192737;--muted:#596879;--line:#dce4ea;--orange:#a64d00}*{box-sizing:border-box}body{margin:0;background:#f4f7fa;color:var(--ink);font:17px/1.75 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}main{max-width:1140px;margin:auto;padding:48px 28px 80px}h1{font-size:40px;line-height:1.18;margin:12px 0 20px}h2{font-size:27px;line-height:1.4;margin-top:48px}h3{font-size:22px;line-height:1.4}.lead{font-size:21px}.muted,small{color:var(--muted)}.eyebrow{color:var(--blue);font-size:14px;letter-spacing:.1em;font-weight:700}article,figure,.box{margin:22px 0;background:white;padding:25px 30px;border:1px solid var(--line);border-radius:12px}figure{padding:16px}img{width:100%;height:auto;display:block}figcaption{padding:14px 14px 4px}blockquote{margin:22px 0;padding:18px 22px;border-left:4px solid var(--blue);background:#edf6fc;font-size:19px;line-height:1.6}a{color:var(--blue)}.pill{display:inline-block;background:#e7eff6;border-radius:20px;padding:4px 13px;margin:4px;font-size:14px}table{border-collapse:collapse;width:100%;font-size:15px;background:#fff}th,td{padding:12px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}th{background:#e9f0f5}code{font-size:14px;overflow-wrap:anywhere}details{margin:16px 0}summary{cursor:pointer;font-weight:600}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:14px;line-height:1.5;background:#f2f5f8;padding:15px}.small{font-size:15px}.warn{border-left:4px solid var(--orange);padding-left:20px}.scroll{overflow:auto}@media(max-width:700px){main{padding:24px 14px}h1{font-size:30px}article,.box{padding:18px}table{min-width:650px}}@media print{body{background:white}main{padding:0}figure,article{break-inside:avoid}details{display:none}a{color:inherit}}
</style><main><div class="eyebrow">EMPIRICAL CASE STUDY · ANALYSIS COMPLETED 2026-11-30</div><h1>From reasoning to action<br>in an asynchronous trading arena</h1><p class="lead">最适合 poster 的主线：模型能否把市场判断及时转化为行动、在反馈中修正，以及在长时间运行中保持正确的状态理解。</p><p><span class="pill">2 × 5 min</span><span class="pill">1 × 30 min</span><span class="pill">1 interrupted long run</span><span class="pill">All P&amp;L at true hidden C</span></p><p class="muted">这是探索性案例研究，不是模型能力排行榜，也不是严格因果消融。以下英文段落可直接作为 poster 文案；中文提供解释、数字与边界。</p>''']
parts.append('<div class="box"><h3>建议选三张主图</h3><p><a href="#03_glm_divergence">图 3：信念与持仓分化</a>、<a href="#07_peer_profit">图 7：短局收益来自谁</a>、<a href="#06_interrupted_adaptation">图 6：及时行动与程序修复</a>。如果 poster 更强调 agent architecture，用<a href="#04_strategy_adoption">图 4：策略实际运行时间</a>替换图 7。</p><p>图均提供 PNG、SVG、PDF。排版优先用 SVG/PDF；保持坐标与中断标记，长图注可移到 poster 正文。</p></div>')
parts.append('<h2>可以直接放到 poster 的核心段落</h2><blockquote>Across two five-minute games, one complete 30-minute game, and one interrupted long game, performance depended on how agents converted beliefs into timely actions. Short-run winners earned their gains against peers; the complete long game exposed opposing value estimates and persistent state-tracking errors. Strategy access did not imply sustained automation, while installed programs continued executing during a provider outage. These cases suggest evaluating belief revision, action timing, and program persistence separately from final rank or reasoning effort.</blockquote>')
parts.append('<h2>发现与证据</h2>')
for title,cn,en,caveat in cards:parts.append(f'<article><h3>{E(title)}</h3><p>{E(cn)}</p><blockquote>{E(en)}</blockquote><p class="small muted">解释边界：{E(caveat)}</p></article>')
parts.append('<h2>实验范围与收益口径</h2><p><strong>P&amp;L(t)=cash(t)+position(t)×C。</strong>C 只用于事后评价，不是提供给 agent 的信息。每个成交的贡献为 signed quantity×(C−price)；无初始持仓、无交易费，逐笔求和与终点余额/持仓、完整局结算值一致。</p><div class="scroll"><table><tr><th>Run</th><th>时长</th><th>隐藏 C</th><th>状态与限制</th></tr>')
for r,desc in zip(runs,['完整；与第二局 C 相近。','完整；与 30A 的后段并行运行，延迟比较存在资源/服务负载混杂。','完整；唯一完整长局。','12:35.8 首次 provider suspension，13:13.9 停止快照；无最终结算。']):parts.append(f'<tr><td>{E(r["key"])}</td><td>{r["end"]/60:.2f} min</td><td>{r["center"]:.2f}</td><td>{E(desc)}</td></tr>')
parts.append('</table></div><p class="small muted">最后中断局 C=73.80 来自只读检查点，并与承诺的随机种子复算一致；未推进引擎、未恢复游戏。只导出验证结果，未导出 secret 或凭证。早期未完成的 pilot 不计入这四局。</p>')
parts.append('<p>阵容：DeepSeek V4.1 Flash / off；GLM 5.3 / low；MiniMax M3 / low（普通与策略）；Inkling 2 Small / low；Muse Spark Open / medium；GLM 5.3 / high（普通与策略）。本组 temperature=0.3、max output tokens=4096，无额外固定调用间隔；已启用策略按 500ms 周期评估。</p>')
parts.append('<h2>完整长局的时间变化：按真实 C 重新排名</h2><p class="warn">纠正之前使用市场价标记的 8→2→1 与 2→6→7：按真实 C，5/10/20 分钟分别为 GLM high <strong>6→2→1</strong>，GLM high + strategy <strong>5→6→8</strong>。两套口径不能混用。</p><div class="scroll"><table><tr><th>Seat</th><th>5 min</th><th>10 min</th><th>20 min</th><th>30 min</th></tr>')
for p in ORDER:
 vals=[next(a for a in t['agents'] if a['preset']==p) for t in derived['snapshots30A']]
 parts.append('<tr><td>'+E(NAMES[p])+'</td>'+''.join(f'<td>#{a["rank"]} · {a["pnl"]:+,.2f}</td>' for a in vals)+'</tr>')
parts.append('</table></div>')
parts.append('<h2>加策略：结果与实际使用必须一起报告</h2><div class="scroll"><table><tr><th>Run</th><th>MiniMax 普通 / 策略 P&amp;L</th><th>GLM high 普通 / 策略 P&amp;L</th><th>自动 maker fills<br>MiniMax / GLM</th></tr>')
for r in runs:
 m={a['preset']:a for a in r['metrics']};pair=lambda p:f'{m[p]["pnlAtC"]:+,.2f} / {m[p+"-strategy"]["pnlAtC"]:+,.2f}'
 parts.append(f'<tr><td>{r["key"]}</td><td>{pair("fw-minimax")}</td><td>{pair("fw-glm-high")}</td><td>{(m["fw-minimax-strategy"]["program"] or {}).get("makerFills",0)} / {(m["fw-glm-high-strategy"]["program"] or {}).get("makerFills",0)}</td></tr>')
parts.append('</table></div><p class="small muted">MiniMax 策略席位在两局短局和中断局更好、完整长局更差；GLM 策略席位也不是稳定单向改善。两种席位持仓、行为轨迹与工具提示不同。成交归档缺少把每笔成交可靠绑定到策略版本的完整关联，故不把席位总收益冒充为自动策略收益。</p>')
parts.append('<h2>图表与可下载版本</h2>')
for name,title,caption in figs:
 links=' · '.join(f'<a href="figures/{name}.{ext}">{ext.upper()}</a>' for ext in ['png','svg','pdf'])
 parts.append(f'<figure id="{name}"><img src="figures/{name}.png" alt="{E(title)}"><figcaption><strong>{E(title)}</strong><p>{E(caption)}</p>{links}</figcaption></figure>')
parts.append('<h2>推理记录：可核对的原文与行动</h2><p>以下 reasoning 是 provider 返回并写入日志的文本，note 是模型给出的简短行动理由。它们是模型陈述的推理，不是内部机制的完整观测。引用时最好写 “the trace states / the agent reported”，并与实际行动一起展示。</p>')
for v in evidence:
 if int(v['seconds']) not in [588,865,849,612,368,463,18,200,291]:continue
 mins=int(v['seconds']//60);secs=v['seconds']%60
 parts.append(f'<details><summary>{E(v["run"])} · {E(NAMES[v["preset"]])} · {mins}:{secs:05.2f}</summary><p><strong>Note</strong>: {E(v.get("note") or "")}</p>')
 if v.get('precedingInputHeader'):parts.append('<p><strong>Preceding input:</strong></p><pre>'+E(json.dumps(v['precedingInputHeader'],ensure_ascii=False,indent=2))+'</pre>')
 reason=v.get('reasoning') or '';parts.append('<p><strong>Recorded reasoning'+(' (excerpt)' if len(reason)>2000 else '')+'</strong></p><pre>'+E(reason[:2000])+('…' if len(reason)>2000 else '')+'</pre>')
 parts.append('<p><strong>Actions</strong></p><pre>'+E(json.dumps(v['actions'],ensure_ascii=False,indent=2))+'</pre><p class="small">Source: '+E(v['source'])+'<br>decisionId: '+E(str(v['decisionId']))+'</p></details>')
parts.append('''<h2>可以提出的研究假说，以及现在还不能下的结论</h2><div class="box"><p><strong>适合提出的假说：</strong>复杂推理的价值可能集中在稀疏的估值修正、风控和程序诊断；快速执行更可能帮助抓住价格尚未调整的短暂窗口。程序复用可以让低频推理与高频执行共存，但不能替代正确估值与持续状态跟踪。</p><p><strong>目前不能声称：</strong>高 reasoning 普遍更适合长局；低 reasoning 普遍更赚钱；加策略一定提高收益；某个模型已学会准确预测对手；两次短局胜利具有统计显著性。</p><p>后续验证可在多组 C/种子、重复席位交换与受控负载下，把“是否有策略权限”“是否实际启用”“推理预算/延迟”分开；预先定义价格发现速度、信念误差、无行动耗时、有效订单率和风险调整后的收益。本次分析未启动任何新模型运行。</p></div><h2>复现与数据</h2><p>逐笔重建余额与持仓后，与各局终点校验；完整局还与官方结算 P&amp;L 校验。调用统计使用 server 决策，排除 late，并在中断局截到首次 provider 错误；终点收益和程序计数保留停机前尾段。策略时段由约 1 秒采样估计。</p><p>“Execution-changing”指至少一个成功 place/replace/cancel/set_strategy/clear_strategy 回复；“wait only”指成功动作全为 wait；“read/plan”是其他成功动作；“no tool”指动作列表为空。wait 可能是在让既有订单或程序正常工作，不能直接视为浪费。</p><p><a href="metrics.json">metrics.json</a> · <a href="derived.json">derived.json</a> · <a href="evidence.json">evidence.json</a> · <a href="interrupted-ground-truth.json">中断局 C 验证记录</a></p><p><a href="analyze.py">analyze.py</a> · <a href="make_figures.py">make_figures.py</a> · <a href="build_report.py">build_report.py</a></p><pre>python analyze.py
python make_figures.py
python build_report.py</pre><p class="small muted">需 NumPy、Matplotlib 和原 repo 的四局归档。脚本路径按 reports/poster-insights-2026-11-29 定位。ZIP 包提供可浏览报告、图表与分析数据，不包含大型原始轨迹、私有数据库或任何 API 密钥。小样本、不同 C、竞赛相互作用与并发负载限制了因果解释；同局大量决策不是大量独立实验。</p></main></html>''')
(OUT/'index.html').write_text('\n'.join(parts),encoding='utf-8')
# UTF-8 plain text for easy copy/paste into poster authoring tools.
text=['From reasoning to action in an asynchronous trading arena','Exploratory cases: two five-minute games, one complete 30-minute game, one interrupted long game. All P&L is retrospectively valued at hidden C.','']
for title,cn,en,caveat in cards:text += [title,en,'Evidence: '+cn,'Limit: '+caveat,'']
(OUT/'poster-copy.txt').write_text('\n'.join(text),encoding='utf-8')
files=[OUT/x for x in ['index.html','poster-copy.txt','metrics.json','derived.json','evidence.json','interrupted-ground-truth.json','analyze.py','make_figures.py','build_report.py']]+sorted((OUT/'figures').glob('*'))
with zipfile.ZipFile(OUT/'poster-insights.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
 for f in files:z.write(f,arcname=str(f.relative_to(OUT)))
print('Built index.html, poster-copy.txt and poster-insights.zip')
