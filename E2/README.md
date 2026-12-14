# 印地语离线语音助手

2026 年实验室技术考核 E2。Vosk 小型印地语模型在本地识别语音，白名单解析器执行 14 类指令，eSpeak NG 合成本地语音回复。支持麦克风与扬声器，也支持题目允许的电脑音频文件模拟；运行时不使用云服务或 API 密钥。

本项目的实测平台为 Windows 电脑，不将本机结果称为树莓派性能。灯和风扇明确使用模拟状态，时间、日期查询与回复音量控制在本机执行。已有的 E1 工程保持在仓库根目录。

## 演示与实测

见约 46 秒的 [带输入语音与实际回复的演示视频](demo/hindi-assistant.mp4) 和 [完整会话记录](demo/session.json)。视频是实际离线运行的遥测回放，输入为标注的合成印地语音频，不冒充真人麦克风录制或桌面录屏。

![离线助手实际会话回放](demo/preview.gif)

14 条标准指令均正确执行；42 个标准、变声和噪声样本中正确执行 39 个，六个负样本均被拒绝。按真实速度回放标准语音时，话音结束到回复 WAV 就绪的 P95 为 575 ms，最慢约 577 ms。完整口径、原始数据和失败样本见 [性能报告](docs/PERFORMANCE.md)。

## 安装与运行

### 树莓派 4 或 5 与 Linux

推荐 64 位 Raspberry Pi OS、Python 3.11、USB 麦克风及可用扬声器；先在系统中配置好音频设备。以下安装步骤需要网络，安装完成后的助手流程不需要网络：

```bash
cd E2
sudo apt-get update
sudo apt-get install -y python3-venv espeak-ng libportaudio2
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_model.py
python -m assistant devices
python -m assistant listen
```

已下载模型压缩包时，可以完全离线安装模型：

```bash
python scripts/download_model.py --archive /path/to/vosk-model-small-hi-0.22.zip
```

安装器校验 SHA-256 后解压。启动助手时只读取明确的本地模型路径；模型缺失则报错，不会自动连接网络下载。首次安装模型约下载 44.5 MB，解压约 82.1 MB。部署与设备限制详见 [架构与部署](docs/ARCHITECTURE.md)。

### Windows

安装 Python 3.11 和 [eSpeak NG](https://github.com/espeak-ng/espeak-ng/releases/tag/1.52.0)，然后在 E2 目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/download_model.py
$env:E2_ESPEAK='C:\Program Files\eSpeak NG\espeak-ng.exe'
.\.venv\Scripts\python.exe -m assistant listen
```

当前开发电脑已在忽略的 `.local.json` 配置好本地环境，可从仓库根目录运行：

```powershell
.\E2\run.ps1 -Mode commands
.\E2\run.ps1 -Mode devices
.\E2\run.ps1 -Mode listen
.\E2\run.ps1 -Mode file -Wav tests/fixtures/calibration-light_on.wav -Realtime -Play
.\E2\run.ps1 -Mode verify
```

`.local.json` 格式见 `config/local.example.json`，不上传个人绝对路径。便携解压的 eSpeak NG 若具有相邻的 `espeak-ng-data` 目录，程序会为其子进程配置数据路径。

### 使用 WAV 模拟输入

```bash
python -m assistant file --wav tests/fixtures/calibration-light_on.wav --realtime --play
python -m assistant file --wav your-recording.wav --save-reply runtime/reply.wav
```

支持 PCM16 WAV，自动转单声道与 16 kHz。`--realtime` 按音频真实时长回放，才能测量流式响应延迟；未指定时为离线批处理，其耗时不能冒充真实语音响应延迟。文件模式的 `--play` 才启动扬声器，`listen` 模式则在接收指令后播放回复。

需要指定设备时使用 `--input-device N` 和 `--output-device N`；Windows 包装脚本对应 `-InputDevice N` 和 `-OutputDevice N`。麦克风只在显式 `listen` 模式开启，Ctrl+C 或说出退出指令即可停止。

## 指令

所有指令及等价表达见 [commands.json](config/commands.json)。完整中文动作对照表见 [性能报告](docs/PERFORMANCE.md#指令与动作)。未知文本、`[unk]`、低置信度和不完整的危险短词不会执行操作；不使用模糊拼写纠正来猜测电器动作。

## 架构

```mermaid
flowchart LR
    A[显式开启麦克风 或 PCM16 WAV] --> B[16 kHz 单声道与有界队列]
    B --> C[流式 Vosk 印地语 ASR]
    C --> D[静音端点与置信度]
    D --> E[14 类白名单意图]
    E --> F[时间 日期 音量 与模拟电器]
    F --> G[本地 eSpeak NG]
    G --> H[扬声器输出]
```

监听时关闭扬声器，回复时关闭麦克风，避免识别自身声音。每次监听最多 8 秒，队列最多存两秒 PCM，输入溢出时拒绝执行；静音不会反复播报错误。音频与模型推理均留在本地，默认不保存麦克风录音、回复 WAV 或会话文本文件。

## 验证与复现

```bash
python scripts/verify.py
python scripts/benchmark.py --baseline --output results/baseline.json
python scripts/benchmark.py --output results/optimized.json
python scripts/benchmark.py --realtime --profile calibration --output results/realtime.json
```

验证包含真实 ASR/TTS、未知输入不改变设备、七条连续语音状态闭环、异步音频溢出、最长输入限制、不擅自写录音文件，以及四项命令逻辑检查。48 个固定 WAV 均有来源与 SHA-256，42 个正样本为三个合成配置，另有六个负样本；不得将结果推广为真人识别准确率。

[E2 GitHub Actions](https://github.com/Nefibata-dream-traveler/e1-cortex-m3-2026/actions/workflows/e2-offline.yml) 在显式安装依赖和模型后，将整个验证进程及 TTS 子进程放进无外部网络的 Linux 网络命名空间。远程验证结果以实际 Actions 记录为准，本地 Windows 记录没有冒称完成操作系统级断网测试。

首次远程断网验证已[实际通过](https://github.com/Nefibata-dream-traveler/e1-cortex-m3-2026/actions/runs/49268180278)。其中安装器校验模型，实际语音测试在隔离网络内运行；之后的每次提交以工作流页面为准。

下载自该次 GitHub Actions 的[原始 Linux 验证产物](results/linux-offline-verification.json)也保存在仓库中：24 个声学与集成用例、四项逻辑测试通过，`os_network_namespace_verified=true`，Python 网络调用为零。[CI 来源记录](results/ci-offline.json)注明对应提交，区别于本地 Windows 的验证文件。

## 文件与资料

- [架构与部署](docs/ARCHITECTURE.md)：线程、流式端点、隐私、状态与树莓派配置。
- [模型优化记录](docs/OPTIMIZATION.md)：失败尝试、解码语法与模型复用，没有编造微调或量化。
- [性能报告](docs/PERFORMANCE.md)：基线、压力测试、响应口径、资源与限制。
- `results/`：基线、优化、实时回放、环境与验证的原始记录。
- `tests/fixtures/`：实际合成音频及清晰标注的生成参数。
- `models/manifest.json`：官方模型来源、许可证与下载文件校验值；模型目录不提交到 Git。
- `demo/`：实际会话、回复 WAV、MP4 和 GIF。材料生成脚本在 `scripts/`。

重新制作演示时，安装可选 `requirements-authoring.txt`、本地 FFmpeg 以及 Devanagari 字体，设置 eSpeak 路径后先运行 `scripts/record_demo.py`，再运行 `scripts/render_demo.py --work /path/to/scratch`。视频字幕通过 HarfBuzz/FreeType 或 libraqm 完成组合字排版，不逐个码点绘制印地语。

原题：[Arm Developer Labs PS1](https://arm-education.github.io/Arm-Developer-Labs/Challenge_Page.html)。模型：[Vosk Hindi small 0.22](https://alphacephei.com/vosk/models)，Apache-2.0。语音合成：[eSpeak NG](https://github.com/espeak-ng/espeak-ng)，遵循其自身开源许可证；本仓库未捆绑外部工具二进制。

使用 Codex 辅助设计、编码和实际运行。树莓派实机测量、真人印地语麦克风评估以及题目通用要求的三张真实 AI 交流截图仍需考生自行补充，现有材料未伪造这些证据。
