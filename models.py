from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from database import Base
import datetime
import uuid

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    phone_number = Column(String, nullable=True) # Mobile for alerts and OTP
    current_otp = Column(String, nullable=True)
    otp_expiry = Column(DateTime, nullable=True)
    otp_attempts = Column(Integer, default=0)
    full_name = Column(String, nullable=True)
    bio = Column(Text, nullable=True)
    profile_image = Column(String, nullable=True)
    role = Column(String, default="user") # 'admin' or 'user'
    is_active = Column(Boolean, default=True)

class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    original_filename = Column(String)
    stored_filename = Column(String)
    upload_time = Column(DateTime, default=datetime.datetime.utcnow)
    status = Column(String, default="verified") # e.g. verified, deleted
    analysis_result = Column(String, nullable=True) # e.g. Original, Fake
    authenticity_score = Column(Integer, default=0)
    expiry_date = Column(DateTime, nullable=True)
    file_hash = Column(String) # For tamper detection
    uploader_id = Column(Integer)
    compliance_status = Column(String, nullable=True)  # Compliant | Partially Compliant | Non-Compliant

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer)
    action = Column(String)
    target_id = Column(String, nullable=True) # file id or user id affected
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    ip_address = Column(String)

class ComplianceResult(Base):
    __tablename__ = "compliance_results"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(String, index=True)           # FK → documents.id
    status = Column(String)                            # Compliant | Partially Compliant | Non-Compliant
    score = Column(Integer, default=0)                 # 0-100
    clause_details = Column(Text, nullable=True)       # JSON list of per-clause results
    missing_clauses = Column(Text, nullable=True)      # JSON list of missing clause names
    recommendations = Column(Text, nullable=True)      # JSON list of recommendation strings
    analyzed_at = Column(DateTime, default=datetime.datetime.utcnow)

