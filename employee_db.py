import pandas as pd
from config import EMPLOYEE_CSV

def get_employee_code(username):
    if not username:
        return "Unknown"
    
    # Đảm bảo username có dấu @
    username = f"@{username.replace('@', '')}"
    
    try:
        # Đọc file CSV (Bỏ qua dòng đầu nếu cần, ở đây giả định dòng 1 là header)
        df = pd.read_csv(EMPLOYEE_CSV, dtype=str)
        
        # Tìm kiếm trong cột C (Index 2) hoặc cột E (Index 4)
        # Lưu ý: Tên cột trong file của bạn có thể chứa khoảng trắng
        result = df[(df.iloc[:, 2] == username) | (df.iloc[:, 4] == username)]
        
        if not result.empty:
            # Lấy mã số ở cột A và xóa dấu .0
            code = str(result.iloc[0, 0]).replace('.0', '')
            # Lấy link ở cột F (Index 5: A=0, B=1, C=2, D=3, E=4, F=5)
            link = result.iloc[0, 5]
            return code, link

        return "Not Found"
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return "Error"

def get_employee_link(username):
    if not username: return None
    username = f"@{username.replace('@', '')}"
    try:
        # Đọc file CSV
        df = pd.read_csv(EMPLOYEE_CSV, dtype=str)
        # Tìm nhân viên dựa trên Username
        result = df[(df.iloc[:, 2] == username) | (df.iloc[:, 4] == username)]
        
        if not result.empty:
            # Cột F tương ứng với Index 5 (A=0, B=1, C=2, D=3, E=4, F=5)
            link = result.iloc[0, 5]
            return link if pd.notna(link) else None
        return None
    except Exception as e:
        print(f"Error reading link from CSV: {e}")
        return None