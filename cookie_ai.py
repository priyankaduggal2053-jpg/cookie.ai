import os, re, json, time, uuid, subprocess, tempfile, streamlit as st, streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Cookie", page_icon="https://githubusercontent.com", layout="wide")
MEMORY_FILE = "cookie_memory.json"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                for k, v in (("threads", {}), ("sites", []), ("videos", [])): d.setdefault(k, v)
                return d
        except Exception: pass
    return {"threads": {}, "sites": [], "videos": []}

def save_memory(mem):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f: json.dump(mem, f, ensure_ascii=False, indent=2)

def record_site_reel(html_code, out_path):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "Playwright not installed. Add playwright to requirements.txt!"
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_code); html_path = tf.name
    vid_dir = tempfile.mkdtemp()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": 430, "height": 932}, record_video_dir=vid_dir, record_video_size={"width": 720, "height": 1560})
            page = ctx.new_page()
            page.goto(f"file://{html_path}", wait_until="networkidle", timeout=20000)
            page.wait_for_timeout(1200)
            total_h = page.evaluate("document.body.scrollHeight")
            for y in range(0, min(total_h, 4500), 180):
                page.evaluate(f"window.scrollTo({{top: {y}, behavior: 'smooth'}})")
                page.wait_for_timeout(200)
            page.wait_for_timeout(600)
            page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
            page.wait_for_timeout(800)
            vid_file = page.video.path(); ctx.close(); browser.close()
        if os.path.exists(vid_file):
            try: subprocess.run(["ffmpeg", "-y", "-i", vid_file, "-c:v", "libx264", "-pix_fmt", "yuv420p", out_path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception: os.replace(vid_file, out_path)
            return True, out_path
        return False, "Video file was not created."
    except Exception as e:
        return False, f"Recorder note: {e}"
    finally:
        if os.path.exists(html_path): os.remove(html_path)

if "memory" not in st.session_state: st.session_state.memory = load_memory()
if "active_thread" not in st.session_state or st.session_state.active_thread not in st.session_state.memory["threads"]:
    if st.session_state.memory["threads"]: st.session_state.active_thread = list(st.session_state.memory["threads"].keys())[-1]
    else:
        tid = str(uuid.uuid4())[:8]
        st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
        st.session_state.active_thread = tid
if "active_site_idx" not in st.session_state:
    st.session_state.active_site_idx = len(st.session_state.memory["sites"]) - 1 if st.session_state.memory["sites"] else 0

HERO = '<div class="hero-card"><svg class="cookie-mascot" width="74" height="74" viewBox="0 0 140 140"><path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/><path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/><path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/><circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/><circle class="cookie-eye" cx="57" cy="66" r="4.5" fill="#000"/><circle class="cookie-eye" cx="83" cy="66" r="4.5" fill="#000"/><ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/><path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg><div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I\'m Cookie! 🍪☁️✨</div><div style="font-size:0.95rem;color:#000;font-weight:700;">Your warm cloud best friend, personal tutor, web publisher & video creator</div></div></div>'
st.markdown(HERO, unsafe_allow_html=True)
nav = st.radio("Workspace", ["💗 1. Chat & Study Tutor", "☕ 2. Websites & AI Assistants", "🩶 3. Video Maker"], horizontal=True, label_visibility="collapsed")

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your API key...")
    model_choice = st.selectbox("Speed Model", ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview"), index=0)
    st.markdown("### ⏱️ Focus Study Timer")
    tm = st.selectbox("Session Length", (25, 45, 60, 10), format_func=lambda m: f"{m} min {'Break ☕' if m==10 else 'Focus 📚'}")
    components.html(f'<div style="background:rgba(255,255,255,0.92);border:2px solid #9333ea;border-radius:20px;padding:10px;text-align:center;"><div id="td" style="font-size:1.7rem;font-weight:900;color:#000;">{tm:02d}:00</div><div style="display:flex;gap:6px;justify-content:center;margin-top:6px;"><button onclick="sT()" style="background:#ec4899;color:#000;border:none;border-radius:99px;padding:5px 12px;font-weight:800;cursor:pointer;">▶ Start</button><button onclick="pT()" style="background:#e9d5ff;color:#000;border:1px solid #9333ea;border-radius:99px;padding:5px 10px;font-weight:800;cursor:pointer;">⏸</button><button onclick="rT()" style="background:#fff;color:#000;border:1px solid #9333ea;border-radius:99px;padding:5px 10px;font-weight:800;cursor:pointer;">↺</button></div></div><script>let t={tm}*60,l=t,iv=null;function u(){{document.getElementById("td").innerText=String(Math.floor(l/60)).padStart(2,"0")+":"+String(l%60).padStart(2,"0");}}function sT(){{if(iv)return;iv=setInterval(()=>{{if(l>0){{l--;u();}}else{{clearInterval(iv);iv=null;document.getElementById("td").innerText="🎉 Done!";}}}},1000);}}function pT(){{clearInterval(iv);iv=null;}}function rT(){{pT();l=t;u();}}</script>', height=96)
    if "1." in nav:
        st.markdown("### 💬 Study & Chat History")
        if st.button("➕ New Chat", type="primary", use_container_width=True):
            tid = str(uuid.uuid4())[:8]
            st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
            st.session_state.active_thread = tid; save_memory(st.session_state.memory); st.rerun()
        for tid, tdata in reversed(list(st.session_state.memory["threads"].items())):
            if st.button(f"{'💖 ' if tid == st.session_state.active_thread else '💭 '}{tdata.get('title', 'Chat')}", key=f"th_{tid}", use_container_width=True):
                st.session_state.active_thread = tid; st.rerun()
    elif "2." in nav:
        st.markdown("### 🌐 Created Websites")
        for idx in range(len(st.session_state.memory["sites"]) - 1, -1, -1):
            s = st.session_state.memory["sites"][idx]
            if st.button(f"{'☕ ' if idx == st.session_state.active_site_idx else '📄 '}{s['brand']} ({s['city']})", key=f"site_{idx}", use_container_width=True):
                st.session_state.active_site_idx = idx; st.rerun()
    else:
        st.markdown("### 🎬 Created Videos")
        for v in reversed(st.session_state.memory["videos"]): st.caption(f"🎞️ {v['prompt'][:32]}...")
    accent = st.color_picker("Custom Accent Glow", "#ec4899")
    low_data = st.toggle("📶 Low-Data Mode", value=False)
    if st.button("🧹 Clear Current Tab History", use_container_width=True):
        if "1." in nav: st.session_state.memory["threads"][st.session_state.active_thread]["messages"] = []
        elif "2." in nav: st.session_state.memory["sites"] = []; st.session_state.active_site_idx = 0
        else: st.session_state.memory["videos"] = []
        save_memory(st.session_state.memory); st.rerun()

tab_color = {"💗 1. Chat & Study Tutor": "#f8d7f0", "☕ 2. Websites & AI Assistants": "#e6d5c3", "🩶 3. Video Maker": "#d1d5db"}[nav]
prev_color = st.session_state.get("prev_color", tab_color); st.session_state["prev_color"] = tab_color
fade_id = st.session_state.get("fade_id", 0) + 1; st.session_state["fade_id"] = fade_id
CLOUDS = "radial-gradient(circle at 12% 18%,rgba(255,255,255,0.92) 0 42px,transparent 44px),radial-gradient(circle at 16% 15%,rgba(255,255,255,0.92) 0 54px,transparent 56px),radial-gradient(circle at 21% 18%,rgba(255,255,255,0.92) 0 40px,transparent 42px),radial-gradient(circle at 72% 28%,rgba(255,255,255,0.88) 0 38px,transparent 40px),radial-gradient(circle at 76% 25%,rgba(255,255,255,0.88) 0 50px,transparent 52px),radial-gradient(circle at 81% 28%,rgba(255,255,255,0.88) 0 36px,transparent 38px),radial-gradient(circle at 38% 76%,rgba(255,255,255,0.88) 0 44px,transparent 46px),radial-gradient(circle at 43% 73%,rgba(255,255,255,0.88) 0 56px,transparent 58px),radial-gradient(circle at 48% 76%,rgba(255,255,255,0.88) 0 40px,transparent 42px)"
anim = "none" if low_data else "cloudMove 18s ease-in-out infinite alternate"


