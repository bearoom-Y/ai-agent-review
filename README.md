# AI 编程与智能体开发 · TRAE 上机复习

**先跑通一条普通问答，再用补考问题演示暂停与恢复。** 能说清两条路径为什么不同，再接模型、加工具。按 2026 秋季[班级进度表](https://dblab.xmu.edu.cn/post/ai-programming-agent-2026/)，12 月 18 日安排综合案例开发。下列练习用于复习，具体题目、可携带资料和联网规则看现场通知。

| 剩余时间 | 建议动作 | 完成标志 |
|---|---|---|
| 5 分钟 | 读下面的流程，跑离线示例 | 说出分支条件和最终答案来源 |
| 15 分钟 | [第 9 章逐页导读、代码与自测](LANGGRAPH.md) | 能改一个分支，能解释工具为什么要回到模型 |
| 30 分钟 | [九章速记、六次实验、TRAE 提示词](COURSE.md)，再做云端验证 | 能按题目从空目录搭建并验收 |

## 1 · 在 TRAE 打开这个文件夹

Windows 下选择含 `requirements.txt` 的项目根目录，打开 **PowerShell** 终端。本机已经准备好 `.venv` 时直接跳到第二段。新电脑从 GitHub 的 Code 菜单复制 HTTPS 地址，用 `git clone 仓库地址` 获取项目，进入项目目录后执行一次以下命令。使用 Python 3.13 的环境已做离线验证。

```powershell
python --version
git --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

在 TRAE 选择当前项目的 `.venv\Scripts\python.exe` 作为解释器。终端可直接指定解释器，免去激活脚本。每次新开 PowerShell 先重新设置 `$py`。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m unittest -v
& $py assistant_graph.py "作业怎么交？"
& $py assistant_graph.py "食堂几点开门？"
& $py tool_loop.py
```

依次应看到测试通过、模拟平台与回执、材料不足、`human → ai → tool → ai` 和 **91.0**。工具题使用课件示例权重。输入题目时不要使用真实姓名、成绩、学号等个人信息。

## 2 · 用两次命令复现人工审核

```mermaid
flowchart LR
    A([START]) --> B[分类] --> C[检索材料] --> D[起草]
    D -->|普通| F[定稿]
    D -->|需复核| E[暂停并等待教师]
    E -->|同一线程恢复| F
    F --> G([END])
```

```powershell
& $py assistant_graph.py "我想申请补考" --thread case01
& $py assistant_graph.py --thread case01 --resume edit --text "请先向任课教师核实申请材料。"
```

第一条只显示待审草稿。第二条模拟教师修改，输出应与 `--text` 相同。也可另开案例试 `--resume approve` 采用原稿或 `--resume reject` 拒绝。每次新问题用新 ID，恢复用原 ID。关闭终端后仍可恢复，需保留本地 `practice.sqlite` 并重设 `$py`。这是单机角色模拟，没有用户鉴权。

**改题时去哪里找** · [assistant_graph.py](assistant_graph.py) 的 `RULES` 换资料，`classify` 改分类和复核条件，`retrieve` 改检索，`compose` 改草稿，`finish` 决定如何处理教师意见。当前是关键词匹配，遇到措辞变化可能漏判。它不具备语义检索能力，向量版见[高级练习](LANGGRAPH.md)。[tool_loop.py](tool_loop.py) 是另一张图，离线用预设消息模拟模型选择，工具函数和图是真实执行的。

## 3 · 接腾讯云 TokenHub

老师 12 月 9 日考前材料第 1–7 页讲的是调用托管模型 API。模型运行在腾讯云，本机运行 Python 工作流。TRAE 用来写代码的模型配置与 Python 应用的 Key 分开管理。

1. 在 [TokenHub 模型广场](https://console.cloud.tencent.com/tokenhub/models) 登录，按页面要求实名认证并开通。核对可领取的模型额度、有效期和余额。
2. 进入“快速接入”，新建 API Key，按讲义选择 `deepseek-v4-pro`，勾选“仅使用免费额度”。若没有该选项或余额不明，先用离线模式。脚本自身不能限制账单。
3. 在下面第一行创建本地配置后，**用编辑器**打开 `.env`，只把自己的 Key 填在 `TOKENHUB_API_KEY=` 后面，保存。不要把 Key 发给 AI、写进命令行或放进截图。`.env.example` 保持空密钥。
4. 确认选定模型的 API 标识与 `TOKENHUB_MODEL` 一致。讲义第 5 页的 HTTP POST 地址为 `https://tokenhub.tencentmaas.com/v1/chat/completions`，SDK 的 `base_url` 只写到 `/v1`。参考[腾讯云 DeepSeek 调用说明](https://cloud.tencent.com/document/product/1823/132248)。

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
git check-ignore -v .env
```

**填好后逐条执行**，每条都可能消耗额度，工具循环可能多次请求。只用模拟问题，联网会把问题和相关练习材料发给模型。

```powershell
& $py cloud.py
& $py assistant_graph.py "作业提交后要检查什么？" --cloud
& $py tool_loop.py --cloud --ask "请调用 notice 查询实验报告通知。"
```

第一条用 OpenAI SDK 验证能否收到非空文本。第二条用 LangChain 提示词链起草，没命中材料就跳过模型。第三条让模型自主选工具，看到 `tool` 消息才能证明工具执行过。可在 [cloud.py](cloud.py) 查看接入代码。此处用讲义模型并关闭其思考模式，切换其他模型时核对工具支持和参数。

## 4 · 卡住时先定位哪一层

| 现象 | 先做什么 |
|---|---|
| 找不到模块、运行按钮与终端结果不同 | `& $py -c "import sys; print(sys.executable)"`，用同一个解释器跑 `-m pip check` 和安装命令 |
| 缺 Key、401 / 403 | 检查 `.env` 真实扩展名、Key 所属平台与模型权限；只看是否已填，不打印值 |
| 400 / 404 | 对照控制台查模型 ID、接口路径、工具参数。先单独跑 `cloud.py` |
| 429、超时或额度不足 | 看频率限制、网络和余额，停止循环请求；改跑离线版 |
| 只看到待复核 | 这是预期中断。使用同一数据库、原 ID 和 `--resume`，不要重发问题 |
| 路由报错、循环过深 | 对照条件返回值与映射键，查有没有退出分支，检查计数是否更新 |
| 工具没执行 | 查 `bind_tools`、工具说明、最后一条 AI 消息的 `tool_calls` 和模型支持情况 |

## 5 · 留下可复现的提交

先看 `git status --short`，只添加自己改过的文件。下面以改动主图和测试为例。已配置远程且在自己的练习分支时可推送。

```powershell
& $py -m unittest -v
git add assistant_graph.py test_review.py
git diff --cached
git commit -m "补充助教路由及回归测试"
git push -u origin HEAD
```

检查暂存区不含 `.env`、数据库、虚拟环境、截图或密钥。若 Key 已泄露，及时到控制台撤销并重建。GitHub 保存代码和说明，换机仍需本地配置环境与 Key。

资料入口 · [课程教材及实验手册下载区](https://dblab.xmu.edu.cn/post/ai-programming-agent/) · [老师的代码和提示词](https://dblab.xmu.edu.cn/blog/6701/) · [第 9 章原课件](https://dblab.xmu.edu.cn/wp-content/uploads/2026/09/%E7%AC%AC9%E7%AB%A0-%E6%99%BA%E8%83%BD%E4%BD%93%E5%BC%80%E5%8F%91%E6%A1%86%E6%9E%B6LangGraph-%E6%9E%97%E5%AD%90%E9%9B%A8-AI%E7%BC%96%E7%A8%8B%E4%B8%8E%E6%99%BA%E8%83%BD%E4%BD%93%E5%BC%80%E5%8F%91.pdf)。本仓库为独立整理的复习笔记与练习，不含原 PDF 或账户资料。
