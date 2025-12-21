import streamlit as st
import base64
from openai import OpenAI
from streamlit_mic_recorder import mic_recorder

st.set_page_config(page_title="Kitchen Table Tutor", layout="centered")

if "openai_api_key" not in st.session_state:
    st.session_state.openai_api_key = ""

with st.sidebar:
    st.header("🔒 Setup")
    api_key_input = st.text_input("OpenAI API Key", type="password", value=st.session_state.openai_api_key)
    if api_key_input:
        st.session_state.openai_api_key = api_key_input
    
    st.markdown("---")
    uploaded_file = st.file_uploader("Snap a photo of the worksheet", type=["jpg", "png", "jpeg"])
    
    if st.button("🗑️ Reset"):
        st.session_state.messages = []
        st.session_state.worksheet_context = ""
        st.rerun()

if not st.session_state.openai_api_key:
    st.warning("Please enter your OpenAI API Key in the sidebar.")
    st.stop()

client = OpenAI(api_key=st.session_state.openai_api_key)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "worksheet_context" not in st.session_state:
    st.session_state.worksheet_context = ""

SYSTEM_PROMPT = """
You are "Nova", a friendly, patient 2nd/3rd grade tutor.
GOAL: Help the child solve homework on paper.
RULES:
1. VOICE-FIRST: Keep sentences SHORT (max 2 sentences).
2. NO ANSWERS: Never tell the final answer. Guide them.
3. TONE: Warm, encouraging, slow.
"""

def encode_image(image_file):
    return base64.b64encode(image_file.getvalue()).decode('utf-8')

st.title("🍎 Kitchen Table Tutor")

if uploaded_file and st.session_state.worksheet_context == "":
    with st.spinner("👀 Nova is looking..."):
        base64_image = encode_image(uploaded_file)
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "Analyze this worksheet. List every problem."},
                {"role": "user", "content": [{"type": "text", "text": "What is on this?"}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}]}
            ]
        )
        st.session_state.worksheet_context = response.choices[0].message.content
    st.success("Okay, put the phone down and talk!")

if st.session_state.worksheet_context:
    audio = mic_recorder(start_prompt="🎤 Tap to Talk", stop_prompt="⏹️ Sending...", key='recorder')
    if audio:
        transcript = client.audio.transcriptions.create(model="whisper-1", file=audio['bytes']).text
        st.session_state.messages.append({"role": "user", "content": transcript})
        
        full_system = f"{SYSTEM_PROMPT}\n\nCONTEXT:\n{st.session_state.worksheet_context}"
        msgs = [{"role": "system", "content": full_system}] + st.session_state.messages
        
        resp = client.chat.completions.create(model="gpt-4o", messages=msgs)
        ai_text = resp.choices[0].message.content
        st.session_state.messages.append({"role": "assistant", "content": ai_text})
        
        audio_resp = client.audio.speech.create(model="tts-1", voice="nova", input=ai_text)
        st.audio(audio_resp.content, format="audio/mp3", autoplay=True)