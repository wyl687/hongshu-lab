"""Cover features from matching_pipeline.image_worker and notebook 02.

Image-format code is fixed at 0 per the new model delivery contract.
The original training OCR package version was not recorded in the source.
"""
from functools import lru_cache
from pathlib import Path
import shutil
import tempfile
import threading
from io import BytesIO
import json
import warnings

import numpy as np
from PIL import Image, ImageOps, ImageStat

FEATURES = ['封面清晰度', '是否有人脸', '人脸面积占比', '是否有文字', '文字面积占比', '文字块数量', '文字总字数']
SOURCE = '02_封面补充特征提取.ipynb / 单元格 8、10'
_LOCK = threading.Lock()


def basic_properties(data):
    """The seven raw physical fields in matching_pipeline.image_worker.

    No image copies are written, and no descriptive-label/data-cleaning code runs.
    """
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(BytesIO(data)) as original:
            fmt = original.format
            if original.width * original.height > 40_000_000:
                raise ValueError('图片像素过大，请上传不超过 4000 万像素的封面。')
            original.load()
            ImageOps.exif_transpose(original, in_place=True)
            width, height = original.size
            if width <= 0 or height <= 0:
                raise ValueError('图片尺寸无效。')
            if original.mode in ('RGBA', 'LA') or 'transparency' in original.info:
                with original.convert('RGBA') as rgba:
                    with Image.new('RGBA', rgba.size, (255, 255, 255, 255)) as background:
                        background.alpha_composite(rgba)
                        rgb = background.convert('RGB')
            else:
                rgb = original if original.mode == 'RGB' else original.convert('RGB')
            try:
                with rgb.convert('L') as gray:
                    brightness = ImageStat.Stat(gray).mean[0]
                with rgb.convert('HSV') as hsv:
                    with hsv.getchannel('S') as channel:
                        saturation = ImageStat.Stat(channel).mean[0]
            finally:
                if rgb is not original:
                    rgb.close()
    if not (np.isfinite(brightness) and np.isfinite(saturation)):
        raise ValueError('图片基础特征不是有限数值。')
    return {'封面宽度': width, '封面高度': height, '封面宽高比': width / height,
            '封面方向': '竖图' if height > width else '横图' if width > height else '正方形',
            '平均亮度': brightness, '平均饱和度': saturation, '图片实际格式': fmt}


def encode_baseline(raw):
    mapping = json.loads((Path(__file__).parent / 'research_data/已核对编码.json').read_text())
    encoded = {k: float(raw[k]) for k in ['封面宽度', '封面高度', '封面宽高比', '平均亮度', '平均饱和度']}
    encoded['封面方向_编码'] = mapping['封面方向'][raw['封面方向']]
    encoded['图片实际格式_编码'] = 0
    return encoded


@lru_cache(maxsize=1)
def resources():
    import cv2
    from rapidocr_onnxruntime import RapidOCR
    # Keep the original asset name and bytes; OpenCV DNN may reject Chinese paths.
    temp = tempfile.TemporaryDirectory(prefix='note-insight-yunet-')
    model = Path(temp.name) / 'face_detection_yunet.onnx'
    shutil.copyfile(Path(__file__).parent / 'feature_assets/face_detection_yunet.onnx', model)
    detector = cv2.FaceDetectorYN_create(str(model), '', (320, 320), 0.6, 0.3, 5000)
    ocr = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=2)
    return detector, ocr, temp


def physical(img, detector):
    """Original notebook formula, scaling, thresholds and rounding."""
    import cv2
    H, W = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    clarity = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    scale = 320.0 / max(H, W)
    nw, nh = max(1, round(W * scale)), max(1, round(H * scale))
    detector.setInputSize((nw, nh))
    ok, faces = detector.detect(cv2.resize(img, (nw, nh)))
    has_face, area = 0, 0.0
    if ok and faces is not None and len(faces) > 0:
        has_face = 1
        for f in faces:
            area += (f[2] / scale) * (f[3] / scale)
    return round(clarity, 2), has_face, round(float(area) / (H * W), 4) if has_face else 0.0


def text_features(img, ocr, max_side=800):
    """Original notebook OCR formula, excluding the unused viral-word column."""
    import cv2
    H, W = img.shape[:2]
    if max(H, W) > max_side:
        s = max_side / max(H, W)
        simg = cv2.resize(img, (max(1, int(W * s)), max(1, int(H * s))))
    else:
        simg = img
    result, _ = ocr(simg)
    has_text = 1 if (result and len(result) > 0) else 0
    n_blocks = len(result) if result else 0
    total_chars, text_area, all_text = 0, 0.0, ''
    if result:
        for item in result:
            all_text += item[1]
            total_chars += len(item[1])
            text_area += cv2.contourArea(np.array(item[0], dtype=np.float32))
    sh, sw = simg.shape[:2]
    area_ratio = float(text_area) / (sh * sw) if has_text else 0.0
    return has_text, round(area_ratio, 4), n_blocks, total_chars, all_text


def extract_with_text(data):
    """Return numeric features and verbatim block-order text from one OCR pass."""
    import cv2
    try:
        baseline = basic_properties(data)
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('无法读取图片，请换一张封面。') from exc
    img = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError('无法解码这张封面。')
    # Detector input size is mutable; serialize shared resource access.
    with _LOCK:
        detector, ocr, _temp = resources()
        stats = text_features(img, ocr)
        values = physical(img, detector) + stats[:4]
    confirmed = {name: int(value) if name in ['是否有人脸', '是否有文字', '文字块数量', '文字总字数'] else float(value) for name, value in zip(FEATURES, values)}
    confirmed.update(encode_baseline(baseline))
    return confirmed, stats[4]


def extract(data):
    """Compatibility entry point for callers needing only numeric features."""
    return extract_with_text(data)[0]
