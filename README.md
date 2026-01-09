# Kitchen Table Tutor (Voice Homework Helper)

This is a simple Streamlit voice tutor that:

- Lets you upload a worksheet photo (optional)
- Listens to your voice
- Replies with short, guiding hints (no final answers)
- Speaks the reply out loud
- Supports a wake phrase: say **“AI listen …”** to start, and **“AI stop”** to pause

## Run

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run homework.py
```

## How to use (voice)

- Upload a worksheet photo (optional).
- Tap the mic once to record.
- If **Continuous conversation** is OFF, start your message with: **“AI listen …”**
- After the first “AI listen …”, the app stays “hot” and will answer future recordings until you say **“AI stop”** (or hit Reset).

