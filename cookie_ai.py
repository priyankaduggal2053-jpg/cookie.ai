import os, re, json, time, uuid, subprocess, streamlit as st, streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Cookie", page_icon="https://githubusercontent.com", layout="wide")

MEMORY_FILE = "cookie_memory.json"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("threads", {})
                data.setdefault("sites", [])
                data.setdefault("videos", [])
                if "chat" in data and data["chat"] and not data["threads"]:
                    tid = str(uuid.uuid4())[:8]
                    first_msg = data["chat"][0]["content"] if isinstance(data["chat"], list) else "Saved Chat"
                    data["threads"][tid] = {"title": first_msg[:28], "messages": data["chat"]}
                return data
        except Exception:
            pass
    return {"threads": {}, "sites": [], "videos": []}

def save_memory(mem):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)

if "memory" not in st.session_state:
    st.session_state.memory = load_memory()
if "active_thread" not in st.session_state or st.session_state.active_thread not in st.session_state.memory["threads"]:
    if st.session_state.memory["threads"]:
        st.session_state.active_thread = list(st.session_state.memory["threads"].keys())[-1]
    else:
        tid = str(uuid.uuid4())[:8]
        st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
        st.session_state.active_thread = tid

HERO_HTML = """<div class="hero-card"><svg class="cookie-mascot" width="76" height="76" viewBox="0 0 140 140">
<path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/>
<path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/>
<path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
<circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/>
<circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/>
<circle class="cookie-eye" cx="57" cy="66" r="4.5" fill="#000"/><circle class="cookie-eye" cx="83" cy="66" r="4.5" fill="#000"/>
<ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/>
<path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg>
<div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I'm Cookie! 🍪☁️✨</div>
<div style="font-size:0.95rem;color:#000;font-weight:700;">Your warm cloud best friend, personal tutor, web publisher & video creator</div></div></div>"""

st.markdown(HERO_HTML, unsafe_allow_html=True)
nav = st.radio("Workspace", ["💗 1. Chat & Study Tutor", "☕ 2. Websites & AI Assistants", "🩶 3. Video Maker"], horizontal=True, label_visibility="collapsed")

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your API key...")
    model_choice = st.selectbox("Speed Model", ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview"), index=0)

    st.markdown("---")
    st.markdown("### ⏱️ Focus Study Timer")
    timer_mins = st.selectbox("Session Length", (25, 45, 60, 10), format_func=lambda m: f"{m} min {'Break ☕' if m==10 else 'Focus 📚'}")
    components.html(f"""
    <div style="background:rgba(255,255,255,0.92);border:2px solid #9333ea;border-radius:20px;padding:10px;text-align:center;font-family:'Arial Rounded MT Bold',sans-serif;">
      <div id="tdisp" style="font-size:1.7rem;font-weight:900;color:#000;letter-spacing:1px;">{timer_mins:02d}:00</div>
      <div style="display:flex;gap:6px;justify-content:center;margin-top:6px;">
        <button onclick="startT()" style="background:#ec4899;color:#000;border:none;border-radius:99px;padding:5px 12px;font-weight:800;cursor:pointer;">▶ Start</button>
        <button onclick="pauseT()" style="background:#e9d5ff;color:#000;border:1px solid #9333ea;border-radius:99px;padding:5px 10px;font-weight:800;cursor:pointer;">⏸</button>
        <button onclick="resetT()" style="background:#fff;color:#000;border:1px solid #9333ea;border-radius:99px;padding:5px 10px;font-weight:800;cursor:pointer;">↺</button>
      </div>
    </div>
    <script>
      let total={timer_mins}*60, left=total, iv=null;
      function upd(){{let m=String(Math.floor(left/60)).padStart(2,'0'),s=String(left%60).padStart(2,'0');document.getElementById('tdisp').innerText=m+':'+s;}}
      function startT(){{if(iv)return;iv=setInterval(()=>{{if(left>0){{left--;upd();}}else{{clearInterval(iv);iv=null;document.getElementById('tdisp').innerText='🎉 Done!';}}}},1000);}}
      function pauseT(){{clearInterval(iv);iv=null;}}
      function resetT(){{pauseT();left=total;upd();}}
    </script>
    """, height=96)

    st.markdown("---")
    st.markdown("### 💬 Chat History")
    if st.button("➕ New Chat", type="primary", use_container_width=True):
        tid = str(uuid.uuid4())[:8]
        st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
        st.session_state.active_thread = tid
        save_memory(st.session_state.memory)
        st.rerun()

    for tid, tdata in reversed(list(st.session_state.memory["threads"].items())):
        is_curr = (tid == st.session_state.active_thread)
        label = f"{'💖 ' if is_curr else '💭 '}{tdata.get('title', 'Chat')}"
        if st.button(label, key=f"th_{tid}", use_container_width=True):
            st.session_state.active_thread = tid
            st.rerun()

    st.markdown("---")
    accent = st.color_picker("Custom Accent Glow", "#ec4899")
    low_data = st.toggle("📶 Low-Data Mode", value=False)
    if st.button("🧹 Clear Current Tab History", use_container_width=True):
        if "1." in nav:
            st.session_state.memory["threads"][st.session_state.active_thread]["messages"] = []
        elif "2." in nav:
            st.session_state.memory["sites"] = []
        else:
            st.session_state.memory["videos"] = []
        save_memory(st.session_state.memory)
        st.rerun()

tab_color = {
    "💗 1. Chat & Study Tutor": "#f8d7f0",
    "☕ 2. Websites & AI Assistants": "#e6d5c3",
    "🩶 3. Video Maker": "#d1d5db"
}[nav]
prev_color = st.session_state.get("prev_color", tab_color)
st.session_state["prev_color"] = tab_color
fade_id = st.session_state.get("fade_id", 0) + 1
st.session_state["fade_id"] = fade_id

CLOUD_PATTERN = """
radial-gradient(circle at 12% 18%, rgba(255,255,255,0.92) 0 42px, transparent 44px),
radial-gradient(circle at 16% 15%, rgba(255,255,255,0.92) 0 54px, transparent 56px),
radial-gradient(circle at 21% 18%, rgba(255,255,255,0.92) 0 40px, transparent 42px),
radial-gradient(circle at 72% 28%, rgba(255,255,255,0.88) 0 38px, transparent 40px),
radial-gradient(circle at 76% 25%, rgba(255,255,255,0.88) 0 50px, transparent 52px),
radial-gradient(circle at 81% 28%, rgba(255,255,255,0.88) 0 36px, transparent 38px),
radial-gradient(circle at 38% 76%, rgba(255,255,255,0.88) 0 44px, transparent 46px),
radial-gradient(circle at 43% 73%, rgba(255,255,255,0.88) 0 56px, transparent 58px),
radial-gradient(circle at 48% 76%, rgba(255,255,255,0.88) 0 40px, transparent 42px),
radial-gradient(circle at 28% 22%, rgba(255,255,255,0.98) 0 3px, transparent 4px),
radial-gradient(circle at 64% 16%, rgba(255,255,255,0.98) 0 3.5px, transparent 4.5px),
radial-gradient(circle at 85% 65%, rgba(255,255,255,0.98) 0 3px, transparent 4px)
"""

anim_css = "none" if low_data else "cloudMove 18s ease-in-out infinite alternate"

CSS_BLOCK = f"""<style>
html, body, [class*="css"], .stApp, p, label, span, h1, h2, h3, div, input, textarea, button {{ font-family: 'Arial Rounded MT Bold', 'Comic Sans MS', 'Segoe UI', sans-serif !important; font-weight: 800 !important; }}
span[data-testid="stIconMaterial"] {{ font-family: 'Material Symbols Rounded' !important; font-weight: 400 !important; }}
@keyframes bubblePop {{ 0% {{ opacity: 0; transform: scale(0.86) translateY(18px); border-radius: 50%; }} 65% {{ opacity: 1; transform: scale(1.015) translateY(-3px); border-radius: 28px; }} 100% {{ opacity: 1; transform: scale(1) translateY(0px); }} }}
@keyframes ringBurst {{ 0% {{ box-shadow: 0 0 0 0px rgba(244, 114, 182, 0.75); }} 100% {{ box-shadow: 0 0 0 28px rgba(244, 114, 182, 0); }} }}
@keyframes cloudMove {{0%{{background-position:0px 0px,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0}}100%{{background-position:120px 30px,120px 30px,120px 30px,-100px 20px,-100px 20px,-100px 20px,90px -25px,90px -25px,90px -25px,15px -15px,-15px 15px,10px -10px}}}}
@keyframes bob {{0%,100%{{transform:translateY(0) rotate(0deg)}}50%{{transform:translateY(-5px) rotate(2deg)}}}}
@keyframes blink {{0%,92%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(0.1)}}}}
@keyframes heroGlow {{0%,100%{{box-shadow:0 6px 20px rgba(236,72,153,0.18)}}50%{{box-shadow:0 10px 28px rgba(192,132,252,0.38)}}}}
@keyframes colorFade_{fade_id} {{ 0% {{ background-color: {prev_color}; }} 100% {{ background-color: {tab_color}; }} }}
.block-container{{max-width:96%!important;padding:1rem 2rem 4rem 2rem!important;}}
header[data-testid="stHeader"]{{background:transparent!important;}}
[data-testid="stAppViewContainer"]{{
    background-color:{tab_color}!important;
    background-image:{CLOUD_PATTERN}!important;
