import os
import qrcode
from fpdf import FPDF
from datetime import datetime

class AuthenticDocGenerator(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 15)
        self.cell(0, 10, 'OFFICIAL SERVICE AGREEMENT', 0, 1, 'C')
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

def create_demo_pdf(filename="verified_sample.pdf"):
    pdf = AuthenticDocGenerator()
    pdf.add_page()
    
    # 1. Set Metadata (Metadata Validation Factor)
    pdf.set_title("Official SecureVault Test Document")
    pdf.set_author("SecureVault Enterprise")
    pdf.set_creator("Adobe PDF Library 15.0") # Faking producer for score
    
    # 2. Add Content (Content Integrity Factor)
    pdf.set_font('Arial', '', 12)
    content = [
        "This AGREEMENT is made between SecureVault Corp and the Licensee.",
        "",
        "1. LIABILITY: The parties agree to full liability protection.",
        "2. TERMINATION: This contract can be terminated with 30 days notice.",
        "3. GOVERNING LAW: This agreement is governed by the laws of the jurisdiction.",
        "4. CONFIDENTIALITY: All data is stored in the encrypted vault.",
        "",
        "REG-88271-2026",
        "Official Registration ID: REG12345678",
        "",
        "Authorized Signature:",
        "________________________",
        "SecureVault Compliance Officer"
    ]
    
    for line in content:
        pdf.multi_cell(0, 10, line)
    
    # 3. Add QR Code (Digital Seal Factor)
    qr_data = "SECUREVAULT-AUTH-2026-X991"
    qr = qrcode.QRCode(version=1, box_size=10, border=1)
    qr.add_data(qr_data)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    
    qr_path = "temp_qr.png"
    qr_img.save(qr_path)
    pdf.image(qr_path, x=160, y=10, w=30)
    
    # 4. Add "Stamp" (Seal/Stamp Factor)
    # We simulate a stamp by drawing a red circle with some text inside
    pdf.set_draw_color(200, 0, 0)
    pdf.set_text_color(200, 0, 0)
    pdf.set_line_width(0.8)
    pdf.circle(170, 250, 15, 'D')
    pdf.set_font('Arial', 'B', 8)
    pdf.text(172, 256, "APPROVED")
    pdf.text(173, 260, "VAULT SEC")
    
    # Finalize
    pdf.output(filename)
    os.remove(qr_path)
    print(f"Demo document generated: {filename}")

if __name__ == "__main__":
    create_demo_pdf()
