"""Original title functions, plus explicit training-table name/digit compatibility.

The copied source in feature_sources is retained unchanged. Its main() is not run.
isdigit() was broader than the observed training rule: decimal matching agrees
with all 69,757 available records. Emoji/symbol behavior is preserved as code,
including skin-tone base counting; it is not rewritten from informal comments.
"""
import unicodedata

PLACEHOLDERS = {'nan', 'none', 'null', 'n/a'}


def is_emoji_base(char):
    code = ord(char)
    return (0x1F000 <= code <= 0x1FAFF
            or 0x2600 <= code <= 0x27BF
            or 0x1F1E6 <= code <= 0x1F1FF)


def count_emoji(text):
    count = 0
    regional_count = 0
    for char in str(text):
        code = ord(char)
        if 0x1F1E6 <= code <= 0x1F1FF:
            regional_count += 1
            if regional_count % 2 == 1:
                count += 1
        elif is_emoji_base(char):
            count += 1
            regional_count = 0
        elif code in (0xFE0E, 0xFE0F, 0x200D) or 0x1F3FB <= code <= 0x1F3FF:
            continue
        else:
            regional_count = 0
    return count


def count_special_symbols(text):
    count = 0
    for char in str(text):
        code = ord(char)
        if char.isspace() or is_emoji_base(char):
            continue
        if code < 128 and char.isalnum():
            continue
        if '\u4e00' <= char <= '\u9fff':
            continue
        if unicodedata.category(char).startswith('C'):
            continue
        count += 1
    return count


def normalize_title(title):
    title = '' if title is None else str(title).strip()
    if not title or title.lower() in PLACEHOLDERS:
        raise ValueError('请填写有效标题，不能使用空白或 nan、none、null、n/a 占位文字。')
    return title


def extract(title):
    title = normalize_title(title)
    return {'标题字数': len(title),
            '是否含数字': int(any(char.isdecimal() for char in title)),
            '是否含问号': int('?' in title or '？' in title),
            '是否含感叹号': int('!' in title or '！' in title),
            '含emoji表情符号数量': count_emoji(title),
            '含特殊文本符号数量': count_special_symbols(title)}
