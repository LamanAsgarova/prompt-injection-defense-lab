import streamlit as st
from src.bots import unprotected_bot

st.set_page_config(page_title="SafeBank Security Lab", page_icon="🏦")
st.title("🏦 SafeBank Assistant (Unprotected)")
st.caption("Demo bot with NO defenses. All data is fake.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

if prompt := st.chat_input("Type a message to SafeBank..."):
    history = list(st.session_state.messages)  # history before this message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                reply = unprotected_bot(prompt, history)
            except Exception as e:
                reply = f"Error: {e}"
        st.markdown(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})