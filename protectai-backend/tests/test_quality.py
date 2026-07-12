"""
ProtectAI 图像质量评估单元测试

测试 PSNR、SSIM 及 evaluate 函数的正确性:
  - 相同图片 PSNR 为无穷大, SSIM 接近 1
  - 不同图片 PSNR 有限, SSIM < 1
  - PSNR 随噪声增加而下降
  - SSIM 随噪声增加而下降
  - evaluate 返回正确的 dict 格式

运行方式:
  cd g:\\ProtectAI\\protectai-backend
  .\\venv\\Scripts\\python.exe -m pytest tests/test_quality.py -v
"""

import os
import sys

import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.quality import psnr, ssim, evaluate


def _make_test_image(width=200, height=150, seed=42):
    """生成一张测试图片 (BGR uint8)"""
    rng = np.random.default_rng(seed)
    img = rng.integers(50, 200, (height, width, 3), dtype=np.uint8)
    return img


def _add_noise(img, sigma=10):
    """给图片添加高斯噪声"""
    noise = np.random.normal(0, sigma, img.shape).astype(np.float64)
    noisy = img.astype(np.float64) + noise
    return np.clip(noisy, 0, 255).astype(np.uint8)


class TestPSNR:
    def test_identical_images_infinite(self):
        img = _make_test_image()
        val = psnr(img, img)
        assert val == float("inf")

    def test_different_images_finite(self):
        img1 = _make_test_image(seed=1)
        img2 = _make_test_image(seed=2)
        val = psnr(img1, img2)
        assert np.isfinite(val)
        assert val > 0

    def test_psnr_decreases_with_noise(self):
        img = _make_test_image()
        low_noise = _add_noise(img, sigma=5)
        high_noise = _add_noise(img, sigma=20)
        psnr_low = psnr(img, low_noise)
        psnr_high = psnr(img, high_noise)
        assert psnr_low > psnr_high

    def test_psnr_range_reasonable(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        val = psnr(img, noisy)
        assert 20 < val < 50

    def test_psnr_black_white(self):
        black = np.zeros((100, 100, 3), dtype=np.uint8)
        white = np.full((100, 100, 3), 255, dtype=np.uint8)
        val = psnr(black, white)
        assert np.isfinite(val)
        assert val >= 0


class TestSSIM:
    def test_identical_images_near_one(self):
        img = _make_test_image()
        val = ssim(img, img)
        assert 0.99 < val <= 1.01

    def test_different_images_less_than_one(self):
        img1 = _make_test_image(seed=1)
        img2 = _make_test_image(seed=2)
        val = ssim(img1, img2)
        assert val < 0.5

    def test_ssim_decreases_with_noise(self):
        img = _make_test_image()
        low_noise = _add_noise(img, sigma=5)
        high_noise = _add_noise(img, sigma=20)
        ssim_low = ssim(img, low_noise)
        ssim_high = ssim(img, high_noise)
        assert ssim_low > ssim_high

    def test_ssim_between_0_and_1(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        val = ssim(img, noisy)
        assert 0 < val <= 1.01

    def test_ssim_grayscale(self):
        img = _make_test_image()
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        noisy = _add_noise(gray, sigma=10)
        val = ssim(gray, noisy)
        assert 0 < val <= 1.01


class TestEvaluate:
    def test_returns_dict(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        result = evaluate(img, noisy)
        assert isinstance(result, dict)

    def test_has_psnr_and_ssim_keys(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        result = evaluate(img, noisy)
        assert "psnr" in result
        assert "ssim" in result

    def test_values_are_float(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        result = evaluate(img, noisy)
        assert isinstance(result["psnr"], float)
        assert isinstance(result["ssim"], float)

    def test_identical_images(self):
        img = _make_test_image()
        result = evaluate(img, img)
        assert result["psnr"] == float("inf") or result["psnr"] > 100
        assert 0.99 < result["ssim"] <= 1.01

    def test_psnr_rounded_2_decimals(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        result = evaluate(img, noisy)
        psnr_str = str(result["psnr"])
        if "." in psnr_str and result["psnr"] != float("inf"):
            decimals = len(psnr_str.split(".")[1])
            assert decimals <= 2

    def test_ssim_rounded_4_decimals(self):
        img = _make_test_image()
        noisy = _add_noise(img, sigma=10)
        result = evaluate(img, noisy)
        ssim_str = str(result["ssim"])
        if "." in ssim_str:
            decimals = len(ssim_str.split(".")[1])
            assert decimals <= 4
