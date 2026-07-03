"""
图像质量评估模块

提供 PSNR 和 SSIM 两项客观指标, 用于评估水印嵌入对图像质量的影响。
"""

import cv2
import numpy as np


def psnr(original, processed):
    """
    峰值信噪比 (Peak Signal-to-Noise Ratio)
    >35 dB: 人眼基本不可见差异
    >30 dB: 质量良好
    <25 dB: 质量明显下降

    参数:
        original:  原图 BGR uint8
        processed: 处理后 BGR uint8

    返回:
        float, dB 值
    """
    orig = original.astype(np.float64)
    proc = processed.astype(np.float64)
    mse = np.mean((orig - proc) ** 2)
    if mse < 1e-10:
        return float("inf")
    return 10.0 * np.log10(255.0 ** 2 / mse)


def ssim(original, processed):
    """
    结构相似性 (Structural Similarity Index)
    >0.95: 视觉质量优秀
    >0.90: 质量良好
    <0.80: 明显失真

    使用滑动窗口 (11x11 高斯窗) 计算局部 SSIM 后取平均。

    参数:
        original:  原图 BGR uint8
        processed: 处理后 BGR uint8

    返回:
        float, 0~1
    """
    orig = original.astype(np.float64)
    proc = processed.astype(np.float64)

    # 多通道取平均
    channels = orig.shape[2] if orig.ndim == 3 else 1
    total = 0.0
    for c in range(channels):
        o = orig[:, :, c] if channels > 1 else orig
        p = proc[:, :, c] if channels > 1 else proc
        total += _ssim_single(o, p)
    return total / channels


def _ssim_single(img1, img2):
    """单通道 SSIM"""
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2

    img1 = img1.astype(np.float64)
    img2 = img2.astype(np.float64)

    kernel = cv2.getGaussianKernel(11, 1.5)
    window = np.outer(kernel, kernel.transpose())

    mu1 = cv2.filter2D(img1, -1, window)[5:-5, 5:-5]
    mu2 = cv2.filter2D(img2, -1, window)[5:-5, 5:-5]
    mu1_sq = mu1 ** 2
    mu2_sq = mu2 ** 2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = cv2.filter2D(img1 ** 2, -1, window)[5:-5, 5:-5] - mu1_sq
    sigma2_sq = cv2.filter2D(img2 ** 2, -1, window)[5:-5, 5:-5] - mu2_sq
    sigma12 = cv2.filter2D(img1 * img2, -1, window)[5:-5, 5:-5] - mu1_mu2

    ssim_map = ((2 * mu1_mu2 + c1) * (2 * sigma12 + c2)) / \
               ((mu1_sq + mu2_sq + c1) * (sigma1_sq + sigma2_sq + c2))
    return float(np.mean(ssim_map))


def evaluate(original, processed):
    """
    一次性计算 PSNR 和 SSIM

    返回:
        dict: {"psnr": float, "ssim": float}  (原生 Python float, 可安全 JSON 序列化)
    """
    return {
        "psnr": float(round(psnr(original, processed), 2)),
        "ssim": float(round(ssim(original, processed), 4)),
    }
