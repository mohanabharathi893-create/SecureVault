import os
from fpdf import FPDF

class ReportPDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 12)
        self.set_text_color(99, 102, 241) # Primary
        self.cell(0, 10, 'SecureVault Enterprise System Documentation', 0, 1, 'R')
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

def generate_pdf():
    md_path = "final_report.md"
    if not os.path.exists(md_path):
        print("Error: final_report.md not found.")
        return

    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    pdf = ReportPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    for line in lines:
        pdf.set_x(10) # Always start at left margin
        line = line.strip()
        if not line:
            pdf.ln(5)
            continue
            
        if line.startswith("# "):
            pdf.set_font('Arial', 'B', 20)
            pdf.set_text_color(30, 41, 59)
            pdf.multi_cell(0, 15, line[2:], align='L')
            pdf.ln(5)
        elif line.startswith("## "):
            pdf.set_font('Arial', 'B', 16)
            pdf.set_text_color(99, 102, 241)
            pdf.multi_cell(0, 10, line[3:])
            pdf.ln(2)
        elif line.startswith("### "):
            pdf.set_font('Arial', 'B', 14)
            pdf.set_text_color(51, 65, 85)
            pdf.multi_cell(0, 10, line[4:])
        elif line.startswith("- "):
            pdf.set_font('Arial', '', 11)
            pdf.set_text_color(71, 85, 105)
            pdf.set_x(20) 
            pdf.multi_cell(0, 7, f"* {line[2:]}")
        else:
            pdf.set_font('Arial', '', 11)
            pdf.set_text_color(71, 85, 105)
            pdf.multi_cell(0, 7, line.replace('*', '').replace('**', ''))

    output_path = "SecureVault_Final_Report.pdf"
    pdf.output(output_path)
    print(f"PDF Report generated: {output_path}")

if __name__ == "__main__":
    generate_pdf()
