# 原始规范与实现依据

1. [Quarkslab 原题](https://blog.quarkslab.com/internship-offers-for-the-2026-2027-season.html#assignment_2)：手写启动和链接脚本、UART、两项独立检查、最多两页报告、失败尝试和 AI 披露。本文档对应 E1；同仓库 E2 的资料与结果另见 E2 目录。
2. [Arm Cortex-M3 Technical Reference Manual DDI 0337](https://developer.arm.com/documentation/ddi0337/latest/)：按寄存器名定位 DWT Control Register、Cycle Count Register、Flash Patch and Breakpoint Control Register；关注 CYCCNTENA、NOCYCCNT、NUMCOMP、KEY、ENABLE 和 NUM_CODE。具体调试资源取决于实现配置，不能把某一复位值推广到所有芯片。
3. [Armv7-M Architecture Reference Manual DDI 0403](https://developer.arm.com/documentation/ddi0403/latest/)：复位时从向量表装载 MSP 和 PC、Thumb 入口、异常向量、VTOR、SysTick 与 PPB 的架构背景。
4. [Arm AN385](https://developer.arm.com/documentation/dai0385/latest/)：MPS2 Cortex-M3 FPGA 的存储映射、CMSDK APB UART0 地址与外设。代码按 25 MHz 系统时钟设置 BAUDDIV=217，实际约 115207 baud。
5. [QEMU v9.2.4 armv7m.c](https://github.com/qemu/qemu/blob/v9.2.4/hw/arm/armv7m.c#L381)：System PPB 默认区对特权访问采用 RAZ/WI，源码明确以未实现的 DWT 为例。DWT 与 FPB 是独立寄存器块，但在此版本 QEMU 中共享默认 PPB 后备行为，不能视作统计独立证据。
6. [QEMU v9.2.4 mps2.c](https://github.com/qemu/qemu/blob/v9.2.4/hw/arm/mps2.c)：AN385 内存布局、25 MHz 时钟、UART 映射。
7. [QEMU v9.2.4 CMSDK APB UART](https://github.com/qemu/qemu/blob/v9.2.4/hw/char/cmsdk-apb-uart.c)：DATA、STATE、CTRL、BAUDDIV 的读写语义。
8. [Arm CMSIS core_cm3.h 定义参考](https://github.com/ARM-software/CMSIS_5/blob/develop/CMSIS/Core/Include/core_cm3.h)：只用于对照寄存器位名；工程不包含、不链接该头文件或任何 SDK、HAL、RTOS。
9. [xPack QEMU v9.2.4-1](https://github.com/xpack-dev-tools/qemu-arm-xpack/releases/tag/v9.2.4-1)：实测 Windows 可执行文件来源。发布资产 API 提供的 SHA-256 与下载文件一致，见 `results/toolchain.json`。

参考资料核对日期：2026-12-14。硬件预期来自文档与实现配置条件，仓库没有宣称已在实体 Cortex-M3 上验证。
