# 第 9 章 · 从看懂图到独立搭图

[回到上机步骤](README.md) · [林子雨老师第 9 章 PDF](https://dblab.xmu.edu.cn/wp-content/uploads/2026/09/%E7%AC%AC9%E7%AB%A0-%E6%99%BA%E8%83%BD%E4%BD%93%E5%BC%80%E5%8F%91%E6%A1%86%E6%9E%B6LangGraph-%E6%9E%97%E5%AD%90%E9%9B%A8-AI%E7%BC%96%E7%A8%8B%E4%B8%8E%E6%99%BA%E8%83%BD%E4%BD%93%E5%BC%80%E5%8F%91.pdf) · [教材配套 Python 代码](https://dblab.xmu.edu.cn/blog/6734/)

以下页码按 127 页 PDF 阅读器计。左两列归纳课件，右列是自拟验收办法。班级主页只列出实验 6 的主题，具体提交格式以实验手册为准。

| 页码 | 学习内容与课件任务 | 用什么证明自己会做 |
|---|---|---|
| 7–16 | 从顺序链到图。图可以分支、回到前一节点，也能暂停等待人 | 画出“检索→起草→复核或直接定稿”，解释何时用简单链就够 |
| 18–21 | 状态记数据，节点做计算，边选下一步 | 指出问题、草稿、复核标记分别在哪一步写入和读取 |
| 23–29 | `state_node_edge.py` 用关键词分类再回复 | 换问题，打印分类结果和回复，确认前一步的更新流到下一步 |
| 32–40 | `two_edges.py` 区分知识和计算；`three_edges.py` 增加情绪判断 | 同时包含投诉和算式时先处理情绪，解释路由优先级 |
| 41–48 | `llm_intent.py` 让模型分类；`condition_edge_cycle.py` 让模糊问题回到检查节点 | 非法标签走默认分支；问题变清楚或追问满 3 次就退出 |
| 50–55 | `langgraph_toolnode_demo.py` 查询通知、计算成绩 | 从消息里找工具名、参数、实际结果和模型总结 |
| 57–69 | 消息历史、自定义课程字段、内存与 SQLite 检查点、状态回看 | 同 ID 可续接；新 ID 不串话；重启后比较两种存储 |
| 72–82 | `course-agent.py` 规则版课程助教，教师复核 | 普通问题一次结束，特殊问题首次暂停，恢复后看教师修订生效 |
| 83–101 | 向量检索和生成，用本地资料建立索引 | 展示命中的材料片段，再逐句核对答案 |
| 102–110 | 在 RAG 图接回人工审核 | 让复核人同时看到问题、证据和草稿，验证可以改稿 |
| 111–120 | 从本地脚本到线上服务 | 说明状态放哪里、谁能审核、请求超时怎么处理、如何回滚 |

## 先写最小图

可以把这段独立存成 `mini.py` 运行。把输入换成“请计算 2+3”再跑一次。此处只练分流，计算分支提示下一步，不会执行任意表达式。

```python
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict, total=False):
    question: str
    intent: str
    answer: str

def classify(s):
    return {"intent": "calc" if "计算" in s["question"] else "qa"}

g = StateGraph(State)
g.add_node("classify", classify)
g.add_node("calc", lambda s: {"answer": "转计算工具"})
g.add_node("qa", lambda s: {"answer": "转知识问答"})
g.add_edge(START, "classify")
g.add_conditional_edges("classify", lambda s: s["intent"], {"calc": "calc", "qa": "qa"})
for name in ("calc", "qa"):
    g.add_edge(name, END)
app = g.compile()
print(app.invoke({"question": "什么是状态？"}))
```

**改成三路**。先注册 `empathy` 节点并连到 `END`。分类时优先识别投诉，再判断计算，其他走问答。最后在条件映射中补上 `"empathy": "empathy"`。漏改映射会让返回值找不到目标。若分类来自模型，先去空白、限定标签集合，非法输出回到默认路由。

**改成循环**。检查节点根据当前问题和 `count` 决定下一步。追问节点取得补充文本后更新问题，同时把 `count` 加一，再连回检查节点。若一直读取同一问题，循环只会重复。业务上限决定何时放弃，图的 `recursion_limit` 用作最后保护。

## 用一条补考问题读懂状态

| 到达的节点 | 本次更新的字段 | 下一个动作 |
|---|---|---|
| `classify` | `topic="补考"`，`needs_review=True` | 先保留原问题，再找依据 |
| `retrieve` | `docs` 包含模拟规则 | 传给起草节点 |
| `compose` | `draft` 保存草稿 | 条件边读复核标记，进入 `review` |
| `review` | `interrupt(payload)` 首次暂停，恢复后写入 `decision` | 等待外部给意见，同一 ID 继续 |
| `finish` | `answer` 采用修改稿或通过的原稿，驳回时不给出草稿 | 到达 `END` |

[本地实现](assistant_graph.py) 中的节点只返回变化字段。普通字段默认覆盖；`logs: Annotated[list[str], add]` 把每步日志拼起来，每次只返回新增项。`MessagesState` 的消息按 ID 合并，新增消息追加，同 ID 可更新。把完整历史反复当增量传入会有重复风险。

调试时先查最后一个正确节点。下面的变量对应 `assistant_graph.py` 中编译好的 `app` 与配置 `cfg`，在 SQLite 连接打开期间使用。

```python
snapshot = app.get_state(cfg)
print(snapshot.next)                     # 暂停时查看下一节点
print(snapshot.values.get("logs"))       # 查实际走过的路径
for step in app.get_state_history(cfg):
    print(step.next)                     # 最近的快照在前
```

- `invoke` 返回这次运行的结果。想观察每步，可对新输入改用 `app.stream(data, cfg, stream_mode="updates")`。`values` 看完整状态，`messages` 可看模型消息片段和元数据。
- `compile(checkpointer=...)` 负责接入检查点。`InMemorySaver` 只在实例存活时有效；`SqliteSaver` 跨进程需同一文件、同一线程且图结构兼容。用户资料等长期信息应单独按身份管理。
- 外部检测 `__interrupt__` 后，调用 `app.invoke(Command(resume={"approved": True}), cfg)`。恢复会重新进入被中断的节点，暂停前避免发送通知、扣费或重复写表。`thread_id` 用于定位状态，不能证明审核人身份。

参考 [LangGraph 中断与恢复](https://docs.langchain.com/oss/python/langgraph/interrupts) 和[检查点与线程](https://docs.langchain.com/oss/python/langgraph/persistence)。

## 分清两种“回去再跑”

```mermaid
flowchart LR
    H([用户]) --> A[agent]
    A -->|返回 tool_calls| T[ToolNode]
    T -->|ToolMessage| A
    A -->|已有最终回复| Z([END])
```

[工具练习](tool_loop.py) 中，`@tool` 的类型和说明告诉模型工具如何使用。`bind_tools` 提供可选工具，模型生成调用请求，`tools_condition` 检查最后一条 AI 消息；`ToolNode` 执行并把结果写回。模型再读一遍结果，才可给出自然语言总结。核对 `tool_call_id` 与请求 ID 能确定结果属于哪次调用。详见[工具文档](https://docs.langchain.com/oss/python/langchain/tools)。

**自测** · 如果模型直接说“91.0”，算成功调用吗？不能仅凭数值认定。要看到 `ai(tool_calls) → tool(91.0) → ai`。如果是人工复核，则需要外部恢复指令，不能让模型自己循环批准。

## 高级版 · 从规则检索升级到 RAG

RAG 即检索增强生成。把可更新的事实放在知识库，先找材料再组织回答。检查点保存某个会话的进度，向量库存放可搜索的资料，两者用途不同。

课件方案采用本地 Ollama，下面的原配套脚本在[老师的代码页第 9.7 节](https://dblab.xmu.edu.cn/blog/6734/)。本仓库默认使用轻量关键词检索，**没有打包模型、向量库或老师的脚本**。仅在需要复现该节且设备允许时准备以下组件。

```powershell
ollama list
ollama pull gemma4:e4b
ollama pull nomic-embed-text
& $py -m pip install langchain-ollama langchain-chroma chromadb langchain-text-splitters
```

1. 服务未运行时先在另一终端执行 `ollama serve`。聊天模型写答案，嵌入模型把文本转成向量。模型下载可能很大。
2. **离线建库**。准备 UTF-8 的 `course_docs_sample.txt`，参考 `build_vector_db_ollama.py` 切成带来源编号的文本块。课件示例块长 120、重叠 20，用嵌入模型编码并写入 Chroma。
3. **在线查询**。参考 `course_agent_ollama_rag.py`，用相同嵌入模型、目录和集合名查最相似的 3 块。看命中材料能否支持回答。即使返回 3 条，也可能全部无关。
4. **受控生成**。只把问题和相关材料交给回答模型，要求指出依据，缺证据就说明不足。腾讯云可替换生成环节，仍需单独准备嵌入和检索组件。
5. **人工复核**。参考 `course_agent_ollama_rag_review.py`，生成后按风险分流。拿普通作业、成绩申诉、资料外问题各跑一次。记录命中片段、路由、审核结果和最终答复。

**如果题目要求部署**，先固定 Python 版本和配置，用 FastAPI 或 Flask 提供提问和恢复接口；再接持久化检查点、离线索引更新与线上检索，给外部调用设置超时和降级。审核入口验证身份与事项归属，日志脱敏，观察延迟、失败率和恢复成功率，最后在测试环境验证容器及回滚流程。调用云 API 本身只完成模型接入。
