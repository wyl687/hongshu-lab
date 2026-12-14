"""Local, data-bound editorial observations. No AI calls or causal claims."""
from pathlib import Path
from functools import lru_cache
import json
import math
import re
import title_features


@lru_cache(maxsize=1)
def reference_data():
    path=Path(__file__).parent/'research_data/建议区训练参照.json'
    if not path.exists():
        return None
    return json.loads(path.read_text())


def number(features,key):
    value=(features or {}).get(key)
    try:
        value=float(value)
    except (ValueError,TypeError):
        return None
    return value if math.isfinite(value) else None


def reference_scope(analysis,reference):
    category=(analysis or {}).get('预测类别')
    if reference and category in reference['categories']:
        return reference['categories'][category],f'模型识别类别「{category}」训练样本'
    if reference:
        return reference['overall'],'热度模型训练集整体'
    return None,'未加载统计参照'


def position(value,field,ref):
    if value is None or not ref or field not in ref.get('fields',{}):
        return None
    q=ref['fields'][field]
    if value<q['q25']:
        return 'low'
    if value>q['q75']:
        return 'high'
    return 'middle'


def metric(label,value,unit='',decimals=0):
    rendered='待提取' if value is None else f'{value:.{decimals}f}{unit}'
    return {'label':label,'value':rendered}


def report(title,features=None,image_size=None,analysis=None,reference=None):
    features=dict(features or {})
    ref,scope=reference_scope(analysis,reference if reference is not None else reference_data())
    n=ref['n'] if ref else 0
    try:
        calculated=title_features.extract(title)
    except ValueError:
        calculated={}
    # Delivered values take precedence; never replace the model's stored features.
    tf={k:number(features,k) if k in features else v for k,v in calculated.items()}
    length=tf.get('标题字数')
    digits=tf.get('是否含数字')
    emoji=tf.get('含emoji表情符号数量')
    symbols=tf.get('含特殊文本符号数量')
    questions=tf.get('是否含问号')
    exclamations=tf.get('是否含感叹号')
    title_card={'id':'title','icon':'✎','title':'标题表达','status':'等待标题','facts':[], 'actions':[], 'basis':'标题实际统计'}
    if length is None:
        title_card['actions']=['输入有效标题后，这里将显示字数、表情与符号，并根据当前表达给出检查项。']
    else:
        title_card['facts']=[metric('标题长度',length,' 字'),metric('表情计数',emoji),metric('特殊符号',symbols)]
        flag=lambda x:'待提取' if x is None else '有' if x else '无'
        title_card['detail']=f'数字：{flag(digits)}　问号：{flag(questions)}　感叹号：{flag(exclamations)}'
        p=position(length,'标题字数',ref)
        if re.search(r'[!！?？]{2,}',str(title)):
            title_card['status']='检查连续标点'
            title_card['actions'].append('检测到连续问号或感叹号，可比较简化标点后的语气，保留你真正想强调的一处。')
        elif p=='high':
            title_card['status']='相对较长'
            title_card['actions'].append('标题长度高于参照样本第 75 百分位。可以先把对象或核心信息前置，再检查是否有可删的重复修饰。')
        elif p=='low':
            title_card['status']='表达较精简'
            title_card['actions'].append('标题长度低于参照样本第 25 百分位。检查读者能否看懂主题；如果已表达完整，不必为了凑字数加长。')
        else:
            title_card['status']='检查信息重点'
            title_card['actions'].append('当前字数位于参照样本中间区间。可读一遍标题，确认最想表达的信息是否出现在前半句。' if ref else '检查标题前半句是否已经表达对象或核心信息。')
        if emoji is None or symbols is None:
            title_card['actions'].append('表情或特殊符号计数尚未取得，暂不作装饰数量判断。')
        elif emoji+symbols>0:
            title_card['actions'].append(f'统计到 {int(emoji or 0)} 个表情计数、{int(symbols or 0)} 个特殊符号。可逐一检查这些装饰是否有助于表达，而非仅增加视觉负担。')
        elif digits:
            title_card['actions'].append('标题包含数字。检查它是否对应正文中的真实时间、数量或步骤，避免只有数字吸引点击却没有内容承接。')
        else:
            title_card['actions'].append('标题未使用表情或特殊符号，可保持这种直接表达；如需补充信息，优先补具体对象或场景。')
        if ref:
            title_card['basis']=f'标题统计；参照长度 P25={ref["fields"]["标题字数"]["q25"]:g}、P75={ref["fields"]["标题字数"]["q75"]:g} 字'
    width=number(features,'封面宽度')
    height=number(features,'封面高度')
    if (width is None or height is None) and image_size:
        width,height=image_size
    bright=number(features,'平均亮度')
    clarity=number(features,'封面清晰度')
    cover={'id':'cover','icon':'▧','title':'封面可读性','status':'等待封面','facts':[], 'actions':[], 'basis':'封面特征统计'}
    if width is not None and height is not None:
        shape='竖版' if height>width else '横版' if width>height else '方形'
        cover['detail']=f'{shape} · {int(width)} × {int(height)} px'
        cover['facts']=[metric('平均亮度',bright,' /255',1),metric('清晰度统计',clarity,'',2)]
        bp=position(bright,'平均亮度',ref)
        cp=position(clarity,'封面清晰度',ref)
        if bright is None or clarity is None:
            cover['status']='等待读取特征'
            cover['actions']=['已读取图片尺寸；点击“分析这篇笔记”或“提取封面补充特征”，再显示亮度与清晰度观察。']
        else:
            cover['status']='先检查主体与细字'
            if bp=='low':
                cover['status']='亮度相对较低'
                cover['actions'].append('平均亮度低于参照样本第 25 百分位。可重点检查暗部主体和细字是否清楚；暗色设计本身并不等于效果差。')
            elif bp=='high':
                cover['status']='亮度相对较高'
                cover['actions'].append('平均亮度高于参照样本第 75 百分位。建议检查浅色文字、亮部主体是否容易与背景混在一起。')
            else:
                cover['actions'].append('平均亮度位于参照样本中间区间。仍可缩小到信息流尺寸，检查主体是否一眼可见。' if ref else '缩小到信息流尺寸，检查主体是否一眼可见。')
            if cp=='low':
                cover['actions'].append('清晰度统计低于参照样本第 25 百分位。建议放大检查关键边缘；留白、纯色或柔焦图片也可能得到较低值，不能据此直接判为模糊。')
            else:
                cover['actions'].append('清晰度统计未落入参照样本较低区间。它不能代替对小字、压缩痕迹和主体细节的人工查看。' if ref else '清晰度是边缘变化统计，不等于人工对画面清楚与否的判断。')
            if ref:
                cover['basis']=f'参照亮度 P25={ref["fields"]["平均亮度"]["q25"]:.1f}、P75={ref["fields"]["平均亮度"]["q75"]:.1f}；清晰度 P25={ref["fields"]["封面清晰度"]["q25"]:.2f}'
    else:
        cover['actions']=['上传封面或选择交付样例后，显示这张图片的尺寸、亮度与清晰度。']
    area=number(features,'文字面积占比')
    blocks=number(features,'文字块数量')
    chars=number(features,'文字总字数')
    has_text=number(features,'是否有文字')
    text={'id':'text','icon':'▤','title':'封面文字布局','status':'等待文字检测','facts':[], 'actions':[], 'basis':'OCR 检测特征，不代表语义理解'}
    if has_text is None or area is None or blocks is None or chars is None:
        text['actions']=['完成封面特征读取后，显示文字面积、检测块数与字数；此时不对图文是否一致作判断。']
    else:
        text['facts']=[metric('文字面积',area*100,'%',1),metric('文字块',blocks),metric('识别字数',chars)]
        ap=position(area,'文字面积占比',ref)
        np=position(blocks,'文字块数量',ref)
        if has_text==0:
            text['status']='未检测到文字'
            text['actions']=['本次 OCR 未检测到文字，不等于图片中一定没有文字。若希望封面依靠画面表达，可先检查主体是否清楚，不必为了加字而加字。','如果封面实际有重要文字，建议在缩略图中核对它的大小、方向与对比度；检测遗漏时不把零值当作内容评价。']
        else:
            if ap=='high':
                text['status']='文字面积相对较高'
                text['actions'].append('文字面积高于参照样本第 75 百分位。可先圈出一条最关键的信息，检查其他说明是否需要同等突出，减少多个重点争抢视线。')
            elif ap=='low':
                text['status']='文字面积相对较小'
                text['actions'].append('文字面积低于参照样本第 25 百分位。若这些文字承担主题表达，请检查缩略图中能否看清；若只是包装或界面细字，不必全部放大。')
            else:
                text['status']='检查阅读顺序'
                text['actions'].append('当前检测到封面文字。可以按缩略图大小查看，确认最重要的一句话是否最先被读到。')
            if np=='high':
                text['actions'].append(f'检测到 {int(blocks)} 个文字块，高于参照样本第 75 百分位。可检查是否能建立标题、补充说明和细节的阅读层级。')
            else:
                text['actions'].append(f'OCR 共识别 {int(chars)} 个字符、{int(blocks)} 个文字块。请核对关键内容是否识别完整；这不能直接证明封面与标题意思一致。')
        if ref:
            text['basis']=f'OCR 统计；参照文字面积 P25={ref["fields"]["文字面积占比"]["q25"]*100:.1f}%、P75={ref["fields"]["文字面积占比"]["q75"]*100:.1f}%'
    return {'title':str(title),'scope':scope,'reference_n':n,'cards':[title_card,cover,text],
            'semantics_status':'未进行图文语义一致性判断；需要能读图的 AI 及正文/创作背景。',
            'method':'当前数值与本地编辑规则；训练集分位只作描述，不是质量阈值或因果结论。'}
