import json
import os
import re
import hashlib

log_path = r"C:\Users\Usuario\.gemini\antigravity-ide\brain\5f95ee3e-e0d5-4acb-b7ea-2395df877c38\.system_generated\tasks\task-221.log"
app_path = r"d:\JP\JP\empresas\Clinica DelMat\SITEMA WEB\frontend\src\App.tsx"
locales_dir = r"d:\JP\JP\empresas\Clinica DelMat\SITEMA WEB\frontend\src\locales\es"

with open(log_path, 'r', encoding='utf-8') as f:
    log_data = json.load(f)

with open(app_path, 'r', encoding='utf-8') as f:
    app_code = f.read()

findings = log_data['findings']

texts_to_replace = set()
for f in findings:
    msg = f['message']
    if "JSX element not internationalized: '" in msg:
        part1 = msg.split("JSX element not internationalized: '", 1)[1]
        text_to_find = part1.rsplit("'.  You should support", 1)[0]
        texts_to_replace.add(text_to_find)

translations = {}

def get_key(text):
    clean = re.sub(r'[^a-zA-Z0-9 ]', '', text.strip())
    words = clean.split()
    if not words: return "t" + hashlib.sha256(text.encode()).hexdigest()[:6]
    res = words[0].lower() + ''.join(w.capitalize() for w in words[1:])
    return res[:30]

for text in texts_to_replace:
    key = get_key(text)
    counter = 1
    while key in translations and translations[key] != text.strip():
        key = f"{get_key(text)}{counter}"
        counter += 1
    
    translations[key] = text.strip()
    
    # regex: match `>` + optional whitespace + exact text + optional whitespace + `<`
    # replace with `>` + whitespace + `{t('key')}` + whitespace + `<`
    escaped_text = re.escape(text)
    pattern = r'(>[\s\n]*)' + escaped_text + r'([\s\n]*<)'
    replacement = r'\g<1>' + f"{{t('{key}')}}" + r'\g<2>'
    app_code = re.sub(pattern, replacement, app_code)

if "import i18n from" not in app_code:
    lines = app_code.split('\n')
    lines.insert(0, "import i18n from './i18n';")
    lines.insert(1, "const t = i18n.t.bind(i18n);")
    app_code = '\n'.join(lines)

os.makedirs(locales_dir, exist_ok=True)
with open(os.path.join(locales_dir, 'translation.json'), 'w', encoding='utf-8') as f:
    json.dump(translations, f, indent=2, ensure_ascii=False)

with open(app_path, 'w', encoding='utf-8') as f:
    f.write(app_code)

print(f"Extracted {len(texts_to_replace)} strings.")
print("I18N EXTRACION COMPLETADA")
