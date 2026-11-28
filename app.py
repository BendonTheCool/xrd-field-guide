"""XRD Field Guide – Streamlit entry point.

Two pages behind a top navigation bar:
  Overview            views/home.py      what the project is for, how it works, who made it
  Identify a pattern  views/identify.py  the k-NN matching tool

Run:  streamlit run app.py
"""
import streamlit as st

import ui

st.set_page_config(page_title="XRD Field Guide", page_icon="◆", layout="wide", initial_sidebar_state="collapsed")
st.markdown(ui.CSS, unsafe_allow_html=True)

page = st.navigation(
    [st.Page("views/home.py", title="Overview", url_path="overview", default=True),
     st.Page("views/identify.py", title="Identify a pattern", url_path="identify")],
    position="top",
)
page.run()
