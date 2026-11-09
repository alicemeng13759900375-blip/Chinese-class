# 家庭调解室开源方案评估

核验日期：2026-11-09。设备为 Apple M5、16GB 内存的 MacBook Air。现有网站为原生 JavaScript + Python 标准库服务器，未安装 Node/npm。以下均区分程序、模型权重与云服务的许可。

| 方案 | 费用、许可及维护 | Apple Silicon、中文与接入 | 结论及主要限制 |
| --- | --- | --- | --- |
| [Ollama](https://github.com/ollama/ollama) | MIT；本地运行无按量API费。官方仓库最近推送 2026-11-08 UTC，未归档 | macOS 14+，Apple GPU；HTTP接口可直接接现有Python | 已采用。模型另有许可；并发受统一内存、上下文和GPU限制，安装不等于能够服务20人 |
| [LangGraph.js](https://github.com/langchain-ai/langgraphjs) | MIT；2026-11-08 UTC仍有推送，未归档；框架免费不代表模型API免费 | 可在macOS的JS环境运行；中文由模型决定 | 本版不引入。两名角色和少量受控状态可直接维护，当前项目也没有Node环境；未来复杂多Agent工作流再考虑 |
| [FunASR](https://github.com/modelscope/FunASR) | 源码MIT，2026-11-09 UTC仍有推送；模型使用各自协议 | 支持中文、多模型；Python/PyTorch及原生依赖较重 | 作为候选，不安装完整框架。不能把源码MIT等同于所有模型权重MIT |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | 源码Apache-2.0；2026-11-07 UTC仍有推送，未归档；权重单独核验 | 提供macOS arm64；离线CPU ONNX识别，适合接本机Python | 已采用SenseVoice int8模型。普通话识别可用，但留学生口音尚未实测，必须保留人工修改 |
| [DeepSeek-R1](https://github.com/deepseek-ai/DeepSeek-R1) / [Ollama 1.5b](https://ollama.com/library/deepseek-r1:1.5b) | 本地约1.1GB量化权重；DeepSeek发布MIT，蒸馏的Qwen基座还需保留相关声明 | 已在本机安装、首先测试 | 本次结构化角色回复测试反复无效JSON、重复编号及截断，未选作默认。不能把1.5b结果推广到整个DeepSeek系列 |
| [Qwen3 4b](https://ollama.com/library/qwen3:4b) | Apache-2.0权重；Q4_K_M约2.5GB，本地推理无按量费用 | 本机Metal可运行，独立角色上下文、JSON输出较稳定 | 本版默认。一次测得加载约3.5GB、100%GPU；并非整机峰值内存。有限测试不能保证不编造，仍需固定剧情保护与教师监督 |
| [Kokoro-82M](https://github.com/hexgrad/kokoro) / [权重](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0，可本地使用 | 有中文语音；需增加推理与发音依赖 | 已评估，尚未安装或试听，不声称已接入 |
| macOS系统TTS | 随系统使用，无本次新增服务费；属于Apple系统组件，并非开源模型 | 本机 `say` + `afconvert`，中文Flo与Tingting区分母女 | 本版实际采用。无需声音克隆、无需上传；迁移Linux服务器要换TTS |

SenseVoice使用官方[sherpa预训练模型页面](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html)提供的int8 ONNX包。包中LICENSE指向FunASR模型协议；[SenseVoice上游](https://github.com/QwenAudio/SenseVoice)区分MIT源码与FunASR Model Open Source License权重。部署或分发时保留模型许可证及署名，不能以sherpa源码Apache-2.0代替模型协议。本项目私有模型目录保留原LICENSE。

官方资料还包括 [Ollama macOS要求](https://docs.ollama.com/macos)、[结构化输出](https://docs.ollama.com/capabilities/structured-outputs)和[并发、上下文与内存说明](https://docs.ollama.com/faq)。仓库维护时间是本次查询GitHub API的快照，不代表长期维护承诺。

## DeepSeek官方API备用方案

核对[官方价格入口](https://api-docs.deepseek.com/quick_start/pricing)与其跳转的官方接入说明时，出现 `deepseek-flash`（DeepSeek-V4.1-Flash-1017）及 `deepseek-v4-pro`，接口支持OpenAI兼容格式，基础地址为 `https://api.deepseek.com`。模型名、价格会变化，应在启用当天再核对。官方API需要Key，并按token等规则收费；网页聊天免费不能推导出API免费。本次未开通、未调用任何付费云API，未填写Key。未核得完整可引用价格表，因此不写未经核实的具体单价。

## 实际性能与推荐

默认组合为 Ollama + Qwen3 4b + 轻量Python角色状态 + sherpa-onnx/SenseVoice + macOS系统TTS。没有额外引入LangGraph或云平台。

真实本地模型合成验收12轮，11轮通过模型生成，1轮提示词攻击由明确标记的固定保护提示处理；11轮平均约3.64秒、最长5秒。这是有限脚本测试，不能代表所有学生表达。随后页面验收发现一次未经设定的“参加活动很紧张”描述，已增加拦截及回归用例；仍不能以字符串规则保证零幻觉。

保守配置同时只允许2次LLM推理、等待空位1秒。10个同时请求：2成功、8繁忙；20个同时请求：2成功、18繁忙，其他异常0。成功请求平均分别约3.66和6.29秒；繁忙率80%和90%，绝不能称为20人并发达标。完整结果在 `tests/agent-live-benchmark.json`，全部使用虚构合成数据，不含学生资料。当前仅适合本机个人或小组错峰演示。

更大课堂优先考虑校内较强GPU服务器、排队与错峰调查；在验证HTTPS、真实身份、组员授权及数据权限后再开放局域网。付费云API可作为另行授权的选项，本版没有接入；并非必须付费才能继续开发。
