import streamlit as st
import base64
import io
import re
from openai import OpenAI
from streamlit_mic_recorder import mic_recorder

st.set_page_config(page_title="Kitchen Table Tutor", layout="centered")

if "openai_api_key" not in st.session_state:
    st.session_state.openai_api_key = ""
if "messages" not in st.session_state:
    st.session_state.messages = []
if "worksheet_context" not in st.session_state:
    st.session_state.worksheet_context = ""
if "listening_mode" not in st.session_state:
    # When False, user must say wake phrase "AI listen" to trigger a response.
    # When True, respond to every recording (continuous conversation).
    st.session_state.listening_mode = False

WAKE_PHRASE = "ai listen"
SLEEP_PHRASE = "ai stop"

with st.sidebar:
    st.header("🔒 Setup")
    api_key_input = st.text_input("OpenAI API Key", type="password", value=st.session_state.openai_api_key)
    if api_key_input:
        st.session_state.openai_api_key = api_key_input
    
    st.markdown("---")
    st.session_state.listening_mode = st.toggle(
        "Continuous conversation (no wake phrase)",
        value=st.session_state.listening_mode,
        help="If off, say “AI listen …” to trigger a reply. Say “AI stop” to pause.",
    )
    uploaded_file = st.file_uploader("Snap a photo of the worksheet", type=["jpg", "png", "jpeg"])
    
    if st.button("🗑️ Reset"):
        st.session_state.messages = []
        st.session_state.worksheet_context = ""
        st.session_state.listening_mode = False
        st.rerun()

if not st.session_state.openai_api_key:
    st.warning("Please enter your OpenAI API Key in the sidebar.")
    st.stop()

client = OpenAI(api_key=st.session_state.openai_api_key)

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

def _normalize_text(text: str) -> str:
    # Lowercase and collapse whitespace; keep letters/numbers/spaces only.
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()

def _audio_bytes_to_file(audio: dict) -> io.BytesIO:
    """
    Convert streamlit-mic-recorder output into a file-like object
    acceptable by OpenAI transcription APIs.
    """
    fmt = (audio.get("format") or "wav").lower()
    # Prefer wav from mic_recorder, but keep extension aligned anyway.
    ext = "wav" if fmt in {"wav", "wave"} else fmt
    buf = io.BytesIO(audio["bytes"])
    # OpenAI's SDK uses the filename extension to infer content type.
    buf.name = f"speech.{ext}"
    buf.seek(0)
    return buf

def transcribe_audio(audio: dict) -> str:
    audio_file = _audio_bytes_to_file(audio)
    # whisper-1 is supported broadly; keep it to avoid surprises.
    return client.audio.transcriptions.create(model="whisper-1", file=audio_file).text

st.title("🍎 Kitchen Table Tutor")

if uploaded_file and st.session_state.worksheet_context == "":
    with st.spinner("👀 Nova is looking..."):
        base64_image = encode_image(uploaded_file)
        mime = uploaded_file.type or "image/jpeg"
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "Analyze this worksheet. List every problem."},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "What is on this? List every problem you see."},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64_image}"}},
                    ],
                },
            ]
        )
        st.session_state.worksheet_context = response.choices[0].message.content
    st.success("Okay, put the phone down and talk!")

if st.session_state.worksheet_context:
    st.caption(
        "Tip: If wake phrase mode is on, start with “AI listen …”. "
        "Say “AI stop” to pause."
    )
    # Use WAV to keep transcription reliable.
    audio = mic_recorder(
        start_prompt="🎤 Tap to Talk",
        stop_prompt="⏹️ Sending...",
        format="wav",
        key="recorder",
    )
    if audio:
        try:
            transcript = transcribe_audio(audio)
        except Exception as e:
            st.error(f"Could not transcribe audio: {e}")
            st.stop()

        normalized = _normalize_text(transcript)

        # Sleep phrase always works.
        if SLEEP_PHRASE in normalized:
            st.session_state.listening_mode = False
            st.info("Okay — I’ll wait. Say “AI listen …” when you’re ready.")
            st.stop()

        should_reply = st.session_state.listening_mode or (WAKE_PHRASE in normalized)
        if not should_reply:
            st.info("I’m listening… start with “AI listen …”.")
            st.stop()

        # If wake phrase was used, remove it from the message we send.
        user_text = transcript
        if WAKE_PHRASE in normalized and not st.session_state.listening_mode:
            # Remove the first occurrence in a forgiving way (case-insensitive).
            user_text = re.sub(r"\bai\s+listen\b[:,\-]?\s*", "", transcript, flags=re.IGNORECASE).strip()
            # After wake phrase, keep conversation “hot” until user says AI stop or resets.
            st.session_state.listening_mode = True

        if not user_text:
            st.info("Tell me what you’re working on.")
            st.stop()

        st.session_state.messages.append({"role": "user", "content": user_text})
        
        full_system = f"{SYSTEM_PROMPT}\n\nCONTEXT:\n{st.session_state.worksheet_context}"
        msgs = [{"role": "system", "content": full_system}] + st.session_state.messages
        
        try:
            resp = client.chat.completions.create(model="gpt-4o", messages=msgs)
            ai_text = resp.choices[0].message.content
        except Exception as e:
            st.error(f"Could not get an answer: {e}")
            st.stop()

        st.session_state.messages.append({"role": "assistant", "content": ai_text})
        
        try:
            audio_resp = client.audio.speech.create(model="tts-1", voice="nova", input=ai_text)
            st.audio(audio_resp.content, format="audio/mp3", autoplay=True)
        except Exception as e:
            st.warning(f"Answer ready, but TTS failed: {e}")