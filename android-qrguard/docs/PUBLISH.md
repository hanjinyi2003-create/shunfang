# 上传 GitHub 需要哪些文件

分两类：**源码仓库**里放文档与代码，**Release 附件**里放安装包。不要把 APK 提交进 git 历史。

## 一、源码仓库（提交到 git）

| 文件 / 目录 | 必需 | 作用 |
|---|---|---|
| `README.md` | 是 | 项目说明、功能、安装、限制、参数表 |
| `CHANGELOG.md` | 是 | 版本变更记录 |
| `RELEASE_NOTES.md` | 建议 | 对应本次 Release 的说明，可直接粘贴到 GitHub Release 正文 |
| `SHA256SUMS.txt` | 是 | 安装包校验值，用户下载后可自行核对 |
| `.gitignore` | 是 | 排除密钥、构建产物 |
| `src/` | 是 | 二维码模块源码（2 个 Java 类 + 2 个资源文件） |
| `manifest/service-snippet.xml` | 是 | 合并到原包时需要的服务声明片段 |
| `tools/TestDetect.java` | 是 | 检测管线回归测试 |
| `docs/BUILD.md` | 是 | 构建步骤、工具版本、踩坑记录 |
| `docs/PUBLISH.md` | 是 | 本文件 |
| `LICENSE` | 建议 | **需你自行决定**（MIT / Apache-2.0 等），不要默认沿用他人的许可 |

## 二、Release 附件（不建议进 git）

| 文件 | 说明 |
|---|---|
| `shunfang-1.5.1-qr4s.apk` | 安装包本体，作为 Release asset 上传 |
| `SHA256SUMS.txt` | 与 APK 一起挂在 Release 里方便核对 |

## 三、绝对不要上传

| 文件 | 原因 |
|---|---|
| `*.keystore` / `*.jks` / `siging.properties` | 签名私钥泄露后任何人都能伪造升级包 |
| 签名口令、密码 | 同上 |
| `proj/`（apktool 解码目录） | 数百 MB 中间产物，且包含原包全部资源 |
| `dl/`、`toolchain/` | 工具链二进制，按 `docs/BUILD.md` 让使用者自行下载 |
| 原版基线 APK | 若你对它没有分发权，不要公开；构建时由使用者自备 |

## 四、发布命令示例

```powershell
git init
git add README.md CHANGELOG.md RELEASE_NOTES.md SHA256SUMS.txt .gitignore src manifest tools docs
git commit -m "feat: 二维码识别遮挡模块 (1.5.1-qr4s)"
git branch -M main
git remote add origin https://github.com/<你的账号>/<仓库名>.git
git push -u origin main
```

创建 Release 并上传 APK：

```powershell
gh release create v1.5.1-qr4s `
  apk/shunfang-1.5.1-qr4s.apk SHA256SUMS.txt `
  --title "1.5.1-qr4s" `
  --notes-file RELEASE_NOTES.md
```

## 五、上传前自检

1. `git status` 确认没有 `*.keystore`、`*.jks`；
2. `apk/` 目录是否已加入 `.gitignore`（本仓库默认忽略了 `*.apk` 之外无限制，若不想提交二进制请手动排除）；
3. `SHA256SUMS.txt` 中的哈希与实际 APK 一致；
4. README 中的“已知限制”是否仍准确（尤其闪烁周期、Android 11+ 要求）。