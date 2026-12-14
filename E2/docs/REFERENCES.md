# 资料与依赖来源

1. [Arm Developer Labs Challenge Page](https://arm-education.github.io/Arm-Developer-Labs/Challenge_Page.html) 的 PS1：离线 Hindi 助手、CPU 侧 ASR/TTS、10—15 条指令、两秒响应、演示视频及优化和性能材料。题目文档允许电脑模拟，本仓库没有宣称将本机计时等同于树莓派。
2. [Vosk 模型列表](https://alphacephei.com/vosk/models)：small-hi-0.22 为轻量 Hindi 模型，官方列为 Apache-2.0。项目直接使用官方预训练权重，模型下载网址与本次校验 SHA-256 记录在 models/manifest.json。
3. [Vosk Python API](https://github.com/alphacep/vosk-api/tree/master/python)：Model 本地路径、KaldiRecognizer、词结果与可变语法接口。助手不使用会触发自动下载的语言快捷加载方式。
4. [Vosk 官方麦克风示例](https://github.com/alphacep/vosk-api/blob/master/python/example/test_microphone.py)：RawInputStream 与本地 PCM 流的参考。当前实现另外增加有界队列、超时、输入有效性复检和半双工播放。
5. [eSpeak NG 1.52.0](https://github.com/espeak-ng/espeak-ng/releases/tag/1.52.0)：Windows 实测版本。Linux CI 使用 Ubuntu 提供的 eSpeak NG 1.51。外部引擎遵循自身 GPL 许可证，本仓库未提交其二进制或源代码。
6. [sounddevice 文档](https://python-sounddevice.readthedocs.io/)：PortAudio 设备配置、原始输入流、回调状态与本地播放。
7. [Linux network namespaces](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) 与 [unshare](https://man7.org/linux/man-pages/man1/unshare.1.html)：CI 在安装后隔离整个进程树的外部网络，证明运行流程不依赖云服务。
8. [HarfBuzz](https://harfbuzz.github.io/) 与 [FreeType](https://freetype.org/)：用于可选演示制作中的 Devanagari 组合字形；不是 ASR、TTS 或运行时模型依赖。

核对日期：2026-12-14。仓库的合成语音评估来自本次实际生成和运行，未挪用模型官方 WER 或他人树莓派数据作为自身成绩。
