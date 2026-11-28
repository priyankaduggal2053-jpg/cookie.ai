import os, re, time, subprocess, streamlit as st, streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Cookie", page_icon="https://githubusercontent.com", layout="wide")

HERO_HTML = """<div class="hero-card"><svg width="74" height="74" viewBox="0 0 140 140">
<path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/>
<path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/>
<path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
<circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/>
<circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/>
<circle cx="57" cy="66" r="4.5" fill="#000"/><circle cx="83" cy="66" r="4.5" fill="#000"/>
<ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/>
<path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg>
<div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I'm Cookie! 🍪☁️✨</div>
<div style="font-size:0.95rem;color:#000;font-weight:700;">Your warm cloud best friend, personal tutor, web publisher & video creator</div></div></div>"""

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your API key...")
    model_choice = st.selectbox("Speed Model", ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview"), index=0)
    accent = st.color_picker("Custom Accent Glow", "#ec4899")
    low_data = st.toggle("📶 Low-Data Mode", value=False)
    portfolio_url = st.text_input("Portfolio URL", value="https://vercel.app")
    if st.button("🧹 Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.markdown(HERO_HTML, unsafe_allow_html=True)
nav = st.radio("Workspace", ["💗 1. Chat & Study Tutor", "☕ 2. Websites & AI Assistants", "🩶 3. Video Maker"], horizontal=True, label_visibility="collapsed")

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
radial-gradient(circle at 48% 76%, rgba(255,255,255,0.88) 0 40px, transparent 42px)
"""

st.markdown(f"""<style>
html, body, [class*="css"], .stApp, p, label, span, h1, h2, h3, div, input, textarea, button {{ font-family: 'Arial Rounded MT Bold', 'Comic Sans MS', 'Segoe UI', sans-serif !important; font-weight: 800 !important; }}
span[data-testid="stIconMaterial"] {{ font-family: 'Material Symbols Rounded' !important; font-weight: 400 !important; }}
@keyframes bubblePop {{ 0% {{ opacity: 0; transform: scale(0.86) translateY(18px); border-radius: 50%; }} 65% {{ opacity: 1; transform: scale(1.015) translateY(-3px); border-radius: 28px; }} 100% {{ opacity: 1; transform: scale(1) translateY(0px); }} }}
@keyframes ringBurst {{ 0% {{ box-shadow: 0 0 0 0px rgba(244, 114, 182, 0.75); }} 100% {{ box-shadow: 0 0 0 28px rgba(244, 114, 182, 0); }} }}
@keyframes cloudMove {{0%{{background-position:0px 0px,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0}}100%{{background-position:120px 30px,120px 30px,120px 30px,-100px 20px,-100px 20px,-100px 20px,90px -25px,90px -25px,90px -25px,0 0}}}}
@keyframes bob {{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-4px)}}}}
@keyframes colorFade_{fade_id} {{ 0% {{ background-color: {prev_color}; }} 100% {{ background-color: {tab_color}; }} }}
.block-container{{max-width:96%!important;padding:1rem 2rem 4rem 2rem!important;}}
header[data-testid="stHeader"]{{background:transparent!important;}}
[data-testid="stAppViewContainer"]{{
    background-color:{tab_color}!important;
    background-image:{CLOUD_PATTERN}!important;
    animation:colorFade_{fade_id} 0.95s ease-in-out forwards, {"none" if low_data else "cloudMove 18s ease-in-out infinite alternate"}!important;
}}
section[data-testid="stSidebar"]{{
    background-image:{CLOUD_PATTERN},linear-gradient(180deg,#e9d5ff 0%,#d8b4fe 100%)!important;
    border-right:2px solid #9333ea;
}}
.stApp, .stApp p, .stApp label, .stApp span, .stApp h1, .stApp h2, .stApp h3, .stApp div{{color:#000000!important;}}
input, textarea, div[data-baseweb="select"]>div{{background:#ffffff!important;color:#000000!important;border:1.5px solid #4b5563!important;border-radius:14px!important;}}
button{{background:#ffffff!important;color:#000000!important;border:1.5px solid #4b5563!important;border-radius:99px!important;font-weight:800!important;}}
button[kind="primary"]{{background:linear-gradient(90deg,{accent},#c084fc)!important;color:#000000!important;border:none!important;}}
.hero-card{{display:flex;align-items:center;gap:16px;background:rgba(255,255,255,0.94);padding:10px 22px;border-radius:32px;border:2px solid #f472b6;margin-bottom:12px;}}
div[role="radiogroup"]{{background:#000000!important;padding:8px 14px!important;border-radius:99px!important;justify-content:center;gap:12px;margin-bottom:16px;}}
div[role="radiogroup"] label{{background:transparent!important;padding:6px 18px!important;border-radius:99px!important;transition:all 0.35s cubic-bezier(0.34, 1.56, 0.64, 1)!important;}}
div[role="radiogroup"] label p{{color:#ffffff!important;font-weight:800!important;}}
div[role="radiogroup"] label:has(input:checked){{background:linear-gradient(90deg,{accent},#c084fc)!important;animation:ringBurst 0.55s ease-out!important;transform:scale(1.04);}}
section.main .block-container > div > div > div:nth-child(n+4){{animation:bubblePop 0.5s cubic-bezier(0.34, 1.56, 0.64, 1)!important;}}
.think{{display:inline-block;background:linear-gradient(90deg,{accent},#c084fc);color:#000000!important;font-weight:900;padding:10px 22px;border-radius:99px;animation:bob 1s infinite;}}
div[data-testid="stChatMessage"]{{background:rgba(255,255,255,0.95)!important;border-radius:22px!important;border:2px solid #f472b6!important;padding:12px 18px!important;margin:8px 0!important;}}
</style>""", unsafe_allow_html=True)

if "messages" not in st.session_state: st.session_state.messages = []

if nav == "💗 1. Chat & Study Tutor":
    mode = st.selectbox("Cookie Mode", ("Best-Friend Chat (Warm & Fun)", "Step-by-Step Teacher & Quiz Tutor", "Python & Coding Bestie"))
    chat_box = st.container()
    for m in st.session_state.messages:
        if m.get("content"):
            with chat_box.chat_message(m["role"], avatar=("🍪" if m["role"]=="assistant" else "💖")):
                st.markdown(m["content"])
    col_plus1, col_box1 = st.columns([1, 11])
    with col_plus1:
        with st.popover("📷+"):
            up1 = st.file_uploader("Add study files, photos, videos or code", type=["txt", "md", "py", "csv", "pdf", "png", "jpg", "mp4"], key="u1")
    with col_box1:
        with st.form("f1", clear_on_submit=True):
            ic1, ic2 = st.columns([5, 1])
            prompt = ic1.text_input("Chat", label_visibility="collapsed", placeholder="Message Cookie like ChatGPT...")
            sent = ic2.form_submit_button("Send 🍪", use_container_width=True)
    if sent and prompt.strip():
        if not api_key: chat_box.error("Paste your API key in the lavender sidebar first, bestie!")
        else:
            st.session_state.messages.append({"role": "user", "content": prompt.strip()})
            with chat_box.chat_message("user", avatar="💖"):
                st.markdown(prompt.strip())
            with chat_box.chat_message("assistant", avatar="🍪"):
                box = st.empty()
                box.markdown('<div class="think">☁️🍪 Cookie is thinking... ✨</div>', unsafe_allow_html=True)
                try:
                    client = genai.Client(api_key=api_key.strip())
                    contents = [f"Mode: {mode}. Reply warmly as Cookie:\n" + "\n".join([f"{x['role']}: {x['content']}" for x in st.session_state.messages[-6:]])]
                    if up1: contents.append(types.Part.from_bytes(data=up1.getvalue(), mime_type=up1.type or "text/plain"))
                    reply = ""
                    for ch in client.models.generate_content_stream(model=model_choice, contents=contents):
                        if ch.text: reply += ch.text; box.markdown(reply + " ▌")
                    box.markdown(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})
                except Exception as e: box.empty(); st.error(f"Error: {e}")

elif nav == "☕ 2. Websites & AI Assistants":
    st.subheader("☕ Mocha & Latte Studio — Websites & 24/7 AI Assistants")
    m1, m2 = st.columns(2)
    with m1:
        b_name = st.text_input("Brand Name", value="iGlow Med Spa")
        b_city = st.text_input("City", value="Beverly Hills, LA")
    with m2:
        b_theme = st.selectbox("Website Theme", ("Warm Mocha, Latte & Gold", "Lilac Pink Clouds", "Clean Medical White"))
        deploy = st.checkbox("🚀 Auto-Publish Live to Vercel", value=False)
    p_plus2, p_box2, p_btn2 = st.columns([1, 7, 2])
    with p_plus2:
        with st.popover("📷+"):
            up2 = st.file_uploader("Add logo, photos, video or brand brief", type=["png", "jpg", "pdf", "txt", "mp4"], key="u2")
    b_info = p_box2.text_input("Services & Pricing", value="Botox, Emface ($100 consult), IV Therapy, Consultations ($250 deposit)", label_visibility="collapsed")
    if p_btn2.button("Create & Publish ✨", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your API key in the sidebar first!")
        else:
            st.info("☁️🍪 Cookie is building your Latte website + 24/7 AI assistant...")
            try:
                client = genai.Client(api_key=api_key.strip())
                slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
                p = f"Create a complete single-file responsive animated HTML5+CSS+JS website for {b_name} in {b_city}. Services: {b_info}. Theme: {b_theme}. Include a working floating 24/7 AI Concierge chat widget in the bottom-right corner. Return ONLY raw HTML starting with <!DOCTYPE html>."
                html = re.sub(r"^```html\s*|\s*```$", "", client.models.generate_content(model=model_choice, contents=p).text.strip(), flags=re.MULTILINE)
                folder = os.path.join(os.getcwd(), "cookie_sites", slug)
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                    f.write(html)
                st.session_state["html"] = html
                st.session_state["slug"] = slug
                if deploy:
                    res = subprocess.run(["vercel", "--prod", "--yes"], cwd=folder, capture_output=True, text=True, shell=True)
                    urls = [l.strip() for l in res.stdout.splitlines() if l.strip().startswith("https://")]
                    if urls:
                        st.success(f"🌍 Live URL: {urls[-1]}")
            except Exception as e:
                st.error(f"Build error: {e}")
    if "html" in st.session_state:
        st.download_button("⬇️ Download index.html", data=st.session_state["html"], file_name=f"{st.session_state['slug']}.html", mime="text/html")
        if not low_data:
            components.html(st.session_state["html"], height=640, scrolling=True)

elif nav == "🩶 3. Video Maker":
    st.subheader("🩶 Cloud Grey Studio — AI Video Maker")
    v_ratio = st.selectbox("Video Aspect Ratio", ("16:9", "9:16"))
    v_plus3, v_box3, v_btn3 = st.columns([1, 7, 2])
    with v_plus3:
        with st.popover("📷+"):
            up3 = st.file_uploader("Add reference image, clip or script", type=["png", "jpg", "mp4", "txt"], key="u3")
    v_prompt = v_box3.text_input("Video Prompt", value="Warm happy pastel clouds floating at sunset with soft sparkles over a crystal lake, cinematic 4k", label_visibility="collapsed")
    if v_btn3.button("Make Video 🎬✨", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your API key in the sidebar first!")
        else:
            st.info("☁️🍪 Cookie is creating your AI video (~40 seconds)...")
            try:
                client = genai.Client(api_key=api_key.strip())
                op = client.models.generate_videos(model="veo-2.0-generate-001", prompt=v_prompt.strip(), config=types.GenerateVideosConfig(aspect_ratio=v_ratio))
                while not op.done:
                    time.sleep(5)
                    op = client.operations.get(op)
                if op.response and op.response.generated_videos:
                    vid = op.response.generated_videos[0]
                    os.makedirs("cookie_videos", exist_ok=True)
                    path = os.path.join("cookie_videos", f"cookie_{int(time.time())}.mp4")
                    client.files.download(file=vid.video)
                    vid.video.save(path)
                    st.session_state["vid"] = path
            except Exception as e:
                st.error(f"Video note: {e}")
    if "vid" in st.session_state and os.path.exists(st.session_state["vid"]):
        st.video(st.session_state["vid"])

