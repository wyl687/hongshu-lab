"""Validate feature inputs and call the original, unchanged delivery entry point."""
from functools import lru_cache
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import pandas as pd

BUNDLE = Path(__file__).parent / 'model_bundle'
RESEARCH = Path(__file__).parent / 'research_data'
MODEL_VERSION = hashlib.sha256((BUNDLE / 'predict.py').read_bytes() + (BUNDLE / '类别识别器_LR.pkl').read_bytes()).hexdigest()[:12]


@lru_cache(maxsize=1)
def engine():
    spec = spec_from_file_location('note_insight_delivered_predict', BUNDLE / 'predict.py')
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def columns():
    return list(engine()._REQUIRED)


def validate_features(features):
    features = {**features, '图片实际格式_编码': 0}
    required = columns()
    missing = [c for c in required if c not in features]
    if missing:
        raise ValueError('缺少必填特征：' + '、'.join(missing))
    result = {}
    for key in required:
        try:
            value = 0.0 if key == '图片实际格式_编码' else float(features[key])
        except (TypeError, ValueError):
            raise ValueError(f'「{key}」必须为数值，不能留空。') from None
        if not np.isfinite(value):
            raise ValueError(f'「{key}」不能为缺失值或无穷值。')
        if value < 0:
            raise ValueError(f'「{key}」不能为负数。')
        result[key] = value
    for key in ['是否含数字', '是否含问号', '是否含感叹号', '是否有人脸', '是否有文字']:
        if result[key] not in (0, 1):
            raise ValueError(f'「{key}」只能是 0 或 1。')
    for key in ['人脸面积占比', '文字面积占比']:
        if not 0 <= result[key] <= 1:
            raise ValueError(f'「{key}」必须介于 0 和 1 之间。')
    if result['封面方向_编码'] not in (0, 1, 2):
        raise ValueError('封面方向编码只能是 0、1、2。')
    if any(result[k] <= 0 for k in ['封面宽度', '封面高度', '封面宽高比']):
        raise ValueError('封面宽高与宽高比必须大于 0。')
    return result


def read_table(source):
    frame = pd.read_csv(source, encoding='utf-8-sig', dtype=str, keep_default_na=False)
    if frame.empty:
        raise ValueError('特征表没有数据记录。')
    missing = [c for c in ['note_title', *columns()] if c not in frame.columns]
    if missing:
        raise ValueError('特征表缺少列：' + '、'.join(missing))
    return frame.reset_index(drop=True)


@lru_cache(maxsize=1)
def demos():
    return read_table(BUNDLE / '演示样例集.csv')


def demo_cover_path(note_idx):
    """Resolve only registered demo covers; arbitrary paths are not accepted."""
    idx = str(note_idx)
    if not idx.isascii() or not idx.isdigit():
        return None
    registered = demos().loc[demos()['note_idx'] == idx]
    if len(registered) != 1:
        return None
    expected = f'covers/note_{idx}.webp'
    if registered.iloc[0]['封面相对路径'] != expected:
        return None
    path = BUNDLE / 'covers' / f'note_{idx}.webp'
    return path if path.is_file() else None


def row_input(row):
    title = str(row['note_title'])
    if not title.strip():
        raise ValueError('笔记标题不能为空。')
    return title, validate_features(row.to_dict() if hasattr(row, 'to_dict') else row)


def cover_text_from_row(row):
    """Support the delivered column and API-style alias; preserve all OCR text."""
    for key in ['封面OCR文字', 'cover_text']:
        value = row.get(key)
        if value is not None and not pd.isna(value) and value != '':
            if not isinstance(value, str):
                raise ValueError('封面 OCR 原文必须为文本。')
            return value
    return ''


def signature(title, features, source, cover_text=''):
    payload = json.dumps([MODEL_VERSION, title, features, source, cover_text], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def run(title, features, cover_text=''):
    if not isinstance(cover_text, str):
        raise ValueError('封面 OCR 原文必须为文本。')
    valid = validate_features(features)
    valid['图片实际格式_编码'] = 0
    output = engine().predict(note_title=title, features=valid, cover_text=cover_text)
    if output['在白名单']:
        score = output['热门概率']
        if score is None or not np.isfinite(score) or not 0 <= score <= 1:
            raise ValueError('模型返回了无效评分。')
    return output


def classify_cover(title, features, cover_text=''):
    """Run the delivered category model only; never invent heat features/scores."""
    if not str(title or '').strip():
        raise ValueError('请先输入有效的笔记标题。')
    model = engine()
    required = list(model._clf_cov)
    absent = [key for key in required if key not in features]
    if absent:
        raise ValueError('类别识别尚缺特征：' + '、'.join(absent))
    if not isinstance(cover_text, str):
        raise ValueError('封面 OCR 原文必须为文本。')
    row = {'note_title': (str(title or '') + ' ' + cover_text).strip()}
    for key in required:
        try:
            value = 0.0 if key == '图片实际格式_编码' else float(features[key])
        except (TypeError, ValueError):
            raise ValueError(f'「{key}」不是有效数值。') from None
        if not np.isfinite(value):
            raise ValueError(f'「{key}」不是有限数值。')
        row[key] = value
    category = model._clf.predict(pd.DataFrame([row]))[0]
    supported = category in model._wl
    return {'预测类别': category, '在白名单': supported,
            '提示': '本次仅进行类别识别；可在上传页面使用完整标题与封面输入预测热度。' if supported else '该类别样本量不足，暂不提供预测',
            '热门概率': None, '预测热门': None, '仅类别识别': True}


def metadata():
    model = engine()
    return {'类别': list(model._clf_labels), '白名单': sorted(model._wl), '特征分组': model._featdef}


def importance():
    pipeline = engine()._hot
    names = [str(n).split('__', 1)[-1].replace('建模类别名称_', '类别：') for n in pipeline[:-1].get_feature_names_out()]
    values = pipeline[-1].feature_importances_
    return pd.DataFrame({'特征': names, '重要性': values}).sort_values('重要性', ascending=False).reset_index(drop=True)


@lru_cache(maxsize=1)
def evaluations():
    return pd.read_csv(RESEARCH / '04_评估结果汇总.csv', encoding='utf-8-sig')


@lru_cache(maxsize=1)
def origins():
    return pd.read_csv(RESEARCH / '演示样例来源.csv', encoding='utf-8-sig', dtype={'note_idx': str}).set_index('note_idx')
