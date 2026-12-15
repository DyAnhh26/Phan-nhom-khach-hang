from datetime import datetime
import sqlite3
import joblib
import numpy as np
import pandas as pd
import requests
import streamlit as st
from datetime import datetime, timezone, timedelta
# ĐƯỜNG LINK PUSH URL 
PUSH_URL = "https://api.powerbi.com/beta/b1200fe4-9b20-4119-845a-c3bfba04aaf1/datasets/a90772a9-8bde-4a1d-8ca7-0421c9ee26da/rows?experience=power-bi&key=9XtWa8VQPi9t43rZ4oQ3lAwjhrEXtUm1W34plqVUDwplsz8TN4P6S0pmCTRoGXzIqqNqK6lqHsQmcwCSNnS6Jg%3D%3D"

st.set_page_config(page_title="Tư vấn Đầu tư Cá nhân hóa", layout="centered")

kmeans = joblib.load("kmeans_model.pkl")
scaler = joblib.load("scaler.pkl")
cluster_map = joblib.load("cluster_map.pkl")
features = ["Age", "Income_log", "Assets_log", "Risk_score", "Horizon"]

DB_PATH = "investment_warehouse.db"  
TABLE_NAME = "Customer_Portfolio_Realtime"  # Kiểm tra lại tên bảng trong câu lệnh INSERT INTO ở dưới code của bạn


def lay_danh_sach_ma_goc():
  try:
    conn = sqlite3.connect(DB_PATH)
    df_ids = pd.read_sql_query(f"SELECT Customer_ID FROM {TABLE_NAME}", conn)
    conn.close()
    ma_goc = (
        df_ids["Customer_ID"]
        .astype(str)
        .str.strip()
        .str.split()
        .str[0]
        .str.upper()
    )
    return set(ma_goc.dropna())
  except Exception:
    return set()


def tao_ma_khach_hang_moi():
  da_ton_tai = lay_danh_sach_ma_goc()
  so_thu_tu = 4001
  while f"C{so_thu_tu:04d}" in da_ton_tai:
    so_thu_tu += 1
  return f"C{so_thu_tu:04d}"


def kiem_tra_trung_ma(customer_id_nhap):
  ma_sach = customer_id_nhap.strip().split()[0].upper()
  return ma_sach in lay_danh_sach_ma_goc()
def allocate_portfolio(label, age):
  if label == "Nhóm Tăng trưởng Năng động":
    s, b, c = 70, 20, 10
  elif label == "Nhóm Cân bằng Tích lũy":
    s, b, c = 45, 40, 15
  else:
    s, b, c = 15, 55, 30

  if age > 50:
    shift = min(s - 10, int(age) - 50)
    s -= shift
    b += shift
  return s, b, c, f"{s}% CP - {b}% TP - {c}% TG"


st.title(" Hệ thống Tư vấn Đầu tư Cá nhân hóa")

with st.form("form_khach_hang"):
  col1, col2 = st.columns(2)
  with col1:
    cust_id = st.text_input(
        "Mã khách hàng mới", value=tao_ma_khach_hang_moi()
   )
  age = st.slider("Độ tuổi", 18, 85, 28)
  risk = st.slider("Điểm chấp nhận rủi ro (1-10)", 1.0, 10.0, 7.5, step=0.5)
  with col2:
    income = st.number_input("Thu nhập trung bình hàng năm (USD)", min_value=0.0, value=150000.0, step=5000.0)
    assets = st.number_input("Tổng tài sản (USD)", min_value=0.0, value=250000.0, step=10000.0)
    horizon = st.slider("Thời hạn đầu tư (Năm)", 1, 45, 15)

  submitted = st.form_submit_button(
      " Phân tích & Cập nhật vào Dashboard", use_container_width=True
  )

if submitted:
  if not cust_id.strip():
    st.error("⚠️ Vui lòng nhập Mã khách hàng!")
    st.stop()

  ma_kiem_tra = cust_id.strip().split()[0].upper()
  if kiem_tra_trung_ma(ma_kiem_tra):
    st.error(
        f"❌ Mã khách hàng **{ma_kiem_tra}** đã tồn tại trong hệ thống! Vui"
        " lòng nhập mã khác."
    )
    st.stop()

  # ... (Giữ nguyên toàn bộ code xử lý & đẩy Power BI phía dưới của bạn) ...
# 1. Tính logarit và gom 5 đặc trưng vào X_new
  inc_log = np.log1p(income)
  ass_log = np.log1p(assets)
  X_new = pd.DataFrame(
      [[age, inc_log, ass_log, risk, horizon]], columns=features
  )

  # Dòng 101 cũ của bạn giữ nguyên bên dưới:
  c_id = int(kmeans.predict(scaler.transform(X_new))[0])
  c_id = int(kmeans.predict(scaler.transform(X_new))[0])
  c_label = cluster_map[c_id]
  s, b, c, alloc_str = allocate_portfolio(c_label, age)
  now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

  # 1. Lưu vào SQLite Database
  conn = sqlite3.connect("investment_warehouse.db")
  conn.execute(
      """
        INSERT INTO Customer_Portfolio_Realtime 
        (Customer_ID, Age, Income, Total_Assets, Risk_score, Horizon, Income_log, Assets_log,
         Cluster_ID, Cluster_Label, Pct_Stocks, Pct_Bonds, Pct_Cash, Asset_Allocation, Last_Updated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
      (
          cust_id,
          age,
          income,
          assets,
          risk,
          horizon,
          float(inc_log),
          float(ass_log),
          c_id,
          c_label,
          s,
          b,
          c,
          alloc_str,
          now_str,
      ),
  )
  conn.commit()
  conn.close()

  # 2. Ghi nối tiếp vào file CSV trên máy tính
  new_row = pd.DataFrame([{
      "Customer_ID": cust_id,
      "Age": age,
      "Income": income,
      "Total_Assets": assets,
      "Risk_score": risk,
      "Horizon": horizon,
      "Income_log": inc_log,
      "Assets_log": ass_log,
      "Cluster_ID": c_id,
      "Cluster_Label": c_label,
      "Pct_Stocks": s,
      "Pct_Bonds": b,
      "Pct_Cash": c,
      "Asset_Allocation": alloc_str,
      "Last_Updated": now_str,
  }])
  new_row.to_csv(
      "du_lieu_dashboard_ban_dau.csv",
      mode="a",
      header=False,
      index=False,
      encoding="utf-8-sig",
      sep=";",
      decimal=",",
  )
    # Tạo múi giờ Việt Nam (UTC+7)
  vn_tz = timezone(timedelta(hours=7))
  now_vn = datetime.now(vn_tz)
  thoi_gian = now_vn.strftime("%d/%m %H:%M")
  thoi_gian_sap_xep = now_vn.strftime("%Y-%m-%d %H:%M:%S")

  payload = [{
      "Customer_ID": f"{cust_id}",
      "Age": age,
      "Income": round(income, 2),
      "Total_Assets": round(assets, 2),
      "Risk_score": round(risk, 2),
      "Cluster_Label": c_label,
      "Pct_Stocks": s,
      "Pct_Bonds": b,
      "Pct_Cash": c,
      "Asset_Allocation": alloc_str,
      "Thoi_Gian_Nhap": thoi_gian_sap_xep,
    }]
  res = requests.post(PUSH_URL, json=payload)
  st.success(f"**Kết quả phân nhóm:** {c_label} | **Lộ trình:** {alloc_str}")
  m1, m2, m3 = st.columns(3)
  m1.metric(" Cổ phiếu", f"{s}%")
  m2.metric(" Trái phiếu", f"{b}%")
  m3.metric(" Tiền gửi", f"{c}%")

  if res.status_code == 200:
    st.info(
        f" Đã gộp khách hàng **{cust_id}** vào Dashboard Power BI thành công!"
    )
  else:
    st.error(f" Lỗi đẩy API Power BI ({res.status_code}): {res.text}")


# streamlit run nhap_du_lieu.py