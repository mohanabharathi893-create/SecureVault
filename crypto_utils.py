import os
import hashlib
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.backends import default_backend

# In production, this key should be loaded from an environment variable securely.
# For demonstration purposes, we are hardcoding a 32-byte (256-bit) key.
ENCRYPTION_KEY = b"12345678901234567890123456789012" # 32 bytes

def hash_file_content(content: bytes) -> str:
    """Generate SHA-256 hash string for byte content."""
    hasher = hashlib.sha256()
    hasher.update(content)
    return hasher.hexdigest()

def encrypt_file_content(content: bytes) -> bytes:
    """Encrypt byte content using AES-256-CBC."""
    iv = os.urandom(16)
    cipher = Cipher(algorithms.AES(ENCRYPTION_KEY), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()
    
    # Pad the content to matching block sizes
    padder = padding.PKCS7(128).padder()
    padded_data = padder.update(content) + padder.finalize()
    
    encrypted_data = encryptor.update(padded_data) + encryptor.finalize()
    # Prepend IV for decryption
    return iv + encrypted_data

def decrypt_file_content(encrypted_content: bytes) -> bytes:
    """Decrypt byte content using AES-256-CBC."""
    iv = encrypted_content[:16]
    actual_cipher_text = encrypted_content[16:]
    
    cipher = Cipher(algorithms.AES(ENCRYPTION_KEY), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    
    padded_data = decryptor.update(actual_cipher_text) + decryptor.finalize()
    
    # Unpad
    unpadder = padding.PKCS7(128).unpadder()
    data = unpadder.update(padded_data) + unpadder.finalize()
    return data
