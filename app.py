import fitz
import streamlit as st

st.set_page_config(page_title="PDF 填價錢測試")
st.title("PDF 金額框測試版")
st.write("如果見到呢行字，代表 App 已經正常啟動！")

uploaded = st.file_uploader("上傳 PDF", type=["pdf"])
if uploaded:
    doc = fitz.open(stream=uploaded.read(), filetype="pdf")
    st.success(f"成功讀取 PDF，共 {len(doc)} 頁。")
    doc.close()
