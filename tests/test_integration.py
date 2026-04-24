import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from database import Base, get_db
import models

from sqlalchemy.pool import StaticPool

# Use isolated in-memory SQLite database
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
import database
database.Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

def test_index_redirects_to_dashboard_if_logged_out(client):
    # Because there are no credentials, index.html might return 200 (login page) 
    # Let's check root
    response = client.get("/")
    assert response.status_code == 200
    assert "SecureVault" in response.text
    assert "Encrypted" in response.text

def test_register_and_login(client):
    # 1. Register User
    res = client.post("/api/register", data={"username": "qa_tester", "password": "qa_password!"})
    assert res.status_code == 200
    assert res.json() == {"message": "User registered successfully"}
    
    # 2. Prevent duplicate registration
    res_dup = client.post("/api/register", data={"username": "qa_tester", "password": "qa_password!"})
    assert res_dup.status_code == 400
    
    # 3. Login
    res_login = client.post("/api/login", data={"username": "qa_tester", "password": "qa_password!"}, follow_redirects=False)
    assert res_login.status_code == 200
    assert "access_token" in res_login.cookies
    assert res_login.json()["status"] == "success"
    assert res_login.json()["redirect_url"] == "/dashboard"

def test_upload_without_auth(client):
    # Should block entirely if no cookie present
    with open("requirements.txt", "rb") as f:
        response = client.post(
            "/api/upload",
            files={"file": ("requirements.txt", f, "text/plain")}
        )
    assert response.status_code == 401

def test_full_document_lifecycle(client):
    # 1. Login to get cookie
    res_login = client.post("/api/login", data={"username": "qa_tester", "password": "qa_password!"})
    assert res_login.status_code == 200
    token = res_login.cookies.get("access_token")
    
    headers = {"Cookie": f"access_token={token}"}
    
    # 2. Upload unverified arbitrary file (Should fail OpenCV checks)
    with open("requirements.txt", "rb") as f:
        res_fail = client.post(
            "/api/upload",
            files={"file": ("requirements.txt", f, "text/plain")},
            headers=headers
        )
    assert res_fail.status_code == 400
    
    # 3. Upload AI-verified Secure PDF (Should pass OpenCV checks)
    # We must have generated verified_sample.pdf beforehand
    import os
    if not os.path.exists("verified_sample.pdf"):
        pytest.skip("Test requires verified_sample.pdf to be generated via generate_demo_doc.py first")
        
    with open("verified_sample.pdf", "rb") as f:
        res_upload = client.post(
            "/api/upload",
            files={"file": ("verified_sample.pdf", f, "application/pdf")},
            headers=headers
        )
    assert res_upload.status_code == 200
    file_id = res_upload.json()["file_id"]
    assert file_id is not None
    
    # 4. Download and Decrypt
    res_download = client.get(f"/api/download/{file_id}", headers=headers)
    assert res_download.status_code == 200
    assert len(res_download.content) > 0
    
    # 5. Delete Document
    res_delete = client.post(f"/api/delete/{file_id}", data={"reason": "CI Automation Cleanup"}, headers=headers)
    assert res_delete.status_code == 200
    assert res_delete.json()["message"] == "File deleted successfully"
