import re


HASHTAG_PATTERN = re.compile(r'(?<!\w)#\w+')


def _normalize_lines(text):
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in normalized.split("\n")]

    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()

    result = []
    previous_blank = False
    for line in lines:
        is_blank = not line
        if is_blank and previous_blank:
            continue
        result.append(line)
        previous_blank = is_blank
    return "\n".join(result)


def split_caption_and_hashtags(text):
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    hashtags = HASHTAG_PATTERN.findall(normalized)
    text_without_hashtags = HASHTAG_PATTERN.sub("", normalized)
    clean_text = _normalize_lines(text_without_hashtags)

    unique_hashtags = []
    seen = set()
    for hashtag in hashtags:
        key = hashtag.casefold()
        if key not in seen:
            seen.add(key)
            unique_hashtags.append(hashtag)

    return clean_text, unique_hashtags


def extract_and_append_hashtags(text):
    if not text:
        return ""
    clean_text, unique_hashtags = split_caption_and_hashtags(text)

    if unique_hashtags:
        if clean_text:
            return clean_text + "\n\n" + " ".join(unique_hashtags)
        return " ".join(unique_hashtags)
    return clean_text


def format_youtube_texts(title, description):
    clean_title, title_hashtags = split_caption_and_hashtags(title)
    clean_desc, desc_hashtags = split_caption_and_hashtags(description)

    all_hashtags = []
    seen = set()
    for hashtag in title_hashtags + desc_hashtags:
        key = hashtag.casefold()
        if key not in seen:
            seen.add(key)
            all_hashtags.append(hashtag)

    final_desc = clean_desc
    if all_hashtags:
        if clean_desc:
            final_desc = clean_desc + "\n\n" + " ".join(all_hashtags)
        else:
            final_desc = " ".join(all_hashtags)

    return clean_title.replace("\n", " "), final_desc
