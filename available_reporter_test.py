import pandas as pd
import httpx
import os
from dotenv import load_dotenv

# Load cấu hình
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNELS = ["@kenhThuNghiem01", "@kenhThuNghiem02", "@kenhThuNghiem03"] # Thay bằng kênh của bạn
CSV_FILE = "Thông tin Nhân viên - Nhân viên.csv"

def SEND_AVAILABLE_REPORT(USERNAME): 
    try:
        # 1. Đọc file CSV
        df = pd.read_csv(CSV_FILE, dtype=str)
        
        # 2. Tìm nhân viên theo Username (Cột C hoặc E)
        SEARCH_NAME = f"@{USERNAME.replace('@', '')}"
        RESULT = df[(df.iloc[:, 2] == SEARCH_NAME) | (df.iloc[:, 4] == SEARCH_NAME)]
        
        if not RESULT.empty:
            EMP_CODE = RESULT.iloc[0, 0]
            # Lấy link ở cột F (Index 5)
            EMP_LINK = RESULT.iloc[0, 5]
            
            if pd.notna(EMP_LINK):
                MSG = EMP_LINK
                
                # 3. Gửi tới các kênh
                for channel in CHANNELS:
                    URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
                    params = {"chat_id": channel, "text": MSG}
                    httpx.get(URL, params=params)
                
                print(f"✅ Đã gửi link cho {USERNAME}")
            else:
                print(f"❌ Không tìm thấy link cho {USERNAME} ở cột F")
        else:
            print(f"❌ Không tìm thấy nhân viên {USERNAME}")
            
    except Exception as e:
        print(f"Error: {e}")


