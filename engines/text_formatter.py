import re

def extract_and_append_hashtags(text):
    if not text:
        return ""
    hashtags = re.findall(r'#\w+', text)
    clean_text = re.sub(r'#\w+', '', text).strip()
    clean_text = re.sub(r'\s+', ' ', clean_text)
    
    unique_hashtags = []
    for h in hashtags:
        if h not in unique_hashtags:
            unique_hashtags.append(h)
            
    if unique_hashtags:
        # Separate the text and the hashtags by a newline
        if clean_text:
            return clean_text + "\n\n" + " ".join(unique_hashtags)
        else:
            return " ".join(unique_hashtags)
    return clean_text

def format_youtube_texts(title, description):
    title_hashtags = re.findall(r'#\w+', title if title else "")
    clean_title = re.sub(r'#\w+', '', title if title else "").strip()
    clean_title = re.sub(r'\s+', ' ', clean_title)
    
    desc_hashtags = re.findall(r'#\w+', description if description else "")
    clean_desc = re.sub(r'#\w+', '', description if description else "").strip()
    clean_desc = re.sub(r'\s+', ' ', clean_desc)
    
    all_hashtags = []
    for h in title_hashtags + desc_hashtags:
        if h not in all_hashtags:
            all_hashtags.append(h)
            
    final_desc = clean_desc
    if all_hashtags:
        if clean_desc:
            final_desc = clean_desc + "\n\n" + " ".join(all_hashtags)
        else:
            final_desc = " ".join(all_hashtags)
            
    return clean_title, final_desc
