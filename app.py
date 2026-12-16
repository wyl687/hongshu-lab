"""Note Insight Lab: real predictions through the delivered inference entry point."""
from pathlib import Path
from html import escape
import inference
from prediction_view import render as render_prediction
from advice_view import render_advice

import streamlit as st

ROOT = Path(__file__).parent
st.set_page_config(page_title="红薯研究室 · 让好内容被看见", page_icon="🍅", layout="wide", initial_sidebar_state="auto")
st.markdown(f"<style>{(ROOT / 'style.css').read_text()}</style>", unsafe_allow_html=True)
st.markdown(f"<style>{(ROOT / 'advice.css').read_text()}</style>", unsafe_allow_html=True)
st.markdown('<style>.hero-copy h1 span{color:inherit}.hero-copy h1 span:after{display:none}.hero-copy h1 .accent{color:var(--coral)}.hero-copy h1 .accent:after{display:block}@media(max-width:700px){header[data-testid="stHeader"]{height:3rem;background:#faf9f6}.block-container{padding-top:3.4rem}}</style>', unsafe_allow_html=True)

PAGES = ["首页概览", "笔记预测", "案例体验", "研究结果", "项目说明"]
ICONS = ["◈", "✦", "▦", "◷", "◎"]


def html(value):
    st.markdown(value, unsafe_allow_html=True)


def go(page, title=None):
    st.session_state['nav'] = page
    if title is not None:
        st.session_state['note_title'] = title
        st.session_state['example_loaded'] = True


def go_demo(idx):
    st.session_state['nav'] = '笔记预测'
    st.session_state['predict_mode'] = '交付样例'
    st.session_state['demo_selector'] = idx


def section(kicker, title, subtitle=""):
    html(f'<div class="section-heading"><span class="eyebrow">{kicker}</span><h2>{title}</h2><p>{subtitle}</p></div>')


def note_art(kind="food", compact=False):
    arts = {
        'food': '<div class="cover food"><span class="cover-overline">THE SLOW MORNING</span><div class="plate"><div class="toast">✳</div></div><span class="cover-title">认真吃早餐<br>是生活的小确幸</span><span class="cover-small">MY DAILY MOMENTS / 01</span></div>',
        'travel': '<div class="cover travel"><span class="cover-overline">A LITTLE ESCAPE</span><div class="sun"></div><div class="hill back"></div><div class="hill front"></div><span class="cover-title">去有风的地方<br>把日子慢下来</span><span class="cover-small">WEEKEND JOURNAL / 02</span></div>',
        'room': '<div class="cover room"><span class="cover-overline">ROOM FOR MYSELF</span><div class="window"></div><div class="lamp"></div><div class="desk"></div><span class="cover-title">把喜欢的生活<br>装进小小房间</span><span class="cover-small">LIVING NOTES / 03</span></div>',
    }
    return arts[kind]


with st.sidebar:
    html('<div class="brand"><div class="brand-mark">薯<span>✳</span></div><div><strong>红薯研究室</strong><small>NOTE INSIGHT LAB</small></div></div>')
    html('<div class="sidebar-caption">内容的灵感，数据的视角。</div><div class="nav-label">工作空间 / WORKSPACE</div>')
    page = st.radio('页面导航', PAGES, format_func=lambda p: f'{ICONS[PAGES.index(p)]}　{p}', key='nav', label_visibility='collapsed')
    html('<div class="sidebar-project"><span class="tiny-label">本次课题</span><h4>一张封面，一句标题。<br>好内容有什么共同点？</h4><p>小红书图文笔记相对热门预测研究</p><span class="outline-tag">课程小组研究项目</span></div>')
    html('<div class="sidebar-bottom"><span class="status-dot"></span> 已接入交付模型 · 特征表预测<br><small>DESIGNED FOR CURIOUS CREATORS</small></div>')

html(f'<div class="topbar"><span>工作空间 <b>/</b> {page}</span><span class="prototype-pill"><i></i> MODEL CONNECTED · 研究演示</span></div>')


def home():
    html('<div class="intro-line"><span class="eyebrow">FROM INTUITION TO INSIGHT</span><span class="edition">小红书图文笔记研究 / 2026</span></div>')
    hero, visual = st.columns([1.1, 1], gap='large')
    with hero:
        html('<div class="hero-copy"><div class="mini-tag">✦ 灵感，也可以有据可循</div><h1>让每一个好想法，<br>多一份<span class="accent">被看见</span>的可能。</h1><p>从一句标题、一张封面出发，<br>用数据探索图文笔记的热门倾向。</p></div>')
        a, b = st.columns([1, 1.1])
        with a:
            st.button('开始分析笔记　↗', type='primary', width='stretch', on_click=go, args=('笔记预测',))
        with b:
            st.button('先看看示例　→', width='stretch', on_click=go, args=('案例体验',))
        html('<div class="hero-foot"><span>01 输入标题</span><i>→</i><span>02 上传封面</span><i>→</i><span>03 探索结果</span></div>')
    with visual:
        html(f'<div class="hero-visual"><div class="orbit-label">GOOD CONTENT, MEETS DATA.</div><div class="float-note note-back">{note_art("travel")}<div class="note-caption">周末出逃计划｜去山野里透透气</div></div><div class="float-note note-front">{note_art("food")}<div class="note-caption">早餐认真吃，日子慢慢过。</div><div class="note-meta">生活灵感 <span>♡ 记录每个日常</span></div></div><div class="floating-chip"><span>✦</span><div><b>发现内容的另一面</b><small>标题 × 封面 × 数据</small></div></div><span class="art-label">封面为设计示意 · 非数据集样本</span></div>')
    html('<div class="scope-band"><div><span class="scope-icon">◎</span><b>40</b><span>内容类别识别范围</span></div><div><span class="scope-icon">▦</span><b>27</b><span>类别支持热度分析</span></div><div><span class="scope-icon">✦</span><b>20</b><span>标题与封面数值特征</span></div><small>标题 + 封面 + OCR 文字<br>支持 JPG / PNG / WEBP</small></div>')
    section('YOUR CONTENT WORKSPACE', '从灵感到洞察，只需要三步', '把复杂的研究流程，变成一次轻量的内容探索。')
    cols = st.columns(3, gap='medium')
    steps = [('01', '✎', '还原你的内容', '输入笔记标题、上传封面，像发布一篇笔记一样自然。', '标题 + 封面'), ('02', '⌕', '找到内容坐标', '自动识别内容类别，并确认是否在热度分析的支持范围内。', '类别识别 + 范围检查'), ('03', '↗', '读懂分析结果', '查看热门倾向评分与特征概览，理解数据能告诉我们什么。', '倾向评分 + 特征概览')]
    for c, (n, icon, title, desc, tag) in zip(cols, steps):
        with c:
            html(f'<div class="step-card"><div class="step-top"><span>{icon}</span><small>{n}</small></div><h3>{title}</h3><p>{desc}</p><div class="step-tag">{tag}</div></div>')
    html('<div class="research-strip"><div><span class="tiny-label">A SMALL RESEARCH NOTE</span><h3>看见规律，也保留对好内容的想象。</h3><p>标题与封面只解释热度的一部分。这里的分析，是内容探索的起点。</p></div><span class="strip-flower">✳</span></div>')


def predict():
    render_prediction(html, section, suggestions)


def suggestions(title, image, features=None, analysis=None):
    render_advice(title, image, features, analysis)


def cases():
    section('THE INSPIRATION SHELF', '从真实交付样例，开始体验。', '每一篇都绑定原始标题与完整特征，可直接送入真实模型分析。')
    frame = inference.demos()
    st.caption(f'共 {len(frame)} 条交付演示样例，标题、封面与特征按 note_idx 对应；其中音乐样例曾参与类别识别器训练。')
    batch = st.selectbox('浏览样例', range((len(frame)+2)//3), format_func=lambda i: f'第 {i+1} 组 · 样例 {i*3+1}–{min(i*3+3,len(frame))}')
    for col, (_, row) in zip(st.columns(3, gap='large'), frame.iloc[batch*3:batch*3+3].iterrows()):
        with col:
            title, features = inference.row_input(row)
            with st.container(border=True, key=f'case_card_{row["note_idx"]}'):
                cover = inference.demo_cover_path(row['note_idx'])
                if cover:
                    st.image(str(cover), width='stretch')
                else:
                    html('<div class="preview-placeholder" style="height:260px"><span>▧</span><p>此样例封面暂缺</p></div>')
                html(f'<div class="sample-body"><span class="sample-label">交付样例 / {escape(row["note_idx"])}</span><h3>{escape(title)}</h3><p>{int(features["封面宽度"])} × {int(features["封面高度"])} px · 20 个数值特征</p></div>')
                st.button('分析此样例　↗', key=f'demo_{row["note_idx"]}', width='stretch', on_click=go_demo, args=(row['note_idx'],))


def results():
    section('EVIDENCE, NOT JUST INTUITION', '让结果，讲清楚研究。', '热度指标直接读取正式评估汇总，特征贡献读取已交付主模型；不重新训练或使用测试集选模型。')
    evaluations = inference.evaluations()
    def auc_rows(keys):
        pairs = []
        for key, label in keys:
            part = evaluations[evaluations['特征集'] == key].set_index('模型')
            pairs.append((label, float(part.loc['决策树(主)', 'AUC']), float(part.loc['逻辑回归(对照)', 'AUC'])))
        return pairs
    tabs = st.tabs(['热度模型对比', '封面特征消融', '类别识别', '特征贡献'])
    with tabs[0]:
        html('<div class="chart-intro"><h3>标题 + 封面，能带来多少帮助？</h3><p>测试集 ROC-AUC · 越高表示排序区分能力越强</p></div>')
        bars(auc_rows([('仅标题', '仅标题'), ('仅封面', '仅封面'), ('融合', '标题 + 封面')]))
        main = evaluations[(evaluations['模型'] == '决策树(主)') & (evaluations['特征集'] == '融合')].iloc[0]
        for col, label, value in zip(st.columns(4), ['主模型 AUC', '热门召回率', '热门精确率', '热门 F1'], [main['AUC'], main['Recall'], main['Precision'], main['F1']]):
            col.metric(label, f'{value:.4f}')
        st.caption('数据来源：04_评估结果汇总.csv。决策树为主模型；逻辑回归为对照，不据测试集成绩重新选模型。')
        with st.expander('查看完整评估结果（12 组）'):
            st.dataframe(evaluations, hide_index=True, width='stretch')
        st.info('AUC 约 0.56–0.57，区分能力有限。展示时应同时关注热门召回率，不能只看准确率。')
    with tabs[1]:
        html('<div class="chart-intro"><h3>一步步加入封面信息</h3><p>A：基线 → B：加入物理特征 → C：加入 OCR 文字特征</p></div>')
        bars(auc_rows([('A', 'A · 基线'), ('B', 'B · +物理特征'), ('C', 'C · +OCR')]))
        st.caption('表现并非随特征增加而单调上升；OCR 在逻辑回归上带来约 0.0099 的 AUC 提升。')
    with tabs[2]:
        import pandas as pd
        st.dataframe(pd.read_csv(inference.RESEARCH / '类别识别指标.csv', encoding='utf-8-sig'), hide_index=True, width='stretch')
        st.caption('训练覆盖 40 类，独立测试覆盖 27 个白名单类。5 折 CV 用于稳定性评估，未做参数搜索。')
        st.caption('新版主模型使用标题 + 封面 OCR 文字 + 14 个封面数值特征；测试准确率 0.5599，macroF1 0.5652。OCR 原文只用于类别识别。')
        st.caption('来源：03_类别识别器.ipynb 已保存的实际运行输出；未重新训练或重新使用测试集。')
        with st.expander('查看已保存的分类报告与易错分方向'):
            st.text((inference.RESEARCH / '类别识别报告.txt').read_text())
    with tabs[3]:
        st.subheader('决策树使用了哪些特征？')
        feature_importance = inference.importance()
        st.bar_chart(feature_importance.head(15), x='特征', y='重要性', horizontal=True, color='#9caa88')
        st.dataframe(feature_importance, hide_index=True, width='stretch')
        st.caption('来源：已加载的决策树主模型，包括数值特征和类别信息；不涉及重新训练。')
        st.caption('全局特征重要性描述模型如何使用特征，不代表因果关系，也不直接等于单篇笔记的解释。')


def bars(rows):
    html('<div class="legend"><span><i class="coral"></i>决策树 · 主模型</span><span><i class="sage"></i>逻辑回归 · 对照</span></div>')
    rows_html = ''
    for label, dt, lr in rows:
        rows_html += f'<div class="bar-row"><b>{label}</b><div class="bar-pair"><div class="bar-track"><div class="bar coral" style="width:{dt * 100}%"></div><em>{dt:.4f}</em></div><div class="bar-track"><div class="bar sage" style="width:{lr * 100}%"></div><em>{lr:.4f}</em></div></div></div>'
    html(f'<div class="chart-panel">{rows_html}<div class="axis"><span>0.00</span><span>0.25</span><span>0.50</span><span>0.75</span><span>1.00</span></div><p class="chart-foot">ROC-AUC · 完整 0–1 刻度 · 随机排序基准为 0.50</p></div>')


def about():
    section('ABOUT THIS RESEARCH', '把边界讲清楚，也是一种洞察。', '基于封面与标题特征的小红书图文笔记相对热门预测研究。')
    a, b = st.columns([1.3, 1], gap='large')
    with a:
        with st.container(border=True):
            st.subheader('研究如何工作')
            st.write('标题 + 封面 OCR 文字 + 14 个封面数值特征 → 类别识别 → 检查 27 类白名单 → 热度预测。')
            st.write('热门标签根据训练集中各类别互动量的第 80 百分位构造；严格高于门槛记为热门，零互动记为普通。')
            st.write('热度模型使用 6 个标题数值特征、14 个封面特征和类别信息。互动量用于造标签，不进入预测特征。')
            st.write('交付样例、完整特征 CSV，以及新标题配合 JPG、PNG、WEBP 均已通过新版原始 predict.py 接通。新内容可自动提取 20 项数值特征和封面 OCR 原文；图片格式编码按新版交付统一填 0。')
            st.caption('标题算法来自已提供的 extract_title_features.py，字段名称映射到模型要求，数字字段兼容现有训练表的十进制口径；69,752 / 69,757 条记录六项完全一致，剩余 5 条原表标题与已存特征不一致，未修改这些数据。')
    with b:
        html('<div class="boundary-card"><span class="eyebrow">READ THE BOUNDARIES</span><h3>给数据一份恰当的期待。</h3><p>热门倾向评分 ≠ 实际走红概率</p><p>相关特征 ≠ 因果结论</p><p>历史相对热门 ≠ 发布后 7 天热度</p><p>可识别 40 类 ≠ 40 类均已独立验证</p></div>')
    st.subheader('后续接入位置')
    st.dataframe([{'功能': '样例 / 特征表预测', '状态': '已整体接入新版交付包；支持封面OCR文字或 cover_text 列'}, {'功能': '真实案例体验', '状态': '20 张原始封面已按 note_idx 对应；音乐样例仍保留曾参与训练的说明'}, {'功能': '特征贡献', '状态': '已从决策树模型读取真实重要性'}, {'功能': '标题特征', '状态': '6 项已接入，并核对训练表口径'}, {'功能': '封面特征', '状态': '14 项数值特征与 OCR 原文已接通；图片格式编码固定为 0'}, {'功能': '上传新笔记', '状态': '支持 JPG、PNG、WEBP，OCR 原文和 4 项统计量取自同一次识别'}, {'功能': 'AI 创作助手', '状态': '当前可准备任务说明，AI 服务尚未连接'}, {'功能': '研究结果', '状态': '热度评估和类别识别成绩均已同步新版保存输出'}], hide_index=True, width='stretch')


{'首页概览': home, '笔记预测': predict, '案例体验': cases, '研究结果': results, '项目说明': about}[page]()
html('<footer><span>红薯研究室 <b>·</b> NOTE INSIGHT LAB</span><span>课程研究演示 / OCR 原文接入 v8</span></footer>')
