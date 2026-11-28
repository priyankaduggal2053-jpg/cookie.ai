import os, re, json, time, uuid, subprocess, streamlit as st, streamlit.components.v1 as components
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

st.markdown(f"<style>html,body,[class*='css'],.stApp,p,label,span,h1,h2,h3,div,input,textarea,button{{font-family:'Arial Rounded MT Bold','Comic Sans MS','Segoe UI',sans-serif!important;font-weight:800!important}}span[data-testid='stIconMaterial']{{font-family:'Material Symbols Rounded'!important;font-weight:400!important}}@keyframes bubblePop{{0%{{opacity:0;transform:scale(0.86) translateY(18px);border-radius:50%}}65%{{opacity:1;transform:scale(1.015) translateY(-3px);border-radius:28px}}100%{{opacity:1;transform:scale(1) translateY(0)}}}}@keyframes ringBurst{{0%{{box-shadow:0 0 0 0 rgba(244,114,182,0.75)}}100%{{box-shadow:0 0 0 28px rgba(244,114,182,0)}}}}@keyframes cloudMove{{0%{{background-position:0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0}}100%{{background-position:120px 30px,120px 30px,120px 30px,-100px 20px,-100px 20px,-100px 20px,90px -25px,90px -25px,90px -25px}}}}@keyframes bob{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-4px)}}}}@keyframes blink{{0%,92%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(0.1)}}}}@keyframes colorFade_{fade_id}{{0%{{background-color:{prev_color}}}100%{{background-color:{tab_color}}}}}.block-container{{max-width:96%!important;padding:1rem 2rem 4rem 2rem!important}}header[data-testid='stHeader']{{background:transparent!important}}[data-testid='stAppViewContainer']{{background-color:{tab_color}!important;background-image:{CLOUDS}!important;animation:colorFade_{fade_id} 0.95s ease-in-out forwards,{anim}!important}}section[data-testid='stSidebar']{{background-image:{CLOUDS},linear-gradient(180deg,#e9d5ff 0%,#d8b4fe 100%)!important;border-right:2px solid #9333ea}}.stApp,.stApp p,.stApp label,.stApp span,.stApp h1,.stApp h2,.stApp h3,.stApp div{{color:#000!important}}input,textarea,div[data-baseweb='select']>div{{background:#fff!important;color:#000!important;border:1.5px solid #4b5563!important;border-radius:14px!important}}button{{background:#fff!important;color:#000!important;border:1.5px solid #4b5563!important;border-radius:99px!important;font-weight:800!important}}button[kind='primary']{{background:linear-gradient(90deg,{accent},#c084fc)!important;color:#000!important;border:none!important}}.hero-card{{display:flex;align-items:center;gap:16px;background:rgba(255,255,255,0.94);padding:10px 22px;border-radius:32px;border:2px solid #f472b6;margin-bottom:12px}}.cookie-mascot{{animation:bob 2.8s ease-in-out infinite}}.cookie-eye{{animation:blink 4.2s infinite;transform-origin:center 66px}}div[role='radiogroup']{{background:#000!important;padding:8px 14px!important;border-radius:99px!important;justify-content:center;gap:12px;margin-bottom:16px}}div[role='radiogroup'] label{{background:transparent!important;padding:6px 18px!important;border-radius:99px!important;transition:all 0.35s cubic-bezier(0.34,1.56,0.64,1)!important}}div[role='radiogroup'] label p{{color:#fff!important;font-weight:800!important}}div[role='radiogroup'] label:has(input:checked){{background:linear-gradient(90deg,{accent},#c084fc)!important;animation:ringBurst 0.55s ease-out!important;transform:scale(1.04)}}section.main .block-container>div>div>div:nth-child(n+4){{animation:bubblePop 0.5s cubic-bezier(0.34,1.56,0.64,1)!important}}.think{{display:inline-block;background:linear-gradient(90deg,{accent},#c084fc);color:#000!important;font-weight:900;padding:10px 22px;border-radius:99px;animation:bob 1s infinite}}div[data-testid='stChatMessage']{{background:rgba(255,255,255,0.95)!important;border-radius:22px!important;border:2px solid #f472b6!important;padding:12px 18px!important;margin:8px 0!important}}</style>", unsafe_allow_html=True)

if nav == "💗 1. Chat & Study Tutor":
    curr_thread = st.session_state.memory["threads"][st.session_state.active_thread]
    mode = st.selectbox("Cookie Mode", ("Best-Friend Chat (Warm & Fun)", "Step-by-Step Teacher & Quiz Tutor", "Python & Coding Bestie"))
    chat_box = st.container()
    for m in curr_thread["messages"]:
        if m.get("content"):
            with chat_box.chat_message(m["role"], avatar=("🍪" if m["role"] == "assistant" else "💖")): st.markdown(m["content"])
    c1, c2 = st.columns([0.08, 0.92])
    with c1:
        with st.popover("📷+"): up1 = st.file_uploader("Add study files", type=["txt", "md", "py", "csv", "pdf", "png", "jpg", "mp4"], key="u1")
    with c2:
        with st.form("f1", clear_on_submit=True):
            ic1, ic2 = st.columns([0.84, 0.16])
            prompt = ic1.text_input("Chat", label_visibility="collapsed", placeholder="Message Cookie like ChatGPT...")
            sent = ic2.form_submit_button("Send 🍪", use_container_width=True)
    if sent and prompt.strip():
        if not api_key: chat_box.error("Paste your API key in the lavender sidebar first, bestie!")
        else:
            if not curr_thread["messages"]: curr_thread["title"] = prompt.strip()[:26] + ("..." if len(prompt.strip()) > 26 else "")
            curr_thread["messages"].append({"role": "user", "content": prompt.strip()}); save_memory(st.session_state.memory)
            with chat_box.chat_message("user", avatar="💖"): st.markdown(prompt.strip())
            with chat_box.chat_message("assistant", avatar="🍪"):
                box = st.empty(); box.markdown('<div class="think">☁️🍪 Cookie is thinking... ✨</div>', unsafe_allow_html=True)
                try:
                    client = genai.Client(api_key=api_key.strip())
                    contents = [f"Mode: {mode}. Reply warmly as Cookie:\n" + "\n".join([f"{x['role']}: {x['content']}" for x in curr_thread["messages"][-8:]])]
                    if up1: contents.append(types.Part.from_bytes(data=up1.getvalue(), mime_type=up1.type or "text/plain"))
                    reply = ""
                    for ch in client.models.generate_content_stream(model=model_choice, contents=contents):
                        if ch.text: reply += ch.text; box.markdown(reply + " ▌")
                    box.markdown(reply); curr_thread["messages"].append({"role": "assistant", "content": reply}); save_memory(st.session_state.memory); st.rerun()
                except Exception as e: box.empty(); st.error(f"Error: {e}")

elif nav == "☕ 2. Websites & AI Assistants":
    st.subheader("☕ Mocha & Latte Studio — Websites & 24/7 AI Assistants")
    m1, m2 = st.columns(2)
    with m1: b_name = st.text_input("Brand Name", value="iGlow Med Spa"); b_city = st.text_input("City", value="Beverly Hills, LA")
    with m2: b_theme = st.selectbox("Website Theme", ("Warm Mocha, Latte & Gold", "Lilac Pink Clouds", "Clean Medical White")); deploy = st.checkbox("🚀 Auto-Publish Live to Vercel", value=False)
    p1, p2, p3 = st.columns([0.08, 0.72, 0.20])
    with p1:
        with st.popover("📷+"): up2 = st.file_uploader("Add brand files", type=["png", "jpg", "pdf", "txt", "mp4"], key="u2")
    b_info = p2.text_input("Services & Pricing", value="Botox, Emface ($100 consult), IV Therapy, Consultations ($250 deposit)", label_visibility="collapsed")
    if p3.button("Create & Publish ✨", type="primary", use_container_width=True):
        if not api_key: st.error("Paste your API key in the sidebar first!")
        else:
            st.info("☁️🍪 Cookie is building your Latte website + 24/7 AI assistant...")
            try:
                client = genai.Client(api_key=api_key.strip()); slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
                p = f"Create a complete single-file responsive animated HTML5+CSS+JS website for {b_name} in {b_city}. Services: {b_info}. Theme: {b_theme}. Include a working floating 24/7 AI Concierge chat widget in the bottom-right corner. Return ONLY raw HTML starting with <!DOCTYPE html>."
                html = re.sub(r"^```html\s*|\s*```$", "", client.models.generate_content(model=model_choice, contents=p).text.strip(), flags=re.MULTILINE)
                folder = os.path.join(os.getcwd(), "cookie_sites", slug); os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f: f.write(html)
                st.session_state.memory["sites"].append({"brand": b_name, "city": b_city, "slug": slug, "html": html})
                st.session_state.active_site_idx = len(st.session_state.memory["sites"]) - 1; save_memory(st.session_state.memory); st.rerun()
            except Exception as e: st.error(f"Build error: {e}")
    saved_sites = st.session_state.memory["sites"]
    if saved_sites:
        active_site = saved_sites[min(st.session_state.active_site_idx, len(saved_sites) - 1)]
        st.markdown(f"**✨ Viewing Website:** {active_site['brand']} ({active_site['city']})")
        st.download_button("⬇️ Download Selected index.html", data=active_site["html"], file_name=f"{active_site['slug']}.html", mime="text/html")
                if not low_data: components.html(active_site["html"], height=640, scrolling=True)

elif nav == "🩶 3. Video Maker":
    st.subheader("🩶 Cloud Grey Studio — AI Video Maker")
    v_ratio = st.selectbox("Video Aspect Ratio", ("16:9", "9:16"))
    v1, v2, v3 = st.columns([0.08, 0.72, 0.20])
    with v1:
        with st.popover("📷+"): up3 = st.file_uploader("Add reference image", type=["png", "jpg", "mp4", "txt"], key="u3")
    v_prompt = v2.text_input("Video Prompt", value="Warm happy pastel clouds floating at sunset with soft sparkles over a crystal lake, cinematic 4k", label_visibility="collapsed")
    if v3.button("Make Video 🎬✨", type="primary", use_container_width=True):
        if not api_key: st.error("Paste your API key in the sidebar first!")
        else:
            st.info("☁️🍪 Cookie is creating your AI video (~40 seconds)...")
            try:
                client = genai.Client(api_key=api_key.strip())
                op = client.models.generate_videos(model="veo-2.0-generate-001", prompt=v_prompt.strip(), config=types.GenerateVideosConfig(aspect_ratio=v_ratio))
                while not op.done: time.sleep(5); op = client.operations.get(op)
                if op.response and op.response.generated_videos:
                    vid = op.response.generated_videos; os.makedirs("cookie_videos", exist_ok=True)
                    path = os.path.join("cookie_videos", f"cookie_{int(time.time())}.mp4")
                    client.files.download(file=vid.video); vid.video.save(path)
                    st.session_state.memory["videos"].append({"prompt": v_prompt.strip(), "path": path}); save_memory(st.session_state.memory); st.rerun()
            except Exception as e: st.error(f"Video note: {e}")
    for v in reversed(st.session_state.memory["videos"]):
        st.markdown(f"**🎬 Prompt:** {v['prompt']}")
        if os.path.exists(v["path"]): st.video(v["path"])

