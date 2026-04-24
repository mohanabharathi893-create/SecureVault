import os
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

def generate_docx():
    md_path = "final_report.md"
    if not os.path.exists(md_path):
        print("Error: final_report.md not found.")
        return

    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    doc = Document()
    
    # Hero Title
    title = doc.add_heading('SecureVault Enterprise System Report', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        if line.startswith("# "):
            h = doc.add_heading(line[2:], level=1)
            h.style.font.color.rgb = RGBColor(99, 102, 241) # SecureVault Primary
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style='List Bullet')
        else:
            # Handle italics/bold simple markers
            p = doc.add_paragraph(line.replace('*', '').replace('**', ''))

    output_path = "SecureVault_Final_Report.docx"
    doc.save(output_path)
    print(f"DOCX Report generated: {output_path}")

if __name__ == "__main__":
    generate_docx()
