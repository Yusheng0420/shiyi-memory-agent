# 拾忆 · 本地运行的长期记忆助手

| 组员 | 学号 | 分工 |
| --- | --- | --- |
| 段朝睿 | 241250047 | 系统设计、本地推理、记忆管理、网页交互、实验与文档 |

2026 大模型技术基础课程大作业。项目使用 Python、SQLite、Qwen3.5-4B 和中文 BGE，开发过程中使用 Codex 辅助编写代码、测试和整理文档。

## 为什么做这个项目

用户问“下周一有空，推荐点活动”，接着补充“想出门”“最好两个人”“总共只有 50 元”。对话里有三种容易混淆的信息。下周一是这次讨论的日期，50 元是临时限制，喜欢骑行才是下次还可能用到的个人偏好。如果把“想出门”也记成一条确定的日程，助手就会开始询问本来不存在的时间冲突。

拾忆尝试回答两个问题。多轮对话中哪些条件应该继续保留？已经过期或被用户更正的记忆，还应该参与回答吗？

![合成对话回放与工作记忆面板](docs/demo.png)

## 目录导航

| 目录 | 内容 |
| --- | --- |
| [shiyi/](shiyi/) | 对话、记忆管理、检索与本地服务，网页请求从 [webapp.py](shiyi/webapp.py) 进入 |
| [web/](web/) | 网页、样式与交互 |
| [experiments/](experiments/) | 综合评测、消融实验与旧版对照 |
| [bench/](bench/) | 合成题目、逐条回答、指标与对照图表 |
| [tests/](tests/) | 单元测试 |
| [scripts/](scripts/) | 依赖安装、模型准备、浏览器与真实模型检查 |
| [docs/](docs/) | 评测报告与演示截图 |

以下命令都在仓库根目录运行。Python 子模块使用 `python -m 包名.模块名` 调用。

## 系统如何处理一轮对话

```mermaid
flowchart TD
  A[当前输入与最近对话] --> B[模型解析意图和候选字段]
  B --> C[更新当前任务与限制]
  B --> D[校验明确的日程或个人事实]
  D --> E[(SQLite 长期记忆)]
  E --> F[过滤过期与休眠记录]
  F --> G[关键词、实体和向量召回]
  F --> H[兴趣排序与反思]
  C --> I[组装回答上下文]
  G --> I
  H --> I
  I --> J[本地模型生成建议]
  D --> K[程序核对时间冲突]
```

- **短期记忆**。按会话读取最近 12 轮。输入受上下文预算限制。关联事实已经变化时跳过失效轮次，避免整段历史一起丢失。实现见 [conversation.py](shiyi/conversation.py)。
- **工作记忆**。模型判断延续、换题或确认安排，提取需要增加和撤销的条件。程序校验用户原话并合并到会话状态，保存在每轮的 trace 中。实现见 [working.py](shiyi/working.py) 和 [planner.py](shiyi/planner.py)。
- **长期记忆**。常用属性存在 facts 表，开放属性保存在 memories 表。检索结合实体、词面重合与 BGE 余弦相似度。默认向量阈值 0.45，最多保留与最高分相差 0.07 以内的前三项。见 [vectors.py](shiyi/vectors.py)、[retrieval.py](shiyi/retrieval.py)。
- **遗忘和反思**。部分字段按半衰期衰减，近期使用会延长保留时间。保留分不超过 0.25 的记录进入休眠。日程到期单独处理。反思需至少三条去重证据，推测与原始事实分开。见 [lifecycle.py](shiyi/lifecycle.py)、[reflection.py](shiyi/reflection.py)。
- **兴趣排序**。已决定的活动提供较弱证据，参与按不同日期计数，近期评价影响分数。计划、实际参与、明确喜好分开处理。权重是手工设定的启发式参数，详见 [interests.py](shiyi/interests.py)。

## 在 Windows 上运行

实测环境为 Windows x64、Python 3.13.5、PowerShell 7、RTX 4060 Laptop 8 GB。准备 Git、[uv](https://docs.astral.sh/uv/) 和支持 CUDA 12.4 的 NVIDIA 驱动。首次下载需要联网，模型、动态库和解压文件建议预留 8 GB 以上空间。脚本会检查文件 SHA-256。

```powershell
git clone https://github.com/Yusheng0420/shiyi-memory-agent.git
Set-Location shiyi-memory-agent
./scripts/setup_vectors.ps1
./scripts/setup_runtime.ps1
./.venv/Scripts/python.exe -X utf8 launch.py
```

默认网页地址为 [127.0.0.1:18731](http://127.0.0.1:18731/)，模型服务端口为 18135。后续可双击“启动拾忆.cmd”。按 Ctrl+C 停止启动器及其启动的模型进程。也可以使用 `./scripts/run.ps1 -Web`。

[config.py](shiyi/config.py) 默认从仓库同级的 `tmp/q35` 读取 `model.gguf` 和 `server/llama-server.exe`。自定义路径时，给 setup_runtime.ps1 传入 -Runtime，并将环境变量 MEMORY_AGENT_RUNTIME 设为相同的绝对路径。运行库下载脚本仅面向 Windows x64。模型上下文上限 8192，单槽推理，关闭思考模式。

聊天记录和记忆以明文保存在本机的 memory.sqlite3。默认网页供单人本机使用，没有多用户认证，请勿向公网开放。关闭自动记忆仍会保存聊天。删除会话与清除长期记忆是独立操作。仓库中的示例与评测均使用合成资料。

## 怎么验证

无需下载模型时，用 Python 直接运行 `python -m experiments.summarize_bench` 核对仓库中已保存的实验结果。完整复跑时保持模型服务开启，另开一个 PowerShell 窗口。

```powershell
$py = "./.venv/Scripts/python.exe"
& $py -X utf8 -m unittest -q
& $py -X utf8 -m experiments.benchmark
& $py -X utf8 -m experiments.benchmark_chat
& $py -X utf8 -m experiments.benchmark_unseen
& $py -X utf8 -m experiments.summarize_bench
```

复跑会更新 bench 下的相应结果。各场景使用内存数据库，不需要个人聊天文件。额外的界面测试需要本机 Chrome 和 Playwright，可在项目虚拟环境中安装 playwright 后运行 `python -m scripts.check_layers_browser`。

## 实验结果

同一批 100 个合成场景，每组各回答一次。每个任务 20 例，表中数字为严格匹配的题数。为了单独观察组件贡献，短答测试统一限制最近两轮，使用相同提示与评分方式。网页服务另做集成评测。

| 逐步启用的组件 | 资料 | 更正 | 到期 | 近期上下文 | 早期限制 | 总分 | 平均耗时 | 平均总 token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A 仅模型 | 0 | 0 | 20 | 0 | 0 | 20 | 144.0 ms | 60.3 |
| B 加短期对话 | 0 | 0 | 20 | 20 | 0 | 40 | 167.5 ms | 68.7 |
| C 加向量检索 | 20 | 20 | 0 | 20 | 0 | 60 | 183.7 ms | 77.9 |
| D 加生命周期过滤 | 20 | 20 | 20 | 20 | 0 | 80 | 185.2 ms | 76.1 |
| E 加工作记忆 | 20 | 20 | 20 | 20 | 15 | 95 | 384.7 ms | 154.6 |

C 组把过期讲座当成当前安排。A、B 两组没有读取日程，统一回答未知，在这道负例上也得分。E 组错的五题都是距离上限，模型多输出了“最多”两个字。我们保留原始严格评分。加入工作记忆后，每题平均多耗时约 200 毫秒，部分开销来自额外的结构化提取。

网页后端在同一开发集上从 78/100 提升到 100/100。另写的 12 条新问法命中 9 条，其中资料问答 6/6，对话回忆 3/6。后者仍会在换一种说法后丢失上文。

更多结果见 [实验报告](docs/evaluation.md)、[逐题输入](bench/cases.json)、[500 条原始结果](bench/runs.jsonl) 和 [两版多轮对话](bench/layers_comparison.html)。HTML 请下载后在浏览器中打开。场景由少量模板变换得到，结果只反映这些任务上的表现。

## 参考资料与许可

仓库不包含第三方模型权重或编译好的运行库。下载并使用时遵守各自的许可条款。

| 来源 | 用途 | 许可 |
| --- | --- | --- |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)、[Unsloth GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) | 本地文本推理，Q4_K_M | Apache-2.0 |
| [BGE-small-zh-v1.5](https://huggingface.co/BAAI/bge-small-zh-v1.5)、[Xenova ONNX](https://huggingface.co/Xenova/bge-small-zh-v1.5) | 中文检索，量化 ONNX | MIT |
| [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13800) | Windows CUDA 推理服务 | MIT，CUDA 组件另适用 [NVIDIA 条款](https://docs.nvidia.com/cuda/eula/index.html) |
| [NumPy](https://github.com/numpy/numpy)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[Tokenizers](https://github.com/huggingface/tokenizers) | 向量计算、编码器推理、分词 | BSD-3-Clause、MIT、Apache-2.0 |
| [Playwright](https://github.com/microsoft/playwright-python) | 可选浏览器测试 | Apache-2.0 |

设计参考包括 [Generative Agents](https://arxiv.org/abs/2304.03442) 的记忆与反思、[Mem0](https://github.com/mem0ai/mem0)（Apache-2.0）的记忆管理、[Graphiti](https://github.com/getzep/graphiti)（Apache-2.0）的多路排名融合，以及 [LangChain](https://github.com/langchain-ai/langchain)（MIT）的时间加权检索思路。
