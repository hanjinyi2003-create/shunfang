# 瞬防 · 二维码遮挡（Shunfang QRGuard）

在「瞬防」1.5.1 原版基础上，合并了一个独立的**二维码识别与遮挡**模块。原有功能保持不变。

本目录保存该模块的源码与构建文档；安装包位于仓库根目录的 `shunfang-1.5.1-qr4s.apk`（SHA-256 见 `SHA256SUMS.txt`），不重复存放。

## 功能

| 功能 | 来源 | 说明 |
|---|---|---|
| 诈骗 / 钓鱼页面告警 | 原版 | 收到诈骗短信后，跳转到本应用的告警页 |
| 二维码识别与遮挡 | 本模块 | 浏览器页面上被识别为二维码的方块，用黑色块盖住，阻止扫描 |
| 诈骗短信回复阻断 | 原版 | 回复框禁止输入数字，发送按钮被遮挡 |

## 版本与兼容性

- 包名：`com.shunfang.app`
- 版本：`1.5.1`（versionCode 9）
- minSdk 24 / targetSdk 36
- **二维码模块需要 Android 11 及以上**（依赖 `AccessibilityService.takeScreenshot`，API 30 起提供）；低于该版本时其余功能正常，仅二维码模块不生效

## 安装

1. 安装仓库根目录的 `shunfang-1.5.1-qr4s.apk`；
2. 若手机上已有旧版且签名不同，先卸载（卸载会清空诈骗案件数据）；
3. 打开应用，按提示授予短信 / 通知权限；
4. 进入「设置 → 无障碍」，开启**两个**开关：
   - `瞬防二维码遮挡`（本模块，负责二维码识别与遮挡）
   - 原版的页面遮挡服务（负责告警与短信页面遮挡）

## 二维码模块工作方式

```
AccessibilityService（仅在浏览器类应用处于前台时工作）
  → takeScreenshot 截图（服务配置声明 canTakeScreenshot=true）
  → 缩放到 900px 宽 → 转灰度
  → ZXing 解码（整屏快扫）
  → 命中不足 2 个时，再做 2x3 分块补扫（解决一屏多个二维码互相干扰）
  → 由 ResultPoint 反算屏幕矩形，外扩 42%
  → TYPE_ACCESSIBILITY_OVERLAY 覆盖黑色块，吞掉触摸
```

参数：

| 常量 | 值 | 含义 |
|---|---|---|
| `SCAN_INTERVAL_MS` | 1000 | 每秒截屏扫描一次 |
| `KEEP_MS` | 3000 | 命中后遮挡保持 3 秒 |
| 周期 | 4000 | 显示 3 秒 + 空白 1 秒，即每 4 秒闪一次 |
| `SCAN_WIDTH` | 900 | 解码前缩放宽 |
| `MAX_BOXES` | 12 | 单屏最多遮挡块数 |

跳过自身的包名（含 `com.shunfang.app`），不会干扰原版的告警页与短信页面。

## 目录结构

```
.
├── README.md
├── CHANGELOG.md
├── RELEASE_NOTES.md
├── SHA256SUMS.txt
├── .gitignore
├── src/
│   ├── com/shunfang/qrguard/QrGuardService.java
│   ├── com/shunfang/qrguard/MainActivity.java
│   └── res/
│       ├── xml/qr_service.xml
│       └── values/qrguard_strings.xml
├── manifest/
│   └── service-snippet.xml
├── tools/
│   ├── build.ps1          编译 + 打包 + 对齐 + 签名的参考脚本
│   └── TestDetect.java    检测管线自测（纯 Java SE，可用真实二维码图片回归）
└── docs/
    ├── BUILD.md           构建步骤与工具版本
    └── PUBLISH.md         上传 GitHub 时需要哪些文件
```

## 安全与隐私

- 不申请 `INTERNET` 权限，模块本身无任何网络能力；
- 截图只存在于内存中，解码完成后立即回收，不落盘、不上传；
- 无障碍服务只在浏览器类应用前台时工作，其余场景不截图；
- 源码不包含任何签名密钥，请勿把 `*.keystore` / `*.jks` / 密码提交到仓库。

## 已知限制

- 遮挡块本身会被截进下一帧，因此识别 → 遮挡 → 清空会周期闪烁（当前 4 秒一次）；这是本方案固有代价。
- 开启 `FLAG_SECURE` 的浏览器（部分隐私模式）截图为空，无法识别。
- 只识别二维码（QR Code），不识别条形码。
- 仅当包名包含 `browser / chrome / firefox / edge / samsung / quark / mqqbrowser` 等关键字时才工作，其他浏览器需在 `BROWSER_HINTS` 中追加。

## 免责声明

本项目用于反诈防护场景。请勿将其用于限制他人设备、监控或任何未经授权的用途。