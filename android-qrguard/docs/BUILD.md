# 构建说明

## 工具版本（本次实际使用）

| 工具 | 版本 | 获取方式 |
|---|---|---|
| JDK | 17（JRE 即可运行以下 jar） | 任意 JDK 17 |
| ECJ | 3.38.0 | `org.eclipse.jdt:ecj:3.38.0` |
| R8 / D8 | 8.1.56 | `com.android.tools:r8:8.1.56` |
| aapt2 | 8.1.0-10154469 | `com.android.tools.build:aapt2:8.1.0-10154469-windows` |
| android.jar | API 35 | Android SDK platform 35 |
| ZXing core | 3.5.3 | `com.google.zxing:core:3.5.3` |
| apktool | 3.x | apktool 官方 release |
| uber-apk-signer | 1.x | 用于 zipalign 校验后的签名 |

国内网络可替换为镜像：

- 腾讯 Android SDK 镜像：`https://mirrors.cloud.tencent.com/AndroidSDK/`
- 阿里云 Maven 镜像：`https://maven.aliyun.com/repository/google`、`/public`

## 一、编译二维码模块

```powershell
java -jar ecj.jar -source 1.8 -target 1.8 -nowarn `
  -bootclasspath android.jar -cp zxing-core.jar `
  -d classes <所有 src 下的 .java>

java -cp r8.jar com.android.tools.r8.D8 --release --min-api 30 `
  --lib android.jar --output dex <classes 下所有 .class> zxing-core.jar
```

产物：`dex/classes.dex`（约 469 KB，含 ZXing）。它是最终 APK 里的 `classes2.dex`。

## 二、把模块合并进原 APK

```powershell
# 1. 只解码资源与清单，保留原 classes.dex 不动
java -jar apktool.jar d -s -f --frame-path .\fw -o proj base.apk

# 2. 追加服务声明（见 manifest/service-snippet.xml）
#    在 proj\AndroidManifest.xml 的 <application> 内插入该节点

# 3. 复制资源
#    src\res\xml\qr_service.xml      -> proj\res\xml\qr_service.xml
#    src\res\values\qrguard_strings.xml -> proj\res\values\qrguard_strings.xml

# 4. 重新编译资源并打包
java -jar apktool.jar b proj -o merged.apk --frame-path .\fw --aapt aapt2.exe

# 5. 加入模块 dex
#    merged.apk 内追加 classes2.dex；Android 5.0+ 会自动加载 classes*.dex

# 6. 对齐与签名
zipalign.exe -p -f 4 merged.apk aligned.apk
java -jar uber-apk-signer.jar -a aligned.apk --ks release.keystore --ksAlias <alias> ...
```

## 三、踩坑记录

### 1. `$` 开头的内部矢量子资源

原包里存在 `res/drawable/$avd_hide_password__0.xml` 这类资源（由 `<aapt:attr>` 内联路径生成）。aapt2 会以
`invalid entry name` 拒绝编译。

处理：统一重命名为 `qrsub_*`，并同步三处

- 文件名本身
- `res/values/public.xml` 中的 `name="$..."` 声明
- 所有引用，如 `<animated-vector android:drawable="@drawable/$avd_hide_password__0">`

由于 `public.xml` 保留了原有 ID，重命名后资源 ID 保持不变，主程序仍能正确取到资源。实测 6117 个原资源 ID 全部一致。

### 2. `ResultPoint` 是裁剪区域相对坐标

分块扫描时若直接按整图坐标换算，遮挡框会整体偏移。必须加回裁剪原点：

```java
float px = p.getX() + offsetX;
float py = p.getY() + offsetY;
```

### 3. 一屏多个二维码时整屏解码失败

ZXing 在多码同屏时可能直接抛 `NotFoundException`。处理：整屏快扫失败则退化为 2x3 带重叠的分块扫描。

### 4. apktool 默认写用户目录

`apktool` 默认把框架文件写到 `%LOCALAPPDATA%\apktool`，在受限环境下会失败。使用 `--frame-path <本地目录>` 规避。

## 四、回归测试

```powershell
java -jar ecj.jar -source 1.8 -target 1.8 -cp zxing-core.jar -d testout tools\TestDetect.java
java -cp "testout;zxing-core.jar" TestDetect
```

用例：单个二维码、两个二维码、1080x2400 满屏缩放。三个用例应全部 PASS，并打印遮挡矩形与期望矩形的覆盖关系。