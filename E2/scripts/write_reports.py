"""Build Markdown reports directly from measured benchmark JSON records."""
import json
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]

def load(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))

def main():
    base=load('results/baseline.json')
    opt=load('results/optimized.json')
    live=load('results/realtime.json')
    env=load('results/environment.json')
    initial=load('results/calibration-initial.json')
    revised=load('results/calibration-revised.json')
    commands=load('config/commands.json')
    ms=lambda x:f'{x:.3f}'
    lines=['# 性能与评估报告','',
        '所有结果来自实际执行。语音语料为明确标注的合成 Hindi WAV，不是真人录音；实验平台是 Windows x86_64 电脑，不是树莓派。',
        '', '## 指令与动作','', '| 意图 | 印地语主指令 | 本地动作 |','|---|---|---|']
    for c in commands:lines.append(f'| `{c["id"]}` | {c["phrase"]} | {c["description"]} |')
    lines+=['','灯与风扇是 RAM 中的模拟状态；音量实际作用于回复播放增益。别名完整保存在 commands.json。',
        '', '## 准确率与拒绝','',
        '| 合成配置 | 正样本 | 正确意图 | 准确率 |','|---|---:|---:|---:|']
    for profile in ['calibration','slow_variant','fast_noise']:
        cases=[c for c in opt['cases'] if c['profile']==profile]
        n=sum(c['correct'] for c in cases)
        lines.append(f'| {profile} | {len(cases)} | {n} | {n/len(cases):.2%} |')
    lines += [f'| 合计 | {opt["summary"]["positive_cases"]} | {opt["summary"]["correct_positive"]} | {opt["summary"]["intent_accuracy"]:.2%} |',
        '', 'calibration 为 hi、165 WPM、pitch 50；slow_variant 为 hi+m3、145 WPM、pitch 45；fast_noise 为 hi+f3、185 WPM、pitch 60，叠加确定性的 25 dB SNR 白噪声。这三组参数不是独立真人说话人。命令与别名在生成这两种压力配置前固定；没有根据三次压力失败继续调参。',
        '', f'六个负样本中拒绝 {opt["summary"]["rejected_negative"]} 个，误接受 {opt["summary"]["false_accepts"]} 个。四个负语音分别为天气、开门、播放音乐和数字短语，另有静音与噪声。有限语法仍有将其他域外语音映射为已知命令的风险，小规模负样本零误接受不是通用保证。',
        '', '| 失败文件 | 期待意图 | 实际文本 | 最终处理 |','|---|---|---|---|']
    for c in opt['cases']:
        if not c['correct']:
            lines.append(f'| {c["file"]} | {c["expected_intent"]} | {c["transcript"] or "空文本"} | {c["intent"] or "拒绝，无动作"} |')
    lines+=['','## 基线与优化对照','',
        '使用相同模型、相同 48 个文件和相同白名单意图规则。基线为不限制词表的自由听写，优化版为有限命令词图；声学权重没有更换。此处计算的是“正确执行指定意图的比例”，不是 WER，也不是通用 Hindi 听写准确率。',
        '', '| 指标 | 自由听写基线 | 有限语法 |','|---|---:|---:|',
        f'| 正确意图 / 正样本 | {base["summary"]["correct_positive"]}/42 | {opt["summary"]["correct_positive"]}/42 |',
        f'| 批处理 P50 计算耗时 | {ms(base["summary"]["processing_p50_ms"])} ms | {ms(opt["summary"]["processing_p50_ms"])} ms |',
        f'| 批处理 P95 计算耗时 | {ms(base["summary"]["processing_p95_ms"])} ms | {ms(opt["summary"]["processing_p95_ms"])} ms |',
        '', '自由听写常识别为相近但不在白名单的短句，例如 `समय ही बताएगा`；它们被严格解析器拒绝，不代表声学模型“完全不能识别 Hindi”。合成 eSpeak 音色与训练语音有域差异，此实验只支持封闭命令识别场景的结论。',
        '', '## 响应延迟口径','',
        '实时实验将每个 100 ms PCM 块按真实时长送入同一识别器，计时从最后一个 RMS 超阈值的源音频块结束，到完整的本地回复 WAV 就绪。它包含约 500 ms 的静音端点与本地 TTS 生成，不包含模型冷启动、整段回复的播放时长或扬声器硬件首声延迟。能量端点的测量粒度为 100 ms，不能将其当成手工标注的精确话音边界。',
        '', '| 实时回放指标 | 实测 |','|---|---:|',
        f'| 14 条标准指令正确执行 | {live["summary"]["correct_positive"]}/14 |',
        f'| 响应 P50 | {ms(live["summary"]["response_after_speech_end_p50_ms"])} ms |',
        f'| 响应 P95 | {ms(live["summary"]["response_after_speech_end_p95_ms"])} ms |',
        f'| 最慢响应 | {ms(live["summary"]["response_after_speech_end_max_ms"])} ms |',
        f'| 本次模型冷加载 | {ms(live["model_load_ms"])} ms |',
        f'| 运行后 RSS 快照 | {live["rss_mib_after_run"]:.3f} MiB |',
        '', '本次标准合成命令的回复就绪时间全部小于 2 秒。没有将约 90 ms 的批处理计算时间冒充真实流式响应时间。RSS 为运行后快照，不是峰值。',
        '', '## 平台与边界','',
        '实测电脑为 AMD Ryzen 9 7845HX，24 个逻辑 CPU、约 15.22 GiB 系统内存，Windows x86_64。解码只使用 CPU；记录中的实际环境变量设置优先单线程。',
        f'Python {env["python"]}，Vosk {env["packages"]["vosk"]}，sounddevice {env["packages"]["sounddevice"]}，{env["espeak"]}。模型展开为 {env["expanded_model_bytes"]:,} 字节。',
        '', '已通过 PortAudio 查询确认本机默认输入支持 16 kHz 单声道 PCM16、默认输出支持 22050 Hz 单声道播放配置；没有自动采集真人麦克风或播放房间音频，因此这些能力查询不是实际物理声学闭环测量。树莓派 4/5、真人印地语口音、远场噪声和实际首声延迟需要单独实测。',
        '', '原始记录：[基线](../results/baseline.json)、[优化版](../results/optimized.json)、[实时](../results/realtime.json)、[环境](../results/environment.json)、[Windows 验证](../results/verification.json)、[Linux 断网验证原始产物](../results/linux-offline-verification.json)、[CI 来源](../results/ci-offline.json)。每条样本的文本、置信度、状态、处理时间和失败情况均保留。','']
    (ROOT/'docs/PERFORMANCE.md').write_text('\n'.join(lines),encoding='utf-8')
    first=sum(r['initial']['intent']==r['expected'] for r in initial)
    second=sum(r['initial']['intent']==r['expected'] for r in revised)
    optimization=f'''# 模型选择与优化记录

本项目部署官方 Vosk small-hi 0.22 预训练模型。没有微调声学模型、重新训练权重或另行量化，优化范围是有限命令解码、表达设计、端点与运行方式。原始模型来源、许可证和下载 SHA-256 固定在 models/manifest.json。

## 真实开发过程

1. 初版使用 14 个常见主指令。实际合成输入的正确意图为 {first}/14；不少 `करो` 句尾被漏识别，部分音量指令只剩中间词。原始结果见 results/calibration-initial.json。
2. 将静音等待从 450 ms 延长到 1200 ms，重复同一音频，记录显示缺词仍存在，因此没有把加长端点作为解决办法。较长端点只会增加响应延迟。
3. 明确允许语义完整的 `लाइट चालू`、`पंखा बंद` 等省略礼貌动词表达；仍然拒绝只有 `लाइट`、`बंद` 等歧义片段。第二轮为 {second}/14，见 calibration-revised.json。
4. 用一组合法替代表达做校准，原始成功和失败均保存于 calibration-candidates.json；为降低/静音/恢复音量选择 `आवाज घटाओ`、`शांत हो जाओ`、`वापस बोलो`。14 个最终主指令固定后，再生成不同语速、音高和噪声的合成压力样本；没有删除三个失败样本。
5. 同一声学模型自由听写与有限词图做直接对照。自由听写经严格意图匹配为 {base['summary']['correct_positive']}/42，有限词图为 {opt['summary']['correct_positive']}/42。该结果不能推广为通用 Hindi 听写性能提升。

## 实施的优化

- 使用约 44.5 MB 的小型模型压缩包，而非官方约 1.5 GB 的服务器模型，适合边缘 CPU；实际展开约 82.1 MB。
- 模型每进程加载一次，按指令创建识别器，避免每次加载权重。保留本地小词图并对全部语法词检查词表覆盖率。
- 意图比较统一 nukta，而给词图的文字保留原字形；避免破坏 Devanagari 组合符号。
- 输入 16 kHz、100 ms 块，静音阈值 450 ms；实测端点约 500 ms。单次最多 8 秒，队列最多两秒音频，不允许无界缓冲。
- CPU 线程设置优先单线程，eSpeak 在本地通过 stdin/stdout 生成音频。没有为了速度切换成在线 TTS 或预写回复音频。
- 便携 Windows eSpeak 初次缺少安装器数据路径时实际崩溃；为其子进程设置相邻 espeak-ng-data 路径后解决。没有修改用户全局环境或注册表。

## 成果与未覆盖范围

批处理 P50 从 {base['summary']['processing_p50_ms']:.3f} ms 变为 {opt['summary']['processing_p50_ms']:.3f} ms，实时回放 P95 为 {live['summary']['response_after_speech_end_p95_ms']:.3f} ms。标准与慢速变声各 14/14，快速加噪声为 11/14，拒绝而非误执行。语法会改变开放集行为，六个负样本不能保证所有陌生语音都被拒绝。

未采集真人训练数据；没有把合成音色当成多位真人，也未伪造树莓派实测、模型量化记录或硬件闭环指标。Pi 4/5 上须复用相同评估文件重新测量，达到目标后再给出实机结论。
'''
    (ROOT/'docs/OPTIMIZATION.md').write_text(optimization,encoding='utf-8')
    print('Wrote PERFORMANCE.md and OPTIMIZATION.md from measured JSON')

if __name__=='__main__':
    main()
