# 易腐库存研究智能体（Perishable-Researcher）

> 《人工智能与数学》课程终期作业  
> 课题：CVaR 风险惩罚下年龄依赖易腐品库存 MDP 的最优补货结构研究

面向“CVaR 风险惩罚下年龄依赖随机变质易腐品库存 MDP”的开源研究代码与数学智能体。

它不是通用聊天机器人：目标是推进一个**可判定对象**——给定参数，判断最优补货是否满足
弱单调与强 base-stock；若怀疑结构失效，则搜索“同总库存、不同年龄构成、不同最优订货”的反例，
并用有理数精确动态规划排除浮点误差。

## 0. 课程交付物

| 路径 | 内容 |
|---|---|
| `report/终期报告.docx` | 终期报告（18 页） |
| `slides/终期汇报_易腐品库存mdp.pptx` | 终期汇报 PPT（12 页） |
| `report/严格结果与证明.md` | 命题 1–4 的完整推导与精确反例 |
| `report/7分钟汇报讲稿.docx` | 逐页对应的 7 分钟讲稿 |
| `report/汇报提纲.md` | 汇报提纲 |
| `report/evidence/` | AI 候选猜想、智能体对话记录 |
| `figures/` | 报告与 PPT 使用的图表、代码摘录图 |
| `results/` | 全部实验 CSV、汇总 JSON、claims 与 traces |

## 1. 目录结构

| 文件 / 目录 | 作用 |
|---|---|
| `model.py` | 状态、需求、年龄依赖伯努利变质、FIFO、成本、转移 |
| `solver.py` | 有限期后向动态规划 + 嵌套 CVaR |
| `structure.py` | 弱单调判据与强 base-stock 判据 |
| `experiments.py` | 单配置求解与网格扫描 |
| `propositions.py` | 命题 1-4 与有理数精确反例（输出 md） |
| `final_studies.py` | 终期实验：失效区域、α 相变、精确反例族、大网格 |
| `final_precision_check.py` | 用 50 位十进制复核 α=0.95 的失效 |
| `final_figures.py` | 生成终期报告图表（含研究结构图） |
| `make_final_report.py` | 生成终期报告 docx |
| `test_core.py` | 四项单元测试（标准库 unittest） |
| `UPSTREAM.md` | 开源基线、改造点与接口映射 |
| `make_conjectures.py` | 让智能体生成候选猜想并保存真实对话 |
| `agent/tools.py` | 基础工具 5 个（求解、策略、α 对比、扫描、解释） |
| `agent/research.py` | 研究型 skill：结构判定、反例搜索、claim_id |
| `agent/graph_agent.py` | 图编排：planner / tool_executor / verifier / reporter |
| `agent/app.py`、`agent/web.py` | 命令行与网页界面 |
| `results/` | 全部实验 CSV 与汇总 JSON（含 claim_id） |
| `report/` | 终期报告、严格证明、讲稿与证据 |
| `slides/` | 终期汇报 PPT |
| `figures/` | 报告/PPT 图表与代码摘录图 |

## 2. 环境

```
Python 3.10+
pip install -r requirements.txt
```

## 3. 快速开始

```powershell
# 1) 复现全部数值实验（写入 results/）
python final_studies.py --all

# 2) 生成图表与报告
python final_figures.py
python make_final_report.py

# 3) 命题与精确反例
python propositions.py

# 3b) 高精度复核与单元测试
python final_precision_check.py
python -m unittest test_core -v

# 4) 智能体：规则模式（不需要密钥）
python -m agent.graph_agent --no-llm --demo

# 5) 智能体：接入 DeepSeek
python -m agent.app --set-key sk-xxxxxxxx
python -m agent.app --web --port 8100
```

`config.json` 保存密钥，已列入 `.gitignore`：**不要把密钥提交到仓库**。

> 说明：`final_figures.py`、`make_final_report.py`、`propositions.py` 已改为仓库相对路径；重新生成 PPT 时需自备蓝色模板，放到 `templates/blue_template.pptx` 或通过环境变量 `PPT_TEMPLATE` 指定模板路径。

## 4. 智能体设计

```
START → planner → tool_executor → verifier → (planner | reporter) → END
```

- **图编排**：基于开源 LangGraph（MIT，v1.3.4）的 `StateGraph` 构建四节点图，条件边由 verifier 决定继续或收尾；
- **claim_id**：每个数值类工具的输出都带参数与结果的哈希（SHA-256 前 16 位），便于复算核对；
- **failed_path**：工具失败时记录步骤、错误与障碍类别，避免静默重试；
- **数字对账**：reporter 输出前检查回答中的小数是否都在工具返回里，否则标注 `[核对]`；
- **轨迹落盘**：每轮问答写入 `results/traces/*.jsonl`，可回放完整节点轨迹；
- **会话隔离**：网页按 cookie 分配独立 Agent，多标签页不串上下文；
- **双模式**：LLM 模式负责规划与解释，规则模式在断网或未配置密钥时保证结论可复现；
- **边界声明**：数值判定不说成定理，反例与定理严格区分。

9 个工具：`solve_model`、`policy_map`、`compare_alpha`、`sweep`、`explain`、
`structure_check`、`counterexample_search`、`minimize_counterexample`、`auto_research`。

后四个是 skill 层：判定单组参数的结构、按总库存搜反例、把反例缩到最小规模、
自动完成“设计网格→批量求解→统计→给结论”的研究循环。

## 4.1 复算与核对

```bash
python verify_claim.py                 # 列出最近的 claim
python verify_claim.py <claim_id>      # 按登记的参数重跑并比对哈希
```

`verify_claim.py` 退出码 0 表示一致，1 表示不一致，2 表示无记录。

## 5. claim_id 对照

| 结果 | claim_id |
|---|---|
| 失效区域（108 组） | `fb83b7edc32eda7d` |
| α 细扫（60 组） | `a0bcc7d049685cac` |
| 大网格（405 组） | `1a979427d5810bcf` |
| 精确反例族（48 组） | `46c66ea800a59a16` |
| 命题 1-3 与精确反例 | `555c322d594444a4` |
| 命题 4 数值校验 | `cb3b6a63eabc2a22` |

## 6. 许可

MIT License，见 `LICENSE`。
