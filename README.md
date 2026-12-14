# 瞬防（Shunfang）：面向短信与网址的本地诈骗风险识别系统

## 摘要

本文设计并实现了一个在本地浏览器中运行的短信与网址诈骗风险识别系统，名为「瞬防」。系统面向日常生活中最常见的三类风险动作——扫描二维码、提交验证码、向陌生账户转账——在用户执行这些动作之前给出判断。全部推断在用户设备上完成，消息正文不上传至任何服务器。

系统包含两个相互独立的判别部件。短信侧采用词频特征（一元词与二元词组）加逻辑回归，在 Mishra 与 Soni（2022）三分类短信集的留出测试集上，对 106 条诈骗短信命中 99 条（93.4%），宏平均 F1 为 86.6%，在 9,000 条日常短信上的误报率为 0.70%。网址侧采用字符片段（长度 3 至 5）加逻辑回归，阈值取 0.4，并在此之前设置短链、公共托管域名与品牌仿冒三条规则。

为确认上述选择，本文在同一数据划分上比较了 22 个模型，涵盖 13 个分类器、3 种情绪特征设置、4 种句向量模型、Qwen2.5-1.5B-Instruct 零样本判别与 DistilBERT 微调。结果表明：加入情绪特征可提升宏平均 F1，但会降低诈骗召回；随机森林与线性 SGD 在测试集上多命中 2 条诈骗短信，代价是宏平均 F1 分别降至 73.6% 与 76.0%；DistilBERT 命中 98 条，仍低于词频模型；Qwen2.5-1.5B 零样本在同等误报约束下未命中任何一条测试诈骗短信。基于「少漏一条诈骗」优先于「平均指标更高」的取舍，系统最终保留词频加逻辑回归方案。

除网页版本外，本文另提供一个 Android 客户端（1.5.1-qr4s）。它在保留原版告警与回复阻断功能的基础上，新增浏览器页面的二维码识别与遮挡，用于在系统层面阻止「扫码」这一动作（见第 7 节）。

## 1 研究背景与问题界定

短信与即时通信中的诈骗通常不依赖技术漏洞，而是通过话术引导受害者自行完成高风险操作：扫描来源不明的二维码、把收到的验证码转发给对方、或向指定账户转账。此类攻击的识别难点有三。其一，文本本身往往不含明显违禁词，而是以快递、账户异常、中奖等日常事由出现。其二，同一诈骗剧本会不断改写措辞与链接，基于固定黑名单的方法容易失效。其三，若把消息上传至云端模型判别，用户需先交出隐私内容，这与防诈骗的初衷相冲突。

因此本文将问题限定为：在不离开用户设备的前提下，对一条消息或一个网址给出「普通 / 推销 / 诈骗」的判断，并在高风险动作发生前进行干预，而不是对诈骗团伙进行溯源。

## 2 系统设计

系统为单页应用，导航栏包含五个页面。各页面的职责与判定方式如下。

| 页面 | 职责 | 判定方式 |
| --- | --- | --- |
| Read（读一条消息） | 对粘贴的消息给出普通、推销或诈骗的判断，并标注发送方试图引发的情绪 | 词频特征加逻辑回归，诈骗分数阈值 0.22 |
| Guard（扫码或转账前停一下） | 面向儿童与老年人，出现扫码、验证码、转账等动作时中断操作 | 规则匹配，含「链接 + 紧急 / 奖励 / 权威 / 冻结」组合 |
| Shield（拦住回复里的钥匙） | 在回复框中检出验证码、银行卡号与证件号，默认不发送 | 正则规则，含香港身份证格式 |
| Link（链接） | 只判断网址本身，不打开页面 | 规则优先，其余域名用字符片段加逻辑回归，阈值 0.4 |
| Notes（实验对照） | 呈现模型比较、数据说明与消融结果 | 读取随包发布的实验 JSON |

界面沿用原始英文演示稿的文案与版式，页面标签为 Read、Guard、Shield、Link、Notes。Read 与 Link 的判定均在浏览器内完成，模型文件随页面一同加载。

网页版本运行于浏览器，无法阻止用户在系统浏览器中扫描二维码。为此，Android 客户端把同类干预下沉到系统层：以无障碍服务监视浏览器页面，识别其中的二维码并用覆盖层遮挡，使受害者无法完成扫码动作。其实现与限制见第 7 节。

### 2.1 链接判断为何单独成页

短信模型在分词阶段会把所有网址统一归约为同一个词元 `url`。这一处理使模型对「消息里是否含链接」敏感，却无法区分链接指向的真实域名与仿冒域名。换言之，`whatsapp.com` 与 `whats-app.com` 在短信模型中不可区分。

链接判断因此独立成页，导航上称为「链接」（Link）。页面上可直接复现的两个例子为：

| 输入 | 输出 |
| --- | --- |
| `www.whatsapp.com` | Normal |
| `www.whats-app.com` | Scam domain，impersonates whatsapp |

链接页的判定顺序为：先识别短链（如 `bit.ly`、`t.co`）与允许任意用户发布内容的托管域名；再检查域名是否在品牌列表中而并非该品牌官方域名，若是则判为品牌仿冒；其余域名交由字符片段模型打分。页面不发起任何网络请求，不打开被判断的网址。

## 3 数据与实验设置

标注数据采用 Mishra 与 Soni（2022）发布的三分类短信集（Mendeley Data，doi:10.17632/f45bkkt8pr.1）。去重并剔除标签冲突样本后，普通短信 4,834 条、推销短信 435 条、诈骗短信 528 条，按 60/20/20 划分，随机种子固定为 42，训练集、验证集、测试集分别为 3,477、1,160、1,160 条。测试集中普通 967 条、推销 87 条、诈骗 106 条。

日常短信取自 NUS SMS Corpus（Chen 与 Kan，2013），用于度量误报：其中 9,000 条英文短信作为误报测试集，另有 2,000 条仅用于确定阈值。情绪词表由 GoEmotions（Demszky 等，2020）的 58,009 条标注评论经逐点互信息聚合得到 27 组，另补充少量中文情绪词。

阈值的选择只使用验证集：在 2,000 条阈值调校短信上把诈骗误报率控制在 1% 以内，并在此约束下最大化验证集诈骗召回。测试集不参与模型与阈值的选择。

## 4 实验结果与讨论

### 4.1 线上模型

词频加逻辑回归在测试集上的混淆矩阵如下：106 条诈骗短信中 99 条判为诈骗、7 条判为推销、0 条判为普通；967 条普通短信中 961 条判为普通、5 条判为诈骗；87 条推销短信中 57 条判为推销。对应的诈骗召回为 93.4%，宏平均 F1 为 86.6%，9,000 条日常短信中有 0.70% 被判为诈骗。

### 4.2 与其余模型的比较

同一划分下 22 个模型的主要结果如下（测试集诈骗样本 106 条）。

| 模型 | 测试集命中 | 宏平均 F1 | 日常短信误报率 |
| --- | --- | --- | --- |
| 词频 + 逻辑回归（线上采用） | 99（93.4%） | 86.6% | 0.70% |
| 线性 SGD（三类逻辑回归） | 101（95.3%） | 76.0% | 0.53% |
| 随机森林 | 101（95.3%） | 73.6% | 0.79% |
| 字符片段（3–5）+ 逻辑回归 | 96（90.6%） | 88.1% | 0.46% |
| 句向量 + 三类情绪得分 + 逻辑回归 | 98（92.5%） | 83.9% | 1.11% |
| DistilBERT（微调 2 轮） | 98（92.5%） | 84.2% | 0.92% |
| Qwen2.5-1.5B-Instruct（零样本） | 0（0.0%） | 27.1% | 0.43% |

三点值得说明。第一，随机森林与线性 SGD 在测试集上各多命中 2 条诈骗短信，但同时把更多推销短信判为普通，宏平均 F1 分别下降 13.0 与 10.6 个百分点；在浏览器端，树模型的体积也明显大于线性模型。第二，字符片段模型的宏平均 F1 高于词频模型（88.1% 对 86.6%），但验证集仅命中 92 条，按「以验证集诈骗召回为准」的选择规则未被采用。第三，DistilBERT 与句向量方案均未超过词频模型，而 Qwen2.5-1.5B 在零样本条件下几乎不输出诈骗类，抽查显示其把中奖、冻结、链接类短信判为推销。

### 4.3 情绪特征的消融

将 GoEmotions 的显性情绪词并入词频特征后，验证集与测试集召回同时下降（测试集 99 → 94 条），宏平均 F1 由 86.6% 升至 88.4%；改用紧急、恐惧、奖励、权威四类诱导线索后，测试集命中 98 条，宏平均 F1 为 84.0%。两种设置都未能提高诈骗召回。原因在于词频向量中 `urgent`、`prize` 等词已有独立维度，情绪列只是把同一批词重复计数；而在句向量中词语失去独立维度，情绪得分才可能补充信息——这也是 Shahriar 等（2022）在邮件钓鱼任务上报告增益的前提。

系统因此只把情绪作为解释输出：命中哪几类情绪词用于说明发送方在施压还是在许诺，不参与诈骗与否的判定。

### 4.4 字符伪装与还原

把字母间的 a、e、i、o、s 替换为 4、3、1、0、5 后，词频模型测试集命中由 99 降至 91 条（85.8%）；在分词前将夹在字母之间的数字还原为对应字母，可恢复到 99 条。该还原步骤改动了 18 条普通测试短信与 9,000 条日常短信中的 65 条的概率值，但没有改变任何一条的最终判定。

### 4.5 Guard 的覆盖范围

Guard 使用规则而非分类模型。在 9,000 条英文日常短信上，其触发率为 0.011%；在 8,000 条中文日常短信上为 0.05%；在测试集 967 条普通短信上为 0。相应地，规则只覆盖 7.5% 的测试诈骗短信，因为多数英文诈骗样本并不出现「扫码」「验证码」等字面动作。Guard 与 Read 承担不同目标：前者追求极低打扰、拦住最危险的即时动作，后者追求较高的诈骗召回。二者不可互相替代。

## 5 安装与运行

运行环境要求 Node.js 20 或更高版本，无需 Python 即可使用页面。

```bash
cd shunfang
npm install
npm run dev
```

浏览器访问 <http://127.0.0.1:3847>。模型文件位于 `shunfang/public/model/`，已随仓库提供，无需先行训练。若需长时间演示，可执行 `npm run build` 后 `npm start`，端口仍为 3847。

重新训练词频模型需要 Python 3.11 及以上版本与 `research/requirements.txt` 中的依赖，并按 `research/train_message_checker.py` 顶部注释准备语料。句向量、Qwen 与 DistilBERT 的对照脚本另需 PyTorch 与相应模型库，这些依赖不参与页面运行。

## 6 目录结构与文件说明

### 6.1 网址检查

| 文件 | 作用 |
| --- | --- |
| `research/url_checker/check_url.py` | 只依据地址字符串判断，不打开页面 |
| `research/url_checker/run_url_checker_demo.py` | 网址检查的演示入口 |
| `research/url_checker/export_url_model_to_browser.py` | 将训练好的模型导出为浏览器可读格式 |
| `research/url_checker/url_checker_model.joblib` | 已训练的网址判别模型 |
| `shunfang/src/lib/check-url.ts` | 网页端与 Python 一致的判定逻辑 |
| `shunfang/src/components/url-checker-panel.tsx` | 「链接」页面 |

### 6.2 短信检查

| 文件 | 作用 |
| --- | --- |
| `shunfang/src/lib/check-message.ts` | 判断一条短信属于普通、推销还是诈骗 |
| `shunfang/src/lib/find-secret-in-reply.ts` | 检出回复中的验证码、卡号与证件号 |
| `shunfang/src/lib/sample-messages.ts` | 页面内置示例 |
| `shunfang/src/components/shunfang-app.tsx` | 应用外壳与页面切换 |
| `shunfang/src/components/read-message-panel.tsx` | Read，单条消息判别 |
| `shunfang/src/components/stop-before-scan-panel.tsx` | Guard，高风险动作拦截 |
| `shunfang/src/components/block-secret-reply-panel.tsx` | Shield，敏感号码拦截 |
| `shunfang/src/components/experiment-notes-panel.tsx` | Notes，实验数据呈现 |
| `shunfang/src/components/highlight-matched-words.tsx` | 标出触发判定的词 |

### 6.3 训练与对比脚本

| 文件 | 作用 |
| --- | --- |
| `research/train_message_checker.py` | 训练词频加逻辑回归模型 |
| `research/compare_message_classifiers.py` | 朴素贝叶斯、支持向量机、字符模型等对比 |
| `research/compare_tree_and_neighbor_models.py` | 决策树、随机森林、梯度提升与近邻模型对比 |
| `research/compare_sentence_vector_models.py` | 句向量与情绪得分融合对比 |
| `research/compare_qwen_zero_shot.py` | Qwen2.5-1.5B 零样本对比 |
| `research/fine_tune_distilbert.py` | DistilBERT 微调 |
| `research/check_message_checker_matches_python.ts` | 校验浏览器得分与 Python 实现一致 |

对外入口函数为 `judgeUrl`（网址判别）、`checkMessage`（消息判别）与 `findSecretInReply`（敏感信息检出）。

## 7 Android 客户端与二维码遮挡模块

Android 客户端为单包发布，包名 `com.shunfang.app`，版本 1.5.1（versionCode 9），minSdk 24、targetSdk 36。它在原版功能之上合并了一个独立的二维码识别与遮挡模块（包名 `com.shunfang.qrguard`）。原版功能包括诈骗与钓鱼页面的告警、以及诈骗短信回复框的数字输入阻断；新增模块负责识别浏览器页面中的二维码并将其遮住。二维码模块依赖 `AccessibilityService.takeScreenshot`，需要 Android 11（API 30）及以上；低于该版本时其余功能正常，仅该模块不生效。

### 7.1 处理流程

模块以独立无障碍服务运行，仅在浏览器类应用处于前台时工作。每一轮处理依次为：截屏；将图像缩放至 900 px 宽并转为灰度；交由 ZXing 解码；若整屏命中不足 2 个二维码，再以 2×3 分块补扫，以缓解一屏多码时的互相干扰；由解码结果中的三个定位点反算屏幕矩形并向外扩张 42%；最后以 `TYPE_ACCESSIBILITY_OVERLAY` 覆盖黑色块，并拦截该区域的触摸。

关键参数为：扫描间隔 1,000 ms，命中后遮挡保持 3,000 ms，即每 4 秒完成一次「显示—清空」循环；单屏最多遮挡 12 块。服务跳过自身包名，因此不会干扰原版的告警页与短信页面。

### 7.2 隐私与边界

模块不申请 `INTERNET` 权限，自身不具备任何网络能力；截图只存在于内存，解码完成后立即回收，不写入存储。这一设定与网页版本一致：判断与处理均不离开设备。

已知限制有四项。其一，遮挡块会被截入下一帧，因此识别、遮挡、清空呈周期性闪烁，这是该方案的固有代价。其二，开启 `FLAG_SECURE` 的浏览器页面截图为空，无法识别。其三，只识别 QR Code，不识别条形码。其四，服务以包名关键字判定浏览器，目前覆盖 chrome、firefox、edge、samsung、quark、mqqbrowser 等，其他浏览器需在源码的 `BROWSER_HINTS` 中追加。

### 7.3 源码与安装包

模块源码、服务声明片段与构建文档位于 `android-qrguard/`：`src/` 为两个 Java 类与两个资源文件，`manifest/service-snippet.xml` 为合并进原包的服务声明，`tools/TestDetect.java` 为检测管线的回归测试，`docs/BUILD.md` 记录工具版本、编译与合并步骤及踩坑，`docs/PUBLISH.md` 说明发布时哪些文件应进入仓库、哪些只作为 Release 附件。

安装包为仓库根目录的 `shunfang-1.5.1-qr4s.apk`（31,433,531 字节），SHA-256 为 `ebaa01b2bbb9fe283ffe657c40bb29741dc021f22d6d60cf1387d99131ff152c`。仓库只保留这一份副本，模块目录内不再重复存放。安装后需在「设置 → 无障碍」中同时开启「瞬防二维码遮挡」与原版的页面遮挡服务。

构建还原需要 JDK 17、ECJ、R8/D8、aapt2、android.jar（API 35）、ZXing core 3.5.3、apktool 与 uber-apk-signer，具体版本与命令见 `android-qrguard/docs/BUILD.md`。模块的变更记录见同目录的 `CHANGELOG.md` 与 `RELEASE_NOTES.md`。

## 8 数据可得性、许可与伦理

标注短信与日常短信均来自公开语料，其许可由原始发布方决定，本仓库不重新分发训练文本，仅提供导出的模型文件与实验记录。清空原始语料后，`npm install && npm run dev` 仍可完整复现页面的全部判断。

系统默认不联网：消息文本、网址与判定结果均留在本地。这一设计既是隐私考虑，也限制了能力边界——页面不查询域名注册信息，也不做页面内容分析，因此无法识别「域名较新」或「网页仿冒登录框」这类需要外部信息的诈骗。

## 9 局限与后续工作

其一，词频模型以英文语料训练，中文场景主要依赖 Guard 的规则，覆盖范围有限。其二，Guard 的召回仅 7.5%，其定位是降低而非消除风险。其三，网址模型只使用字符串特征，对同形字、Unicode 混写与短链跳转的识别仍依赖规则。其四，系统给出的是单条消息的风险提示，不构成法律或金融建议。

后续工作包括：扩充中文标注数据并评估跨语言迁移；把网址模型扩展到同形字与国际化域名；在不牺牲召回的前提下压缩模型体积，以便在移动端离线运行（仓库附带 Android 安装包供演示）。

## 10 参考文献

1. Mishra, S., Soni, D. (2022). SMS Phishing Dataset for Machine Learning and Pattern Recognition. Mendeley Data, doi:10.17632/f45bkkt8pr.1.
2. Almeida, T., Hidalgo, J., Yamakami, A. (2011). Contributions to the Study of SMS Spam Filtering. UCI Machine Learning Repository, doi:10.24432/C5CC84.
3. Chen, T., Kan, M.-Y. (2013). Creating a Live, Public Short Message Service Corpus: The NUS SMS Corpus. Language Resources and Evaluation, 47(2), 299–355.
4. Demszky, D., et al. (2020). GoEmotions: A Dataset of Fine-Grained Emotions. ACL.
5. Shahriar, S., Mukherjee, A., Gnawali, O. (2022). Improving Phishing Detection with Psychological Traits. arXiv:2208.06792.
6. Timko, D., Rahman, M. L. (2024). Smishtank: Commercial SMS Phishing Datasets. CODASPY, doi:10.1145/3626232.3653282.
7. Timko, D., et al. (2023). Phishing in SMS: User Susceptibility. arXiv:2311.06911.
8. Seo, et al. (2024). Korean Smishing Corpus and Detection. IEEE Access, doi:10.1109/ACCESS.2024.3349577.
9. Sanh, V., et al. (2019). DistilBERT, a Distilled Version of BERT. arXiv:1910.01108.
10. Qwen Team (2024). Qwen2.5 Technical Report. arXiv:2412.15115.

## 11 文档与材料

- [README-userguide.md](README-userguide.md)：完整使用说明（英文）
- [android-qrguard/README.md](android-qrguard/README.md)：Android 客户端与二维码遮挡模块说明
- [android-qrguard/docs/BUILD.md](android-qrguard/docs/BUILD.md)：该模块的构建步骤、工具版本与问题记录
- `瞬防实验总结.docx`：研究目的、数据、模型与结果的中文总结
- `Shunfang_Submission_Report_DeAI_Final(1).docx`：课程提交报告
- `Shunfang_Final_Presentation_v5(1).pptx`：演示文稿
- `shunfang-1.5.1-qr4s.apk`：Android 客户端，31,433,531 字节，SHA-256 见 `android-qrguard/SHA256SUMS.txt`
