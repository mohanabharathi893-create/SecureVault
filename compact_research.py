import os
import re

def compact(c, ext):
    if ext == '.py':
        # Remove single line comments
        c = re.sub(r'#.*', '', c)
        # Remove docstrings
        c = re.sub(r'\'\'\'.*?\'\'\'', '', c, flags=re.DOTALL)
        c = re.sub(r'\"\"\".*?\"\"\"', '', c, flags=re.DOTALL)
    elif ext == '.html':
        c = re.sub(r'<!--.*?-->', '', c, flags=re.DOTALL)
    elif ext == '.css':
        c = re.sub(r'/\*.*?\*/', '', c, flags=re.DOTALL)
    
    lines = [l for l in c.splitlines() if l.strip()]
    return len(lines)

files = [
    'main.py', 'models.py', 'database.py', 'auth.py', 
    'verification.py', 'crypto_utils.py', 'start_app.py', 
    'migrate_db.py', 'generate_demo_doc.py', 
    'generate_report_docx.py', 'generate_report_pdf.py'
]
dirs = ['templates', 'static/css']

all_files = []
for f in files:
    all_files.append(f)
for d in dirs:
    if os.path.exists(d):
        for f in os.listdir(d):
            if f.endswith(('.html', '.css')):
                all_files.append(os.path.join(d, f))

total = 0
for f in all_files:
    if os.path.exists(f):
        ext = os.path.splitext(f)[1]
        with open(f, 'r', encoding='utf-8') as file:
            total += compact(file.read(), ext)

print(f"Total compact lines: {total}")
