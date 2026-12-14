from html import escape
import hashlib
import json
import streamlit as st
from advice_engine import report


def html(value):
    st.markdown(value,unsafe_allow_html=True)


def render_advice(title,image,features=None,analysis=None):
    observations=report(title,features,image.size if image else None,analysis)
    html('<div class="section-heading"><span class="eyebrow">OBSERVE, THEN IMPROVE</span><h2>这篇笔记，可以从哪里改？</h2><p>根据当前标题与封面特征给出具体检查项。每张卡片都展示依据，不把统计差异解释为热度提升方法。</p></div>')
    if title.strip():
        html(f'<div class="advice-current"><span>当前笔记</span><strong>{escape(title)}</strong><small>本地规则观察 · 未调用 AI</small></div>')
    scope=observations['scope']
    if observations['reference_n']:
        st.caption(f'描述性参照：{scope}，共 {observations["reference_n"]:,} 条；只使用训练集。未预测时用训练集整体，预测后按识别类别取参照。')
    for col,card in zip(st.columns(3,gap='medium'),observations['cards']):
        facts=''.join(f'<div><small>{escape(m["label"])}</small><b>{escape(m["value"])}</b></div>' for m in card['facts'])
        actions=''.join(f'<li>{escape(action)}</li>' for action in card['actions'])
        with col:
            html(f'<div class="advice-card advice-dynamic" data-observation="{card["id"]}"><div class="advice-icon">{card["icon"]}<span>{escape(card["status"])}</span></div><h3>{escape(card["title"])}</h3><div class="advice-facts">{facts}</div><div class="advice-detail">{escape(card.get("detail",""))}</div><ol class="advice-actions">{actions}</ol><div class="advice-basis">依据：{escape(card["basis"])}</div></div>')
    with st.expander('通用检查与建议依据'):
        st.write('建议先看清自己要表达什么，再检查缩略图可读性和标题承诺是否由正文承接。相关性不等于因果，建议不保证走红，也不等于模型的单篇解释。')
        st.write('“相对较高/较低”使用训练样本的第 25、75 百分位。这是便于定位当前数值的描述性参照，不是设计合格线；不同内容风格可以有不同取舍。')
        st.write('OCR 值来自已提取特征，不代表已经理解图片、知道图中内容或判定图文一致。没有特征时展示等待状态，不拿缺失值当作零。')
        st.download_button('保存当前观察与建议',json.dumps(observations,ensure_ascii=False,indent=2).encode('utf-8'),'笔记观察与建议.json','application/json',key='download_observations')
    with st.expander('图文一致性与 AI 改写 · 待连接服务'):
        st.caption('当前未连接能读图的 AI，尚未自动判断标题与封面是否一致，也未生成 AI 改写。可以先准备包含本篇真实特征的优化任务。')
        settings,summary=st.columns([1,1.05],gap='large')
        with settings:
            direction=st.segmented_control('你想优先优化什么？',['标题改写','封面建议','图文搭配'],default='标题改写',key='advice_direction')
            tone=st.selectbox('希望的表达风格',['自然分享','简洁实用','轻松活泼'],key='advice_tone')
            context=st.text_area('补充一点创作背景',placeholder='写清目标读者、希望表达的重点与真实经历。',height=90,max_chars=1000,key='advice_context')
            body=st.text_area('正文节选（可选）',placeholder='判断标题是否有正文承接时，需要这些信息。',height=90,max_chars=3000,key='advice_body')
        with summary:
            html('<div class="ai-output"><span class="eyebrow">BASED ON THIS NOTE</span><h3>任务将带入这篇笔记的真实信息</h3><p>标题、当前特征、上面的观察与建议，以及你补充的背景和正文。</p><p>外部 AI 还需要另行附上对应封面，才能进行图像理解。</p><small>以下仅为任务准备，不是已生成的 AI 诊断。</small></div>')
        payload={'title':title,'features':dict(features or {}),'analysis':analysis,'image_size':list(image.size) if image else None,'direction':direction or '标题改写','tone':tone,'context':context,'body':body,'observations':observations}
        # Fingerprint all evidence, so changing note/features/results invalidates a prepared task.
        serialized=json.dumps(payload,ensure_ascii=False,sort_keys=True,default=float)
        signature=hashlib.sha256(serialized.encode()).hexdigest()
        if st.button('准备本篇 AI 优化任务　↗',key='prepare_advice',type='primary',disabled=not title.strip()):
            prompt=f'''请作为内容编辑，针对以下真实输入提出建议。
原标题：{title}
优先方向：{payload['direction']}
风格：{tone}
创作背景：{context or '未提供；信息不足时请明确询问，不要编造。'}
正文节选：{body or '未提供；不能断言标题承诺与正文相符。'}
当前数值与本地观察：
{json.dumps(observations,ensure_ascii=False,indent=2)}
完整输入特征：{json.dumps(features or {},ensure_ascii=False,default=float)}
模型结果：{json.dumps(analysis,ensure_ascii=False,default=float)}

这个文本任务没有附带图片像素。未收到图片时，不能声称看见主体、配色、文字内容或图文不一致；OCR 数值只说明统计量。
如另行附上封面，请区分“输入事实”“直接视觉观察”“编辑建议”，说明每条建议的具体依据。
如选择标题改写，提供三个保留原意的候选标题并解释修改理由，不编造数字、效果或经历。
分位参照不是质量标准，特征关联不是因果。不得保证走红、编造热度提升、改写后分数或把评分当作校准概率。'''
            st.session_state['advice_prepared']={'signature':signature,'prompt':prompt}
        prepared=st.session_state.get('advice_prepared')
        if prepared and prepared['signature']==signature:
            st.info('本篇任务已准备好，尚未发送给任何 AI 服务。复制任务并另行附上当前封面后使用。')
            st.code(prepared['prompt'],language=None,wrap_lines=True)
        elif prepared:
            st.caption('当前笔记、特征或背景已经变化，请重新准备任务。')
