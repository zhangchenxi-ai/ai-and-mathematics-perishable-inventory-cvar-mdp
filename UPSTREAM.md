# 开源基线与改造说明

本仓库的智能体编排层基于开源项目 **LangGraph**（MIT 协议，v1.3.4）构建；
同时保留本项目旧版 `agent/loop.py`（v0）作为改造前对照。

为避免含糊，下面把上游项目、改造点与接口映射列清楚。

## 1. 上游开源基线

| 项 | 内容 |
|---|---|
| 上游项目 | LangGraph（LangChain 开源图编排库） |
| 版本 | 1.3.4（`requirements.txt` 要求 `langgraph>=1.0`） |
| 源码地址 | https://github.com/langchain-ai/langgraph |
| 许可证 | MIT（`License-Expression: MIT`） |
| 使用方式 | 用 `StateGraph(AgentState)` 定义并编译四节点研究智能体 |
| 改造前对照 | `agent/loop.py`：本项目 v0 单文件 while 循环式研究助手（MIT） |

`agent/loop.py` 原样保留，供阅读与 diff 比对；`agent/graph_agent.py` 是改造后的
LangGraph 实现。

## 2. 改造点

| 维度 | 改造前（loop.py / LangGraph 最小图） | 改造后（graph_agent.py） | 证据 |
|---|---|---|---|
| 控制流 | `while` 循环，隐式状态 | LangGraph `StateGraph` 显式四节点 `planner → tool_executor → verifier → reporter`，`verifier` 条件边决定回 planner 或 reporter | `agent/graph_agent.py::_build_graph` |
| 状态 | 散落在循环变量 | `AgentState(TypedDict)`：messages / observations / claim_ids / failed_path / trace 等字段 | `agent/graph_agent.py::AgentState` |
| 工具 | 5 个基础工具 | 5 个基础工具 + 4 个研究型 skill（`structure_check`、`counterexample_search`、`minimize_counterexample`、`auto_research`） | `agent/tools.py`、`agent/research.py` |
| 可追溯 | 无 | 每个数值结果附 `claim_id`（参数与结果哈希前 16 位） | `agent/research.py::claim_id` |
| 失败处理 | 异常直接中断 | 写入 `failed_path`（步骤、错误、障碍类别、下一步），不静默重试 | `graph_agent.py::tool_executor` |
| 结论校验 | 无 | 数字对账：回答中的小数必须能在工具输出中找到，否则标“[核对]” | `graph_agent.py::reporter`、`agent/verify.py` |
| 离线复现 | 依赖 LLM | 规则模式 `--no-llm`，与 LLM 模式共用同一工具和求解器，数值结论一致 | `python -m agent.graph_agent --no-llm --demo` |
| 结论形态 | 一段自然语言 | 结论 + 证据 + claim_id + 边界；轨迹写入 `results/traces/*.jsonl` | `graph_agent.py::reporter`、`verify.save_trace` |

## 3. LangGraph 接口映射（上游 API → 本项目）

| LangGraph 接口 | 本项目用法 |
|---|---|
| `StateGraph(AgentState)` | 定义四节点图与状态字段 |
| `add_node(name, fn)` | 注册 `planner`、`tool_executor`、`verifier`、`reporter` 四个节点 |
| `add_conditional_edges(...)` | `planner` 去工具或报告；`verifier` 决定继续循环或收尾 |
| `compile()` | 生成可执行的图对象 `GraphAgent.graph` |
| `graph.invoke(state, config={"recursion_limit": ...})` | 每次 `GraphAgent.ask(query)` 的实际执行入口 |

旧版接口仍兼容：

| v0 接口 | 改造后 | 说明 |
|---|---|---|
| `Agent.run(query)` | `GraphAgent.ask(query)` | 返回结构扩展为带 `trace`、`claim_ids`、`failed_path`、`trace_file` 的字典 |
| `TOOL_SPECS` | `TOOL_SPECS + RESEARCH_TOOL_SPECS` | 工具描述格式不变，9 个工具统一经由 `_dispatch` 调用 |
| `call_tool(name, args)` | 同名函数 + `_dispatch` | 统一的 `(ok, result)` 返回约定未变 |

## 4. 没有做的事

- 没有修改 LangGraph 源码，只使用其公开 API 构图；
- 没有改造 Moonshine 等其他第三方智能体应用，因此不声称“改造了 Moonshine”；
  本仓库声称的是“基于开源 LangGraph 构建并改造了本项目的四节点研究智能体”。
- LLM 只负责规划与组织证据，不参与数值计算；所有数值由本项目精确求解器产生。

## 5. 复现

```powershell
pip install -r requirements.txt
python -m agent.graph_agent --no-llm --demo   # 规则模式，两条真实调用链
```

接入 DeepSeek（或任何 OpenAI Chat Completions 兼容接口）时，配置环境变量
`AGENT_API_KEY`、`AGENT_BASE_URL`、`AGENT_MODEL` 即可；未配置时自动退回规则模式。
