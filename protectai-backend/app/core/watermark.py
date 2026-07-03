"""
增强版 DCT 数字水印模块 (v2)

改进点:
  1. 使用低频系数对, 显著提升 JPEG 压缩鲁棒性
  2. 增大嵌入 margin, 确保量化后系数关系不被翻转
  3. 提取时过滤不确定 slot (|a-b| 过小), 减少系统性错误
  4. 支持裁剪偏移搜索, 尝试不同块对齐提取最优结果
  5. 重复编码 + 多数投票 + CRC-16 校验

水印负载结构 (24 字节 / 192 bit):
  | Magic (4B) | Version (1B) | Timestamp (4B) | CopyrightHash (8B) | UserHash (4B) | Reserved (1B) | CRC16 (2B) |
"""

import hashlib
import struct
import time

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# 常量定义
# ---------------------------------------------------------------------------

# 低频系数对: 选择 JPEG 量化步长较小的位置 (<= 19)
# JPEG 标准亮度量化表:
#   16  11  10  16  24  40  51  61
#   12  12  14  19  26  58  60  55
#   14  13  16  24  40  57  69  56
#   14  17  22  29  51  87  80  62
#   ...
# 选择 (0~3, 0~3) 区域内的系数对, 避开 DC (0,0)
COEFF_PAIRS = [
    ((0, 1), (1, 0)),    # Q: 11 vs 12  → Q50 步长 11/12, 非常鲁棒
    ((0, 2), (2, 0)),    # Q: 10 vs 14  → 非常鲁棒
    ((1, 1), (0, 3)),    # Q: 12 vs 16  → 鲁棒
    ((3, 0), (1, 2)),    # Q: 14 vs 14  → 鲁棒
    ((2, 1), (2, 2)),    # Q: 13 vs 16  → 鲁棒
    ((1, 3), (3, 1)),    # Q: 19 vs 17  → 中等
    ((2, 3), (3, 2)),    # Q: 24 vs 22  → Q50 以下可能失效
    ((3, 3), (4, 2)),    # Q: 29 vs 22  → Q50 以下可能失效
]

NUM_PAIRS = len(COEFF_PAIRS)
MAGIC = b"PAWM"
VERSION = 2
PAYLOAD_SIZE = 24          # 字节
PAYLOAD_BITS = 192         # 24 * 8
REPETITION = 6             # 每个 payload bit 重复 6 次 (增大投票基数)
ENCODED_BITS = PAYLOAD_BITS * REPETITION  # 1152

# 提取时 |a-b| 低于此阈值的 slot 不参与投票 (过滤 JPEG 量化归零的情况)
EXTRACT_DIFF_THRESHOLD = 0.5

# 三档保护强度
# base_margin 需大于 JPEG Q50 量化步长才能在该质量下存活
#   低频位置 Q50 步长 ~10-19, standard margin=14 可覆盖大部分
#   strong margin=22 可覆盖全部低频对
STRENGTH_PROFILES = {
    "light":    {"base_margin": 7.0,  "adaptive_scale": 3.0},   # 目标: 存活 Q75
    "standard": {"base_margin": 14.0, "adaptive_scale": 5.0},   # 目标: 存活 Q50
    "strong":   {"base_margin": 22.0, "adaptive_scale": 8.0},   # 目标: 存活 Q30
}

DEFAULT_COPYRIGHT = "ProtectAI Copyright | Do Not Train"
DEFAULT_USER_ID = "protectai-demo"


# ---------------------------------------------------------------------------
# 嵌入
# ---------------------------------------------------------------------------

def embed_watermark(image, copyright_text=DEFAULT_COPYRIGHT,
                    user_id=DEFAULT_USER_ID, strength="standard", timestamp=None):
    """
    在 BGR 图像中嵌入增强 DCT 水印。

    参数:
        image:         BGR numpy 数组 (uint8)
        copyright_text: 版权文本 (用于生成 hash)
        user_id:       用户标识 (用于生成 hash)
        strength:      "light" | "standard" | "strong"
        timestamp:     Unix 时间戳, None 则取当前时间

    返回:
        带水印的 BGR numpy 数组 (uint8)
    """
    config = STRENGTH_PROFILES.get(strength, STRENGTH_PROFILES["standard"])

    ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb).astype(np.float32)
    y_channel = ycrcb[:, :, 0].copy()
    height, width = y_channel.shape

    height8 = height - height % 8
    width8 = width - width % 8
    if height8 < 8 or width8 < 8:
        return image

    payload = _build_payload(copyright_text, user_id, timestamp)
    payload_bits = _bytes_to_bits(payload)

    encoded_bits = []
    for bit in payload_bits:
        encoded_bits.extend([bit] * REPETITION)
    encoded_len = len(encoded_bits)

    base_margin = config["base_margin"]
    adaptive_scale = config["adaptive_scale"]

    slot_idx = 0
    for row in range(0, height8, 8):
        for col in range(0, width8, 8):
            block = y_channel[row:row + 8, col:col + 8] - 128.0
            dct_block = cv2.dct(block.astype(np.float32))

            # 块方差 -> 自适应 margin (纹理丰富区域嵌入更强)
            block_var = float(np.var(block))
            margin = base_margin + min(block_var / 50.0, 1.0) * adaptive_scale

            for (r1, c1), (r2, c2) in COEFF_PAIRS:
                bit = encoded_bits[slot_idx % encoded_len]

                a = float(dct_block[r1, c1])
                b = float(dct_block[r2, c2])
                diff = a - b
                target = margin if bit else -margin

                if bit and diff < target:
                    delta = (target - diff) / 2.0
                    dct_block[r1, c1] = a + delta
                    dct_block[r2, c2] = b - delta
                elif not bit and diff > target:
                    delta = (diff - target) / 2.0
                    dct_block[r1, c1] = a - delta
                    dct_block[r2, c2] = b + delta

                slot_idx += 1

            restored = cv2.idct(dct_block) + 128.0
            y_channel[row:row + 8, col:col + 8] = restored

    ycrcb[:, :, 0] = np.clip(y_channel, 0, 255)
    return cv2.cvtColor(ycrcb.astype(np.uint8), cv2.COLOR_YCrCb2BGR)


# ---------------------------------------------------------------------------
# 提取
# ---------------------------------------------------------------------------

def extract_watermark(image):
    """
    从图像中提取 DCT 水印。

    支持裁剪偏移搜索: 尝试不同块对齐, 取置信度最高的结果。

    参数:
        image: BGR numpy 数组 (uint8)

    返回:
        dict:
            found:          bool, Magic + CRC 校验是否通过
            confidence:     float 0~1
            version:        int
            timestamp:      int
            copyright_hash: str (hex)
            user_hash:      str (hex)
            payload_hex:    str
    """
    ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb).astype(np.float32)
    y_channel = ycrcb[:, :, 0]
    height, width = y_channel.shape

    height8 = height - height % 8
    width8 = width - width % 8
    if height8 < 8 or width8 < 8:
        return {"found": False, "confidence": 0.0}

    # 一次性提取所有 slot 的 (diff, abs_diff) 值
    diffs = []
    for row in range(0, height8, 8):
        for col in range(0, width8, 8):
            block = y_channel[row:row + 8, col:col + 8] - 128.0
            dct_block = cv2.dct(block.astype(np.float32))
            for (r1, c1), (r2, c2) in COEFF_PAIRS:
                a = float(dct_block[r1, c1])
                b = float(dct_block[r2, c2])
                diffs.append(a - b)

    total_slots = len(diffs)

    # 尝试不同偏移 (块对齐), 取最佳结果
    # 偏移步长 = NUM_PAIRS (即按块粒度搜索)
    best_result = None
    best_confidence = -1.0

    for offset in range(0, ENCODED_BITS, NUM_PAIRS):
        result = _vote_and_decode(diffs, offset)
        if result["found"]:
            result["offset"] = offset
            return result
        if result["confidence"] > best_confidence:
            best_confidence = result["confidence"]
            best_result = result

    best_result["offset"] = None
    return best_result


def _vote_and_decode(diffs, offset=0):
    """对给定偏移进行投票解码, 返回结果 dict"""
    vote_ones = [0] * ENCODED_BITS
    vote_total = [0] * ENCODED_BITS

    for slot_idx, diff in enumerate(diffs):
        # 过滤不确定 slot: JPEG 量化后系数差接近 0 时不投票
        if abs(diff) < EXTRACT_DIFF_THRESHOLD:
            continue
        encoded_idx = (slot_idx + offset) % ENCODED_BITS
        vote_ones[encoded_idx] += 1 if diff > 0 else 0
        vote_total[encoded_idx] += 1

    # 多数投票: 对每个 payload bit 聚合 R 次重复
    payload_bits = []
    confidence_sum = 0.0
    valid_bits = 0

    for i in range(PAYLOAD_BITS):
        ones = 0
        total = 0
        for j in range(REPETITION):
            idx = i * REPETITION + j
            ones += vote_ones[idx]
            total += vote_total[idx]
        if total > 0:
            ratio = ones / total
            payload_bits.append(1 if ratio > 0.5 else 0)
            confidence_sum += abs(ratio - 0.5) * 2.0
            valid_bits += 1
        else:
            payload_bits.append(0)

    if valid_bits > 0:
        avg_confidence = confidence_sum / valid_bits
    else:
        avg_confidence = 0.0

    payload_bytes = _bits_to_bytes(payload_bits)
    parsed = _parse_payload(payload_bytes)

    if parsed is None:
        return {
            "found": False,
            "confidence": round(avg_confidence, 4),
            "payload_hex": payload_bytes.hex(),
        }

    return {
        "found": True,
        "confidence": round(avg_confidence, 4),
        "version": parsed["version"],
        "timestamp": parsed["timestamp"],
        "copyright_hash": parsed["copyright_hash"],
        "user_hash": parsed["user_hash"],
        "payload_hex": payload_bytes.hex(),
    }


# ---------------------------------------------------------------------------
# Payload 编解码
# ---------------------------------------------------------------------------

def _build_payload(copyright_text, user_id, timestamp=None):
    """构建 24 字节 payload: Magic + Version + Timestamp + CopyrightHash + UserHash + Reserved + CRC16"""
    if timestamp is None:
        timestamp = int(time.time())

    ch = hashlib.sha256(copyright_text.encode("utf-8")).digest()[:8]
    uh = hashlib.sha256(user_id.encode("utf-8")).digest()[:4]

    buf = bytearray()
    buf.extend(MAGIC)                              # 4B
    buf.append(VERSION)                             # 1B
    buf.extend(struct.pack(">I", timestamp))       # 4B
    buf.extend(ch)                                 # 8B
    buf.extend(uh)                                 # 4B
    buf.append(0x00)                               # 1B reserved
    # 前 22 字节
    crc = _crc16(bytes(buf))
    buf.extend(struct.pack(">H", crc))              # 2B
    return bytes(buf)


def _parse_payload(data):
    """解析并校验 payload, 失败返回 None"""
    if len(data) != PAYLOAD_SIZE:
        return None
    if data[0:4] != MAGIC:
        return None

    version = data[4]
    timestamp = struct.unpack(">I", data[5:9])[0]
    copyright_hash = data[9:17].hex()
    user_hash = data[17:21].hex()

    crc_stored = struct.unpack(">H", data[22:24])[0]
    crc_calc = _crc16(data[:22])
    if crc_stored != crc_calc:
        return None

    return {
        "version": version,
        "timestamp": timestamp,
        "copyright_hash": copyright_hash,
        "user_hash": user_hash,
    }


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _crc16(data):
    """CRC-16-CCITT (poly=0x1021, init=0xFFFF)"""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc


def _bytes_to_bits(data):
    bits = []
    for byte in data:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    return bits


def _bits_to_bytes(bits):
    result = bytearray()
    for i in range(0, len(bits), 8):
        byte = 0
        for j in range(8):
            byte = (byte << 1) | (bits[i + j] if i + j < len(bits) else 0)
        result.append(byte)
    return bytes(result)
