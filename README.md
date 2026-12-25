![Usage Lens · 星澜项目封面](docs/cover.png)

# Usage Lens · 星澜

面向**新版 CodeArts（码道）桌面端**的独立、本机只读用量监控面板。把本机已有的 Token 记录整理成可看、可查、可筛选的桌面仪表盘。

[完整使用说明](docs/USER-GUIDE.md) · [English quick start](README.en.md) · [变更记录](CHANGELOG.md) · [贡献与反馈](CONTRIBUTING.md) · [MIT License](LICENSE)

> v0.3.1 发布候选 · [MIT License](LICENSE)。这是独立实现的本地用量观测器，非官方产品。

![浅雾主题 · 纯合成数据预览](docs/preview-light.png)
<details>
<summary>暗夜主题和紧凑布局（同样为纯合成数据）</summary>

![暗夜主题](docs/preview-dark.png)
![紧凑布局](docs/preview-compact.png)
</details>

图片使用仓库内虚构日志，通过与实际 GUI 共用的矢量布局渲染，不是用户桌面截图，不包含任何真实会话数据。

## 能做什么

- 本地日志的输入、输出、总 Token、推理、缓存命中、缓存创建及命中率，带字段覆盖提示。
- 模型标签分组、每日用量趋势、最近 200 条响应、时间范围、模型标签搜索。
- 浅雾、暗夜主题；自适应窗口与导航；每 10 秒自动刷新。
- 追加前校验已提交日志前缀，再仅解析新尾部。无变化时复用内存数据，避免重复日志读取。
- 独立演示模式，使用仓库内虚构样例，不访问真实码道日志。

本工具不显示官方额度余额、不能恢复缓存额度、不发起上下文压缩，也不能确认真实服务端路由或计费。

## 运行要求

- Windows 10/11，已验证 Windows 本机；其他系统暂未完整测试。
- Python **3.11 或更高版本**和 Tkinter（标准库）。Windows 官方 Python 安装通常带 Tkinter。
- 正常运行没有第三方 Python 依赖，无需安装 VS Code 插件，不需要管理员权限。
- Pillow 9.1+ 仅是重新生成合成预览时的可选开发依赖，用户正常使用不需要它。

## 开始使用

第一次使用推荐阅读 [图文使用说明](docs/USER-GUIDE.md)，先打开纯合成演示熟悉界面。

将目录解压或保存到本机，双击：

| 入口 | 功能 |
| --- | --- |
| Start-Usage-Lens.cmd | 查看本机新版码道日志已有用量 |
| Start-Demo.cmd | 查看纯合成演示，不读本机真实日志 |
| Test.cmd | 执行自动测试与合成数据 GUI 测试 |

命令行入口（从项目根目录运行）：

    python -m codearts_usage
    python -m codearts_usage --demo
    python -m codearts_usage --demo --snapshot

默认只读当前用户主目录下的 .codearts/kernel/sessions 内 JSONL。自定义本地日志目录：

    python -m codearts_usage --root PATH_TO_SESSIONS

--root 与 --demo 互斥。真实数据聚合诊断只返回统计和经过过滤的模型标签，仍属于私人数据，请不要直接公开其输出。

快捷键：Ctrl+1~4 切换页面，Ctrl+T 切换主题，Ctrl+R 手动全量刷新，Ctrl+F 筛选模型。

## 数据兼容性与统计口径

适配的是**新版桌面端 JSONL**，读取本机已写入的 token_usage 和 model_ref 等结构化字段。当前未适配旧版 CodeArts Agent 的 opencode.db 数据源、其他厂商客户端、云端 API 或官方计费系统。

| 指标 | 本地日志字段（主要名称） |
| --- | --- |
| 输入 / 输出 / 总量 | prompt_tokens / completion_tokens / total_tokens |
| 推理 | reasoning_tokens |
| 缓存命中 | cached_tokens、兼容别名 |
| 缓存创建 | cache_creation_input_tokens、cache_write_tokens 等明确字段 |
| 模型 / 供应方 | model_ref 的 model_id / provider_id |

只统计存在且有效的数值字段。横线表示缺失，0 表示实际记录为零，星号表示部分覆盖。大数在窄卡片上可能显示约数，详情表保留精确整数。

总量使用日志原字段：已验证的新版日志记录中总量 = 输入 + 输出，推理包含于输出，缓存命中包含于输入，不重复相加。缓存命中率仅用具备有效配对的 cached_tokens / prompt_tokens 样本。请求数是未标记为合成的助手记录，不等于官方计费请求数。模型与供应方只是本地日志标签，不证明真实后端路由。字段缺失时不会猜测缓存创建、积分、上下文占用或压缩行为；max_tokens 含义未确认。

同会话内按记录 ID 合并正文/索引，更新版本优先、同版本完整记录优先。发生冲突时不把旧值拼入新版记录。日期范围以本地时间为准，今日和滚动范围不包含未来时间记录。

## 可靠性与隐私

- 只在选定日志根目录内扫描 JSONL，并校验解析后的路径；不向码道写入数据。
- 只保留数字用量、时间、过滤后的模型标签及用于内存去重的标识。不输出或持久保存对话正文、提示词、工具输入/输出、推理正文或凭据。日志行仅为提取元数据而在本机内存中解析。
- 无网络请求、遥测、数据上传、自动更新或服务端 API。不安装服务，不更改系统设置。
- 积累的元数据只在进程内缓存；关闭窗口即停止监控。手动刷新会重读源文件。正常自动刷新可复用未变化文件；追加时流式 SHA-256 核对已消费前缀，随后解析新尾部（诊断分别统计解析和前缀校验字节）。轮转、截断、重写后重读。
- 同大小且 mtime 被刻意保留的改写最迟在周期性全量校验或手动刷新时发现。并发追加可能延后一次刷新；不稳定文件保留可用旧快照并提示。
- 单行超过 32 MiB 或损坏时跳过，正在写入的末行后续重试。未知的日志格式变化可能使部分指标不可用。
- 模型标签过滤是防护措施，不保证任意用户自定义标签完全没有隐私信息。反馈问题应使用演示模式，不要发布真实日志、输出、数据库、截图、账号或凭据。

## 测试与开发

全部自动测试使用临时虚构日志，发布候选的示例也是纯虚构数据。双击 Test.cmd，或者：

    python -B -m unittest discover -s tests -v
    python -B -m codearts_usage --demo --snapshot
    python -B -m codearts_usage --demo --benchmark
    python -B -m codearts_usage --demo --smoke-ui

可选合成预览（需已有 Pillow 9.1+）：

    python -B -m codearts_usage --demo --preview

预览由 codearts_usage/visual.py 和 GUI 共用布局，渲染到 docs/ 三张 PNG；没有对桌面截图功能。原创项目封面另有 [SVG 源文件](docs/cover.svg) 和 [生成脚本](docs/render_cover.py)，已有 Pillow 时通过 python -B docs/render_cover.py 在本地重建封面 PNG，无需下载字体或素材。GitHub Actions 的 Windows CI 是手动触发配置，仅使用虚构数据，尚未在远端 CI 上实际执行。

## 常见问题

- **启动没有窗口**：先确认 Python 版本与 Tkinter 可用，再执行 Start-Usage-Lens.cmd --verify，用合成数据进行隐藏界面验证。
- **无用量**：确认正在使用新版码道，并且已经产生 JSONL 会话日志；诊断页也会显示源目录是否存在。
- **为什么缓存率或积分为空？** 本机记录可能没有该字段或有效配对，程序不会填零或猜测。
- **为何与官方积分/额度不同？** 这里只汇总本机记录，不是服务端账单或额度页面。
- **读数滞后**：日志可能仍在写入，等待下一次自动刷新或手动刷新。

发现问题请参考 [CONTRIBUTING.md](CONTRIBUTING.md)，使用合成日志重现。

## 项目结构

- codearts_usage/：数据层、GUI、共用绘图布局、CLI 和合成预览工具。
- tests/：单元及布局回归测试。
- examples/：纯虚构 JSONL 样例。
- docs/：合成渲染 PNG。
- .github/：问题反馈模板与可选手动 CI 工作流。
- Start-Usage-Lens.cmd / Start-Demo.cmd / Test.cmd：无安装 Windows 入口。

## 独立实现及许可证

Usage Lens 是独立实现，非华为、CodeArts 或 CodeArts Bar 官方产品，也不代表上述项目。界面受一般桌面工作台布局启发，未复用其他项目的源码、原始标志或截图资产。运行时使用 Python 标准库及 Tkinter；可选预览由 Pillow 生成，均不随本目录捆绑分发。

项目采用标准 [MIT License](LICENSE)。允许在保留版权及许可声明等条件下使用、复制、修改、发布、分发和再许可，按原样提供且不附带担保。正式许可条款以 LICENSE 为准。
