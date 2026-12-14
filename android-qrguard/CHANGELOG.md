# 变更记录

## 1.5.1-qr4s

- 新增二维码识别与遮挡模块（`com.shunfang.qrguard`），作为独立无障碍服务 `QrGuardService` 合并进原包。
- 识别管线：`takeScreenshot` → 缩放 900px 宽 → 灰度 → ZXing `QR_CODE` 解码 → 三分点反算矩形 → 覆盖层遮挡。
- 整屏快扫失败或命中不足 2 个时，追加 2x3 分块补扫，修复一屏多个二维码时整屏解码失败的问题。
- 修复分块扫描坐标偏移：`ResultPoint` 为裁剪区域相对坐标，需加回 `left/top` 偏移。
- 遮挡参数调整为每 4 秒一个循环（显示 3000ms + 空白 1000ms）。

## 1.5.1-qr

- 将二维码模块合并进原 APK，单包安装。
- 解决 aapt2 不接受 `$` 开头内部矢量子资源的问题：重命名为 `qrsub_*` 并同步 `public.xml` 与全部引用，资源 ID 保持不变。
- 校验原 `classes.dex`、`libreactnative.so` 与原始包逐字节一致。

## 1.0.0

- 首个独立辅助版 APK（包名 `com.shunfang.qrguard`），与主程序分体安装。