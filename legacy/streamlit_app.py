
import streamlit as st
import ollama
import joblib
from db import add_user, verify_user



# Load fallback model once
model = joblib.load("C:/Users/DELL/Downloads/chatbot_response_model.pkl")



# Initialize session state variables
if 'conversation_history' not in st.session_state:
    st.session_state['conversation_history'] = []

if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False

if 'username' not in st.session_state:
    st.session_state['username'] = ""

if 'page' not in st.session_state:
    st.session_state['page'] = "login"


#Chatbot Functions


def generate_response(user_input):
    st.session_state['conversation_history'].append({"role": "user", "content": user_input})
    try:
        response = ollama.chat(model="mistral", messages=st.session_state['conversation_history'])
        ai_response = response['message']['content']
        st.session_state['conversation_history'].append({"role": "assistant", "content": ai_response})
        return ai_response
    except Exception as e:
        print(f"Ollama failed: {e}")
        predicted_response = model.predict([user_input])[0]
        st.session_state['conversation_history'].append({"role": "assistant", "content": predicted_response})
        return predicted_response



def generate_affirmation():
    prompt = "Provide a positive affirmation to encourage someone who is feeling stressed or overwhelmed"
    try:
        response = ollama.chat(model="mistral", messages=[{"role": "user", "content": prompt}])
        return response['message']['content']
    except:
        return "You are doing better than you think. Keep going."



def generate_meditation_guide():
    prompt = "Provide a 5-minute guided meditation script to help someone relax and reduce stress."
    try:
        response = ollama.chat(model="mistral", messages=[{"role": "user", "content": prompt}])
        return response['message']['content']
    except:
        return "Close your eyes and take a deep breath. Inhale... Exhale... Focus only on your breathing..."



#Auth Functions

def login():
    st.title("Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        if verify_user(username, password):
            st.success("Logged in successfully!")
            st.session_state['logged_in'] = True
            st.session_state['username'] = username
            st.session_state['conversation_history'] = []
        else:
            st.error("Incorrect username or password")


def register():
    st.title("Register")
    username = st.text_input("Choose a username", key="reg_user")
    password = st.text_input("Choose a password", type="password", key="reg_pass")
    password_confirm = st.text_input("Confirm password", type="password", key="reg_pass_confirm")
    if st.button("Register"):
        if password != password_confirm:
            st.error("Passwords do not match!")
        elif add_user(username, password):
            st.success("User registered successfully! Please log in.")
            st.session_state['page'] = "login"
        else:
            st.error("Username already taken or registration failed.")


#Chatbot UI


def chatbot_app():
    st.title("Mental Health Support Agent")

    for msg in st.session_state['conversation_history']:
        role = "You" if msg['role'] == "user" else "AI"
        st.markdown(f"**{role}:** {msg['content']}")

    user_message = st.text_input("How can I help you today?", key="chat_input")

    if user_message:
        with st.spinner("Thinking..."):
            ai_response = generate_response(user_message)
            st.markdown(f"**AI:** {ai_response}")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Give me a positive Affirmation"):
            affirmation = generate_affirmation()
            st.markdown(f"**Affirmation:** {affirmation}")
    with col2:
        if st.button("Give me a guided meditation"):
            meditation = generate_meditation_guide()
            st.markdown(f"**Guided Meditation:** {meditation}")

    if st.button("Logout"):
        st.session_state['logged_in'] = False
        st.session_state['username'] = ""
        st.session_state['conversation_history'] = []
        st.session_state['page'] = "login"



#Main App


def main():
    if st.session_state['logged_in']:
        chatbot_app()
    else:
        menu = st.sidebar.selectbox("Menu", ["Login", "Register"])
        st.session_state['page'] = menu.lower()
        if st.session_state['page'] == "login":
            login()
        elif st.session_state['page'] == "register":
            register()


if __name__ == "__main__":
    main()
