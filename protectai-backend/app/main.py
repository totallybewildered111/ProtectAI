
import json
import logging
import shutil
import os
import time
import traceback
from logging.handlers import RotatingFileHandler
from uuid import uuid4

import secrets
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request, Depends
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates

from app.image_processor import protect_image
from app.core.watermark import embed_watermark, extract_watermark
from app.core.quality import evaluate as evaluate_quality

# ---------------------------------------------------------------------------
# 日志配置
# ---------------------------------------------------------------------------
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
)

# 文件日志 - 通用日志
file_handler = RotatingFileHandler(
    os.path.join(LOG_DIR, "protectai.log"),
    maxBytes=5 * 1024 * 1024,
    backupCount=5,
    encoding="utf-8",
)
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT))
logging.getLogger().addHandler(file_handler)

# 文件日志 - 上传记录专用
upload_handler = RotatingFileHandler(
    os.path.join(LOG_DIR, "uploads.log"),
    maxBytes=10 * 1024 * 1024,
    backupCount=10,
    encoding="utf-8",
)
upload_handler.setLevel(logging.INFO)
upload_handler.setFormatter(logging.Formatter("%(asctime)s | %(message)s", datefmt=LOG_DATE_FORMAT))
upload_logger = logging.getLogger("protectai.uploads")
upload_logger.setLevel(logging.INFO)
upload_logger.addHandler(upload_handler)
upload_logger.propagate = False

logger = logging.getLogger("protectai")


def log_upload(event: str, **kwargs):
    """记录上传事件到 uploads.log, 每行一条可解析记录"""
    record = {"event": event}
    record.update(kwargs)
    upload_logger.info(json.dumps(record, ensure_ascii=False))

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
    """检查图片像素尺寸, 超限自动缩放, 防止 OOM"""
    import cv2
    img = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="无法读取图片, 请确认文件格式正确")
    h, w = img.shape[:2]
    pixels = h * w
    logger.info(f"图片尺寸: {w}x{h} ({pixels/1e6:.1f}MP)")

    need_resize = False
    scale = 1.0

    if h > MAX_DIMENSION or w > MAX_DIMENSION:
        scale = min(MAX_DIMENSION / w, MAX_DIMENSION / h)
        need_resize = True
    if pixels * (scale ** 2) > MAX_IMAGE_PIXELS:
        scale = min(scale, (MAX_IMAGE_PIXELS / pixels) ** 0.5)
        need_resize = True

    if need_resize:
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        logger.info(f"自动缩放: {w}x{h} -> {new_w}x{new_h}")
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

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


def _get_client_ip(request: Request) -> str:
    """获取客户端真实 IP, 支持代理"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    return request.client.host if request.client else "unknown"


@app.post("/protect")
async def protect(request: Request, file: UploadFile = File(...), strength: str = Form("standard")):
    """
    接收上传图片, 调用多层保护处理, 返回保护后图片。
    响应头附带 X-PSNR / X-SSIM 质量指标。
    """
    request_id = uuid4().hex[:8]
    client_ip = _get_client_ip(request)
    logger.info(f"[{request_id}] /protect 请求: ip={client_ip}, strength={strength}, file={file.filename}")

    if strength not in {"light", "standard", "strong"}:
        log_upload("reject_invalid_strength", request_id=request_id, ip=client_ip,
                   strength=strength, filename=file.filename)
        raise HTTPException(status_code=400, detail="不支持的保护强度")

    if not file.content_type or not file.content_type.startswith("image/"):
        log_upload("reject_not_image", request_id=request_id, ip=client_ip,
                   content_type=file.content_type, filename=file.filename)
        raise HTTPException(status_code=400, detail="请上传图片文件")

    # 保存上传文件 (带大小限制)
    try:
        input_path, safe_name, original_name = _safe_save_upload(file)
        file_size = os.path.getsize(input_path)
    except HTTPException as exc:
        log_upload("reject_file_too_large", request_id=request_id, ip=client_ip,
                   filename=file.filename, reason=exc.detail)
        raise

    log_upload("upload_start", request_id=request_id, ip=client_ip,
               endpoint="/protect", filename=original_name, file_size=file_size, strength=strength)

    try:
        # 检查图片像素尺寸
        img = _check_image_size(input_path)
        width, height = img.shape[1], img.shape[0]

        # 执行保护处理
        t0 = time.time()
        result = protect_image(input_path, strength=strength)
        elapsed = time.time() - t0
        quality = result["quality"]
        logger.info(f"[{request_id}] 保护处理完成: {elapsed:.2f}s, quality={quality}")

        output_size = os.path.getsize(result["output_path"])
        log_upload("protect_success", request_id=request_id, ip=client_ip,
                   filename=original_name, file_size=file_size, strength=strength,
                   width=width, height=height, elapsed=round(elapsed, 2),
                   psnr=round(quality["psnr"], 2), ssim=round(quality["ssim"], 4),
                   output_size=output_size)

        return FileResponse(
            result["output_path"],
            filename=f"protected_{original_name}",
            headers={
                "X-PSNR": str(quality["psnr"]),
                "X-SSIM": str(quality["ssim"]),
            },
        )
    except HTTPException as exc:
        log_upload("process_failed", request_id=request_id, ip=client_ip,
                   filename=original_name, strength=strength,
                   error_type=exc.__class__.__name__, error_detail=str(exc.detail))
        raise
    except MemoryError:
        logger.error(f"[{request_id}] 内存不足, 图片可能过大")
        log_upload("oom_error", request_id=request_id, ip=client_ip,
                   filename=original_name, strength=strength)
        raise HTTPException(status_code=400, detail="图片过大导致内存不足, 请缩小图片后重试")
    except ValueError as exc:
        logger.warning(f"[{request_id}] 处理失败: {exc}")
        log_upload("process_error", request_id=request_id, ip=client_ip,
                   filename=original_name, strength=strength,
                   error_type="ValueError", error_detail=str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(f"[{request_id}] 未预期错误: {exc}\n{traceback.format_exc()}")
        log_upload("unexpected_error", request_id=request_id, ip=client_ip,
                   filename=original_name, strength=strength,
                   error_type=exc.__class__.__name__, error_detail=str(exc))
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
async def watermark_embed(request: Request, file: UploadFile = File(...), strength: str = Form("standard"),
                          copyright_text: str = Form("ProtectAI Copyright | Do Not Train"),
                          user_id: str = Form("protectai-demo")):
    """增强版 DCT 水印嵌入接口。返回 JSON 含质量指标。"""
    request_id = uuid4().hex[:8]
    client_ip = _get_client_ip(request)
    logger.info(f"[{request_id}] /watermark/embed 请求: ip={client_ip}, strength={strength}")

    if strength not in {"light", "standard", "strong"}:
        log_upload("reject_invalid_strength", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/embed", strength=strength, filename=file.filename)
        raise HTTPException(status_code=400, detail="不支持的保护强度")
    if not file.content_type or not file.content_type.startswith("image/"):
        log_upload("reject_not_image", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/embed", filename=file.filename)
        raise HTTPException(status_code=400, detail="请上传图片文件")

    input_path, safe_name, original_name = _safe_save_upload(file)
    file_size = os.path.getsize(input_path)
    log_upload("upload_start", request_id=request_id, ip=client_ip,
               endpoint="/watermark/embed", filename=original_name,
               file_size=file_size, strength=strength)

    try:
        import cv2
        img = _check_image_size(input_path)
        width, height = img.shape[1], img.shape[0]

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
        output_size = os.path.getsize(output_path)

        log_upload("embed_success", request_id=request_id, ip=client_ip,
                   filename=original_name, file_size=file_size, strength=strength,
                   width=width, height=height, elapsed=round(elapsed, 2),
                   psnr=round(quality["psnr"], 2), ssim=round(quality["ssim"], 4),
                   output_size=output_size)

        return {
            "message": "水印嵌入成功",
            "output_path": output_path,
            "quality": quality,
            "strength": strength,
        }
    except HTTPException:
        log_upload("process_failed", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/embed", filename=original_name, strength=strength)
        raise
    except MemoryError:
        log_upload("oom_error", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/embed", filename=original_name, strength=strength)
        raise HTTPException(status_code=400, detail="图片过大导致内存不足, 请缩小图片后重试")
    except Exception as exc:
        logger.error(f"[{request_id}] 水印嵌入失败: {exc}\n{traceback.format_exc()}")
        log_upload("embed_error", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/embed", filename=original_name, strength=strength,
                   error_type=exc.__class__.__name__, error_detail=str(exc))
        raise HTTPException(status_code=500, detail="处理失败, 请稍后重试")
    finally:
        try:
            os.remove(input_path)
        except OSError:
            pass
        _cleanup_old_files(UPLOAD_DIR)
        _cleanup_old_files(OUTPUT_DIR)


# ---------------------------------------------------------------------------
# 管理后台 — 仅限服务器本地访问
# ---------------------------------------------------------------------------

ADMIN_TOKEN = os.environ.get("PROTECTAI_ADMIN_TOKEN", "protectai-admin-2026")


def _verify_admin(request: Request):
    """验证管理 token: 优先从 header, 其次从 query 参数 (方便浏览器直接访问页面)"""
    token = request.headers.get("X-Admin-Token")
    if not token:
        token = request.query_params.get("token")
    if not token or not secrets.compare_digest(token, ADMIN_TOKEN):
        raise HTTPException(status_code=403, detail="禁止访问")
    return True


@app.get("/admin")
def admin_page(request: Request, token: str = ""):
    """管理页面入口 — 需要带 token 参数才能访问"""
    if not token or not secrets.compare_digest(token, ADMIN_TOKEN):
        raise HTTPException(status_code=403, detail="禁止访问")
    return templates.TemplateResponse(name="admin.html", request=request)


@app.get("/admin/api/files")
def admin_list_files(_=Depends(_verify_admin)):
    """列出 outputs 目录中的所有图片"""
    if not os.path.exists(OUTPUT_DIR):
        return []
    exts = (".png", ".jpg", ".jpeg", ".webp")
    files = []
    for name in sorted(os.listdir(OUTPUT_DIR), reverse=True):
        fp = os.path.join(OUTPUT_DIR, name)
        if not os.path.isfile(fp) or not name.lower().endswith(exts):
            continue
        size = os.path.getsize(fp)
        mtime = os.path.getmtime(fp)
        size_str = f"{size/1024:.0f} KB" if size < 1024*1024 else f"{size/1024/1024:.1f} MB"
        files.append({
            "name": name,
            "size": size,
            "size_str": size_str,
            "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime)),
        })
    return files


@app.get("/admin/api/thumb/{filename}")
def admin_thumbnail(filename: str, _=Depends(_verify_admin)):
    """返回缩略图"""
    safe = os.path.basename(filename)
    fp = os.path.join(OUTPUT_DIR, safe)
    if not os.path.isfile(fp):
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(fp, media_type="image/jpeg")


@app.get("/admin/api/file/{filename}")
def admin_download_file(filename: str, _=Depends(_verify_admin)):
    """下载或查看原图"""
    safe = os.path.basename(filename)
    fp = os.path.join(OUTPUT_DIR, safe)
    if not os.path.isfile(fp):
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(fp, filename=safe)


@app.delete("/admin/api/delete/{filename}")
def admin_delete_file(filename: str, _=Depends(_verify_admin)):
    """删除单个文件"""
    safe = os.path.basename(filename)
    fp = os.path.join(OUTPUT_DIR, safe)
    if not os.path.isfile(fp):
        raise HTTPException(status_code=404, detail="文件不存在")
    try:
        os.remove(fp)
        logger.info(f"[admin] 删除文件: {safe}")
        return {"ok": True, "deleted": safe}
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {e}")


@app.delete("/admin/api/clear")
def admin_clear_all(_=Depends(_verify_admin)):
    """清空 outputs 目录中的所有图片"""
    exts = (".png", ".jpg", ".jpeg", ".webp")
    deleted = 0
    if os.path.exists(OUTPUT_DIR):
        for name in os.listdir(OUTPUT_DIR):
            if name.lower().endswith(exts):
                try:
                    os.remove(os.path.join(OUTPUT_DIR, name))
                    deleted += 1
                except OSError:
                    pass
    logger.info(f"[admin] 批量清空: 删除 {deleted} 个文件")
    return {"ok": True, "deleted": deleted}


@app.post("/watermark/extract")
async def watermark_extract_endpoint(request: Request, file: UploadFile = File(...)):
    """增强版 DCT 水印提取接口。"""
    request_id = uuid4().hex[:8]
    client_ip = _get_client_ip(request)
    logger.info(f"[{request_id}] /watermark/extract 请求: ip={client_ip}")

    if not file.content_type or not file.content_type.startswith("image/"):
        log_upload("reject_not_image", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/extract", filename=file.filename)
        raise HTTPException(status_code=400, detail="请上传图片文件")

    input_path, safe_name, original_name = _safe_save_upload(file)
    file_size = os.path.getsize(input_path)
    log_upload("upload_start", request_id=request_id, ip=client_ip,
               endpoint="/watermark/extract", filename=original_name, file_size=file_size)

    try:
        import cv2
        img = _check_image_size(input_path)

        t0 = time.time()
        result = extract_watermark(img)
        elapsed = time.time() - t0
        logger.info(f"[{request_id}] 水印提取完成: {elapsed:.2f}s, found={result['found']}, confidence={result['confidence']}")

        log_upload("extract_result", request_id=request_id, ip=client_ip,
                   filename=original_name, file_size=file_size, elapsed=round(elapsed, 2),
                   found=result["found"], confidence=round(result["confidence"], 4))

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
        log_upload("process_failed", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/extract", filename=original_name)
        raise
    except Exception as exc:
        logger.error(f"[{request_id}] 水印提取失败: {exc}\n{traceback.format_exc()}")
        log_upload("extract_error", request_id=request_id, ip=client_ip,
                   endpoint="/watermark/extract", filename=original_name,
                   error_type=exc.__class__.__name__, error_detail=str(exc))
        raise HTTPException(status_code=500, detail="处理失败, 请稍后重试")
    finally:
        try:
            os.remove(input_path)
        except OSError:
            pass
        _cleanup_old_files(UPLOAD_DIR)
