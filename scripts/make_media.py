"""Create a truthful UART log replay GIF and the two-page technical report.

Optional authoring dependencies: Pillow and reportlab. The firmware needs
neither. Never use this script to make supposed AI conversation screenshots.
"""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]

def find_font(candidates):
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None

def make_gif():
    from PIL import Image, ImageDraw, ImageFont
    capture = json.loads((ROOT/'results/latest/run.json').read_text(encoding='utf-8'))
    if not capture['complete']:
        raise ValueError('Refusing to create a success demo from an incomplete capture')
    lines = [event['line'] for event in capture['events']]
    fontpath = find_font(['C:/Windows/Fonts/consola.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'])
    font = ImageFont.truetype(fontpath, 21) if fontpath else ImageFont.load_default(size=21)
    small = ImageFont.truetype(fontpath, 16) if fontpath else ImageFont.load_default(size=16)
    frames = []
    width, height = 1120, 1010
    for count in range(0, len(lines)+1):
        im = Image.new('RGB', (width, height), '#111820')
        draw = ImageDraw.Draw(im)
        draw.rectangle((0,0,width,54), fill='#263342')
        draw.text((28,17), 'QEMU 9.2.4  |  mps2-an385  |  Cortex-M3  |  UART0', font=font, fill='#FFFFFF')
        draw.text((28,76), 'REAL UART CAPTURE - SLOWED REPLAY', font=small, fill='#9CAFC3')
        for n, line in enumerate(lines[:count]):
            color = '#E3EAF2'
            if 'PASS' in line or 'VERDICT=' in line or line == 'E1_DONE':
                color = '#8CE8AF'
            elif line.startswith(('CHECK','CONTROL')):
                color = '#99CFFF'
            elif line.startswith(('LIMITATION','CPUID_ONLY')):
                color = '#F5CF8B'
            draw.text((28,116+n*28), line, font=font, fill=color)
        draw.text((28,height-58), 'Captured: '+capture['started_utc'], font=small, fill='#9CAFC3')
        draw.text((28,height-33), 'ELF SHA256: '+capture['elf_sha256'][:24]+'  |  no semihosting', font=small, fill='#9CAFC3')
        frames.append(im)
    output = ROOT/'assets/demo.gif'
    output.parent.mkdir(exist_ok=True)
    (ROOT/'assets/demo-source.json').write_text(json.dumps(capture, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=[700]+[170]*(len(frames)-2)+[3500], loop=0, optimize=True)
    print(f'GIF: {len(frames)} frames, {output.stat().st_size} bytes')

def make_report():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    fontpath = find_font(['C:/Windows/Fonts/simsun.ttc', '/usr/share/fonts/truetype/arphic/uming.ttc'])
    if fontpath:
        pdfmetrics.registerFont(TTFont('ReportCN', fontpath, subfontIndex=0))
    else:
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
        pdfmetrics.registerFontFamily('ReportCN', normal='STSong-Light')
    fontname = 'ReportCN' if fontpath else 'STSong-Light'
    styles = {
        'title': ParagraphStyle('title', fontName=fontname, fontSize=20, leading=28, textColor=colors.black, spaceAfter=12, wordWrap='CJK'),
        'sub': ParagraphStyle('sub', fontName=fontname, fontSize=9, leading=14, textColor=colors.HexColor('#555555'), spaceAfter=11, wordWrap='CJK'),
        'heading': ParagraphStyle('heading', fontName=fontname, fontSize=12, leading=18, textColor=colors.black, spaceBefore=12, spaceAfter=5, keepWithNext=True, wordWrap='CJK'),
        'body': ParagraphStyle('body', fontName=fontname, fontSize=10.4, leading=16.2, textColor=colors.black, spaceAfter=6, wordWrap='CJK'),
        'ref': ParagraphStyle('ref', fontName=fontname, fontSize=8.5, leading=12.5, textColor=colors.HexColor('#333333'), spaceAfter=4, wordWrap='CJK'),
    }
    story = []
    def add(text, style='body'):
        story.append(Paragraph(escape(text), styles[style]))
    add('Cortex M3 裸机环境检测技术报告', 'title')
    add('实验室技术考核 E1  |  2026-12-14  |  QEMU mps2-an385', 'sub')
    add('结果与范围', 'heading')
    add('固件在 QEMU 9.2.4 中实际运行，通过 UART0 输出原始寄存器值并判断为 EMULATOR_LIKELY。DWT 周期计数器与 FPB 控制寄存器分别呈现未实现特征；SysTick 计数正常。默认计时、icount shift=0 与 shift=3 的结果一致。未使用实体硬件，硬件栏均为文档支持的条件性预期。')
    add('从复位到 main', 'heading')
    add('链接脚本将向量表与代码置于 0x00000000 的 4 MiB SSRAM1，数据置于 0x20000000 的 4 MiB SSRAM2/3。复位时核心从向量表装载 MSP=0x20400000 和带 Thumb 位的 Reset_Handler。手写汇编关闭中断，将 .data 从加载地址复制到 RAM，清零 .bss，设置 VTOR，执行 DSB/ISB 后调用 main。')
    add('main 直接配置 0x40004000 的 CMSDK APB UART0，BAUDDIV=217、CTRL.TXEN=1，轮询 STATE.TXFULL 后写 DATA。25 MHz 下约为 115207 baud。启动实测 .data=0x13579BDF、.bss=0。固件在 E1_DONE 后 WFI；主机运行器收到标志才终止 QEMU。显式禁用半主机，不依赖 C 标准库、SDK、HAL 或 RTOS。')
    add('检查一 DWT 周期计数器', 'heading')
    add('读取 DEMCR（0xE000EDFC），保存原状态并设置 TRCENA[24]；保存 DWT_CTRL（0xE0001000）与 CYCCNT（0xE0001004），使能 CYCCNTENA[0]。在 16384 次 NOP 的有界循环前后读取 CYCCNT，再恢复保存状态。QEMU 实测 CTRL 初始和使能后均为 0，NUMCOMP=0，NOCYCCNT=0，计数前后与增量均为 0，说明写入未保持且计数未推进。')
    add('真实 Cortex-M3 若实现并允许访问该周期计数器，应满足 NOCYCCNT=0、CYCCNTENA 可置位且增量大于 0；资源数量和精确增量取决于芯片配置，不能给出统一常量。若明确无计数器或出现其他混合行为，结果为 UNKNOWN。依据为 Arm DDI 0337 的 DWT Control Register 与 Cycle Count Register。')
    add('检查二 FPB 控制寄存器', 'heading')
    add('独立访问 FP_CTRL（0xE0002000），读取 NUM_CODE，并以 KEY[1]=1 翻转 ENABLE[0]，读回后恢复原 ENABLE；不设置任何断点比较器。QEMU 的初始、翻转、恢复值及 NUM_CODE 均为 0。真实实现存在且可访问 FPB 时，NUM_CODE 应非零，ENABLE 应随合法 KEY 写入翻转并可恢复。依据为 Arm DDI 0337 的 FPB Control Register。操作应在无调试器占用的复位早期执行。')
    story.append(PageBreak())
    add('验证与检测边界', 'title')
    add('Cortex M3 裸机环境检测  |  技术报告续页', 'sub')
    add('独立性与保守判定', 'heading')
    add('DWT 与 FPB 是不同硬件组件，分别检验计数推进和控制位写入保持。QEMU v9.2.4 的 armv7m.c 说明未实现 PPB 区对特权读写采用 RAZ/WI；两项在该版本共享这一后备机制，因此并非统计独立、不可伪造的证据。SysTick 位于独立实现区域，用作正向检查，防止把“全部访问失效”简单误认为模拟器。')
    add('仅在 SysTick 正常且两项均呈现未实现特征时输出 EMULATOR_LIKELY；两项均正常工作时输出 HARDWARE_LIKE；冲突、未知配置或 SysTick 失败则输出 INCONCLUSIVE。真实芯片的调试资源裁剪、锁定、访问限制可能造成误判或异常。无实体硬件测试，不能声称已验证真实芯片识别率。')
    add('失败尝试与可绕过方式', 'heading')
    add('真实构建并运行的第一版仅读取 CPUID（0xE000ED00），得到 0x410FC231，字段为 Arm、Cortex-M3、r0p1。这是合法核心身份，既可能由真实实现报告，也可由 QEMU 准确模拟，故不能据此区分环境。该版 ELF、日志和首个开发提交均保留。计时快慢也未采用，因为主机负载和 icount 设置会改变仿真时序。')
    add('攻击者可在 QEMU 补齐 DWT 与 FPB 的寄存器和计数行为，或直接修补读数与判定分支；也可在真实芯片关闭相关调试资源使其更像模拟器。两项检查适合展示仿真覆盖差异，不构成可信执行或反篡改证明。')
    add('实际验证与交付证据', 'heading')
    add('ELF 检查确认 Arm ELF32、正确的 MSP 和 Thumb 复位入口、完整 48 个向量、无未解析符号，反汇编无 BKPT 或 SVC。三种计时配置均完成正常探针流程；未定义指令负向固件真实产生 CFSR=0x00010000、HFSR=0x40000000，报告 E1_FAULT；无效镜像也不会被运行器误记为完成。五个真实 QEMU 用例通过。')
    add('artifacts 保存实际 ELF 与 map，results 保存原始 UART、QEMU 未实现访问日志、采集时间、ELF SHA-256 与 verification.json。GIF 为真实 UART 记录的慢速回放，不冒充桌面录屏。make run 自动构建和运行，make test 执行上述验证。CI 配置尚不等同于远程运行成功。')
    add('工具与 AI 使用', 'heading')
    add('使用 GNU Arm Embedded Toolchain 10.3.1、xPack QEMU 9.2.4、GNU Make 4.4.1 和 Python；Pillow 与 ReportLab 仅用于材料生成。Codex（基于 GPT-6）辅助设计、编码、命令执行与资料整理；构建和测试证据由实际工具产生，不代称考生本人已经独立核验。考生需理解代码并补充三张真实 AI 交流截图。')
    add('资料依据', 'heading')
    add('Arm DDI 0337 Cortex-M3 TRM：DWT 与 FPB；Arm DDI 0403 Armv7-M ARM：复位、异常、PPB 与 SysTick；Arm AN385：MPS2 地址与 UART。官方入口：developer.arm.com/documentation/ddi0337、ddi0403、dai0385。', 'ref')
    add('QEMU v9.2.4：hw/arm/armv7m.c、hw/arm/mps2.c、hw/char/cmsdk-apb-uart.c。原题：Quarkslab 2026–2027 internship offers 的 Protections against dynamic attacks for firmware。可点击链接及寄存器定位见 docs/REFERENCES.md。', 'ref')
    output = ROOT/'docs/report.pdf'
    def footer(canvas, doc):
        canvas.setFont(fontname, 8)
        canvas.setFillColor(colors.HexColor('#555555'))
        canvas.drawString(42, 24, 'E1 Cortex-M3  |  QEMU 9.2.4')
        canvas.drawRightString(A4[0]-42, 24, str(doc.page)+' / 2')
    doc = SimpleDocTemplate(str(output), pagesize=A4, rightMargin=42, leftMargin=42,
                            topMargin=35, bottomMargin=42, title='Cortex M3 裸机环境检测技术报告', author='E1 project contributors')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print('PDF: '+str(output))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gif-only', action='store_true')
    parser.add_argument('--report-only', action='store_true')
    args = parser.parse_args()
    if not args.report_only:
        make_gif()
    if not args.gif_only:
        make_report()
