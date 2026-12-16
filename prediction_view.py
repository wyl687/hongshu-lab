"""Streamlit view for delivered examples, CSV rows and raw-image readiness."""
from io import BytesIO
from html import escape
import json
import hashlib

from PIL import Image, ImageOps, UnidentifiedImageError
import streamlit as st

import inference
import title_features

COVER_SCHEMA = 'matching-pillow-ocr-text-v2'


def extract_cover(data):
    from cover_features import extract_with_text
    values, text = extract_with_text(data)
    return {'digest': hashlib.sha256(data).hexdigest(), 'features': values,
            'cover_text': text, 'schema': COVER_SCHEMA}


def render(html, section, suggestions):
    section('CONTENT ANALYSIS', '你的下一篇笔记，从这里开始。', '使用交付样例或完整特征表，获得真实模型分析结果。')
    html('<div class="flow"><b>01　准备内容</b><span>→</span><span>02　识别类别</span><span>→</span><span>03　查看结果</span></div>')
    mode = st.segmented_control('输入方式', ['交付样例', '特征表导入', '上传新笔记'], default='交付样例', key='predict_mode')
    try:
        metadata = inference.metadata()
        frame = inference.demos()
    except Exception:
        st.error('模型暂时无法加载，请检查安装依赖和交付文件。')
        with st.expander('查看排查信息'):
            import traceback
            st.code(traceback.format_exc())
        return
    row, features, source, image, raw_data = None, None, None, None, None
    cover_values, raw_title_values, decoded_format, demo_cover = None, None, None, None
    cover_text = ''
    if mode == '交付样例':
        ids = frame['note_idx'].tolist()
        selected = st.selectbox('选择一篇交付样例', ids, key='demo_selector', format_func=lambda idx: f"{idx} · {frame.loc[frame['note_idx'] == idx, 'note_title'].iloc[0]}")
        if selected is not None:
            row = frame[frame['note_idx'] == selected].iloc[0]
            source = f'交付演示样例 / note_idx={selected}'
            demo_cover = inference.demo_cover_path(selected)
            if demo_cover:
                with Image.open(demo_cover) as raw:
                    raw.load()
                    image = ImageOps.exif_transpose(raw).copy()
        st.caption('20 条样例的标题、封面和预计算特征已按 note_idx 对应。均标为应用集，其中音乐样例曾用于类别识别器训练。')
        if selected:
            origin = inference.origins().loc[selected]
            st.caption(f'当前样例原类别：{origin["建模类别名称"]}；数据划分：应用集。' + ('该笔记曾用于类别识别器训练，不能作为未见样本验证。' if bool(origin['类别识别器训练中出现过']) else '未出现在类别识别器取数名单中；这是应用演示，不是测试集评估。'))
    elif mode == '特征表导入':
        file = st.file_uploader('导入建模端输出的特征 CSV', type=['csv'], key='feature_upload', max_upload_size=50, help='需要 note_title 与全部 20 个数值特征；可带封面OCR文字或 cover_text 列，note_idx 可选。单文件最大 50MB。')
        st.caption('标题与特征绑定；封面OCR文字可选，缺少时类别模型仅使用标题文本。图片格式编码按新版交付统一使用 0。')
        with st.expander('查看需要的列与格式'):
            st.write(['note_title', '封面OCR文字（可选，或 cover_text）', *inference.columns()])
            template = frame.iloc[:0].to_csv(index=False).encode('utf-8-sig')
            st.download_button('下载空白特征表模板', template, '特征表模板.csv', 'text/csv', on_click='ignore')
        if file:
            try:
                imported = inference.read_table(BytesIO(file.getvalue()))
                st.caption(f'已读取 {len(imported):,} 条记录。按序号选择单篇分析，不进行测试集重新评估。')
                pos = int(st.number_input('选择记录序号', min_value=1, max_value=len(imported), value=1, step=1)) - 1
                row = imported.iloc[pos]
                source = f'导入特征表 / {file.name} / 第 {pos+1} 条'
            except (ValueError, UnicodeError) as exc:
                st.error(str(exc))
    else:
        st.info('输入标题并上传 JPG、PNG 或 WEBP 封面，即可自动提取 20 项数值特征和封面文字。封面文字与标题共同用于识别类别。')
    if row is not None:
        try:
            bound_title, features = inference.row_input(row)
            cover_text = inference.cover_text_from_row(row)
        except ValueError as exc:
            st.error(str(exc))
            bound_title = str(row['note_title'])
    else:
        bound_title = ''
    left, right = st.columns([1.15, 1], gap='large')
    with left:
        with st.container(border=True):
            html('<div class="panel-top"><h3>笔记内容</h3><span>CONTENT INPUT</span></div>')
            if mode == '上传新笔记':
                title = st.text_area('笔记标题', key='note_title', placeholder='输入你的笔记标题', height=110, max_chars=200, help='按原始方法去除首尾空白，保留标题内部的空格、标点和表情。')
                try:
                    raw_title_values = title_features.extract(title)
                except ValueError as exc:
                    if title.strip():
                        st.caption(str(exc))
                upload = st.file_uploader('上传笔记封面', type=['jpg', 'jpeg', 'png', 'webp'], key='raw_cover', max_upload_size=10)
                if upload:
                    try:
                        raw_data = upload.getvalue()
                        with Image.open(BytesIO(raw_data)) as raw:
                            decoded_format = raw.format
                            if raw.width * raw.height > 40_000_000:
                                raise ValueError('图片像素过大，请上传不超过 4000 万像素的封面。')
                            raw.load()
                            image = ImageOps.exif_transpose(raw).convert('RGB')
                    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
                        raw_data = None
                        st.error('这张图片暂时无法读取，请换一张图片。')
                if st.button('提取封面补充特征　✦', disabled=image is None, key='extract_cover'):
                    try:
                        with st.spinner('正在检测人脸与封面文字…'):
                            st.session_state['cover_extracted'] = extract_cover(raw_data)
                    except ImportError:
                        st.error('尚未安装图片提取组件，请按使用说明安装 requirements-image.txt。')
                    except Exception as exc:
                        st.error(f'封面特征提取未完成：{exc}')
                extracted = st.session_state.get('cover_extracted')
                if raw_data and extracted and extracted.get('schema') == COVER_SCHEMA and extracted['digest'] == hashlib.sha256(raw_data).hexdigest():
                    cover_values = extracted['features']
                    cover_text = extracted['cover_text']
                if cover_values and raw_title_values:
                    candidate = {**cover_values, **raw_title_values}
                    if all(key in candidate for key in inference.columns()):
                        try:
                            features = inference.validate_features(candidate)
                        except ValueError as exc:
                            st.error(str(exc))
            else:
                title = bound_title
                st.text_area('笔记标题', value=title, disabled=True, height=110, key=f'bound_title_{inference.signature(title, features, source)}')
                if row is not None:
                    html(f'<div class="subtle-note">✦ {escape(source)}<br>标题与全部特征绑定，使用建模端原值。</div>')
                else:
                    st.caption('请先选择样例，或导入完整特征表。')
            can_analyze = bool(raw_title_values) and image is not None if mode == '上传新笔记' else features is not None
            analyze = st.button('分析这篇笔记　↗', type='primary', width='stretch', disabled=not can_analyze, key='real_predict')
            if mode == '上传新笔记':
                st.caption('支持 JPG、PNG、WEBP；可先提取封面特征查看输入，也可直接点击分析。')
    with right:
        html('<div class="panel-top"><h3>笔记预览</h3><span>CONTENT PREVIEW</span></div>')
        if image:
            if demo_cover:
                with st.container(key='selected_demo_cover'):
                    st.image(image, width='stretch', caption=f'note_idx {selected} · 样例原始封面')
            else:
                st.image(image, width=300)
        elif features:
            html(f'<div class="preview-placeholder"><span>▧</span><h3>封面图片未随包提供</h3><p>已提供 {int(features["封面宽度"])} × {int(features["封面高度"])} px 封面的完整特征。</p><p>实际推理使用交付特征，不使用示意图。</p></div>')
        else:
            html('<div class="preview-placeholder"><span>▧</span><h3>给灵感一张封面</h3><p>选择样例，或上传你的内容。</p></div>')
        html(f'<div class="preview-title">{escape(title) if title else "你的笔记标题，会出现在这里。"}</div>')
    if analyze and mode == '上传新笔记':
        try:
            if cover_values is None:
                with st.spinner('正在读取封面、检测人脸与文字…'):
                    st.session_state['cover_extracted'] = extract_cover(raw_data)
                cover_values = st.session_state['cover_extracted']['features']
                cover_text = st.session_state['cover_extracted']['cover_text']
            features = inference.validate_features({**cover_values, **raw_title_values})
        except ImportError:
            features = None
            st.error('尚未安装图片提取组件，请按使用说明安装 requirements-image.txt。')
        except Exception as exc:
            features = None
            st.error(f'特征提取未完成，未调用预测：{exc}')
    if mode == '上传新笔记':
        extracted = st.session_state.get('cover_extracted')
        if raw_data and extracted and extracted.get('schema') == COVER_SCHEMA and extracted['digest'] == hashlib.sha256(raw_data).hexdigest():
            assembled = {**extracted['features'], **(raw_title_values or {})}
            missing = [name for name in inference.columns() if name not in assembled]
            if not missing and features is not None:
                st.success('20 / 20 项特征已就绪，可进行完整预测。')
            elif not missing:
                st.warning('20 项字段已齐备，但存在未通过数值校验的值，暂不进行预测。')
            else:
                st.info(f'已提取 {len(assembled)} / 20 项特征，尚缺：' + '、'.join(missing))
            with st.expander('查看本次自动提取的特征'):
                st.dataframe([{'特征': k, '值': v} for k, v in assembled.items()], hide_index=True, width='stretch')
                partial = {'已确认特征': assembled, '封面OCR文字': cover_text, '图片SHA256': extracted['digest'], '状态': '完整特征' if not missing else '不完整特征，不能直接用于预测', '缺少字段': missing}
                st.download_button('下载已提取的特征', json.dumps(partial, ensure_ascii=False, indent=2).encode('utf-8'), '笔记输入特征.json', 'application/json', on_click='ignore')
            st.caption('计算公式与阈值沿用原 Notebook；训练时 OCR / OpenCV 的完整版本及样图未提供，尚不能宣称与历史特征逐图一致。')
    active_features = features if features is not None else cover_values
    if mode == '上传新笔记' and cover_values:
        source = '上传封面 / SHA256=' + hashlib.sha256(raw_data).hexdigest()
    if row is not None or (mode == '上传新笔记' and cover_values is not None):
        with st.expander('查看用于类别识别的封面文字'):
            st.text(cover_text if cover_text else '未提供或未识别到封面文字，本次类别识别仅使用标题文本。')
            st.caption('来自同一次 OCR 的识别块，按返回顺序直接拼接，不添加分隔符、不排序、不去重；OCR 图像长边不超过 800。原文只进入类别识别器，不进入热度模型。')
    sig = inference.signature(title, active_features, source, cover_text) if active_features else None
    if analyze and features:
        try:
            with st.spinner('识别类别并分析热门倾向…'):
                model_title = title_features.normalize_title(title) if mode == '上传新笔记' else title
                output = inference.run(model_title, features, cover_text=cover_text)
            st.session_state['real_result'] = {'signature': sig, 'output': output, 'features': features, 'title': model_title, 'source': source, 'cover_text': cover_text}
        except (ValueError, TypeError) as exc:
            st.session_state.pop('real_result', None)
            st.error(f'未能完成预测：{exc}')
        except Exception:
            st.session_state.pop('real_result', None)
            st.error('模型运行失败，请检查交付依赖与特征表格式。')
    stored = st.session_state.get('real_result')
    result = stored['output'] if stored and sig and stored['signature'] == sig else None
    section('ANALYSIS REPORT', '分析结果', '类别识别 → 支持范围检查 → 决策树热度预测。评分为模型输出，未经概率校准。')
    category_only = result is not None and result.get('仅类别识别', False)
    supported = result is not None and result['在白名单'] and not category_only
    category = escape(str(result['预测类别'])) if result else '等待分析'
    score = f"{result['热门概率']:.4f}" if supported else '—'
    label = ('相对热门' if result['预测热门'] else '普通') if supported else '待补标题特征' if category_only and result['在白名单'] else '暂不提供预测' if result else '等待分析'
    for col, name, value, note in zip(st.columns([1, 1, 1.2]), ['识别类别', '热门倾向评分', '模型判定'], [category, score, label], ['由类别识别器自动判断', '决策树主模型 · 0–1 倾向评分', '判定采用交付入口默认阈值 0.5']):
        with col:
            html(f'<div class="result-card"><span class="tiny-label">{name}</span><h2>{value}</h2><p>{note if supported or name != "模型判定" else "支持范围内才进行热度预测"}</p></div>')
    if result and not result['在白名单']:
        st.warning(result['提示'])
    elif category_only:
        st.info(result['提示'])
    if result:
        st.caption(f'数据来源：{source}。此处是单条模型推理，不是重新进行测试集评估。')
        st.caption(f'类别识别已接收封面 OCR 原文（{len(stored["cover_text"])} 字符）。' if stored['cover_text'] else '未提供或未识别到封面文字，类别识别仅使用标题文本。')
        report = {'来源': source, '标题': title, '模型使用标题': stored['title'], '识别类别': result['预测类别'], '类别在热度支持范围': result['在白名单'], '本次仅类别识别': bool(category_only), '热门倾向评分': result['热门概率'], '模型判定': label, '提示': result['提示'], '特征': active_features, '说明': '评分未经概率校准，不等于实际走红概率；仅识别类别时不生成热度评分。'}
        report.update({'封面OCR文字': stored['cover_text'], '模型版本': inference.MODEL_VERSION})
        st.download_button('保存本次分析', json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8'), '笔记分析.json', 'application/json', on_click='ignore')
    elif stored:
        st.caption('输入已切换，原分析结果已隐藏；请重新分析当前内容。')
    with st.expander('查看实际输入特征与模型支持范围'):
        if active_features:
            st.dataframe([{'特征': k, '值': v} for k, v in active_features.items()], hide_index=True, width='stretch')
        st.caption('以上数值来自交付特征表或已核对的原始封面计算方法，不以页面字符计数覆盖建模值。')
        st.write('支持热度预测的类别：' + '、'.join(metadata['白名单']))
        st.write(f"类别识别训练范围 {len(metadata['类别'])} 类；热度预测支持 {len(metadata['白名单'])} 类。")
    html('<div class="method-note">研究口径：判断历史样本中同类内容的相对热门倾向；评分不等于实际走红概率。</div>')
    suggestions(title, image, active_features, result)
