# 实验室嵌入式技术考核

公开仓库：[Nefibata-dream-traveler/e1-cortex-m3-2026](https://github.com/Nefibata-dream-traveler/e1-cortex-m3-2026) · [远程构建与验证记录](https://github.com/Nefibata-dream-traveler/e1-cortex-m3-2026/actions/workflows/verify.yml)

本仓库包含两个独立题目，保留各自的源码、实际运行结果与开发提交记录：

| 题目 | 项目入口 | 实测与演示 |
|---|---|---|
| E1 Cortex-M3 裸机环境检测 | 本页及根目录工程 | [两页报告](docs/report.pdf)、[UART GIF](assets/demo.gif) |
| E2 印地语离线语音助手 | [E2 运行说明](E2/README.md) | [性能报告](E2/docs/PERFORMANCE.md)、[带音频演示](E2/demo/hindi-assistant.mp4) |

E2 采用 Vosk 和 eSpeak NG，支持 14 条本地指令。标准合成语音 14/14 正确；含变声与噪声的 42 个正样本为 39/42，六个负样本全部拒绝。电脑实时回放的回复就绪 P95 约 575 ms；这不是树莓派或真人麦克风的实测指标。[E2 断网验证记录](https://github.com/Nefibata-dream-traveler/e1-cortex-m3-2026/actions/workflows/e2-offline.yml)包含 Linux 网络命名空间中的实际 ASR 与 TTS 测试。

![E2 实际离线会话回放](E2/demo/preview.gif)

## E1 Cortex M3 裸机环境检测

2026 年实验室技术考核 E1。目标为 QEMU `mps2-an385` 的 Cortex-M3：自行编写向量表、复位启动、链接脚本和 CMSDK UART 驱动，以 DWT 与 FPB 两项检查识别当前环境的模拟器特征，不使用 SDK、HAL、IDE 或 RTOS。

**已实际构建并在 QEMU 9.2.4 运行。** 默认计时、icount=0、icount=3 三种配置均输出 `EMULATOR_LIKELY`，另通过真实异常和无效镜像两项负向测试。硬件预期来自 Arm 文档，尚无实体芯片实测。检测为启发式：调试模块被裁剪或受限的芯片也可能呈现相似特征。

## 实际运行演示

![真实 QEMU UART 输出的慢速回放](assets/demo.gif)

动图由真实执行的 UART 日志逐行回放生成，为便于阅读放慢播放；不是桌面录屏，也没有手写或替换输出。动图对应的全部原始行、真实采集时间和 ELF 哈希固定保存在 [demo-source.json](assets/demo-source.json)，最近一次运行见 [uart.log](results/latest/uart.log)。生成脚本为 [make_media.py](scripts/make_media.py)。

## 快速运行

需要 GNU Arm 工具链、QEMU（含 mps2-an385）、GNU Make、Python 3.10+。固件构建和运行只需要 Python 标准库，无 pip 依赖。

### Ubuntu 或 Debian

```bash
sudo apt-get update
sudo apt-get install -y gcc-arm-none-eabi binutils-arm-none-eabi qemu-system-arm make python3
make run
make test
```

`make run` 自动构建并实际运行；UART 输出完成后主机运行器关闭 QEMU。正常固件不会退出、不会调用半主机服务，而是在 `E1_DONE` 后执行 WFI。

### Windows PowerShell

本次开发所在电脑已配置私有的 `.tools/config.json`，在本仓库目录运行：

```powershell
.\scripts\run.ps1
.\scripts\run.ps1 -Target test
```

新电脑先安装或解压 [GNU Arm Embedded Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads)、[xPack QEMU](https://github.com/xpack-dev-tools/qemu-arm-xpack/releases/tag/v9.2.4-1)、[GNU Make Windows](https://github.com/mbuilov/gnumake-windows) 和 Python，再传入实际路径。路径含空格时保留引号：

```powershell
.\scripts\run.ps1 -GccBin 'C:\tools\arm-gnu\bin' `
  -Qemu 'C:\tools\qemu\bin\qemu-system-arm.exe' `
  -Make 'C:\tools\make.exe' -Target run
```

工具已在 PATH 时也可直接 `make PYTHON=python run`。可选参数 `CROSS_COMPILE`、`QEMU` 与 `PYTHON` 支持替换本机工具位置；不要把真实凭据、个人绝对路径或工具二进制上传到仓库。

### 直接运行已提交的 ELF

```bash
python3 scripts/run_qemu.py --elf artifacts/firmware.elf --output results/replay
```

或直接运行原始 QEMU 命令，手动结束进程：

```bash
qemu-system-arm -M mps2-an385 -cpu cortex-m3 -display none \
  -monitor none -serial stdio -semihosting-config enable=off \
  -kernel artifacts/firmware.elf
```

## 已测结果

| 项目 | QEMU 9.2.4 实测 | 真实 Cortex-M3 的条件性预期 |
|---|---|---|
| .data / .bss | 0x13579BDF / 0x00000000 | 相同；验证手写启动 |
| CPUID | 0x410FC231 | 可相同；不能单独区分环境 |
| DWT_CTRL 初始 / 使能后 | 0x00000000 / 0x00000000 | 计数器存在且可访问时，CYCCNTENA 可置位 |
| DWT_CYCCNT 增量 | 0x00000000 | 周期计数器存在且运行时大于零 |
| FP_CTRL 初始 / 翻转后 | 0x00000000 / 0x00000000 | FPB 存在且可访问时，NUM_CODE 非零、ENABLE 可翻转 |
| SysTick | PASS，前后读数不同 | 正常计数；仅作为正向检查 |
| 总体判断 | EMULATOR_LIKELY | 两项均工作时 HARDWARE_LIKE，其他情况 INCONCLUSIVE |

以上硬件栏均不是硬件实测值。DWT 与 FPB 是不同寄存器块，但此版 QEMU 中共享 PPB 默认 RAZ/WI 机制；两项同时成立不构成不可伪造的证明。详见 [两页技术报告](docs/report.pdf)、[设计决策](docs/DECISIONS.md) 和 [Arm 与 QEMU 参考依据](docs/REFERENCES.md)。

## 启动与判断流程

```mermaid
flowchart TD
    A[复位读取 MSP 与 Thumb 入口] --> B[手写 Reset Handler]
    B --> C[复制 data 清零 bss 设置 VTOR]
    C --> D[UART0 输出和启动自检]
    D --> E[CPUID 记录 但不用于判定]
    E --> F[SysTick 正向检查]
    F --> G[DWT 计数检查与恢复]
    G --> H[FPB 控制位检查与恢复]
    H --> I[输出原始值与保守结论]
    I --> J[E1_DONE 后 WFI]
```

## 验证内容

`make test` 会真实执行而不模拟日志：

- 检查 ELF32 Arm 格式、Thumb 复位入口、MSP 和全部 48 个向量；确认无未解析符号、BKPT 或 SVC。
- 在默认、icount=0、icount=3 三种配置运行，核对启动自检、两项探针、SysTick 和最终结论，并检查 QEMU 对 DWT/FPB 地址的未实现访问日志。
- 编译并运行注入 `UDF` 的负向固件，确认 CFSR=0x00010000、HFSR=0x40000000，运行器不会误报完成。
- 实际加载无效镜像，确认失败不会被记为成功。

本次 [verification.json](results/verification.json) 为五个真实 QEMU 用例的本地结果。GitHub Actions 在 Linux 上执行相同检查，各次实际远程结果见[构建与验证记录](https://github.com/Nefibata-dream-traveler/e1-cortex-m3-2026/actions/workflows/verify.yml)。

## 文件说明

| 路径 | 内容 |
|---|---|
| `src/`、`linker.ld`、`Makefile` | 手写裸机源码与构建配置 |
| `artifacts/firmware.elf` | 实际构建、可直接加载的 ELF |
| `artifacts/firmware.map` | 链接内存布局 |
| `artifacts/cpuid-baseline.elf` | CPUID 失败判据的实际基线版本 |
| `results/` | 真实 UART、模拟器诊断、时序和验证结果 |
| `docs/report.pdf` | 原题要求的最多两页技术报告 |
| `docs/DECISIONS.md`、`docs/REFERENCES.md` | 设计取舍、边界、工具与资料来源 |
| `assets/demo.gif` | 真实 UART 记录回放 |
| `scripts/` | 运行、验证及材料生成脚本 |
| `.github/workflows/verify.yml` | Linux 构建与 QEMU 检查 |

## AI 使用与开发记录

使用 Codex（基于 GPT-6）辅助设计、编码、命令执行和文档整理；编译、运行与异常测试均实际执行。Git 保留开发时产生的阶段提交，没有回填历史时间或编造考生本人操作。首个提交保留 CPUID 基线，实现两项检测后再提交测试和证据。

本工程采用 MIT 许可证。GNU Arm、QEMU、Make 等外部工具不包含在仓库内，各自遵循原许可证。

## 发布到个人公开仓库

本项目已发布到上方个人公开仓库，并已通过无认证 HTTP 请求核对仓库页面和 GIF 均可访问，远程 GIF 的 Git 对象哈希与本地一致。本地仓库保留完整提交记录。

以下辅助脚本用于将项目发布到其他新建仓库，已发布仓库无需再次运行。脚本使用已登录的 Git Credential Manager，仅在内存中使用凭据，不打印或保存令牌，且不会覆盖已有仓库：

```powershell
.\scripts\publish.ps1 -Account '你的GitHub账号' -RepoName 'e1-cortex-m3-2026'
```

脚本的创建和推送操作会实际公开当前提交。提交网址前，应从未登录浏览器检查访问，并先补齐下面的三张截图。群内网址由考生本人发送。

## 真实 AI 交流截图

**待补充：题目要求的三张截图尚未齐备。** 请将真实交流中本人提出的思路、判断或改进方案与完整 AI 回复一起截图，核对隐私后放入 `docs/ai/`，并在此处嵌入三张图片。当前没有使用生成图片或重绘文本冒充聊天截图。说明见 [截图证据要求](docs/ai/README.md)。
