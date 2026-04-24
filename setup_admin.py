import sqlite3
conn = sqlite3.connect('securevault.db')
cursor = conn.cursor()
cursor.execute('UPDATE users SET role="admin" WHERE username="testadmin"')
conn.commit()
conn.close()
print('Admin role granted.')
