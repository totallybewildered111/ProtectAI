import hashlib
import logging
import os
import time

import cv2
import numpy as np

from app.core.quality import evaluate as evaluate_quality

logger = logging.getLogger("protectai.processor")


OUTPUT_DIR = "outputs"
DEFAULT_COPYRIGHT_TEXT = "ProtectAI Copyright | Do Not Train"

STRENGTH_CONFIG = {
    "light": {
        "label": "轻度",
        "visible_opacity": 0.28,
        "repeat_opacity": 0.0,
        "edge_strip": False,
        "perturb_strength": 3.2,
        "edge_weight": 0.65,
        "texture_weight": 0.55,
        "dct_margin": 2.2,
    },
    "standard": {
        "label": "标准",
        "visible_opacity": 0.38,
        "repeat_opacity": 0.15,
        "edge_strip": False,
        "perturb_strength": 5.4,
        "edge_weight": 0.9,
        "texture_weight": 0.8,
        "dct_margin": 4.5,
    },
    "strong": {
        "label": "强保护",
        "visible_opacity": 0.5,
        "repeat_opacity": 0.24,
        "edge_strip": True,
        "perturb_strength": 8.0,
        "edge_weight": 1.15,
        "texture_weight": 1.0,
        "dct_margin": 7.0,
    },
}


def protect_image(
    image_path,
    strength="standard",
    copyright_text=DEFAULT_COPYRIGHT_TEXT,
    user_id="protectai-demo",
    output_dir=OUTPUT_DIR,
):
    """
    Apply a multi-layer protection pipeline:
    1. content-adaptive spatial perturbation
    2. DCT-domain invisible watermark on Y channel
    3. visible copyright marks
    4. JPEG quality 85 compression adaptation

    返回:
        dict: {"output_path": str, "quality": {"psnr": float, "ssim": float}}
    """
    config = STRENGTH_CONFIG.get(strength, STRENGTH_CONFIG["standard"])
    image = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("无法读取上传的图片，请确认文件格式正确。")

    h, w = image.shape[:2]
    logger.info(f"开始处理: {w}x{h}, strength={strength}")

    t0 = time.time()
    protected = _apply_content_adaptive_perturbation(image, config, copyright_text, user_id)
    logger.info(f"  扰动层完成: {time.time()-t0:.2f}s")

    protected = _embed_dct_watermark(protected, config, copyright_text, user_id)
    logger.info(f"  DCT水印层完成: {time.time()-t0:.2f}s")

    protected = _apply_visible_copyright_layer(protected, config, copyright_text)
    logger.info(f"  可见版权层完成: {time.time()-t0:.2f}s")

    protected = _simulate_jpeg_publish_pipeline(protected, quality=85)
    logger.info(f"  压缩适配完成: {time.time()-t0:.2f}s")

    os.makedirs(output_dir, exist_ok=True)
    filename = os.path.splitext(os.path.basename(image_path))[0]
    output_path = os.path.abspath(os.path.join(output_dir, f"protected_{strength}_{filename}.png"))
    if not cv2.imwrite(output_path, protected):
        raise ValueError("保护图保存失败，请检查输出目录权限。")

    logger.info(f"  保存完成: {output_path} ({os.path.getsize(output_path)/1024:.0f} KB)")

    # 计算客观质量指标 (基于保护后与原图的差异)
    quality = evaluate_quality(image, protected)
    return {"output_path": output_path, "quality": quality}


def _apply_content_adaptive_perturbation(image, config, copyright_text, user_id):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    height, width = gray.shape

    edges = cv2.Canny(gray.astype(np.uint8), 80, 160).astype(np.float32) / 255.0
    edges = cv2.GaussianBlur(edges, (0, 0), 1.15)

    local_mean = cv2.blur(gray, (9, 9))
    local_sq_mean = cv2.blur(gray * gray, (9, 9))
    texture = np.sqrt(np.maximum(local_sq_mean - local_mean * local_mean, 0))
    texture = cv2.normalize(texture, None, 0, 1, cv2.NORM_MINMAX)

    adaptive_mask = 0.18 + edges * config["edge_weight"] + texture * config["texture_weight"]
    adaptive_mask = cv2.GaussianBlur(np.clip(adaptive_mask, 0.12, 1.0), (0, 0), 0.8)

    low_frequency = _low_frequency_field(height, width, copyright_text, user_id)
    mid_frequency = _mid_frequency_field(height, width, copyright_text, user_id)

    base = image.astype(np.float32)
    strength = config["perturb_strength"]
    signal = (low_frequency * 0.62 + mid_frequency * 0.38) * adaptive_mask * strength

    protected = base.copy()
    protected[:, :, 0] += signal
    protected[:, :, 1] += -0.72 * low_frequency * adaptive_mask * strength + 0.34 * mid_frequency * adaptive_mask * strength
    protected[:, :, 2] += 0.46 * low_frequency * adaptive_mask * strength - 0.82 * mid_frequency * adaptive_mask * strength

    return np.clip(protected, 0, 255).astype(np.uint8)


def _low_frequency_field(height, width, copyright_text, user_id):
    rng = _rng_from_text(f"low:{copyright_text}:{user_id}:{height}x{width}")
    small_h = max(8, height // 96)
    small_w = max(8, width // 96)
    field = rng.normal(0, 1, (small_h, small_w)).astype(np.float32)
    field = cv2.resize(field, (width, height), interpolation=cv2.INTER_CUBIC)
    field = cv2.GaussianBlur(field, (0, 0), max(3, min(height, width) / 90))
    return _normalize_signed(field)


def _mid_frequency_field(height, width, copyright_text, user_id):
    rng = _rng_from_text(f"mid:{copyright_text}:{user_id}:{height}x{width}")
    y, x = np.indices((height, width), dtype=np.float32)
    freq_x = rng.uniform(6.0, 12.0)
    freq_y = rng.uniform(5.0, 11.0)
    phase_a = rng.uniform(0, np.pi * 2)
    phase_b = rng.uniform(0, np.pi * 2)

    wave_a = np.sin((x / max(width, 1)) * np.pi * freq_x + phase_a)
    wave_b = np.cos((y / max(height, 1)) * np.pi * freq_y + phase_b)

    grid_h = max(16, height // 42)
    grid_w = max(16, width // 42)
    grid = rng.normal(0, 1, (grid_h, grid_w)).astype(np.float32)
    grid = cv2.resize(grid, (width, height), interpolation=cv2.INTER_LINEAR)
    grid = cv2.GaussianBlur(grid, (0, 0), 1.4)

    return _normalize_signed(wave_a * 0.45 + wave_b * 0.35 + grid * 0.2)


def _embed_dct_watermark(image, config, copyright_text, user_id):
    ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb).astype(np.float32)
    y_channel = ycrcb[:, :, 0]
    height, width = y_channel.shape
    height8 = height - height % 8
    width8 = width - width % 8
    if height8 < 8 or width8 < 8:
        return image

    bits = _hash_bits(f"{copyright_text}:{user_id}:dct-watermark")
    bit_index = 0
    margin = config["dct_margin"]
    coeff_a = (3, 4)
    coeff_b = (4, 3)

    for row in range(0, height8, 8):
        for col in range(0, width8, 8):
            block = y_channel[row:row + 8, col:col + 8] - 128.0
            dct_block = cv2.dct(block.astype(np.float32))
            bit = bits[bit_index % len(bits)]
            bit_index += 1

            a = dct_block[coeff_a]
            b = dct_block[coeff_b]
            diff = a - b
            target = margin if bit else -margin

            if bit and diff < target:
                delta = (target - diff) / 2
                dct_block[coeff_a] = a + delta
                dct_block[coeff_b] = b - delta
            elif not bit and diff > target:
                delta = (diff - target) / 2
                dct_block[coeff_a] = a - delta
                dct_block[coeff_b] = b + delta

            restored = cv2.idct(dct_block) + 128.0
            y_channel[row:row + 8, col:col + 8] = restored

    ycrcb[:, :, 0] = np.clip(y_channel, 0, 255)
    return cv2.cvtColor(ycrcb.astype(np.uint8), cv2.COLOR_YCrCb2BGR)


def _apply_visible_copyright_layer(image, config, copyright_text):
    protected = image.copy()
    height, width = protected.shape[:2]
    short_side = max(1, min(width, height))
    corner_scale = max(0.55, short_side / 980)
    text = copyright_text[:64]

    protected = _draw_label(
        protected,
        text,
        (max(16, width // 45), max(34, height // 24)),
        corner_scale,
        config["visible_opacity"],
    )

    if config["repeat_opacity"] > 0:
        protected = _draw_repeated_diagonal_watermark(
            protected,
            text,
            max(0.72, short_side / 780),
            config["repeat_opacity"],
        )

    if config["edge_strip"]:
        protected = _draw_edge_copyright_strip(protected, text, config["visible_opacity"])

    return protected


def _draw_label(image, text, origin, font_scale, alpha):
    overlay = image.copy()
    thickness = max(1, int(round(font_scale * 2)))
    cv2.putText(overlay, text, (origin[0] + 2, origin[1] + 2), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), thickness + 1, cv2.LINE_AA)
    cv2.putText(overlay, text, origin, cv2.FONT_HERSHEY_SIMPLEX, font_scale, (245, 250, 255), thickness, cv2.LINE_AA)
    return cv2.addWeighted(overlay, alpha, image, 1 - alpha, 0)


def _draw_repeated_diagonal_watermark(image, text, font_scale, alpha):
    height, width = image.shape[:2]
    layer = np.zeros_like(image)
    mask = np.zeros((height, width), dtype=np.uint8)
    thickness = max(1, int(round(font_scale * 2)))
    step_x = max(280, int(width / 2.4))
    step_y = max(140, int(height / 4.5))

    for y in range(-step_y, height + step_y, step_y):
        for x in range(-step_x, width + step_x, step_x):
            cv2.putText(layer, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
            cv2.putText(mask, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, 255, thickness, cv2.LINE_AA)

    center = (width / 2, height / 2)
    rotation = cv2.getRotationMatrix2D(center, -28, 1.0)
    layer = cv2.warpAffine(layer, rotation, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    mask = cv2.warpAffine(mask, rotation, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    mask_f = (mask.astype(np.float32) / 255.0)[:, :, None] * alpha
    blended = image.astype(np.float32) * (1 - mask_f) + layer.astype(np.float32) * mask_f
    return np.clip(blended, 0, 255).astype(np.uint8)


def _draw_edge_copyright_strip(image, text, alpha):
    height, width = image.shape[:2]
    overlay = image.copy()
    strip_height = max(42, height // 13)
    cv2.rectangle(overlay, (0, height - strip_height), (width, height), (8, 18, 34), -1)

    font_scale = max(0.65, min(width, height) / 900)
    thickness = max(1, int(round(font_scale * 2)))
    message = f"{text} | Strong protection enabled"
    y = height - strip_height // 2 + int(font_scale * 9)
    cv2.putText(overlay, message, (max(18, width // 42), y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (230, 250, 255), thickness, cv2.LINE_AA)
    return cv2.addWeighted(overlay, alpha, image, 1 - alpha, 0)


def _simulate_jpeg_publish_pipeline(image, quality=85):
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        return image
    decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    return decoded if decoded is not None else image


def _hash_bits(text):
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    bits = []
    for byte in digest:
        bits.extend((byte >> shift) & 1 for shift in range(7, -1, -1))
    return bits


def _rng_from_text(text):
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    seed = int.from_bytes(digest[:8], "big") % (2 ** 32)
    return np.random.default_rng(seed)


def _normalize_signed(field):
    field = field.astype(np.float32)
    field -= float(np.mean(field))
    scale = float(np.std(field))
    if scale < 1e-6:
        return np.zeros_like(field, dtype=np.float32)
    return np.clip(field / (scale * 2.5), -1, 1).astype(np.float32)
