"""推理模块（供 Streamlit 部署调用）。

三步流程：类别识别 → 查白名单 → 热度预测。
用法：
    from predict import predict
    result = predict(note_title="...", features={...}, cover_text="封面OCR文字")
cover_text 请直接使用封面 OCR 同一次识别出的文字原文（按识别块顺序累加，不加分隔符、不改写），
降采样长边 800 与训练一致；不传时仅使用标题，保持旧版调用方式不变。
features 需包含：6 个标题特征 + 14 个封面特征（基线7 + 人脸清晰度3 + OCR4），
键名与「完整特征表.csv」一致。见 演示样例集.csv。
不在白名单的类别返回固定提示语，不做热度预测。
"""
from pathlib import Path
import sys
import joblib
import pandas as pd
import jieba

MODEL_DIR = Path(__file__).parent


def jieba_token(s):
    return [w for w in jieba.lcut(s) if len(w.strip()) > 0]


# 03 保存的「类别识别器_LR.pkl」里，TfidfVectorizer 的 tokenizer 被 pickle 记成
# _utils.jieba_token。交付包不含 _utils.py，这里注册一个同名模块到 sys.modules，
# 保证在 Streamlit 等任意环境可直接加载；同时兜底注入 __main__（兼容旧版 pickle）。
import types
import __main__ as _main

if "_utils" not in sys.modules:
    _utils_mod = types.ModuleType("_utils")
    _utils_mod.jieba_token = jieba_token
    sys.modules["_utils"] = _utils_mod
_main.jieba_token = jieba_token

_clf = joblib.load(MODEL_DIR / "类别识别器_LR.pkl")
_clf_labels = joblib.load(MODEL_DIR / "类别识别器_标签列表.pkl")
_clf_cov = joblib.load(MODEL_DIR / "类别识别器_封面特征列.pkl")      # 14 个封面特征
_hot = joblib.load(MODEL_DIR / "热度预测器_DT.pkl")
_wl = set(joblib.load(MODEL_DIR / "热度模型_白名单.pkl"))
_featdef = joblib.load(MODEL_DIR / "热度模型_特征列定义.pkl")

# 「包含爆款词」已从建模特征中移除（词表取自全量热门标题且按真实类别选词，存在信息泄漏），
# 因此热度模型数值特征为 20 个：6 标题 + 14 封面。
_HEAT_NUM = (_featdef["TITLE"] + _featdef["COVER_BASE"]
             + _featdef["COVER_PHYS3"]
             + _featdef.get("COVER_OCR4", _featdef.get("COVER_OCR5", [])))   # 20 个数值特征
CLASS_COL = _featdef["CLASS_COL"]

# 必填字段：全部 20 个数值特征。任何一项缺失或为 NaN 都直接报错，
# 不能把「没算出来」自动当成真实的 0（那会让网页给出看似正常却错误的预测）。
_REQUIRED = list(_HEAT_NUM)


def predict(note_title: str, features: dict, threshold: float = 0.5, cover_text: str = "") -> dict:
    """单条推理。features: 数值特征字典（键名同完整特征表）。

    cover_text 为封面 OCR 原文，可选；提供后与标题拼接，共同用于类别识别。
    必填字段缺失时抛 ValueError，避免把漏算的特征当成真实的 0 而给出看似正常的错误结果。
    """
    if not str(note_title or "").strip():
        raise ValueError("标题为空：请提供有效的笔记标题")
    if not features:
        raise ValueError("features 为空：请先完成标题与封面特征计算再调用预测")
    missing = [c for c in _REQUIRED if c not in features]
    if missing:
        raise ValueError(f"缺少必填特征({len(missing)}个)：{missing[:8]}... 请检查特征计算步骤")
    nan_cols = [c for c in _REQUIRED if pd.isna(features.get(c))]
    if nan_cols:
        raise ValueError(f"特征值为缺失(NaN)({len(nan_cols)}个)：{nan_cols[:8]}... 请检查特征计算步骤")

    f = {k: (0 if pd.isna(v) else v) for k, v in features.items()}

    # 1) 类别识别：标题+封面OCR文字（TF-IDF） + 14 封面数值特征。
    # 与 03 训练时的文本拼接口径一致；cover_text 为空时等价于仅标题，向后兼容。
    cls_text = (str(note_title or "") + " " + str(cover_text or "")).strip()
    cls_row = {"note_title": cls_text}
    for c in _clf_cov:
        cls_row[c] = float(f.get(c, 0))
    pred_cls = _clf.predict(pd.DataFrame([cls_row]))[0]

    # 2) 查白名单
    if pred_cls not in _wl:
        return {
            "预测类别": pred_cls,
            "在白名单": False,
            "提示": "该类别样本量不足，暂不提供预测",
            "热门概率": None,
            "预测热门": None,
        }

    # 3) 热度预测：20 数值特征 + 类别 one-hot
    hot_row = {c: float(f.get(c, 0)) for c in _HEAT_NUM}
    hot_row[CLASS_COL] = pred_cls
    prob = float(_hot.predict_proba(pd.DataFrame([hot_row]))[0, 1])
    return {
        "预测类别": pred_cls,
        "在白名单": True,
        "提示": "",
        "热门概率": round(prob, 4),
        "预测热门": int(prob >= threshold),
    }


if __name__ == "__main__":
    # 冒烟测试：用演示样例集第一条
    demo = MODEL_DIR / "演示样例集.csv"
    if demo.exists():
        row = pd.read_csv(demo, encoding="utf-8-sig", dtype=str).iloc[0]
        feats = {c: row[c] for c in _HEAT_NUM}
        cover_text = row.get("封面OCR文字", row.get("cover_text", ""))
        if pd.isna(cover_text):
            cover_text = ""
        print(predict(row["note_title"], feats, cover_text=cover_text))
    else:
        print("请先生成 演示样例集.csv（阶段五 notebook）")
