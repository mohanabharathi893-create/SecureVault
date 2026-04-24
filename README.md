# SecureVault

SecureVault is an Enterprise-Grade Document Authentication and Management Platform prioritizing immutable cryptography and AI validation methods to securely vault digital payloads.

## System Architecture

The ecosystem relies on an advanced technology stack:
* **Framework:** FastAPI / Uvicorn (Python 3.10)
* **Encryption:** AES-256 Symmetric Layer (via Cryptography Fernet) & Bcrypt Passwords
* **AI Engine:** OpenCV (`cv2`) & PyMuPDF 
* **Storage:** Local encrypted Blob Vault + SQLite Relational Relics

## OpenCV Verification Constraints
Uploads are dynamically intercepted by a rigorous AI pipeline before encryption. 
For a document to be approved and subsequently encrypted into the vault, it must definitively possess:
1. **QR Code Integrity:** A scannable machine-ready QR node must exist on the first page, acting as an immutable e-Governance seal.
2. **Text Validation:** The backend rigorously parses strings to verify the inclusion of strict Government formatting markers.

> **Note:** A developer script `generate_demo_doc.py` is included to easily synthesize perfectly formatted mocked PDFs containing authentic QR Codes.

## Running Locally

1. Install Virtual Dependencies
   `pip install -r requirements.txt`
   *(Optional)* Run `pip install -r requirements-dev.txt` for mockup generation dependencies.
2. Boot Python Core
   `uvicorn main:app --reload`
3. Access UI Control Panel via browser at `http://127.0.0.1:8000`

## Automated Docker Rollout

A production-ready `Dockerfile` and `docker-compose.yml` natively accompany this repository. They encapsulate all dependencies (including native OpenCV Linux libraries) preventing platform discrepancies.

To spin up your own portable enterprise node:
```bash
docker-compose up --build -d
```
The node will automatically map to your local `8000` port and persist the data volumes externally so your secure storage withstands node deletion.

## Running Tests

An integrated CI suite using `pytest` protects the codebase. You can trigger regression runs in a purely isolated SQLite memory environment via:
```bash
pytest tests/
```
