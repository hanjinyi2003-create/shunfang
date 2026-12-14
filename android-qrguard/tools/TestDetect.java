import com.google.zxing.BarcodeFormat;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.EncodeHintType;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.NotFoundException;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.Result;
import com.google.zxing.ResultPoint;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeWriter;

import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

/** 纯 Java SE 侧验证：模拟服务里的 detect() 管线，确认能定位二维码并算出遮挡矩形。 */
public class TestDetect {

    static final int MAX_BOXES = 12;
    static final int SCAN_WIDTH = 900;
    static final int MIN_BOX_PX = 56;
    static final float MAX_AREA_RATIO = 0.45f;

    public static void main(String[] args) throws Exception {
        runCase("单个二维码", 1);
        runCase("两个二维码", 2);
        runCase("缩小页面(1080x2400 满屏截图)", 1);
    }

    static void runCase(String name, int count) throws Exception {
        int W = 600, H = 1000;
        if (name.contains("满屏")) { W = 1080; H = 2400; }
        BufferedImage img = new BufferedImage(W, H, BufferedImage.TYPE_INT_RGB);
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) img.setRGB(x, y, 0xFFFFFF);

        int[][] expect = new int[count][4];
        QRCodeWriter writer = new QRCodeWriter();
        Map<EncodeHintType, Object> hints = new EnumMap<EncodeHintType, Object>(EncodeHintType.class);
        hints.put(EncodeHintType.MARGIN, 2);

        for (int i = 0; i < count; i++) {
            int size = W >= 1000 ? 360 : 220;
            BitMatrix m = writer.encode("https://example.com/pay?id=" + i, BarcodeFormat.QR_CODE, size, size, hints);
            int ox = 60 + i * (size + 60);
            int oy = 300 + i * 40;
            for (int y = 0; y < m.getHeight(); y++)
                for (int x = 0; x < m.getWidth(); x++)
                    if (m.get(x, y)) img.setRGB(ox + x, oy + y, 0x000000);
            expect[i] = new int[]{ox, oy, ox + size, oy + size};
        }

        int[] argb = new int[W * H];
        img.getRGB(0, 0, W, H, argb, 0, W);

        int targetW = Math.min(SCAN_WIDTH, W);
        float scale = (float) W / (float) targetW;
        int targetH = Math.max(1, Math.round(H / scale));

        // 与 Service 相同的最近邻缩放（此处用简单采样模拟 createScaledBitmap）
        int[] small = new int[targetW * targetH];
        for (int y = 0; y < targetH; y++) {
            int sy = Math.min(H - 1, (int) (y * scale));
            for (int x = 0; x < targetW; x++) {
                int sx = Math.min(W - 1, (int) (x * scale));
                small[y * targetW + x] = argb[sy * W + sx];
            }
        }

        byte[] gray = new byte[targetW * targetH];
        for (int i = 0; i < small.length; i++) {
            int c = small[i];
            int r = (c >> 16) & 0xff, g = (c >> 8) & 0xff, b = c & 0xff;
            gray[i] = (byte) (((77 * r + 150 * g + 29 * b) >> 8) & 0xff);
        }

        MultiFormatReader reader = new MultiFormatReader();
        Map<DecodeHintType, Object> dh = new EnumMap<DecodeHintType, Object>(DecodeHintType.class);
        List<BarcodeFormat> fs = new ArrayList<BarcodeFormat>();
        fs.add(BarcodeFormat.QR_CODE);
        dh.put(DecodeHintType.POSSIBLE_FORMATS, fs);
        dh.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
        reader.setHints(dh);

        double maxArea = (double) W * (double) H * MAX_AREA_RATIO;
        List<int[]> boxes = new ArrayList<int[]>();
        long t0 = System.currentTimeMillis();

        decodeRegion(gray, targetW, targetH, 0, 0, targetW, targetH, scale, W, H, maxArea, boxes, reader);

        if (boxes.size() < 2) {
            int cols = 2, rows = 3;
            int tw = targetW / cols, th = targetH / rows;
            int ox = Math.round(tw * 0.14f), oy = Math.round(th * 0.14f);
            for (int r = 0; r < rows; r++) {
                for (int c = 0; c < cols; c++) {
                    int l = Math.max(0, c * tw - ox);
                    int t = Math.max(0, r * th - oy);
                    int rr = Math.min(targetW, (c + 1) * tw + ox);
                    int bb = Math.min(targetH, (r + 1) * th + oy);
                    decodeRegion(gray, targetW, targetH, l, t, rr - l, bb - t,
                            scale, W, H, maxArea, boxes, reader);
                    if (boxes.size() >= MAX_BOXES) break;
                }
            }
        }
        long cost = System.currentTimeMillis() - t0;

        System.out.println("== " + name + " ==");
        System.out.println("   图幅 " + W + "x" + H + " 缩放后 " + targetW + "x" + targetH
                + "  识别到 " + boxes.size() + " 个  耗时 " + cost + "ms");
        boolean ok = boxes.size() >= count;
        for (int i = 0; i < count; i++) {
            boolean hit = false;
            for (int j = 0; j < boxes.size(); j++) {
                int[] b = boxes.get(j);
                int[] e = expect[i];
                if (b[0] <= e[0] + 8 && b[1] <= e[1] + 8 && b[2] >= e[2] - 8 && b[3] >= e[3] - 8) hit = true;
            }
            System.out.println("   QR#" + i + " 期望[" + expect[i][0] + "," + expect[i][1] + ","
                    + expect[i][2] + "," + expect[i][3] + "] 覆盖=" + hit);
            ok = ok && hit;
        }
        for (int j = 0; j < boxes.size(); j++) {
            int[] b = boxes.get(j);
            System.out.println("   遮挡框#" + j + " [" + b[0] + "," + b[1] + "," + b[2] + "," + b[3] + "] "
                    + (b[2] - b[0]) + "x" + (b[3] - b[1]));
        }
        System.out.println("   结果: " + (ok ? "PASS" : "FAIL"));
    }

    static void decodeRegion(byte[] gray, int gw, int gh, int left, int top, int w, int h,
                             float scale, int sw, int sh, double maxArea,
                             List<int[]> out, MultiFormatReader reader) {
        if (w <= 0 || h <= 0) return;
        int guard = 0;
        while (guard++ < 4 && out.size() < MAX_BOXES) {
            int[] found = null;
            try {
                PlanarYUVLuminanceSource src =
                        new PlanarYUVLuminanceSource(gray, gw, gh, left, top, w, h, false);
                Result res = reader.decodeWithState(new BinaryBitmap(new HybridBinarizer(src)));
                found = toScreenRect(res, left, top, scale, sw, sh, maxArea);
            } catch (NotFoundException nf) {
                break;
            } catch (Throwable t) {
                break;
            } finally {
                reader.reset();
            }
            if (found == null) break;
            if (!isDuplicate(out, found)) out.add(found);
            erase(gray, gw, gh, found, scale);
        }
    }

    static boolean isDuplicate(List<int[]> boxes, int[] r) {
        int cx = (r[0] + r[2]) / 2, cy = (r[1] + r[3]) / 2;
        for (int[] b : boxes) {
            if (Math.abs((b[0] + b[2]) / 2 - cx) < 40 && Math.abs((b[1] + b[3]) / 2 - cy) < 40) return true;
        }
        return false;
    }

    static int[] toScreenRect(Result result, int offsetX, int offsetY,
                              float scale, int sw, int sh, double maxArea) {
        ResultPoint[] points = result.getResultPoints();
        if (points == null || points.length == 0) return null;
        float minX = Float.MAX_VALUE, minY = Float.MAX_VALUE, maxX = -1f, maxY = -1f;
        for (ResultPoint p : points) {
            if (p == null) continue;
            float px = p.getX() + offsetX;
            float py = p.getY() + offsetY;
            minX = Math.min(minX, px);
            minY = Math.min(minY, py);
            maxX = Math.max(maxX, px);
            maxY = Math.max(maxY, py);
        }
        if (maxX <= 0 || maxY <= 0) return null;
        float w = maxX - minX, h = maxY - minY;
        float padX = Math.max(w * 0.42f, 12f);
        float padY = Math.max(h * 0.42f, 12f);
        int left = Math.max(0, (int) ((minX - padX) * scale));
        int top = Math.max(0, (int) ((minY - padY) * scale));
        int right = Math.min(sw, (int) ((maxX + padX) * scale));
        int bottom = Math.min(sh, (int) ((maxY + padY) * scale));
        if (right - left < MIN_BOX_PX || bottom - top < MIN_BOX_PX) return null;
        if ((double) (right - left) * (double) (bottom - top) > maxArea) return null;
        return new int[]{left, top, right, bottom};
    }

    static void erase(byte[] gray, int w, int h, int[] r, float scale) {
        int l = Math.max(0, (int) (r[0] / scale));
        int t = Math.max(0, (int) (r[1] / scale));
        int rr = Math.min(w, (int) (r[2] / scale));
        int b = Math.min(h, (int) (r[3] / scale));
        for (int y = t; y < b; y++) {
            int base = y * w;
            for (int x = l; x < rr; x++) gray[base + x] = (byte) 0xff;
        }
    }
}