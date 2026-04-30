from fastapi import FastAPI, Depends, HTTPException, status, File, UploadFile, Request, Form, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import os
import uuid
import datetime
from typing import List
from fastapi import FastAPI

app = FastAPI()

import models, database, auth, crypto_utils, verification
import markdown
from database import engine
import secrets
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Base initialization is handled in the startup block for efficiency

# Manual migration for existing databases using inspection
from sqlalchemy import text, inspect as sa_inspect

def run_migrations():
    try:
        inspector = sa_inspect(engine)
        tables = inspector.get_table_names()
        
        with engine.connect() as conn:
            needs_commit = False
            
            # Documents Table Migrations
            if "documents" in tables:
                doc_cols = [c["name"] for c in inspector.get_columns("documents")]
                if "analysis_result" not in doc_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN analysis_result TEXT"))
                    needs_commit = True
                if "expiry_date" not in doc_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN expiry_date DATETIME"))
                    needs_commit = True
                if "compliance_status" not in doc_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN compliance_status TEXT"))
                    needs_commit = True
                if "authenticity_score" not in doc_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN authenticity_score INTEGER DEFAULT 0"))
                    needs_commit = True
            
            # Users Table Migrations
            if "users" in tables:
                user_cols = [c["name"] for c in inspector.get_columns("users")]
                if "phone_number" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN phone_number TEXT"))
                    needs_commit = True
                if "current_otp" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN current_otp TEXT"))
                    needs_commit = True
                if "otp_expiry" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN otp_expiry DATETIME"))
                    needs_commit = True
                if "otp_attempts" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN otp_attempts INTEGER DEFAULT 0"))
                    needs_commit = True
                if "is_active" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 1"))
                    needs_commit = True
                if "full_name" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN full_name TEXT"))
                    needs_commit = True
                if "bio" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN bio TEXT"))
                    needs_commit = True
                if "profile_image" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN profile_image TEXT"))
                    needs_commit = True

            if needs_commit:
                conn.commit()
                print("[DATABASE] Schema migrations applied successfully.")

            # Data Normalization
            if "users" in tables:
                # Clean up and normalize all existing usernames
                # To handle duplicates, we delete the ones with higher IDs if normalization causes a collision
                conn.execute(text("""
                    DELETE FROM users 
                    WHERE id NOT IN (
                        SELECT MIN(id) 
                        FROM users 
                        GROUP BY TRIM(LOWER(username))
                    )
                """))
                conn.execute(text("UPDATE users SET username = TRIM(LOWER(username))"))
                conn.commit()
                print("[DATABASE] Username normalization applied (duplicates merged).")
                
    except Exception as e:
        print(f"[DATABASE] Migration error: {e}")

# Initialize database and run migrations on module import
models.Base.metadata.create_all(bind=engine)
run_migrations()

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="SecureVault API")

# Configure CORS for local development and potential cross-origin usage
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup directories
os.makedirs("secure_storage", exist_ok=True)
os.makedirs("temp_storage", exist_ok=True)
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)
os.makedirs("templates", exist_ok=True)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Dependency to get user from token for UI routes
def get_current_user_from_cookie(request: Request, db: Session = Depends(database.get_db)):
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        # bearer <token>
        scheme, _, token = token.partition(" ")
        if not token:
            token = scheme # If no bearer prefix used
    except ValueError:
        return None
        
    payload = auth.decode_access_token(token)
    if not payload:
        return None
    username: str = payload.get("sub")
    user = db.query(models.User).filter(models.User.username == username).first()
    return user

def require_user(user: models.User = Depends(get_current_user_from_cookie)):
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user

def require_admin(user: models.User = Depends(get_current_user_from_cookie)):
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    if user.role != "admin":
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough privileges")
    return user

def get_client_ip(request: Request):
    return request.client.host if request.client else "unknown"

def log_audit(db: Session, user_id: int, action: str, target_id: str, ip_address: str):
    log = models.AuditLog(user_id=user_id, action=action, target_id=target_id, ip_address=ip_address)
    db.add(log)
    db.commit()

# --- Auth Routes ---
@app.post("/api/register")
def register(username: str = Form(...), password: str = Form(...), db: Session = Depends(database.get_db)):
    # Normalize username: trim whitespace and lowercase
    username = username.strip().lower()
    
    print(f"[DEBUG] Attempting to register user: '{username}'")
    
    user = db.query(models.User).filter(models.User.username == username).first()
    if user:
        print(f"[DEBUG] Registration failed: Username '{username}' already exists.")
        raise HTTPException(status_code=400, detail="Username already registered")
    
    hashed_pw = auth.get_password_hash(password)
    # Defaulting to admin for demo purposes if it's the first user, else user
    count = db.query(models.User).count()
    role = "admin" if count == 0 else "user"
    
    new_user = models.User(username=username, hashed_password=hashed_pw, role=role)
    db.add(new_user)
    try:
        db.commit()
        db.refresh(new_user)
        print(f"[DEBUG] User successfully registered and committed: '{username}' (ID: {new_user.id})")
    except Exception as e:
        db.rollback()
        print(f"[DEBUG] Database error during registration: {str(e)}")
        raise HTTPException(status_code=500, detail="Database error during registration")
        
    return {"message": "User registered successfully"}

@app.post("/api/login")
def login(request: Request, background_tasks: BackgroundTasks, username: str = Form(...), password: str = Form(...), db: Session = Depends(database.get_db)):
    # Normalize username for lookup
    username = username.strip().lower()
    
    ip_address = get_client_ip(request)
    print(f"[DEBUG] Login attempt for user: '{username}' from IP: {ip_address}")
    
    user = db.query(models.User).filter(models.User.username == username).first()
    
    if not user:
        print(f"[DEBUG] Login failed: User '{username}' not found in database.")
        log_audit(db, 0, "FAILED_LOGIN", username, ip_address)
        raise HTTPException(status_code=401, detail="Incorrect username or password")
        
    if not auth.verify_password(password, user.hashed_password):
        print(f"[DEBUG] Login failed: Password mismatch for user '{username}'.")
        log_audit(db, user.id, "FAILED_LOGIN", username, ip_address)
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    # Issue token immediately (OTP removed)
    access_token_expires = datetime.timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.username, "role": user.role}, expires_delta=access_token_expires
    )
    
    log_audit(db, user.id, "LOGIN_SUCCESS", None, ip_address)
    print(f"[DEBUG] Login successful for user: '{username}'")
    
    response = JSONResponse(content={
        "status": "success",
        "redirect_url": "/dashboard",
        "message": "Access granted! Entering vault..."
    })
    response.set_cookie(
        key="access_token", 
        value=f"Bearer {access_token}", 
        httponly=True, 
        secure=False, 
        samesite="lax"
    )
    return response


@app.post("/api/logout")
def logout(request: Request, db: Session = Depends(database.get_db)):
    response = RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)
    response.delete_cookie("access_token")
    user = get_current_user_from_cookie(request, db)
    if user:
        log_audit(db, user.id, "LOGOUT", None, get_client_ip(request))
    return response


# --- Protected Document Routes ---

@app.post("/api/upload")
async def upload_file(request: Request, file: UploadFile = File(...), db: Session = Depends(database.get_db), current_user: models.User = Depends(require_user)):
    ip_address = get_client_ip(request)
    
    if not file.filename.lower().endswith(('.pdf', '.docx')):
         raise HTTPException(status_code=400, detail="Only PDF and DOCX formats are allowed.")
         
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
         raise HTTPException(status_code=400, detail="File too large. Max 10MB.")
         
    # Verification
    verify_result = verification.verify_document(content, file.filename)
    if not verify_result["passed"]:
         log_audit(db, current_user.id, "UPLOAD_REJECTED", file.filename, ip_address)
         raise HTTPException(status_code=400, detail=verify_result["reason"])
         
    # Processing
    file_id = str(uuid.uuid4())
    stored_filename = f"{file_id}.enc"
    storage_path = os.path.join("secure_storage", stored_filename)
    
    file_hash = crypto_utils.hash_file_content(content)
    encrypted_content = crypto_utils.encrypt_file_content(content)
    
    with open(storage_path, "wb") as f:
        f.write(encrypted_content)
        
    new_doc = models.Document(
        id=file_id,
        original_filename=file.filename,
        stored_filename=stored_filename,
        file_hash=file_hash,
        uploader_id=current_user.id,
        status="verified"
    )
    db.add(new_doc)
    db.commit()
    db.refresh(new_doc)
    
    log_audit(db, current_user.id, "UPLOAD", file_id, ip_address)
    return {"message": "File uploaded successfully.", "file_id": file_id}

# --- AI Analyzer Features ---

@app.post("/api/analyze")
async def analyze_document(request: Request, file: UploadFile = File(...), db: Session = Depends(database.get_db), current_user: models.User = Depends(require_user)):
    ip_address = get_client_ip(request)
    
    if not file.filename.lower().endswith(('.pdf', '.docx')):
         raise HTTPException(status_code=400, detail="Only PDF and DOCX formats are allowed.")
         
    content = await file.read()
    
    # Real AI Analysis via OpenCV/PyMuPDF
    verification_report = verification.verify_document(content, file.filename)
    
    # Threshold for Original document (e.g., > 60% authenticity)
    analysis_result = "Original" if verification_report["authenticity_score"] >= 60 else "Fake"

    
    temp_id = str(uuid.uuid4())
    temp_filename = f"temp_{temp_id}_{file.filename}"
    temp_path = os.path.join("temp_storage", temp_filename)
    
    # Save temporarily to confirm later
    with open(temp_path, "wb") as f:
        f.write(content)
        
    log_audit(db, current_user.id, f"AI_ANALYSIS: {analysis_result} (Risk: {verification_report['risk_score']})", file.filename, ip_address)
    
    return {
        "status": "success",
        "analysis_result": analysis_result,
        "authenticity_score": verification_report["authenticity_score"],
        "risk_score": verification_report["risk_score"],
        "report": verification_report,
        "temp_id": temp_id,
        "filename": file.filename
    }

@app.post("/api/confirm-save")
async def confirm_save(
    request: Request, 
    temp_id: str = Form(...), 
    filename: str = Form(...), 
    analysis_result: str = Form(...),
    authenticity_score: int = Form(...),
    expiry_date: str = Form(...),
    db: Session = Depends(database.get_db), 
    current_user: models.User = Depends(require_user)
):
    ip_address = get_client_ip(request)
    
    # Find temp file
    temp_filename = f"temp_{temp_id}_{filename}"
    temp_path = os.path.join("temp_storage", temp_filename)
    
    if not os.path.exists(temp_path):
        raise HTTPException(status_code=404, detail="Analysis session expired or file not found")
        
    with open(temp_path, "rb") as f:
        content = f.read()
        
    # Standard processing as in upload_file
    file_id = str(uuid.uuid4())
    stored_filename = f"{file_id}.enc"
    storage_path = os.path.join("secure_storage", stored_filename)
    
    file_hash = crypto_utils.hash_file_content(content)
    encrypted_content = crypto_utils.encrypt_file_content(content)
    
    with open(storage_path, "wb") as f:
        f.write(encrypted_content)
        
    # Parse expiry date
    try:
        exp_dt = datetime.datetime.strptime(expiry_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")

    new_doc = models.Document(
        id=file_id,
        original_filename=filename,
        stored_filename=stored_filename,
        file_hash=file_hash,
        uploader_id=current_user.id,
        status="verified",
        analysis_result=analysis_result,
        authenticity_score=authenticity_score,
        expiry_date=exp_dt
    )
    db.add(new_doc)
    db.commit()
    
    # Cleanup temp storage
    os.remove(temp_path)
    
    log_audit(db, current_user.id, "CONFIRM_SAVE", file_id, ip_address)
    return {"message": "Contract securely saved to vault.", "file_id": file_id}

def remove_file(path: str):
    try:
        os.remove(path)
    except OSError:
        pass

@app.get("/api/download/{file_id}")
async def download_file(file_id: str, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user_from_cookie)):
    if not current_user:
         raise HTTPException(status_code=401, detail="Unauthorized")
         
    ip_address = get_client_ip(request)
    
    doc = db.query(models.Document).filter(models.Document.id == file_id).first()
    if not doc or doc.status == "deleted":
        raise HTTPException(status_code=404, detail="File not found")
        
    storage_path = os.path.join("secure_storage", doc.stored_filename)
    if not os.path.exists(storage_path):
         raise HTTPException(status_code=404, detail="Encrypted file not found on disk")
         
    with open(storage_path, "rb") as f:
         encrypted_content = f.read()
         
    decrypted_content = crypto_utils.decrypt_file_content(encrypted_content)
    
    # Tamper detection
    recalculated_hash = crypto_utils.hash_file_content(decrypted_content)
    if recalculated_hash != doc.file_hash:
        log_audit(db, current_user.id, "TAMPER_DETECTED", file_id, ip_address)
        raise HTTPException(status_code=500, detail="TAMPER DETECTED! Mathematical hash mismatch.")
        
    log_audit(db, current_user.id, "DOWNLOAD", file_id, ip_address)
    
    # In a real secured env, we stream directly from memory or create a temporary decrypted file that is wiped.
    temp_path = os.path.join("secure_storage", f"temp_{doc.original_filename}")
    with open(temp_path, "wb") as f:
        f.write(decrypted_content)
        
    background_tasks.add_task(remove_file, temp_path)
    return FileResponse(path=temp_path, filename=doc.original_filename)

@app.get("/api/view/{file_id}")
async def view_file(file_id: str, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user_from_cookie)):
    if not current_user:
         raise HTTPException(status_code=401, detail="Unauthorized")
         
    doc = db.query(models.Document).filter(models.Document.id == file_id).first()
    if not doc or doc.status == "deleted":
        raise HTTPException(status_code=404, detail="File not found")
        
    storage_path = os.path.join("secure_storage", doc.stored_filename)
    if not os.path.exists(storage_path):
         raise HTTPException(status_code=404, detail="Encrypted file not found")
         
    with open(storage_path, "rb") as f:
         encrypted_content = f.read()
         
    decrypted_content = crypto_utils.decrypt_file_content(encrypted_content)
    
    media_type = "application/pdf" if doc.original_filename.lower().endswith(".pdf") else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    
    temp_path = os.path.join("secure_storage", f"view_{doc.id}_{doc.original_filename}")
    with open(temp_path, "wb") as f:
        f.write(decrypted_content)
        
    background_tasks.add_task(remove_file, temp_path)
    return FileResponse(path=temp_path, media_type=media_type, filename=doc.original_filename, headers={"Content-Disposition": "inline"})

@app.post("/api/delete/{file_id}")
async def delete_file(file_id: str, request: Request, reason: str = Form(...), db: Session = Depends(database.get_db), current_user: models.User = Depends(require_user)):
    ip_address = get_client_ip(request)
    
    doc = db.query(models.Document).filter(models.Document.id == file_id).first()
    if not doc or doc.status == "deleted":
         raise HTTPException(status_code=404, detail="File not found")
         
    # Enforce conditional deletion logic
    now = datetime.datetime.utcnow()
    hours_since_upload = (now - doc.upload_time).total_seconds() / 3600
    is_expired = doc.expiry_date and now >= doc.expiry_date
    
    can_delete = hours_since_upload < 24 or is_expired
    
    if not can_delete:
        raise HTTPException(status_code=403, detail="Deletion is restricted. Files can only be deleted within 24 hours of upload or on the contract expiry date.")
         
    # Soft delete in database
    doc.status = "deleted"
    db.commit()
    
    # Do hard delete of the physical encrypted file for maximum security, keeping metadata
    storage_path = os.path.join("secure_storage", doc.stored_filename)
    if os.path.exists(storage_path):
        os.remove(storage_path)
        
    log_audit(db, current_user.id, f"DELETE (Reason: {reason})", file_id, ip_address)
    return {"message": "File deleted successfully"}

# --- View Routes ---
@app.get("/", response_class=HTMLResponse)
def index(request: Request, current_user: models.User = Depends(get_current_user_from_cookie)):
    if current_user:
        return RedirectResponse(url="/dashboard")
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user_from_cookie)):
    if not current_user:
        return RedirectResponse(url="/")
        
    documents = db.query(models.Document).all()
    logs = db.query(models.AuditLog).order_by(models.AuditLog.timestamp.desc()).limit(15).all()
    
    now = datetime.datetime.utcnow()
    
    # Calculate deletion permissions
    for doc in documents:
        hours_since_upload = (now - doc.upload_time).total_seconds() / 3600
        is_expired = doc.expiry_date and now >= doc.expiry_date
        
        doc.can_delete = (hours_since_upload < 24 or is_expired)
        doc.is_owner = (doc.uploader_id == current_user.id)
        
        if not doc.can_delete:
            doc.delete_reason = "Protected until expiry"
        elif hours_since_upload < 24:
            doc.delete_reason = "24h Cooling Period"
        else:
            doc.delete_reason = "Contract Expired"

    return templates.TemplateResponse(request=request, name="dashboard.html", context={
        "user": current_user, 
        "documents": documents,
        "logs": logs
    })

@app.get("/analytics", response_class=HTMLResponse)
def analytics(request: Request, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user_from_cookie)):
    if not current_user:
        return RedirectResponse(url="/")

    now = datetime.datetime.utcnow()
    all_docs  = db.query(models.Document).all()
    all_logs  = db.query(models.AuditLog).order_by(models.AuditLog.timestamp.desc()).all()

    total    = len(all_docs)
    originals = sum(1 for d in all_docs if d.analysis_result == "Original" and d.status != "deleted")
    fakes     = sum(1 for d in all_docs if d.analysis_result == "Fake"     and d.status != "deleted")
    deleted   = sum(1 for d in all_docs if d.status == "deleted")
    active    = total - deleted

    orig_pct  = round((originals / active * 100) if active else 0, 1)
    fake_pct  = round((fakes    / active * 100) if active else 0, 1)

    expiring_soon = sum(
        1 for d in all_docs
        if d.expiry_date and d.status != "deleted"
        and 0 <= (d.expiry_date - now).days <= 30
    )
    users_count = db.query(models.User).count()

    # Action breakdown
    from collections import Counter
    action_map = {}
    action_colors = {
        "UPLOAD": "#6366f1", "CONFIRM_SAVE": "#6366f1",
        "LOGIN": "#10b981", "LOGOUT": "#94a3b8",
        "DELETE": "#ef4444",
        "AI_ANALYSIS": "#f59e0b", "ANALYSIS": "#f59e0b",
        "FAILED_LOGIN": "#f87171",
    }
    for log in all_logs:
        key = log.action.split(":")[0].strip().upper()
        action_map[key] = action_map.get(key, 0) + 1

    max_count = max(action_map.values(), default=1)
    action_stats = []
    for k, v in sorted(action_map.items(), key=lambda x: -x[1])[:8]:
        color = next((c for prefix, c in action_colors.items() if prefix in k), "#64748b")
        action_stats.append({"label": k, "count": v, "pct": round(v / max_count * 100), "color": color})

    # Recent logs with icon mapping
    icon_map = {
        "LOGIN": ("🔓", "login"), "LOGOUT": ("🚪", "login"), "UPLOAD": ("📤", "upload"),
        "CONFIRM_SAVE": ("📤", "upload"), "DELETE": ("🗑️", "delete"),
        "AI_ANALYSIS": ("🤖", "ai"), "ANALYSIS": ("🤖", "ai"),
        "FAILED": ("🚫", "failed"),
    }
    recent_logs = []
    for log in all_logs[:8]:
        key = log.action.split(":")[0].strip().upper()
        icon, icon_class = next(((i, c) for prefix, (i, c) in icon_map.items() if prefix in key), ("📋", "login"))
        secs = int((now - log.timestamp).total_seconds())
        if secs < 60:    time_str = f"{secs}s ago"
        elif secs < 3600: time_str = f"{secs//60}m ago"
        else:             time_str = f"{secs//3600}h ago"
        recent_logs.append({
            "icon": icon, "icon_class": icon_class,
            "action": log.action[:60], "user_id": log.user_id,
            "ip_address": log.ip_address, "time_str": time_str,
        })

    # Risk docs from analysis_result stored
    import hashlib
    risk_docs = []
    for d in all_docs:
        if d.status == "deleted" or not d.analysis_result:
            continue
        
        # Use stored score if available (nonzero), else fall back to heuristic
        if d.authenticity_score > 0:
            risk = 100 - d.authenticity_score
        else:
            seed = int(hashlib.md5(d.id.encode()).hexdigest(), 16) % 100
            if d.analysis_result == "Original":
                risk = seed % 35 + 5
            else:
                risk = seed % 25 + 65
        
        risk_docs.append({"name": d.original_filename[:30], "risk": risk})
    risk_docs.sort(key=lambda x: -x["risk"])

    # Upload timeline (last 7 days)
    timeline = []
    for i in range(6, -1, -1):
        day = now - datetime.timedelta(days=i)
        count = sum(
            1 for d in all_docs
            if d.upload_time.date() == day.date()
        )
        timeline.append({
            "label": day.strftime("%a"),
            "count": count,
            "height": max(count * 14, 4),
        })

    return templates.TemplateResponse(request=request, name="analytics.html", context={
        "user": current_user,
        "stats": {
            "total": total, "originals": originals, "fakes": fakes,
            "deleted": deleted, "active": active,
            "orig_pct": orig_pct, "fake_pct": fake_pct,
            "expiring_soon": expiring_soon, "users": users_count,
        },
        "action_stats": action_stats,
        "recent_logs": recent_logs,
        "risk_docs": risk_docs[:10],
        "upload_timeline": timeline,
    })


@app.get("/compliance", response_class=HTMLResponse)
def compliance(request: Request, db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user_from_cookie)):
    if not current_user:
        return RedirectResponse(url="/")

    now = datetime.datetime.utcnow()
    all_docs = db.query(models.Document).all()
    all_logs = db.query(models.AuditLog).order_by(models.AuditLog.timestamp.desc()).limit(50).all()

    # Policy checks
    fake_docs = [d for d in all_docs if d.analysis_result == "Fake" and d.status != "deleted"]
    cutoff_24h = now - datetime.timedelta(hours=24)
    failed_logins = db.query(models.AuditLog).filter(
        models.AuditLog.action == "FAILED_LOGIN",
        models.AuditLog.timestamp >= cutoff_24h
    ).count()

    policy = {
        "has_fakes": len(fake_docs) > 0,
        "fake_count": len(fake_docs),
        "failed_logins": failed_logins,
    }

    # Compliance score (out of 100)
    score = 100
    if policy["has_fakes"]:         score -= min(policy["fake_count"] * 5, 20)
    if policy["failed_logins"] > 0: score -= min(policy["failed_logins"] * 3, 15)
    compliance_score = max(score, 0)

    # Expiry tracker
    expiry_docs = []
    for d in all_docs:
        if d.status == "deleted" or not d.expiry_date:
            continue
        delta = (d.expiry_date - now).days
        if delta < 0:
            badge, label = "expiry-expired", "Expired"
        elif delta <= 30:
            badge, label = "expiry-soon", f"Expires in {delta}d"
        else:
            badge, label = "expiry-ok", f"OK ({delta}d left)"
        expiry_docs.append({
            "name": d.original_filename[:35],
            "expiry_str": d.expiry_date.strftime("%Y-%m-%d"),
            "badge_class": badge,
            "status_label": label,
        })
    expiry_docs.sort(key=lambda x: x["badge_class"])

    return templates.TemplateResponse(request=request, name="compliance.html", context={
        "user": current_user,
        "compliance_score": compliance_score,
        "policy": policy,
        "expiry_docs": expiry_docs,
        "all_logs": all_logs,
    })


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, current_user: models.User = Depends(get_current_user_from_cookie)):
    if not current_user:
        return RedirectResponse(url="/")
    return templates.TemplateResponse(request=request, name="profile.html", context={"user": current_user})

@app.post("/api/profile/update")
async def update_profile(
    request: Request,
    full_name: str = Form(None),
    phone_number: str = Form(None),
    bio: str = Form(None),
    profile_image: UploadFile = File(None),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_user)
):
    ip_address = get_client_ip(request)
    
    # Update text fields
    if full_name is not None:
        current_user.full_name = full_name
    if phone_number is not None:
        current_user.phone_number = phone_number
    if bio is not None:
        current_user.bio = bio
        
    # Handle profile image upload
    if profile_image and profile_image.filename:
        # Check size (e.g. 2MB)
        contents = await profile_image.read()
        if len(contents) > 2 * 1024 * 1024:
             raise HTTPException(status_code=400, detail="Profile image too large. Max 2MB.")
             
        # Generate safe filename
        ext = os.path.splitext(profile_image.filename)[1].lower()
        if ext not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
             raise HTTPException(status_code=400, detail="Invalid image format.")
             
        # Delete old image if exists
        if current_user.profile_image:
            old_path = os.path.join("static/uploads/avatars", current_user.profile_image)
            if os.path.exists(old_path):
                try: os.remove(old_path)
                except: pass
        
        new_filename = f"{current_user.username}_{uuid.uuid4().hex}{ext}"
        image_path = os.path.join("static/uploads/avatars", new_filename)
        
        os.makedirs(os.path.dirname(image_path), exist_ok=True)
        with open(image_path, "wb") as f:
            f.write(contents)
            
        current_user.profile_image = new_filename
        
    db.commit()
    db.refresh(current_user)
    
    log_audit(db, current_user.id, "PROFILE_UPDATE", current_user.username, ip_address)
    return {"message": "Profile updated successfully"}


@app.get("/report", response_class=HTMLResponse)
async def view_report(request: Request):
    md_path = "final_report.md"
    if not os.path.exists(md_path):
        raise HTTPException(status_code=404, detail="Report source not found.")
    
    with open(md_path, "r", encoding="utf-8") as f:
        md_text = f.read()
    
    html_content = markdown.markdown(md_text, extensions=['tables', 'fenced_code'])
    return templates.TemplateResponse(request=request, name="report.html", context={"content": html_content})

@app.get("/api/download-final-pdf")
async def download_final_pdf():
    report_path = "SecureVault_Final_Report.pdf"
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="Final PDF not found. Please generate it first.")
    return FileResponse(path=report_path, filename="SecureVault_Final_Report.pdf", media_type="application/pdf")

@app.get("/api/download-final-report")
async def download_final_report():
    report_path = "SecureVault_Final_Report.docx"
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="Final report not found. Please generate it first.")
    return FileResponse(path=report_path, filename="SecureVault_Final_Report.docx", media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

if __name__ == "__main__":
    import uvicorn
    # Perform database setup only in the main process
    print("[SecureVault] Initializing database infrastructure...")
    models.Base.metadata.create_all(bind=engine)
    run_migrations()
    
    print("[SecureVault] Startup sequence complete.")
    print("[SecureVault] Access interface at http://127.0.0.1:8000")
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
