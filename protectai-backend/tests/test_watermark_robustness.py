"""
增强版 DCT 水印鲁棒性测试

测试场景:
  1. 无攻击 (基线)
  2. JPEG 压缩 (quality 85/75/50/30)
  3. 缩放攻击 (下采样后上采样)
  4. 高斯模糊
  5. 裁剪 (保留 75%/50%)
  6. 高斯噪声
  7. 旋转

运行方式:
  cd g:\\ProtectAI\\protectai-backend
  .\\venv\\Scripts\\python.exe -m tests.test_watermark_robustness

  也可指定自己的测试图片:
  .\\venv\\Scripts\\python.exe -m tests.test_watermark_robustness --image path/to/image.jpg
"""

import argparse
import os
import sys
import time

import cv2
import numpy as np

# 确保能 import app 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.watermark import (
    embed_watermark,
    extract_watermark,
    DEFAULT_COPYRIGHT,
    DEFAULT_USER_ID,
)
from app.core.quality import evaluate


# ---------------------------------------------------------------------------
# 测试用图生成
# ---------------------------------------------------------------------------

def generate_test_image(size=512):
    """生成一张带纹理的彩色测试图 (渐变 + 几何形状 + 噪点纹理)"""
    img = np.zeros((size, size, 3), dtype=np.uint8)

    # 渐变背景
    for y in range(size):
        for c in range(3):
            img[:, :, c] = np.linspace(30 + c * 20, 200 - c * 30, size, dtype=np.uint8)

    # 几何形状
    cv2.rectangle(img, (50, 50), (200, 200), (60, 120, 200), -1)
    cv2.circle(img, (350, 150), 80, (200, 80, 60), -1)
    cv2.ellipse(img, (150, 380), (100, 50), 30, 0, 360, (80, 200, 120), -1)
    cv2.line(img, (0, 0), (size, size), (255, 255, 255), 3)
    cv2.line(img, (size, 0), (0, size), (200, 200, 200), 2)

    # 文字
    cv2.putText(img, "ProtectAI Test", (100, 280), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (240, 240, 240), 2)

    # 添加细纹理
    noise = np.random.randint(0, 15, (size, size, 3), dtype=np.uint8)
    img = cv2.add(img, noise)

    return img


# ---------------------------------------------------------------------------
# 攻击函数
# ---------------------------------------------------------------------------

def attack_jpeg(image, quality=85):
    """JPEG 压缩攻击"""
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        return image
    return cv2.imdecode(encoded, cv2.IMREAD_COLOR)


def attack_resize(image, scale=0.5):
    """缩放攻击: 下采样后上采样回原尺寸"""
    h, w = image.shape[:2]
    small = cv2.resize(image, (max(1, int(w * scale)), max(1, int(h * scale))),
                       interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, w), interpolation=cv2.INTER_CUBIC)


def attack_blur(image, kernel_size=5):
    """高斯模糊攻击"""
    return cv2.GaussianBlur(image, (kernel_size, kernel_size), 0)


def attack_crop(image, ratio=0.75):
    """裁剪攻击: 保留中心区域"""
    h, w = image.shape[:2]
    ch, cw = int(h * ratio), int(w * ratio)
    y0, x0 = (h - ch) // 2, (w - cw) // 2
    return image[y0:y0 + ch, x0:x0 + cw]


def attack_noise(image, sigma=15):
    """高斯噪声攻击"""
    noise = np.random.normal(0, sigma, image.shape)
    return np.clip(image.astype(np.float64) + noise, 0, 255).astype(np.uint8)


def attack_rotate(image, angle=5):
    """旋转攻击"""
    h, w = image.shape[:2]
    center = (w / 2, h / 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(image, matrix, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)


# ---------------------------------------------------------------------------
# 测试主流程
# ---------------------------------------------------------------------------

def run_robustness_test(image, strength="standard", copyright_text=DEFAULT_COPYRIGHT,
                        user_id=DEFAULT_USER_ID):
    """对给定图像运行完整鲁棒性测试, 返回结果列表"""
    print(f"\n{'=' * 70}")
    print(f"  ProtectAI 增强版 DCT 水印鲁棒性测试")
    print(f"  保护强度: {strength} | 图像尺寸: {image.shape[1]}x{image.shape[0]}")
    print(f"  版权文本: {copyright_text}")
    print(f"  用户标识: {user_id}")
    print(f"{'=' * 70}")

    # 嵌入水印
    t0 = time.time()
    watermarked = embed_watermark(image, copyright_text=copyright_text,
                                  user_id=user_id, strength=strength)
    embed_time = time.time() - t0

    # 质量评估
    quality = evaluate(image, watermarked)
    print(f"\n  嵌入耗时: {embed_time:.3f}s")
    print(f"  PSNR: {quality['psnr']} dB  |  SSIM: {quality['ssim']}")

    # 基线提取
    baseline = extract_watermark(watermarked)
    print(f"  基线提取: found={baseline['found']}, confidence={baseline['confidence']:.4f}")

    # 定义攻击场景
    attacks = [
        ("无攻击 (基线)",       lambda img: img),
        ("JPEG Q85",            lambda img: attack_jpeg(img, 85)),
        ("JPEG Q75",            lambda img: attack_jpeg(img, 75)),
        ("JPEG Q50",            lambda img: attack_jpeg(img, 50)),
        ("JPEG Q30",            lambda img: attack_jpeg(img, 30)),
        ("缩放 0.75x",          lambda img: attack_resize(img, 0.75)),
        ("缩放 0.50x",          lambda img: attack_resize(img, 0.50)),
        ("缩放 0.25x",          lambda img: attack_resize(img, 0.25)),
        ("模糊 3x3",            lambda img: attack_blur(img, 3)),
        ("模糊 5x5",            lambda img: attack_blur(img, 5)),
        ("模糊 7x7",            lambda img: attack_blur(img, 7)),
        ("裁剪 75%",           lambda img: attack_crop(img, 0.75)),
        ("裁剪 50%",           lambda img: attack_crop(img, 0.50)),
        ("噪声 σ=10",          lambda img: attack_noise(img, 10)),
        ("噪声 σ=25",          lambda img: attack_noise(img, 25)),
        ("噪声 σ=50",          lambda img: attack_noise(img, 50)),
        ("旋转 5°",            lambda img: attack_rotate(img, 5)),
        ("旋转 15°",           lambda img: attack_rotate(img, 15)),
    ]

    results = []
    print(f"\n  {'攻击场景':<20} {'提取结果':<8} {'置信度':<10} {'判定'}")
    print(f"  {'-' * 20} {'-' * 8} {'-' * 10} {'-' * 10}")

    for name, attack_fn in attacks:
        attacked = attack_fn(watermarked)
        result = extract_watermark(attacked)
        status = "通过" if result["found"] else "失败"
        results.append({
            "attack": name,
            "found": result["found"],
            "confidence": result["confidence"],
        })
        print(f"  {name:<20} {'是' if result['found'] else '否':<8} "
              f"{result['confidence']:<10.4f} {status}")

    # 统计
    passed = sum(1 for r in results if r["found"])
    total = len(results)
    avg_conf = np.mean([r["confidence"] for r in results])

    print(f"\n  {'=' * 70}")
    print(f"  通过率: {passed}/{total} ({passed / total * 100:.0f}%)  "
          f"平均置信度: {avg_conf:.4f}")
    print(f"  质量评估: PSNR={quality['psnr']} dB, SSIM={quality['ssim']}")
    print(f"{'=' * 70}\n")

    return results, quality


# ---------------------------------------------------------------------------
# 三档强度对比
# ---------------------------------------------------------------------------

def run_strength_comparison(image, copyright_text=DEFAULT_COPYRIGHT,
                             user_id=DEFAULT_USER_ID):
    """对比三档保护强度的表现"""
    print(f"\n{'#' * 70}")
    print(f"  三档保护强度对比测试")
    print(f"{'#' * 70}")

    all_results = {}
    for strength in ["light", "standard", "strong"]:
        results, quality = run_robustness_test(
            image, strength=strength, copyright_text=copyright_text, user_id=user_id
        )
        all_results[strength] = {
            "results": results,
            "quality": quality,
            "pass_rate": sum(1 for r in results if r["found"]) / len(results),
        }

    # 汇总
    print(f"\n{'=' * 70}")
    print(f"  汇总对比")
    print(f"  {'强度':<12} {'PSNR':<10} {'SSIM':<10} {'通过率':<10}")
    print(f"  {'-' * 12} {'-' * 10} {'-' * 10} {'-' * 10}")
    for strength in ["light", "standard", "strong"]:
        data = all_results[strength]
        q = data["quality"]
        print(f"  {strength:<12} {q['psnr']:<10} {q['ssim']:<10} "
              f"{data['pass_rate'] * 100:.0f}%")
    print(f"{'=' * 70}\n")

    return all_results


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="ProtectAI 增强版 DCT 水印鲁棒性测试")
    parser.add_argument("--image", type=str, default=None,
                        help="测试图片路径 (不指定则生成测试图)")
    parser.add_argument("--strength", type=str, default="all",
                        choices=["light", "standard", "strong", "all"],
                        help="保护强度 (默认 all = 三档对比)")
    parser.add_argument("--copyright", type=str, default=DEFAULT_COPYRIGHT,
                        help="版权文本")
    parser.add_argument("--user-id", type=str, default=DEFAULT_USER_ID,
                        help="用户标识")
    parser.add_argument("--size", type=int, default=512,
                        help="生成测试图的尺寸 (默认 512)")
    args = parser.parse_args()

    # 加载或生成测试图
    if args.image and os.path.exists(args.image):
        image = cv2.imread(args.image, cv2.IMREAD_COLOR)
        if image is None:
            print(f"无法读取图片: {args.image}")
            sys.exit(1)
        print(f"已加载测试图片: {args.image} ({image.shape[1]}x{image.shape[0]})")
    else:
        print(f"生成 {args.size}x{args.size} 测试图...")
        image = generate_test_image(args.size)

    if args.strength == "all":
        run_strength_comparison(image, copyright_text=args.copyright,
                                 user_id=args.user_id)
    else:
        run_robustness_test(image, strength=args.strength,
                            copyright_text=args.copyright, user_id=args.user_id)


if __name__ == "__main__":
    main()
