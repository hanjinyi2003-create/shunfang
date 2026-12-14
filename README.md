# 瞬防 Shunfang

在自己电脑上先看一眼再行动：一条短信或 WhatsApp 消息，是在让你扫码、报验证码、点链接，还是转账。所有判断都在浏览器里完成，消息内容不上传。

## 五个页面

| 页面 | 作用 |
| --- | --- |
| 读一条消息 Read | 判断一条消息是普通、推销还是诈骗，并标出对方想让你产生的情绪 |
| 扫码或转账前停一下 Guard | 给小孩和长辈用：三个大问题，或直接贴一条消息；出现扫码、验证码、转账就把整屏拦下 |
| 拦住回复里的钥匙 Shield | 回复框自动找出验证码、卡号、证件号，默认不发送 |
| 链接 Link | 只判断网址本身，不打开页面 |
| 实验对照 Notes | 22 个模型的对比结果 |

## 为什么「链接」要单独一页

短信模型在分词时，所有网址都会被收成同一个 `url`，所以它分不出 `whatsapp.com` 和 `whats-app.com`。链接判断因此单独做了一页，导航上叫「链接」（Link）。

页面上可以直接试这两条：

- `www.whatsapp.com` → Normal
- `www.whats-app.com` → Scam domain，impersonates whatsapp

链接页的规则：短链、随便放网页的域名、仿冒品牌先按规则判，其余域名再用字符片段（3–5 个字符）加逻辑回归打分，阈值 0.4。

## 本机运行

需要 Node.js 20 或更新版本。

```bash
cd shunfang
npm install
npm run dev
```

打开 <http://127.0.0.1:3847>。模型文件已经放在 `shunfang/public/model/`，不用先训练。

## 文件都在做什么

网址检查：

- `research/url_checker/check_url.py`：只看地址，不打开页面
- `research/url_checker/run_url_checker_demo.py`：网址检查的演示页
- `research/url_checker/export_url_model_to_browser.py`：把模型导出给网页
- `research/url_checker/url_checker_model.joblib`：训练好的网址模型
- `shunfang/src/lib/check-url.ts`：网页里用的同一套判断
- `shunfang/src/components/url-checker-panel.tsx`：「链接」这一页

短信检查：

- `shunfang/src/lib/check-message.ts`：判断一条短信是普通、推销还是诈骗
- `shunfang/src/lib/find-secret-in-reply.ts`：在回复里找验证码、卡号、证件号
- `shunfang/src/lib/sample-messages.ts`：页面上的例子
- `shunfang/src/components/shunfang-app.tsx`：整个应用
- `shunfang/src/components/read-message-panel.tsx`：Read，读一条消息
- `shunfang/src/components/stop-before-scan-panel.tsx`：Guard，扫码或转账之前停下
- `shunfang/src/components/block-secret-reply-panel.tsx`：Shield，拦住回复里的钥匙
- `shunfang/src/components/experiment-notes-panel.tsx`：Notes，实验对照
- `shunfang/src/components/highlight-matched-words.tsx`：标出命中的词

训练和对照脚本：

- `research/train_message_checker.py`：训练短信模型
- `research/compare_message_classifiers.py`、`research/compare_tree_and_neighbor_models.py`：朴素贝叶斯、支持向量机、树模型等对比
- `research/compare_sentence_vector_models.py`：句向量对比
- `research/compare_qwen_zero_shot.py`：Qwen 零样本对比
- `research/fine_tune_distilbert.py`：DistilBERT 微调

入口函数：`judgeUrl` 判断一个网址，`checkMessage` 判断一条短信，`findSecretInReply` 找不该发出去的号码。

## 更多材料

- [README-userguide.md](README-userguide.md)：较完整的使用说明
- `瞬防实验总结.docx`：目的、数据、模型、结果与已发表方法的对比
- `Shunfang_Submission_Report_DeAI_Final.docx`：提交报告
- `Shunfang_Final_Presentation_v5.pptx`：演示文稿
- `shunfang-1.5.1-qr4s.apk`：Android 安装包
