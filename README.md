# AiDir.Cut studio 2.2 R2.1

Windows 本地 AI 剪辑工作台。首次部署请选择 Premiere、剪映或同时安装。双版本下，从 Agent 对话启动新剪辑时，若未指定目标，先询问生成 Premiere 工程还是剪映工程。仅预览时不写入宿主。

## 安装

将以下指令发给本机 Agent 即可开始部署。

> 请克隆 https://github.com/zumaczw/AiDir.Cut-studio 到独立目录，读取根目录 SKILL.md，先询问安装 Premiere、剪映还是两者，再执行安装并验证模型、Agent 连接和工作台。

仓库直接提供 Skill 文件树。bridge22 目录内含固定版本的剪辑桥接源码，安装时校验并复制到独立工具目录。模型和媒体工具按安装流程下载。仓库不含用户项目。

## R2 交付说明

本版采用适配 Premiere 25.2 的多轨 XML。旧 CEP 的 TIMELINE2 回执放在对应的 PR-批次目录中命名为 read.tsv 后可核验音视频轨道。旧 CEP 的 SRT 需要在 Premiere 单独导入并从时间轴起点附加。既有扩展保持不变可使用 -NoAdobeChanges。

剪映保存后若正文不可读，在「导演调度」展开项目，选择「人工字幕复核」。退出剪映测试工程后，仅对照客户端输入需要保留的分镜字幕。功能从最近工作台版本构建独立时间线，复用已登记原片，不会推断未确认的人工剪点或特效。保留旧时间线。仅在工程索引和布局可读时启用。

下文为前一版通用说明。

# AiDir.Cut studio 2.2 R1 隔离验收版

首次安装先选宿主。要保留现有 Adobe 环境，请使用 Install.cmd -Agent codex -Edition both -NoAdobeChanges -Port 29272 并提供 -DraftRoot 指向单独的空草稿目录。使用发起部署的 Agent 标识，确保端口及前一个端口均未占用。双版首次不自动写入，选择剪映目标后首剪建稿。

剪映回读仅适用于能读取的草稿。保存并退出工程后核对变更，出现冲突保留原稿。支持已登记素材、连续主轨的可追溯拆分、重排、0.25 到 4 倍恒速、部分线性关键帧以及字幕分段。跨镜字幕会按镜头边界切分。原生特效、曲线变速、倒放和未知素材不能保证还原，保留原时间线并另建时间线核对。

PR 交接使用 30 fps 多轨 XML 与 SRT。新面板选择「导入多轨」后可在导演调度里刷新回执，核对轨道、原路径、源入点、时间线进出点和字幕轨创建状态。旧面板手动导入无自动回执。回执无法证明画面、声道、特效一致。

Start-Director.cmd 可手动恢复。Login-Recovery.ps1 默认只显示当前登录恢复状态。用户明确启用时才传 -Action Enable。撤销时传 -Action Disable。-Simulate 仅测试当前目录 lab 下的快捷方式。回退前先停用对应快捷方式，保留新目录，另用旧版启动器。勿将源码包覆盖到正在使用的工作台。

# AiDir.Cut studio 2.2 本地预览版

在独立目录解压，运行 Install.cmd -Agent codex（换成发起部署的 Agent 标识）。提示时选 1 PR 含原生面板、2 剪映、3 双版。可指定 -Port 20842 避免与旧版冲突。-PlanOnly 只核对选择。-DraftRoot 指向已存在的草稿目录，隔离验证应使用空目录。安装需另下载运行时与模型。

双版先在导演调度选择目标。剪映目标首剪成功自动写一份新草稿，后续修改手动同步。仅预览不写入。PR 目前交接 30fps 多轨 XML + SRT，字幕另附，动效及音频需导入后核对。检测到已有扩展时保留。已有 PR 环境可加 -NoAdobeChanges，仅安装工作台和文件交接。新配套 CEP 使用「导入多轨」选择 sequence.xml。原面板可手动导入 XML 和字幕。真实 Premiere 导入尚未验证。

回退时关闭新版服务，使用原目录原启动器。保留新建草稿及项目，勿用源码备份覆盖数据。下文为旧版说明，冲突时以本节及新版 SKILL.md 为准。

# AiDir.Cut studio

面向 Windows 的 Agent 视频剪辑 Skill。支持从导演方案、脚本、直连素材或参考片开始创作，在工作台完成分镜、选片、画布编排、多轨预览、字幕、旁白与包装。同步剪映前需用户明确确认。保持素材原路径，不调用剪映内部 Agent。

## 安装

把整个仓库放在 Agent 可读写的独立 Skill 目录 aidir-cut-studiojy 中，入口为根目录 SKILL.md。支持 Windows 10/11 x64，需可联网的 PowerShell、系统 curl.exe、可用的 Agent。首次安装建议预留至少 50 GB 可用空间（自动选盘筛选下限为 35 GiB，包含 CUDA 运行库和缓存的实测目录约 40.6 GB）。无需预装 Python、Git、FFmpeg 或模型。

    .\Install.cmd -Agent codex

将 codex 换为实际安装者。安装器在可写固定盘中优先选非系统盘，分配此实例独占的 AiDir.Cut 数据目录。-DataRoot 可指定空目录，-Port 可更换工作台端口（项目服务使用前一端口），-Device cpu 可强制 CPU。默认使用 18841、18842。已有实例占用时不覆盖，另选端口。首次安装下载量约 7–11 GB，速度受网络影响。断线后在同一目录重跑原命令，复用校验通过的缓存。-BindOnly 完成安装、模型验证和绑定，暂不启动。

安装器下载独立 uv 和 Python 3.12、固定版本的[剪辑函数](https://github.com/Jamesczw/AICut-Dir.PR/tree/3f87518e904a35cced3f25f9ecba77b8960d1958/bridge)、FFmpeg、FFprobe、Chinese CLIP、MediaPipe Pose Lite、Vosk 中文完整版和 Qwen3-TTS 1.7B Base。Qwen 的大权重优先使用 ModelScope，备用源为 Hugging Face。PyTorch 安装包优先使用上海交大镜像，备用源为 PyTorch 官方，均核对原始 SHA-256。模型和二进制包的来源与校验值见 bootstrap.py、models.json 和 Install.ps1。驱动支持时选 CUDA 12.8，否则使用 CPU，CPU 合成明显较慢。首次自检加载权重，不生成语音。实际配音需要授权样声。安装程序不改系统 PATH、不装显卡驱动和 Premiere 扩展。第三方代码、模型和服务各有许可和使用条件。

后续双击 Start-Director.cmd，访问 http://127.0.0.1:18842/ 。工具路径和端口记录在 app/wip/installation.json，状态见「设置与连接」。登录、账户权限和 ACP 适配器由安装方提供。首次部署也安装便携版 Node、Remotion 与 Chrome Headless Shell。使用 Remotion 前请核对其许可条件。Install.cmd 和 Start-Director.cmd 仅在本次子进程采用 RemoteSigned，不修改系统策略。外部服务由用户单独授权。

## 可选能力与数据

- 剪映草稿需要本机剪映专业版。同步前设置 AICUT_DRAFTS 为实际草稿根目录，核对版本、写入权限与备份。受保护或不可识别的工程不能保证回读。原片不随工程复制。
- 项目与运行数据位于 app/.stories、app/wip、AI-Cut-Director-Studio/work。升级前备份这些目录，请勿上传私有素材或运行目录。发布版本不含演示工程。
- 核心工作区基于 Slatehand 修改，新增 Agent 工作流、剪辑、画布、媒体分析、剪映交付和本地部署。原项目及第三方权利声明见 LICENSE、THIRD_PARTY_NOTICES.md 与 app/web/third_party。依赖和模型分别适用各自的许可。
