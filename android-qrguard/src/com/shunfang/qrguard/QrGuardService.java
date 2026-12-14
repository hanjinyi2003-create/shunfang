package com.shunfang.qrguard;

import android.accessibilityservice.AccessibilityService;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.ColorSpace;
import android.hardware.HardwareBuffer;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.TextView;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.NotFoundException;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.Result;
import com.google.zxing.ResultPoint;
import com.google.zxing.common.HybridBinarizer;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

/**
 * 独立辅助服务：只在浏览器类应用处于前台时工作。
 * 通过无障碍 takeScreenshot 截图 -> ZXing 定位二维码 -> 无障碍覆盖层遮挡。
 * 与「瞬防」主程序完全隔离，不共享数据、不修改其行为。
 */
public class QrGuardService extends AccessibilityService {

    private static final String TAG = "QrGuard";

    /** 扫描间隔（毫秒） */
    private static final long SCAN_INTERVAL_MS = 1000L;
    /** 命中后遮挡保留时间（毫秒），避免刷新时闪烁 */
    private static final long KEEP_MS = 3000L;
    /** 单屏最多遮挡块数 */
    private static final int MAX_BOXES = 12;
    /** 截图缩放后的宽度，用于降低解码开销 */
    private static final int SCAN_WIDTH = 900;
    /** 小于该边长的框忽略 */
    private static final int MIN_BOX_PX = 56;
    /** 超过屏幕面积该比例的框忽略，防止误遮整屏 */
    private static final float MAX_AREA_RATIO = 0.45f;

    private static final String[] BROWSER_HINTS = {
            "browser", "chrome", "chromium", "firefox", "opera", "edge",
            "mtt", "ucmobile", "quark", "baidu", "sogou", "brave",
            "vivaldi", "duckduckgo", "yandex", "webview", "samsung"
    };

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final List<View> overlayViews = new ArrayList<View>();
    private WindowManager windowManager;
    private MultiFormatReader reader;
    private long lastHitAt = 0L;
    private boolean capturing = false;
    private volatile boolean alive = false;
    private int lastScreenW = 0;
    private int lastScreenH = 0;
    private long nextInterval = SCAN_INTERVAL_MS;

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            if (!alive) return;
            try {
                step();
            } catch (Throwable t) {
                Log.w(TAG, "step failed", t);
                clearOverlays();
            }
            if (alive) handler.postDelayed(this, nextInterval);
        }
    };

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        alive = true;
        windowManager = (WindowManager) getSystemService(WINDOW_SERVICE);
        reader = new MultiFormatReader();
        Map<DecodeHintType, Object> hints = new EnumMap<DecodeHintType, Object>(DecodeHintType.class);
        List<BarcodeFormat> formats = new ArrayList<BarcodeFormat>();
        formats.add(BarcodeFormat.QR_CODE);
        hints.put(DecodeHintType.POSSIBLE_FORMATS, formats);
        hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
        reader.setHints(hints);
        handler.postDelayed(tick, 600L);
        Log.i(TAG, "service connected");
    }

    @Override
    public void onDestroy() {
        alive = false;
        handler.removeCallbacksAndMessages(null);
        clearOverlays();
        super.onDestroy();
    }

    @Override
    public void onInterrupt() {
        // required by AccessibilityService
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // 事件仅用于触发一次即时刷新；没有事件时也由 tick 定时驱动
        if (!alive) return;
        if (event != null && event.getEventType() == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) {
            handler.removeCallbacks(tick);
            handler.postDelayed(tick, 250L);
        }
    }

    private void step() {
        if (windowManager == null) return;
        long now = System.currentTimeMillis();

        if (!isBrowserForeground()) {
            if (now - lastHitAt > KEEP_MS) clearOverlays();
            return;
        }
        if (capturing) return;

        capturing = true;
        try {
            takeScreenshot(Display.DEFAULT_DISPLAY, getMainExecutor(),
                    new TakeScreenshotCallback() {
                        @Override
                        public void onSuccess(ScreenshotResult result) {
                            Bitmap software = null;
                            HardwareBuffer buffer = null;
                            try {
                                buffer = result.getHardwareBuffer();
                                Bitmap wrapped = Bitmap.wrapHardwareBuffer(buffer, result.getColorSpace());
                                if (wrapped != null) {
                                    software = wrapped.copy(Bitmap.Config.ARGB_8888, false);
                                }
                            } catch (Throwable t) {
                                Log.w(TAG, "wrap failed", t);
                            } finally {
                                if (buffer != null) {
                                    try {
                                        buffer.close();
                                    } catch (Throwable ignored) {
                                    }
                                }
                            }
                            try {
                                if (software != null) {
                                    List<Rect> boxes = detect(software);
                                    if (!boxes.isEmpty()) {
                                        lastHitAt = System.currentTimeMillis();
                                        drawOverlays(boxes);
                                    } else if (System.currentTimeMillis() - lastHitAt > KEEP_MS) {
                                        clearOverlays();
                                    }
                                }
                            } catch (Throwable t) {
                                Log.w(TAG, "scan failed", t);
                            } finally {
                                if (software != null) software.recycle();
                                capturing = false;
                            }
                        }

                        @Override
                        public void onFailure(int errorCode) {
                            capturing = false;
                            // 3 = ERROR_TAKE_SCREENSHOT_INTERVAL_TIME_SHORT，被限频时退避
                            nextInterval = (errorCode == 3) ? 2500L : SCAN_INTERVAL_MS;
                            Log.w(TAG, "screenshot failed code=" + errorCode);
                        }
                    });
        } catch (Throwable t) {
            capturing = false;
            nextInterval = SCAN_INTERVAL_MS;
            Log.w(TAG, "takeScreenshot threw", t);
        }
        if (nextInterval != SCAN_INTERVAL_MS && !capturing) {
            // 恢复默认节奏
            nextInterval = SCAN_INTERVAL_MS;
        }
    }

    private boolean isBrowserForeground() {
        try {
            AccessibilityNodeInfo root = getRootInActiveWindow();
            if (root == null) return false;
            CharSequence cs = root.getPackageName();
            String pkg = cs == null ? null : cs.toString();
            root.recycle();
            if (pkg == null) return false;
            String own = getPackageName();
            if (pkg.equals(own)) return false;
            if (pkg.equals("com.shunfang.app")) return false; // 不干扰主程序
            String lower = pkg.toLowerCase();
            for (int i = 0; i < BROWSER_HINTS.length; i++) {
                if (lower.contains(BROWSER_HINTS[i])) return true;
            }
            return false;
        } catch (Throwable t) {
            return false;
        }
    }

    private List<Rect> detect(Bitmap src) {
        List<Rect> out = new ArrayList<Rect>();
        int sw = src.getWidth();
        int sh = src.getHeight();
        if (sw <= 0 || sh <= 0) return out;

        int targetW = Math.min(SCAN_WIDTH, sw);
        float scale = (float) sw / (float) targetW;
        int targetH = Math.max(1, Math.round(sh / scale));

        Bitmap small;
        try {
            small = Bitmap.createScaledBitmap(src, targetW, targetH, false);
        } catch (Throwable t) {
            return out;
        }
        if (small == null) return out;

        int[] argb = new int[targetW * targetH];
        small.getPixels(argb, 0, targetW, 0, 0, targetW, targetH);
        if (small != src) small.recycle();

        byte[] gray = new byte[targetW * targetH];
        for (int i = 0; i < argb.length; i++) {
            int c = argb[i];
            int r = (c >> 16) & 0xff;
            int g = (c >> 8) & 0xff;
            int b = c & 0xff;
            gray[i] = (byte) (((77 * r + 150 * g + 29 * b) >> 8) & 0xff);
        }

        double maxArea = (double) sw * (double) sh * MAX_AREA_RATIO;

        // 快路径：整屏识别
        decodeRegion(gray, targetW, targetH, 0, 0, targetW, targetH, scale, sw, sh, maxArea, out);

        // 整屏失败或只找到一个时，分块补扫，避免一屏多个二维码时互相干扰
        if (out.size() < 2) {
            int cols = 2;
            int rows = 3;
            int tw = targetW / cols;
            int th = targetH / rows;
            int ox = Math.round(tw * 0.14f);
            int oy = Math.round(th * 0.14f);
            for (int r = 0; r < rows; r++) {
                for (int c = 0; c < cols; c++) {
                    int l = Math.max(0, c * tw - ox);
                    int t = Math.max(0, r * th - oy);
                    int rr = Math.min(targetW, (c + 1) * tw + ox);
                    int bb = Math.min(targetH, (r + 1) * th + oy);
                    decodeRegion(gray, targetW, targetH, l, t, rr - l, bb - t,
                            scale, sw, sh, maxArea, out);
                    if (out.size() >= MAX_BOXES) return out;
                }
            }
        }
        return out;
    }

    private void decodeRegion(byte[] gray, int gw, int gh, int left, int top, int w, int h,
                              float scale, int sw, int sh, double maxArea, List<Rect> out) {
        if (w <= 0 || h <= 0) return;
        int guard = 0;
        while (guard++ < 4 && out.size() < MAX_BOXES) {
            Rect found = null;
            try {
                PlanarYUVLuminanceSource source =
                        new PlanarYUVLuminanceSource(gray, gw, gh, left, top, w, h, false);
                BinaryBitmap bitmap = new BinaryBitmap(new HybridBinarizer(source));
                Result result = reader.decodeWithState(bitmap);
                if (result != null) {
                    found = toScreenRect(result, left, top, scale, sw, sh, maxArea);
                }
            } catch (NotFoundException nf) {
                break;
            } catch (Throwable t) {
                break;
            } finally {
                reader.reset();
            }
            if (found == null) break;
            if (!isDuplicate(out, found)) out.add(found);
            // 抹掉已识别区域，继续找同一区域内的下一个
            erase(gray, gw, gh, found, scale);
        }
    }

    private boolean isDuplicate(List<Rect> boxes, Rect r) {
        int cx = r.centerX();
        int cy = r.centerY();
        for (int i = 0; i < boxes.size(); i++) {
            Rect b = boxes.get(i);
            if (Math.abs(b.centerX() - cx) < 40 && Math.abs(b.centerY() - cy) < 40) return true;
        }
        return false;
    }

    private Rect toScreenRect(Result result, int offsetX, int offsetY,
                              float scale, int sw, int sh, double maxArea) {
        ResultPoint[] points = result.getResultPoints();
        if (points == null || points.length == 0) return null;
        float minX = Float.MAX_VALUE, minY = Float.MAX_VALUE;
        float maxX = -1f, maxY = -1f;
        for (int i = 0; i < points.length; i++) {
            ResultPoint p = points[i];
            if (p == null) continue;
            // ResultPoint 是相对于裁剪区域的坐标，需要加回偏移
            float px = p.getX() + offsetX;
            float py = p.getY() + offsetY;
            if (px < minX) minX = px;
            if (py < minY) minY = py;
            if (px > maxX) maxX = px;
            if (py > maxY) maxY = py;
        }
        if (maxX <= 0 || maxY <= 0) return null;

        float w = maxX - minX;
        float h = maxY - minY;
        // 三个定位点只覆盖二维码的一部分，向外扩一圈
        float padX = Math.max(w * 0.42f, 12f);
        float padY = Math.max(h * 0.42f, 12f);

        int left = (int) ((minX - padX) * scale);
        int top = (int) ((minY - padY) * scale);
        int right = (int) ((maxX + padX) * scale);
        int bottom = (int) ((maxY + padY) * scale);

        left = Math.max(0, left);
        top = Math.max(0, top);
        right = Math.min(sw, right);
        bottom = Math.min(sh, bottom);

        if (right - left < MIN_BOX_PX || bottom - top < MIN_BOX_PX) return null;
        if ((double) (right - left) * (double) (bottom - top) > maxArea) return null;
        return new Rect(left, top, right, bottom);
    }

    private void erase(byte[] gray, int w, int h, Rect screenRect, float scale) {
        int l = Math.max(0, (int) (screenRect.left / scale));
        int t = Math.max(0, (int) (screenRect.top / scale));
        int r = Math.min(w, (int) (screenRect.right / scale));
        int b = Math.min(h, (int) (screenRect.bottom / scale));
        for (int y = t; y < b; y++) {
            int base = y * w;
            for (int x = l; x < r; x++) {
                gray[base + x] = (byte) 0xff;
            }
        }
    }

    private void drawOverlays(List<Rect> boxes) {
        if (windowManager == null) return;
        lastScreenW = getResources().getDisplayMetrics().widthPixels;
        lastScreenH = getResources().getDisplayMetrics().heightPixels;

        // 多余的旧视图先移除
        while (overlayViews.size() > boxes.size()) {
            View v = overlayViews.remove(overlayViews.size() - 1);
            removeViewQuietly(v);
        }

        for (int i = 0; i < boxes.size(); i++) {
            Rect r = boxes.get(i);
            View v;
            if (i < overlayViews.size()) {
                v = overlayViews.get(i);
                WindowManager.LayoutParams lp = (WindowManager.LayoutParams) v.getLayoutParams();
                if (lp != null) {
                    lp.x = r.left;
                    lp.y = r.top;
                    lp.width = r.width();
                    lp.height = r.height();
                    try {
                        windowManager.updateViewLayout(v, lp);
                    } catch (Throwable t) {
                        Log.w(TAG, "update overlay failed", t);
                    }
                }
            } else {
                v = buildOverlayView();
                WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                        r.width(), r.height(),
                        WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                                | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                        PixelFormat.TRANSLUCENT);
                lp.gravity = Gravity.TOP | Gravity.LEFT;
                lp.x = r.left;
                lp.y = r.top;
                try {
                    windowManager.addView(v, lp);
                    overlayViews.add(v);
                } catch (Throwable t) {
                    Log.w(TAG, "add overlay failed", t);
                }
            }
        }
    }

    private View buildOverlayView() {
        TextView tv = new TextView(this);
        tv.setText("Don't scan");
        tv.setTextColor(Color.WHITE);
        tv.setTextSize(14f);
        tv.setGravity(Gravity.CENTER);
        tv.setBackgroundColor(Color.BLACK);
        tv.setAlpha(0.97f);
        tv.setClickable(true);
        tv.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                // 吞掉点击，避免穿透到页面
            }
        });
        return tv;
    }

    private void clearOverlays() {
        for (int i = 0; i < overlayViews.size(); i++) {
            removeViewQuietly(overlayViews.get(i));
        }
        overlayViews.clear();
    }

    private void removeViewQuietly(View v) {
        if (windowManager == null || v == null) return;
        try {
            windowManager.removeViewImmediate(v);
        } catch (Throwable ignored) {
        }
    }
}