# Market Arena 对局与模型调用日志

[按 game ID 查找对局](rounds.csv)。这份索引覆盖项目保存的 30 局独立对局导出，包括三场 30 分钟实验、十局短赛和 17 局早期运行。同一局在工作区和下载目录中的相同导出只收录一次。

| 对局 | 引擎中来源为 server 的决策记录 | 已保存的对话消息 | 入口 |
| --- | ---: | ---: | --- |
| 11 月 27 日，Fireworks 常驻策略实验 | 6,730 | 18,726 | [模型调用](2026-11-27-fireworks-strategies/model-calls.jsonl.gz) · [完整轨迹](2026-11-27-fireworks-strategies/round-trace.json.gz) · [逐笔成交](2026-11-27-fireworks-strategies/fills.ndjson) · [Kimi 安装的 55 版策略](2026-11-27-fireworks-strategies/kimi-strategies.json) |
| 11 月 26 日，Fireworks 六席实验 | 6,032 | 18,073 | [模型调用](2026-11-26-fireworks/model-calls.jsonl.gz) · [完整轨迹](2026-11-26-fireworks/round-trace.json.gz) · [逐笔成交](2026-11-26-fireworks/fills.ndjson) |
| 11 月 25 日，Sail 六席实验 | 3,271 | 9,771 | [模型调用](2026-11-25-sail/model-calls.jsonl.gz) · [完整轨迹](2026-11-25-sail/round-trace.json.gz) · [逐笔成交](2026-11-25-sail/fills.ndjson) |
| 11 月 4 日，十局短赛合计 | 1,570 | 4,674 | [逐局原始导出、逐笔成交与可直接阅读的日志](2026-11-04-ten-rounds/raw/) · [启动与进度日志](2026-11-04-ten-rounds/runner.log) |
| 10 月 18 日至 11 月 1 日的早期导出 | 333 条可用 | 1,576 条可用 | [17 局早期导出](early-exports/) |

早期导出中有 7 局保存了轨迹字段，5 局保存了决策字段。索引中的空白表示该版本的导出缺少相应字段，数字 0 表示字段存在且没有记录。每局具体日期见索引的 UTC 日期列。

## 怎么看一次模型调用

三场长局的 `model-calls.jsonl.gz` 每行保留一条引擎 `source == "server"` 的决策记录，并补上对局 ID 和席位名。可以按席位、决策 ID、时间、执行状态或工具动作筛选。成功、错误和超时都保留在引擎记录里。按这个字段计数可能与提供方收到的 HTTP 请求数和账单用量不同。

`round-trace.json.gz` 是完整的游戏导出。`trajectories[].messages` 保留各席位的观察消息、模型输出、工具参数与返回值；`decisions` 保留引擎决策、耗时、用量和记录到的推理摘要。用对局、`agentId` 和 `decisionId` 关联，按消息的步骤和 ID 排序。多个动作可以属于同一次决策。11 月 27 日的完整轨迹还包含 395 条由常驻策略触发的决策。三场长局的消息正文、消息 ID、步骤、时间和决策 ID 均已与各自的运行数据库逐条核对。

在仓库根目录执行下面的命令，可以读出 Kimi 策略席的前两条调用记录。

```sh
gzip -dc reports/arena-logs/2026-11-27-fireworks-strategies/model-calls.jsonl.gz |
  jq -c 'select(.preset == "fw-kimi-pro-strategy") | {decisionId, llmMs, actions}' |
  head -n 2
```

长局目录还包含完整成交流水、实际保存的行情采样、赛前配置、Atlas 回放核验，以及从收盘检查点导出的有限长度事件、订单回执和价格序列。重建成交应使用 `fills.ndjson`。`results.json` 的 fills 字段只保存末尾窗口。可用的 token 用量、缓存与推理字段随引擎和模型版本而异。完整的逐次 HTTP 报文和服务端未返回的推理文本没有保存在这些导出里。[最新实验报告](../2026-11-27-hidden-c-standing-strategies/README.md)

## 其他调用与测试记录

- [Fireworks reasoning effort 接口检查](provider-checks/2026-11-27-fireworks-effort.json)记录了合成输入下的 53 次推理请求汇总，以及工具调用、渲染与输入对比检查。
- [开发检查点索引](development-checkpoints/checkpoints.csv)收录 4 组本地开发与测试检查点，共 90 个对局状态，其中 5 个 game ID 也出现在上述 30 局导出中。这些检查点包含模拟调用、未开赛和中途停止的场次，单独统计。每组的压缩 JSONL 按对局保存当时留存的消息、决策、成交、事件和订单回执。[开发与测试日志](development-checkpoints/)
- [SHA-256 校验清单](SHA256SUMS)覆盖本目录中的归档文件。在本目录执行 `shasum -a 256 -c SHA256SUMS` 可核对下载内容。
