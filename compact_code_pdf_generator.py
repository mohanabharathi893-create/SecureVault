import os
import re
from fpdf import FPDF

class CompactPDF(FPDF):
    def __init__(self):
        super().__init__(orientation='P', unit='mm', format='A4')
        self.set_auto_page_break(auto=True, margin=10)
        self.font_size = 5
        self.line_height = 2.0
        self.col_widths = [60, 60, 60]
        self.col_margins = [10, 75, 140]
        self.current_col = 0
        self.max_cols = 3
        
    def header(self):
        self.set_font('Courier', 'B', 8)
        self.cell(0, 10, 'SecureVault - Compressed Full Codebase (7-Page Edition)', align='C', new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def footer(self):
        self.set_y(-15)
        self.set_font('Courier', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', align='C')

    def add_compact_code(self, filename, content):
        self.set_font('Courier', 'B', 6)
        self.set_text_color(100, 100, 255)
        self.write_in_columns(f"--- FILE: {filename} ---\n")
        self.set_text_color(0, 0, 0)
        self.set_font('Courier', '', 5)
        
        lines = [l for l in content.splitlines() if l.strip()]
        for line in lines:
            # Strip non-latin-1 characters to avoid FPDF error with Courier
            safe_line = line.encode('ascii', 'ignore').decode('ascii')
            self.write_in_columns(safe_line + "\n")

    def write_in_columns(self, text):
        available_y = 270 
        
        lines = text.splitlines(True)
        for line in lines:
            if self.get_y() > available_y:
                self.current_col += 1
                if self.current_col >= self.max_cols:
                    self.add_page()
                    self.current_col = 0
                
                self.set_left_margin(self.col_margins[self.current_col])
                self.set_y(20)
            
            self.set_x(self.col_margins[self.current_col])
            self.write(self.line_height, line)

def strip_code(c, ext):
    # Remove non-ASCII characters to prevent PDF encoding errors
    c = c.encode('ascii', 'ignore').decode('ascii')
    
    if ext == '.py':
        c = re.sub(r'#.*', '', c)
        c = re.sub(r'\'\'\'.*?\'\'\'', '', c, flags=re.DOTALL)
        c = re.sub(r'\"\"\".*?\"\"\"', '', c, flags=re.DOTALL)
    elif ext == '.html':
        c = re.sub(r'<!--.*?-->', '', c, flags=re.DOTALL)
    elif ext == '.css':
        c = re.sub(r'/\*.*?\*/', '', c, flags=re.DOTALL)
    return c

def generate_compact_report():
    pdf = CompactPDF()
    pdf.add_page()
    pdf.set_left_margin(10)
    pdf.set_y(20)
    
    files_to_include = [
        'main.py', 'models.py', 'database.py', 'auth.py', 
        'verification.py', 'crypto_utils.py', 'start_app.py', 
        'migrate_db.py', 'generate_demo_doc.py', 
        'generate_report_docx.py', 'generate_report_pdf.py',
        'requirements.txt', '.env', 'README.md', 'Dockerfile'
    ]
    dirs = ['templates', 'static/css']
    
    all_files = []
    for f in files_to_include: all_files.append(f)
    for d in dirs:
        if os.path.exists(d):
            for f in sorted(os.listdir(d)):
                if f.endswith(('.html', '.css')):
                    all_files.append(os.path.join(d, f))

    for filepath in all_files:
        if os.path.exists(filepath):
            ext = os.path.splitext(filepath)[1]
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Mask secrets in .env
                if ".env" in filepath:
                    content = "\n".join([f"{l.split('=', 1)[0]}=********" if '=' in l else l for l in content.splitlines()])
                
                compacted = strip_code(content, ext)
                pdf.add_compact_code(filepath, compacted)
            except Exception as e:
                pdf.add_compact_code(filepath, f"ERROR READING FILE: {e}")

    output_path = "SecureVault_Full_Code_Compact.pdf"
    pdf.output(output_path)
    print(f"Compact PDF generated: {output_path}")

if __name__ == "__main__":
    generate_compact_report()
