import os, re, io, json, time, uuid, base64, zipfile, calendar, datetime, subprocess, tempfile, urllib.request
import streamlit as st, streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Cookie", page_icon="https://githubusercontent.com", layout="wide")
MEMORY_FILE = "cookie_memory.json"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                for k, v in (("threads", {}), ("sites", []), ("videos", []), ("books", []), ("prompts", []), ("events", [])):
                    d.setdefault(k, v)
                return d
        except Exception:
            pass
    return {"threads": {}, "sites": [], "videos": [], "books": [], "prompts": [], "events": []}

def save_memory(mem):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)

def preview_uploaded_media(up_file, label="📎 Preview Uploaded Media"):
    if not up_file:
        return
    with st.expander(f"{label}: {up_file.name}", expanded=True):
        mime = up_file.type or ""
        raw = up_file.getvalue()
        if mime.startswith("image/"):
            st.image(raw, caption=up_file.name, use_container_width=True)
        elif mime.startswith("video/"):
            st.video(raw)
        elif mime == "application/pdf" or up_file.name.lower().endswith(".pdf"):
            b64 = base64.b64encode(raw).decode("utf-8")
            components.html(f'<iframe src="data:application/pdf;base64,{b64}" width="100%" height="460" style="border:none;border-radius:14px;"></iframe>', height=470)
        else:
            st.code(raw.decode("utf-8", errors="replace")[:4000])

def publish_to_netlify(html_code, token, site_id=""):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("index.html", html_code.encode("utf-8"))
    zip_bytes = buf.getvalue()
    url = f"https://netlify.com{site_id.strip()}/deploys" if site_id.strip() else "https://netlify.com"
    req = urllib.request.Request(url, data=zip_bytes, method="POST")
    req.add_header("Authorization", f"Bearer {token.strip()}")
    req.add_header("Content-Type", "application/zip")
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        live_url = res.get("ssl_url") or res.get("deploy_ssl_url") or res.get("url")
        return live_url, res.get("site_id") or res.get("id", "")

def record_site_reel(html_code, out_path):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "Playwright not installed. Add `playwright` to requirements.txt!"
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_code)
        html_path = tf.name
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
            vid_file = page.video.path()
            ctx.close()
            browser.close()
        if os.path.exists(vid_file):
            try:
                subprocess.run(["ffmpeg", "-y", "-i", vid_file, "-c:v", "libx264", "-pix_fmt", "yuv420p", out_path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                os.replace(vid_file, out_path)
            return True, out_path
        return False, "Video file was not created."
    except Exception as e:
        return False, f"Recorder note: {e}"
    finally:
        if os.path.exists(html_path):
            os.remove(html_path)

if "memory" not in st.session_state:
    st.session_state.memory = load_memory()
if "active_thread" not in st.session_state or st.session_state.active_thread not in st.session_state.memory["threads"]:
    if st.session_state.memory["threads"]:
        st.session_state.active_thread = list(st.session_state.memory["threads"].keys())[-1]
    else:
        tid = str(uuid.uuid4())[:8]
        st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
        st.session_state.active_thread = tid
if "active_site_idx" not in st.session_state:
    st.session_state.active_site_idx = len(st.session_state.memory["sites"]) - 1 if st.session_state.memory["sites"] else 0

HERO = '<div class="hero-card"><svg class="cookie-mascot" width="74" height="74" viewBox="0 0 140 140"><path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/><path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/><path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/><circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/><circle class="cookie-eye" cx="57" cy="66" r="4.5" fill="#000"/><circle class="cookie-eye" cx="83" cy="66" r="4.5" fill="#000"/><ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/><path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg><div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I\'m Cookie! 🍪☁️✨</div><div style="font-size:0.95rem;color:#000;font-weight:700;">All-in-One AI Studio: Tutor, Live Web/App Publisher, Batch Video Maker, Code/Prompt Lab, Novels & Business Calendar</div></div></div>'
st.markdown(HERO, unsafe_allow_html=True)

TABS = [
    "💗 1. Chat & Tutor",
    "☕ 2. Web & App Publisher",
    "🩶 3. Video & Reel Studio",
    "💜 4. Prompt & Code Lab",
    "🎨 5. Coloring Books & Novels",
    "📅 6. Business Calendar"
]
nav = st.radio("Workspace", TABS, horizontal=True, label_visibility="collapsed")

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your Gemini API key...")
    model_choice = st.selectbox("Speed Model", ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview", "gemini-2.5-pro"), index=0)
    with st.expander("🚀 Live Server / Domain Keys"):
        netlify_token = st.text_input("Netlify Personal Access Token", type="password", placeholder="nfp_...")
        netlify_site_id = st.text_input("Custom Netlify Site ID (Optional)", placeholder="Leave blank for new URL")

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
        st.markdown("### 🌐 Created Websites & Apps")
        for idx in range(len(st.session_state.memory["sites"]) - 1, -1, -1):
            s = st.session_state.memory["sites"][idx]
            badge = "🌐" if s.get("live_url") else ("☕" if idx == st.session_state.active_site_idx else "📄")
if st.button(f"{badge} {s['brand']} ({s['city']})", key=f"site_{idx}", use_container_width=True):
st.session_state.active_site_idx = idx; st.rerun()
elif "3." in nav:
st.markdown("### 🎬 Created Videos & Reels")
for v in reversed(st.session_state.memory["videos"]):
st.caption(f"🎞️ {v['prompt'][:32]}...")
elif "4." in nav:
st.markdown("### ⚡ Saved Prompts & Code")
for pr in reversed(st.session_state.memory["prompts"][-6:]):
st.caption(f"🔮 {pr['title'][:32]}...")
elif "5." in nav:
st.markdown("### 📚 Books & Coloring Packs")
for bk in reversed(st.session_state.memory["books"][-6:]):
st.caption(f"📖 {bk['title'][:32]}...")
else:
st.markdown("### 💼 Business Snapshot")
evs = st.session_state.memory["events"]
total_rev = sum(float(e.get("amount", 0) or 0) for e in evs)
st.metric("Tracked Pipeline / Revenue", f"${total_rev:,.0f}")
st.caption(f"📅 {len(evs)} scheduled deliverables & events")
accent = st.color_picker("Custom Accent Glow", "#ec4899")
low_data = st.toggle("📶 Low-Data Mode", value=False)
if st.button("🧹 Clear Current Tab History", use_container_width=True):
if "1." in nav: st.session_state.memory["threads"][st.session_state.active_thread]["messages"] = []
elif "2." in nav: st.session_state.memory["sites"] = []; st.session_state.active_site_idx = 0
elif "3." in nav: st.session_state.memory["videos"] = []
elif "4." in nav: st.session_state.memory["prompts"] = []
elif "5." in nav: st.session_state.memory["books"] = []
else: st.session_state.memory["events"] = []
save_memory(st.session_state.memory); st.rerun()
tab_color = {
"💗 1. Chat & Tutor": "#f8d7f0",
"☕ 2. Web & App Publisher": "#e6d5c3",
"🩶 3. Video & Reel Studio": "#d1d5db",
"💜 4. Prompt & Code Lab": "#e9d5ff",
"🎨 5. Coloring Books & Novels": "#d1fae5",
"📅 6. Business Calendar": "#fef3c7"
}[nav]
prev_color = st.session_state.get("prev_color", tab_color); st.session_state["prev_color"] = tab_color
fade_id = st.session_state.get("fade_id", 0) + 1; st.session_state["fade_id"] = fade_id
CLOUDS = "radial-gradient(circle at 12% 18%,rgba(255,255,255,0.92) 0 42px,transparent 44px),radial-gradient(circle at 16% 15%,rgba(255,255,255,0.92) 0 54px,transparent 56px),radial-gradient(circle at 21% 18%,rgba(255,255,255,0.92) 0 40px,transparent 42px),radial-gradient(circle at 72% 28%,rgba(255,255,255,0.88) 0 38px,transparent 40px),radial-gradient(circle at 76% 25%,rgba(255,255,255,0.88) 0 50px,transparent 52px),radial-gradient(circle at 81% 28%,rgba(255,255,255,0.88) 0 36px,transparent 38px),radial-gradient(circle at 38% 76%,rgba(255,255,255,0.88) 0 44px,transparent 46px),radial-gradient(circle at 43% 73%,rgba(255,255,255,0.88) 0 56px,transparent 58px),radial-gradient(circle at 48% 76%,rgba(255,255,255,0.88) 0 40px,transparent 42px)"
anim = "none" if low_data else "cloudMove 18s ease-in-out infinite alternate"
st.markdown(f"html,body,[class*='css'],.stApp,p,label,span,h1,h2,h3,div,input,textarea,button{{font-family:'Arial Rounded MT Bold','Comic Sans MS','Segoe UI',sans-serif!important;font-weight:800!important}}span[data-testid='stIconMaterial']{{font-family:'Material Symbols Rounded'!important;font-weight:400!important}}@keyframes bubblePop{{0%{{opacity:0;transform:scale(0.86) translateY(18px);border-radius:50%}}65%{{opacity:1;transform:scale(1.015) translateY(-3px);border-radius:28px}}100%{{opacity:1;transform:scale(1) translateY(0)}}}}@keyframes ringBurst{{0%{{box-shadow:0 0 0 0 rgba(244,114,182,0.75)}}100%{{box-shadow:0 0 0 28px rgba(244,114,182,0)}}}}@keyframes cloudMove{{0%{{background-position:0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0}}100%{{background-position:120px 30px,120px 30px,120px 30px,-100px 20px,-100px 20px,-100px 20px,90px -25px,90px -25px,90px -25px}}}}@keyframes bob{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-4px)}}}}@keyframes blink{{0%,92%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(0.1)}}}}@keyframes colorFade_{fade_id}{{0%{{background-color:{prev_color}}}100%{{background-color:{tab_color}}}}}.block-container{{max-width:96%!important;padding:1rem 2rem 4rem 2rem!important}}header[data-testid='stHeader']{{background:transparent!important}}[data-testid='stAppViewContainer']{{background-color:{tab_color}!important;background-image:{CLOUDS}!important;animation:colorFade_{fade_id} 0.95s ease-in-out forwards,{anim}!important}}section[data-testid='stSidebar']{{background-image:{CLOUDS},linear-gradient(180deg,#e9d5ff 0%,#d8b4fe 100%)!important;border-right:2px solid #9333ea}}.stApp,.stApp p,.stApp label,.stApp span,.stApp h1,.stApp h2,.stApp h3,.stApp div{{color:#000!important}}input,textarea,div[data-baseweb='select']>div{{background:#fff!important;color:#000!important;border:1.5px solid #4b5563!important;border-radius:14px!important}}button{{background:#fff!important;color:#000!important;border:1.5px solid #4b5563!important;border-radius:99px!important;font-weight:800!important}}button[kind='primary']{{background:linear-gradient(90deg,{accent},#c084fc)!important;color:#000!important;border:none!important}}.hero-card{{display:flex;align-items:center;gap:16px;background:rgba(255,255,255,0.94);padding:10px 22px;border-radius:32px;border:2px solid #f472b6;margin-bottom:12px}}.cookie-mascot{{animation:bob 2.8s ease-in-out infinite}}.cookie-eye{{animation:blink 4.2s infinite;transform-origin:center 66px}}div[role='radiogroup']{{background:#000!important;padding:8px 14px!important;border-radius:99px!important;justify-content:center;gap:8px;margin-bottom:16px;flex-wrap:wrap}}div[role='radiogroup'] label{{background:transparent!important;padding:6px 14px!important;border-radius:99px!important;transition:all 0.35s cubic-bezier(0.34,1.56,0.64,1)!important}}div[role='radiogroup'] label
p{{color:#fff!important;font-weight:800!important;font-size:0.88rem!important}}div[role='radiogroup'] label:has(input:checked){{background:linear-gradient(90deg,{accent},#c084fc)!important;animation:ringBurst 0.55s ease-out!important;transform:scale(1.04)}}section.main .block-container>div>div>div:nth-child(n+4){{animation:bubblePop 0.5s cubic-bezier(0.34,1.56,0.64,1)!important}}.think{{display:inline-block;background:linear-gradient(90deg,{accent},#c084fc);color:#000!important;font-weight:900;padding:10px 22px;border-radius:99px;animation:bob 1s infinite}}div[data-testid='stChatMessage']{{background:rgba(255,255,255,0.95)!important;border-radius:22px!important;border:2px solid #f472b6!important;padding:12px 18px!important;margin:8px 0!important}}", unsafe_allow_html=True)

---------------------------------------------------------


TAB 1: CHAT & STUDY TUTOR + MEDIA POPUP VIEWER


---------------------------------------------------------

if nav == "💗 1. Chat & Tutor":
curr_thread = st.session_state.memory["threads"][st.session_state.active_thread]
mode = st.selectbox("Cookie Mode", ("Best-Friend Chat (Warm & Fun)", "Step-by-Step Teacher & Quiz Tutor", "Python & Coding Bestie", "Luxury Agency Strategist"))
chat_box = st.container()
for m in curr_thread["messages"]:
if m.get("content"):
with chat_box.chat_message(m["role"], avatar=("🍪" if m["role"] == "assistant" else "💖")):
st.markdown(m["content"])
if m.get("attachment_name"):
st.caption(f"📎 Attached: {m['attachment_name']}")
c1, c2 = st.columns([0.08, 0.92])
with c1:
with st.popover("📷+"):
up1 = st.file_uploader("Upload Image, PDF, Video or Code", type=["txt", "md", "py", "csv", "pdf", "png", "jpg", "jpeg", "webp", "mp4"], key="u1")
with c2:
with st.form("f1", clear_on_submit=True):
ic1, ic2 = st.columns([0.84, 0.16])
prompt = ic1.text_input("Chat", label_visibility="collapsed", placeholder="Message Cookie like ChatGPT...")
sent = ic2.form_submit_button("Send 🍪", use_container_width=True)
if up1:
preview_uploaded_media(up1, "🖼️ Live Attachment Popup")
if sent and prompt.strip():
if not api_key:
chat_box.error("Paste your API key in the lavender sidebar first, bestie!")else:
if not curr_thread["messages"]:
curr_thread["title"] = prompt.strip()[:26] + ("..." if len(prompt.strip()) > 26 else "")
msg_obj = {"role": "user", "content": prompt.strip()}
if up1:
msg_obj["attachment_name"] = up1.name
curr_thread["messages"].append(msg_obj)
save_memory(st.session_state.memory)
with chat_box.chat_message("user", avatar="💖"):
st.markdown(prompt.strip())
with chat_box.chat_message("assistant", avatar="🍪"):
box = st.empty()
box.markdown('☁️🍪 Cookie is thinking... ✨', unsafe_allow_html=True)
try:
client = genai.Client(api_key=api_key.strip())
contents = [f"Mode: {mode}. Reply warmly and thoroughly as Cookie:\n" + "\n".join([f"{x['role']}: {x['content']}" for x in curr_thread["messages"][-8:]])]
if up1:
contents.append(types.Part.from_bytes(data=up1.getvalue(), mime_type=up1.type or "text/plain"))
reply = ""
for ch in client.models.generate_content_stream(model=model_choice, contents=contents):
if ch.text:
reply += ch.text
box.markdown(reply + " ▌")
box.markdown(reply)
curr_thread["messages"].append({"role": "assistant", "content": reply})
save_memory(st.session_state.memory)
st.rerun()
except Exception as e:
box.empty()
st.error(f"Error: {e}")

---------------------------------------------------------


TAB 2: GSAP LUXURY WEBSITES, APPS & LIVE PUBLISHER


---------------------------------------------------------

elif nav == "☕ 2. Web & App Publisher":
st.subheader("☕ Mocha & Latte Studio — GSAP Websites, Apps & Live Server Publisher")
m1, m2, m3 = st.columns(3)
with m1:
b_name = st.text_input("Brand / App Name", value="AURA Medical Spa")
b_city = st.text_input("Target Market / City", value="Beverly Hills • London • Dubai")
with m2:
b_type = st.selectbox("Build Type", ("Luxury Kinetic Website + 24/7 AI", "Installable VIP Patient PWA App", "Interactive SaaS / Agency Flagship"))
b_theme = st.selectbox("Animation & Color Theme", ("Warm Mocha, Latte & Gold (GSAP 3D Scroll & Swipe)", "Editorial Dark Luxury + 3D Scroll", "Lilac Pink Clouds", "Clean Medical White"))
with m3:
auto_deploy = st.checkbox("🚀 Auto-Publish Live to Netlify Server", value=bool(netlify_token))
st.caption("Add your Netlify Token in the sidebar for instant live HTTPS URLs!")
p1, p2, p3 = st.columns([0.08, 0.72, 0.20])
with p1:
with st.popover("📷+"):
up2 = st.file_uploader("Add brand logo, PDF menu, or video", type=["png", "jpg", "jpeg", "pdf", "txt", "mp4"], key="u2")
b_info = p2.text_input("Services, Pricing Tiers & Contact Details", value="Botox, Emface ($150 consult), Glass-Skin Facial ($295), VIP Membership ($499/mo), 48H Delivery", label_visibility="collapsed")
if up2:
preview_uploaded_media(up2, "🖼️ Brand Reference Popup")
if p3.button("Build & Publish ✨", type="primary", use_container_width=True):
if not api_key:
st.error("Paste your API key in the sidebar first!")
else:
st.info("☁️🍪 Cookie is building your GSAP 3D animated website/app + 24/7 AI
        Concierge...")
try:
client = genai.Client(api_key=api_key.strip())
slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
p = (
f"Create a complete, award-winning single-file HTML5+CSS3+JS {b_type} for {b_name} ({b_city}). "
f"Details & Pricing: {b_info}. Theme: {b_theme}. "
f"MANDATORY: Include GSAP 3.12.5 + ScrollTrigger CDNs (cloudflare.com and ScrollTrigger.min.js), "
f"an interactive full-viewport hero showcase with swipe/arrow controls + bottom switcher dock, oversized kinetic typography, 3D floating tilt cards, "
f"scroll-triggered section reveals, glassmorphic pricing cards, comparison table, and a working floating 24/7 AI Concierge chat widget in the bottom-right corner. "
f"Use rich CSS mesh gradients and custom inline SVGs so zero images ever break. Return ONLY raw HTML starting with ."
)
contents = [p]
if up2:
contents.append(types.Part.from_bytes(data=up2.getvalue(), mime_type=up2.type or "text/plain"))
html = re.sub(r"^html\s*|\s*$", "", client.models.generate_content(model=model_choice, contents=contents).text.strip(), flags=re.MULTILINE)
folder = os.path.join(os.getcwd(), "cookie_sites", slug)
os.makedirs(folder, exist_ok=True)
with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
f.write(html)
live_url = ""
if auto_deploy and netlify_token:
try:
live_url, _ = publish_to_netlify(html, netlify_token, netlify_site_id)
except Exception as de:
st.warning(f"Saved locally, Netlify deploy note: {de}")
st.session_state.memory["sites"].append({"brand": b_name, "city": b_city, "slug": slug, "html": html, "live_url": live_url})
st.session_state.active_site_idx = len(st.session_state.memory["sites"]) - 1
save_memory(st.session_state.memory)
st.rerun()
except Exception as e:
st.error(f"Build error: {e}")
saved_sites = st.session_state.memory["sites"]
if saved_sites:
active_site = saved_sites[min(st.session_state.active_site_idx, len(saved_sites) - 1)]
st.markdown(f"✨ Active Build: {active_site['brand']} ({active_site['city']})")
if active_site.get("live_url"):
st.success(f"🌐 LIVE ON SERVER: {active_site['live_url']}")
d1, d2, d3 = st.columns(3)
d1.download_button("⬇️ Download index.html", data=active_site["html"], file_name=f"{active_site['slug']}.html", mime="text/html", use_container_width=True)
if d2.button("🚀 Publish / Push Live Now", use_container_width=True):
if not netlify_token:
st.error("Paste your Netlify Token in the sidebar under 'Live Server / Domain Keys' first!")
else:
try:
live_url, _ = publish_to_netlify(active_site["html"], netlify_token, netlify_site_id)
active_site["live_url"] = live_url
save_memory(st.session_state.memory)
st.rerun()
except Exception as de:
st.error(f"Deploy failed: {de}")
if d3.button("📱 Record 9:16 Reel Walkthrough", use_container_width=True):
os.makedirs("cookie_videos", exist_ok=True)
out_mp4 = os.path.join("cookie_videos", f"{active_site['slug']}reel{int(time.time())}.mp4")
with st.spinner("🎬 Recording 9:16 mobile showcase Reel..."):
ok, msg = record_site_reel(active_site["html"], out_mp4)
if ok:
st.session_state.memory["videos"].append({"prompt": f"9:16 Reel: {active_site['brand']}", "path": out_mp4})
save_memory(st.session_state.memory)
st.success("✅ Reel saved! Open Tab 3 to watch & download.")
else:
st.warning(msg)
if not low_data:
components.html(active_site["html"], height=660, scrolling=True)

---------------------------------------------------------


TAB 3: BATCH AI VIDEO & 9:16 WEBSITE REEL STUDIO


---------------------------------------------------------

elif nav == "🩶 3. Video & Reel Studio":
st.subheader("🩶 Cloud Grey Studio — Batch AI Video & 9:16 Website Reel Maker")
v_mode = st.radio("Studio Mode", ("🎬 Batch AI Video Generator (Veo 2)", "📱 9:16 Website Scroll Reel (Free)"), horizontal=True)
if "Website Scroll Reel" in v_mode:
saved_sites = st.session_state.memory["sites"]
if not saved_sites:
st.info("Create a website in Tab 2 first, then record a 9:16 Reel here!")
else:
names = [f"{i+1}. {s['brand']} ({s['city']})" for i, s in enumerate(saved_sites)]
chosen = saved_sites[names.index(st.selectbox("Choose Website", names, index=len(names) - 1))]
if st.button("Record 9:16 Reel 🎬✨", type="primary", use_container_width=True):
os.makedirs("cookie_videos", exist_ok=True)
out_mp4 = os.path.join("cookie_videos", f"{chosen['slug']}reel{int(time.time())}.mp4")
with st.spinner("🎬 Recording vertical Reel walkthrough..."):
ok, msg = record_site_reel(chosen["html"], out_mp4)
if ok:
st.session_state.memory["videos"].append({"prompt": f"9:16 Reel: {chosen['brand']}", "path": out_mp4})
save_memory(st.session_state.memory)
st.rerun()
else:
st.error(msg)
else:
vc1, vc2 = st.columns(2)
v_ratio = vc1.selectbox("Video Aspect Ratio", ("9:16", "16:9"))
batch_count = vc2.slider("Number of Videos to Generate in Batch", 1, 4, 1)
v1, v2, v3 = st.columns([0.08, 0.72, 0.20])
with v1:
with st.popover("📷+"):
up3 = st.file_uploader("Add reference image or video", type=["png", "jpg", "jpeg", "mp4", "txt"], key="u3")
v_prompt = v2.text_input("Video Prompt", value="Luxury aesthetic medspa interior in warm mocha, rose-gold light, floating silk ribbons and soft sparkles, cinematic 4k", label_visibility="collapsed")
if up3:
preview_uploaded_media(up3, "🖼️ Video Reference Popup")
if v3.button(f"Generate {batch_count} Video(s) 🎬✨", type="primary", use_container_width=True):
if not api_key:
st.error("Paste your API key in the sidebar first!")
else:
st.info(f"☁️🍪 Cookie is generating {batch_count} AI video(s)...")
try:
else:
vc1, vc2 = st.columns(2)
v_ratio = vc1.selectbox("Video Aspect Ratio", ("9:16", "16:9"))
batch_count = vc2.slider("Number of Videos to Generate in Batch", 1, 4, 1)
v1, v2, v3 = st.columns([0.08, 0.72, 0.20])
with v1:
with st.popover("📷+"):
up3 = st.file_uploader("Add reference image or video", type=["png", "jpg", "jpeg", "mp4", "txt"], key="u3")
v_prompt = v2.text_input("Video Prompt", value="Luxury aesthetic medspa interior in warm mocha, rose-gold light, floating silk ribbons and soft sparkles, cinematic 4k", label_visibility="collapsed")
if up3:
preview_uploaded_media(up3, "🖼️ Video Reference Popup")
if v3.button(f"Generate {batch_count} Video(s) 🎬✨", type="primary", use_container_width=True):
if not api_key:
st.error("Paste your API key in the sidebar first!")
else:
st.info(f"☁️🍪 Cookie is generating {batch_count} AI video(s)...")
try:
client = genai.Client(api_key=api_key.strip())
os.makedirs("cookie_videos", exist_ok=True)
for b_idx in range(batch_count):
op = client.models.generate_videos(model="veo-2.0-generate-001", prompt=v_prompt.strip(), config=types.GenerateVideosConfig(aspect_ratio=v_ratio))
while not op.done:
time.sleep(5)
op = client.operations.get(op)
if op.response and op.response.generated_videos:
vid = op.response.generated_videos[0]
path = os.path.join("cookie_videos", f"cookie_{int(time.time())}_{b_idx+1}.mp4")
client.files.download(file=vid.video)
vid.video.save(path)
st.session_state.memory["videos"].append({"prompt": f"[{b_idx+1}/{batch_count}] {v_prompt.strip()}", "path": path})
save_memory(st.session_state.memory)
st.rerun()
except Exception as e:
st.error(f"Video note: {e}")
for v in reversed(st.session_state.memory["videos"]):
st.markdown(f"🎬 Prompt: {v['prompt']}")
if os.path.exists(v["path"]):
st.video(v["path"])
with open(v["path"], "rb") as vf:
st.download_button("⬇️ Download MP4", data=vf.read(), file_name=os.path.basename(v["path"]), mime="video/mp4", key=f"dl_{v['path']}")

---------------------------------------------------------


TAB 4: MASTER PROMPT MAKER & FULL-STACK CODE ARCHITECT


---------------------------------------------------------

elif nav == "💜 4. Prompt & Code Lab":
st.subheader("💜 Royal Lavender Lab — Master Prompt Maker & Full-Stack Code Generator")
lab_mode = st.radio("Lab Mode", ("🔮 Master AI Prompt Engineer", "💻 Full-Stack App & Code Maker"), horizontal=True)
lc1, lc2 = st.columns([0.75, 0.25])
with lc1:
lab_goal = st.text_area("Describe what you want to build or prompt:", height=110, placeholder="e.g., Build a complete Python Streamlit CRM for my sales closers with commission tracking, OR write a master GSAP website prompt...")
with lc2:
code_lang = st.selectbox("Target Output", ("Master Prompt (Copy-Paste)", "Python / Streamlit App", "HTML5 + GSAP + Tailwind", "React / Next.js Component", "JavaScript / Automation Script"))
up4 = st.file_uploader("Reference File (Optional)", type=["py", "js", "html", "txt", "png", "pdf"], key="u4")
if up4:
preview_uploaded_media(up4, "📎 Lab Reference Popup")
if st.button("Generate Master Output ⚡✨", type="primary", use_container_width=True):
if not api_key or not lab_goal.strip():
st.error("Paste your API key in the sidebar and describe your goal!")
else:
with st.spinner("🔮 Cookie is architecting your master prompt / code..."):
try:
client = genai.Client(api_key=api_key.strip())
sys_inst = (
f"You are an elite Principal AI Engineer & Prompt Architect. Target format: {code_lang}. "
f"Produce production-ready, zero-placeholder, copy-pasteable output with complete logic, error handling, and styling. "
f"User goal: {lab_goal.strip()}"
)
contents = [sys_inst]
if up4:
contents.append(types.Part.from_bytes(data=up4.getvalue(), mime_type=up4.type  or "text/plain"))
out_txt = client.models.generate_content(model=model_choice, contents=contents).text.strip()
st.session_state.memory["prompts"].append({"title": lab_goal.strip()[:36], "type": code_lang, "output": out_txt})
save_memory(st.session_state.memory)
st.rerun()
except Exception as e:
st.error(f"Lab error: {e}")
for idx, item in enumerate(reversed(st.session_state.memory["prompts"])):
with st.expander(f"⚡ {item['type']} — {item['title']}", expanded=(idx == 0)):
st.code(item["output"])
ext = "py" if "Python" in item["type"] else ("html" if "HTML" in item["type"] else "txt")
st.download_button(f"⬇️ Download .{ext}", data=item["output"], file_name=f"cookie_build_{idx}.{ext}", key=f"pr_dl_{idx}")

---------------------------------------------------------


TAB 5: COLORING BOOKS & NOVEL STUDIO


---------------------------------------------------------

elif nav == "🎨 5. Coloring Books & Novels":
st.subheader("🎨 Mint Matcha Publishing — Coloring Book & Novel Studio")
book_mode = st.radio("Creative Format", ("🖍️ Printable Coloring Book Pack (SVG Line Art)", "📖 Multi-Chapter Novel / eBook Writer"), horizontal=True)
bc1, bc2 = st.columns([0.7, 0.3])
book_topic = bc1.text_input("Book Theme / Novel Premise", value="Enchanted Parisian Tea Shop & Cloud Kittens" if "Coloring" in book_mode else "A young founder in Delhi who builds a global luxury AI empire in 48 hours")
page_count = bc2.slider("Pages / Chapters to Generate", 1, 6, 3)
if st.button("Create & Render Book ✨📚", type="primary", use_container_width=True):
if not api_key:
st.error("Paste your API key in the sidebar first!")
else:
with st.spinner("🎨 Cookie is illustrating and writing your book..."):
try:
client = genai.Client(api_key=api_key.strip())
if "Coloring" in book_mode:
bp = (
f"Create a printable {page_count}-page coloring book titled '{book_topic}' as a single self-contained HTML document. "
f"Each page must be a clean white A4 printable container (page-break-after: always) with a bold title, decorative border, and an intricate, "
f"crisp black-and-white line-art SVG illustration (stroke='#000', fill='none' or '#fff', stroke-width='2.5') designed specifically for coloring. "
f"Include a '🖨️ Print / Save as PDF' button at the top. Return ONLY raw HTML starting with ."
)
book_out = re.sub(r"^html\s*|\s*$", "", client.models.generate_content(model=model_choice, contents=bp).text.strip(), flags=re.MULTILINE)
st.session_state.memory["books"].append({"title": f"Coloring Book: {book_topic}", "kind": "coloring", "content": book_out})
else:
np = (
f"Write an engaging, richly descriptive {page_count}-chapter novel/novella based on: '{book_topic}'. "
f"Include a compelling book title, chapter headings, vivid sensory scenes, realistic dialogue, and emotional pacing."
)
book_out = client.models.generate_content(model=model_choice, contents=np).text.strip()
st.session_state.memory["books"].append({"title": f"Novel: {book_topic}", "kind": "novel", "content": book_out})
save_memory(st.session_state.memory)
st.rerun()
except Exception as e:
st.error(f"Studio error: {e}")
for idx, bk in enumerate(reversed(st.session_state.memory["books"])):
with st.expander(f"📖 {bk['title']}", expanded=(idx == 0)):
if bk["kind"] == "coloring":
st.download_button("⬇️ Download Printable Coloring Book (.html -> Print PDF)", data=bk["content"], file_name=f"coloring_book_{idx}.html", mime="text/html", key=f"bk_dl_{idx}")
components.html(bk["content"], height=620, scrolling=True)
else:
st.download_button("⬇️ Download Novel (.md)", data=bk["content"], file_name=f"novel_{idx}.md", mime="text/markdown", key=f"nv_dl_{idx}")
st.markdown(bk["content"])

---------------------------------------------------------


TAB 6: BUSINESS COMMAND & INTERACTIVE CALENDAR


---------------------------------------------------------

elif nav == "📅 6. Business Calendar":
st.subheader("📅 Champagne Gold Command — Business Calendar, Client Launches & Closer Tracker")
today = datetime.date.today()
cal_c1, cal_c2 = st.columns([0.42, 0.58])
with cal_c1:
st.markdown("### ➕ Log Client / Business Record")
with st.form("biz_cal_form", clear_on_submit=True):
ev_date = st.date_input("Date", value=today)
ev_title = st.text_input("Client / Deliverable", placeholder="e.g., Beverly Hills MedSpa 48H Launch")
ev_cat = st.selectbox("Category", ("Client Build (48H Delivery)", "Closer Payout / Commission", "Sales Call / Demo", "Content / Reel Drop", "Business Expense / Goal"))
ev_amt = st.number_input("Deal / Payout Value ($)", min_value=0.0, value=1500.0, step=50.0)
ev_status = st.selectbox("Status", ("🟡 In Progress (48H Clock)", "🟢 Completed / Paid", "🔵 Scheduled"))
ev_notes = st.text_input("Notes / Closer Name", placeholder="e.g., Closer: Alex • 50% deposit received")
if st.form_submit_button("Save to Business Calendar 📅✨", type="primary", use_container_width=True):
if ev_title.strip():
st.session_state.memory["events"].append({
"id": str(uuid.uuid4())[:8],
"date": str(ev_date),
"title": ev_title.strip(),
"category": ev_cat,
"amount": ev_amt,
"status": ev_status,
"notes": ev_notes.strip()
})
save_memory(st.session_state.memory)
st.rerun()
with cal_c2:
ym1, ym2 = st.columns(2)
sel_year = ym1.number_input("Year", min_value=2024, max_value=2030, value=today.year)
sel_month = ym2.selectbox("Month", list(range(1, 13)), index=today.month - 1, format_func=lambda m: calendar.month_name[m])
evs = st.session_state.memory["events"]
month_prefix = f"{int(sel_year):04d}-{int(sel_month):02d}"
month_evs = [e for e in evs if e.get("date", "").startswith(month_prefix)]
cal_matrix = calendar.monthcalendar(int(sel_year), int(sel_month))
days_hdr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
grid_html = ""
for dh in days_hdr:
grid_html += f"{dh}"
grid_html += ""
for week in cal_matrix:
grid_html += ""
for day in week:
if day == 0:
grid_html += ""
else:
d_str = f"{month_prefix}-{day:02d}"
day_items = [e for e in month_evs if e.get("date") == d_str]
bg = "#fde68a" if day_items else "#fff"
badge = f"{len(day_items)} deal(s)" if day_items else ""
grid_html += f"{day}{badge}"
grid_html += ""
grid_html += ""
st.markdown(grid_html, unsafe_allow_html=True)
st.markdown(f"### 📋 Scheduled Records ({calendar.month_name[int(sel_month)]} {sel_year})")
if not month_evs:
st.info("No records logged for this month yet. Add your first client build or closer payout on the left!")
else:
for e in sorted(month_evs, key=lambda x: x["date"]):
ec1, ec2 = st.columns([0.85, 0.15])
ec1.markdown(f"{e['date']} • {e['status']} — {e['title']} ({e['category']}) • ${float(e.get('amount', 0)):,.0f}  \n_{e.get('notes', '')}")
if ec2.button("🗑️", key=f"del_ev{e['id']}"):
st.session_state.memory["events"] = [x for x in st.session_state.memory["events"] if x["id"] != e["id"]]
save_memory(st.session_state.memory)
st.rerun()

