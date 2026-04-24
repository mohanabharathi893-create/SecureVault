import sqlite3
import os

db_path = 'securevault.db'

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        print("Adding analysis_result column...")
        cursor.execute("ALTER TABLE documents ADD COLUMN analysis_result TEXT")
    except sqlite3.OperationalError as e:
        print(f"analysis_result error: {e}")
        
    try:
        print("Adding expiry_date column...")
        cursor.execute("ALTER TABLE documents ADD COLUMN expiry_date DATETIME")
    except sqlite3.OperationalError as e:
        print(f"expiry_date error: {e}")
        
    try:
        print("Adding users profile columns...")
        cursor.execute("ALTER TABLE users ADD COLUMN full_name TEXT")
        cursor.execute("ALTER TABLE users ADD COLUMN bio TEXT")
        cursor.execute("ALTER TABLE users ADD COLUMN profile_image TEXT")
    except sqlite3.OperationalError as e:
        print(f"users column error: {e}")
        
    conn.commit()
    conn.close()
    print("Migration complete.")
else:
    print("Database not found. It will be created by the app.")
