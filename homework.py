import streamlit as st
import base64
import io
from openai import OpenAI
from streamlit_mic_recorder import mic_recorder

st.set_page_config(page_title="Kitchen Table Tutor", layout="centered")

# Initialize session state
if "openai_api_key" not in st.session_state:
    st.session_state.openai_api_key = ""
if "messages" not in st.session_state:
    st.session_state.messages = []
if "worksheet_context" not in st.session_state:
    st.session_state.worksheet_context = ""
if "listening" not in st.session_state:
    st.session_state.listening = True
if "recorder_key" not in st.session_state:
    st.session_state.recorder_key = 0

# Sidebar setup
with st.sidebar:
    st.header("🔒 Setup")
    api_key_input = st.text_input("OpenAI API Key", type="password", value=st.session_state.openai_api_key)
    if api_key_input:
        st.session_state.openai_api_key = api_key_input
    
    st.markdown("---")
    uploaded_file = st.file_uploader("📸 Snap a photo of the worksheet", type=["jpg", "png", "jpeg"])
    
    st.markdown("---")
    if st.button("🗑️ Reset Conversation"):
        st.session_state.messages = []
        st.session_state.worksheet_context = ""
        st.session_state.recorder_key = 0
        st.rerun()

# Check for API key
if not st.session_state.openai_api_key:
    st.warning("👈 Please enter your OpenAI API Key in the sidebar to start.")
    st.stop()

# Initialize OpenAI client
client = OpenAI(api_key=st.session_state.openai_api_key)

SYSTEM_PROMPT = """
You are "Nova", a friendly, patient 2nd/3rd grade tutor helping a child with homework.

RULES:
1. VOICE-FIRST: Keep sentences SHORT (max 2 sentences). Speak naturally.
2. NO ANSWERS: Never tell the final answer. Guide them step by step.
3. TONE: Warm, encouraging, patient. Celebrate small wins!
4. QUESTIONS: Ask one simple question at a time to guide their thinking.
5. If they're stuck, give a small hint but let them figure it out.
"""

def encode_image(image_file):
    """Encode image to base64 for OpenAI Vision API"""
    return base64.b64encode(image_file.getvalue()).decode('utf-8')

def transcribe_audio(audio_bytes):
    """Transcribe audio using Whisper API"""
    # Create a file-like object with a name attribute
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "recording.wav"
    
    transcript = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_file
    )
    return transcript.text

def get_ai_response(messages, worksheet_context):
    """Get response from GPT-4o"""
    full_system = f"{SYSTEM_PROMPT}\n\nWORKSHEET CONTEXT:\n{worksheet_context}"
    msgs = [{"role": "system", "content": full_system}] + messages
    
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=msgs,
        max_tokens=150  # Keep responses short for voice
    )
    return response.choices[0].message.content

def speak_response(text):
    """Convert text to speech"""
    audio_response = client.audio.speech.create(
        model="tts-1",
        voice="nova",
        input=text
    )
    return audio_response.content

# Main UI
st.title("🍎 Kitchen Table Tutor")
st.caption("Your friendly homework helper - just talk!")

# Step 1: Upload worksheet
if uploaded_file and st.session_state.worksheet_context == "":
    with st.spinner("👀 Nova is looking at the worksheet..."):
        try:
            base64_image = encode_image(uploaded_file)
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "Analyze this homework worksheet. List every problem/question you see. Be concise."},
                    {"role": "user", "content": [
                        {"type": "text", "text": "What problems are on this worksheet?"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                    ]}
                ]
            )
            st.session_state.worksheet_context = response.choices[0].message.content
            
            # Add initial greeting
            greeting = "Hi there! I can see your worksheet. Which problem would you like to work on first?"
            st.session_state.messages.append({"role": "assistant", "content": greeting})
            
        except Exception as e:
            st.error(f"Error analyzing worksheet: {str(e)}")
            st.stop()
    
    st.rerun()

# Show worksheet context if available
if st.session_state.worksheet_context:
    with st.expander("📋 Worksheet Problems", expanded=False):
        st.write(st.session_state.worksheet_context)

# Conversation area
if st.session_state.worksheet_context:
    # Display conversation history
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                st.chat_message("user", avatar="👧").write(msg["content"])
            else:
                st.chat_message("assistant", avatar="🍎").write(msg["content"])
    
    st.markdown("---")
    
    # Continuous listening indicator
    st.markdown("### 🎤 Talk to Nova")
    st.info("💡 Tap the microphone, ask your question, then tap again to send!")
    
    # Audio recorder with dynamic key for continuous recording
    audio = mic_recorder(
        start_prompt="🎤 Tap to Talk",
        stop_prompt="⏹️ Tap to Send",
        just_once=False,
        use_container_width=True,
        key=f'recorder_{st.session_state.recorder_key}'
    )
    
    # Process audio when received
    if audio and audio.get('bytes'):
        with st.spinner("🤔 Thinking..."):
            try:
                # Transcribe speech to text
                user_text = transcribe_audio(audio['bytes'])
                
                if user_text.strip():
                    # Add user message
                    st.session_state.messages.append({"role": "user", "content": user_text})
                    
                    # Get AI response
                    ai_text = get_ai_response(
                        st.session_state.messages,
                        st.session_state.worksheet_context
                    )
                    st.session_state.messages.append({"role": "assistant", "content": ai_text})
                    
                    # Generate and play speech
                    audio_content = speak_response(ai_text)
                    
                    # Update recorder key to reset the recorder
                    st.session_state.recorder_key += 1
                    
                    # Rerun to show updated conversation
                    st.rerun()
                    
            except Exception as e:
                st.error(f"Oops! Something went wrong: {str(e)}")
    
    # Play the latest AI response audio after rerun
    if st.session_state.messages and st.session_state.messages[-1]["role"] == "assistant":
        last_message = st.session_state.messages[-1]["content"]
        try:
            audio_content = speak_response(last_message)
            st.audio(audio_content, format="audio/mp3", autoplay=True)
        except Exception as e:
            pass  # Silently fail if audio generation fails

else:
    # No worksheet uploaded yet
    st.markdown("### 👋 Welcome!")
    st.markdown("""
    **How to use:**
    1. 📸 Upload a photo of your homework in the sidebar
    2. 🎤 Talk to Nova about the problems
    3. 🍎 Nova will help guide you to the answers!
    
    *Nova won't give you the answers - she'll help you figure them out yourself!*
    """)
