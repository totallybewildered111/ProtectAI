
import logging
import shutil
import os
import time
import traceback
from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app.image_processor import protect_image
from app.core.watermark import embed_watermark, extract_watermark
from app.core.quality import evaluate as evaluate_quality

# ---------------------------------------------------------------------------
# 日志配置
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("protectai")

# ---------------------------------------------------------------------------
# FastAPI 应用
# ---------------------------------------------------------------------------
app = FastAPI(
    title="ProtectAI 对抗性水印系统",
    description="AI训练防护图像处理接口",
    version="1.0.0",
)
templates = Jinja2Templates(directory="app/templates")

UPLOAD_DIR = "uploads"
OUTPUT_DIR = "outputs"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 1.7GB 内存服务器, 限制上传文件大小和图片像素数
MAX_FILE_SIZE = 10 * 1024 * 1024          # 10 MB
MAX_IMAGE_PIXELS = 3000 * 3000            # ~9MP, 约 27MB float32 内存
MAX_DIMENSION = 3000                      # 单边最大像素

# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _safe_save_upload(file: UploadFile, suffix: str = "") -> str:
    """保存上传文件, 带大小检查"""
    original_name = os.path.basename(file.filename or "image.png")
    _, extension = os.path.splitext(original_name)
    extension = extension.lower() if extension else ".png"
    safe_name = f"{uuid4().hex}{suffix}{extension}"
    input_path = os.path.join(UPLOAD_DIR, safe_name)

    total = 0
    with open(input_path, "wb") as buffer:
        while True:
            chunk = file.file.read(1024 * 1024)  # 1MB chunks
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_FILE_SIZE:
                buffer.close()
                os.remove(input_path)
                raise HTTPException(
                    status_code=400,
                    detail=f"文件过大, 最大允许 {MAX_FILE_SIZE // (1024*1024)} MB",
                )
            buffer.write(chunk)

    logger.info(f"文件已保存: {safe_name} ({total/1024:.0f} KB)")
    return input_path, safe_name, original_name


def _check_image_size(image_path: str):
    """检查图片像素尺寸, 防止 OOM"""
    import cv2
    img = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="无法读取图片, 请确认文件格式正确")
    h, w = img.shape[:2]
    pixels = h * w
    logger.info(f"图片尺寸: {w}x{h} ({pixels/1e6:.1f}MP)")

    if h > MAX_DIMENSION or w > MAX_DIMENSION:
        raise HTTPException(
            status_code=400,
            detail=f"图片尺寸 {w}x{h} 超过限制 (单边最大 {MAX_DIMENSION}px)",
        )
    if pixels > MAX_IMAGE_PIXELS:
        raise HTTPException(
            status_code=400,
            detail=f"图片像素数 {pixels/1e6:.1f}MP 超过限制 (最大 {MAX_IMAGE_PIXELS/1e6:.0f}MP)",
        )
    return img


def _cleanup_old_files(directory: str, max_files: int = 50, max_age_hours: int = 24):
    """清理旧文件, 防止磁盘满"""
    now = time.time()
    files = []
    for f in os.listdir(directory):
        fp = os.path.join(directory, f)
        if os.path.isfile(fp):
            files.append((os.path.getmtime(fp), fp))
    files.sort(reverse=True)  # 新文件在前

    # 删除超过 max_age_hours 的旧文件
    deleted = 0
    for mtime, fp in files:
        age_hours = (now - mtime) / 3600
        if age_hours > max_age_hours or len(files) - deleted > max_files:
            try:
                os.remove(fp)
                deleted += 1
            except OSError:
                pass
    if deleted:
        logger.info(f"清理 {directory}: 删除 {deleted} 个旧文件")


# ---------------------------------------------------------------------------
# 全局异常处理
# ---------------------------------------------------------------------------

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"未捕获异常: {exc}\n{traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误, 请稍后重试"},
    )


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(name="index.html", request=request)


@app.post("/protect")
async def protect(file: UploadFile = File(...), strength: str = Form("standard")):
    """
    接收上传图片, 调用多层保护处理, 返回保护后图片。
    响应头附带 X-PSNR / X-SSIM 质量指标。
    """
    request_id = uuid4().hex[:8]
    logger.info(f"[{request_id}] /protect 请求: strength={strength}, file={file.filename}")

    if strength not in {"light", "standard", "strong"}:
        raise HTTPException(status_code=400, detail="不支持的保护强度")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传图片文件")

    # 保存上传文件 (带大小限制)
    input_path, safe_name, original_name = _safe_save_upload(file)

    try:
        # 检查图片像素尺寸
        _check_image_size(input_path)

        # 执行保护处理
        t0 = time.time()
        result = protect_image(input_path, strength=strength)
        elapsed = time.time() - t0
        logger.info(f"[{request_id}] 保护处理完成: {elapsed:.2f}s, quality={result['quality']}")

        quality = result["quality"]
        return FileResponse(
            result["output_path"],
            filename=f"protected_{original_name}",
            headers={
                "X-PSNR": str(quality["psnr"]),
                "X-SSIM": str(quality["ssim"]),
            },
        )
    except HTTPException:
        raise
    except MemoryError:
        logger.error(f"[{request_id}] 内存不足, 图片可能过大")
        raise HTTPException(status_code=400, detail="图片过大导致内存不足, 请缩小图片后重试")
    except ValueError as exc:
        logger.warning(f"[{request_id}] 处理失败: {exc}")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(f"[{request_id}] 未预期错误: {exc}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="处理失败, 请稍后重试")
    finally:
        # 清理上传文件
        try:
            os.remove(input_path)
        except OSError:
            pass
        # 异步清理旧文件
        _cleanup_old_files(UPLOAD_DIR)
        _cleanup_old_files(OUTPUT_DIR)


@app.post("/watermark/embed")
async def watermark_embed(file: UploadFile = File(...), strength: str = Form("standard"),
                          copyright_text: str = Form("ProtectAI Copyright | Do Not Train"),
                          user_id: str = Form("protectai-demo")):
    """增强版 DCT 水印嵌入接口。返回 JSON 含质量指标。"""
    request_id = uuid4().hex[:8]
    logger.info(f"[{request_id}] /watermark/embed 请求: strength={strength}")

    if strength not in {"light", "standard", "strong"}:
        raise HTTPException(status_code=400, detail="不支持的保护强度")
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传图片文件")

    input_path, safe_name, original_name = _safe_save_upload(file)

    try:
        import cv2
        img = _check_image_size(input_path)

        t0 = time.time()
        watermarked = embed_watermark(img, copyright_text=copyright_text,
                                      user_id=user_id, strength=strength)
        elapsed = time.time() - t0
        quality = evaluate_quality(img, watermarked)
        logger.info(f"[{request_id}] 水印嵌入完成: {elapsed:.2f}s, quality={quality}")

        os.makedirs(OUTPUT_DIR, exist_ok=True)
        output_name = f"watermarked_{strength}_{safe_name}"
        output_path = os.path.join(OUTPUT_DIR, output_name)
        cv2.imwrite(output_path, watermarked)

        return {
            "message": "水印嵌入成功",
            "output_path": output_path,
            "quality": quality,
            "strength": strength,
        }
    except HTTPException:
        raise
    except MemoryError:
        raise HTTPException(status_code=400, detail="图片过大导致内存不足, 请缩小图片后重试")
    except Exception as exc:
        logger.error(f"[{request_id}] 水印嵌入失败: {exc}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="处理失败, 请稍后重试")
    finally:
        try:
            os.remove(input_path)
        except OSError:
            pass
        _cleanup_old_files(UPLOAD_DIR)
        _cleanup_old_files(OUTPUT_DIR)


@app.post("/watermark/extract")
async def watermark_extract_endpoint(file: UploadFile = File(...)):
    """增强版 DCT 水印提取接口。"""
    request_id = uuid4().hex[:8]
    logger.info(f"[{request_id}] /watermark/extract 请求")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传图片文件")

    input_path, safe_name, _ = _safe_save_upload(file)

    try:
        import cv2
        img = _check_image_size(input_path)

        t0 = time.time()
        result = extract_watermark(img)
        elapsed = time.time() - t0
        logger.info(f"[{request_id}] 水印提取完成: {elapsed:.2f}s, found={result['found']}, confidence={result['confidence']}")

        return {
            "found": result["found"],
            "confidence": result["confidence"],
            "version": result.get("version"),
            "timestamp": result.get("timestamp"),
            "copyright_hash": result.get("copyright_hash"),
            "user_hash": result.get("user_hash"),
            "payload_hex": result.get("payload_hex"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"[{request_id}] 水印提取失败: {exc}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="处理失败, 请稍后重试")
    finally:
        try:
            os.remove(input_path)
        except OSError:
            pass
        _cleanup_old_files(UPLOAD_DIR)
