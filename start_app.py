import os
import sys
import socket
import subprocess
import time

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def start_application():
    port = 8000
    print(f"--- SecureVault Startup Launcher ---")
    
    if is_port_in_use(port):
        print(f"[!] Warning: Port {port} is already in use.")
        print(f"[!] Please ensure no other instance of SecureVault is running.")
        sys.exit(1)
        
    print(f"[*] Starting SecureVault backend on http://127.0.0.1:{port}...")
    
    try:
        # We use sys.executable to ensure we use the same python environment
        cmd = [sys.executable, "main.py"]
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n[*] SecureVault shut down successfully.")
    except Exception as e:
        print(f"[!] Critical Error during startup: {e}")
        sys.exit(1)

if __name__ == "__main__":
    start_application()
