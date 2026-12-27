import os, re, io, json, time, uuid, base64, socket, threading, calendar, datetime, subprocess, tempfile, urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
import streamlit as st, streamlit.components.v1 as components
from google import genai
from google.genai import types

st.set_page_config(page_title="Cookie", page_icon="🍪", layout="wide")
MEMORY_FILE = "cookie_memory.json"
SITES_DIR = os.path.join(os.getcwd(), "cookie_sites")
VIDEOS_DIR = os.path.join(os.getcwd(), "cookie_videos")
os.makedirs(SITES_DIR, exist_ok=True)
os.makedirs(VIDEOS_DIR, exist_ok=True)

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

@st.cache_resource
def start_own_web_server(port=8505):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True, port
        handler = partial(QuietHandler, directory=SITES_DIR)
        server = ThreadingHTTPServer(("0.0.0.0", port), handler)
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        return True, port
    except Exception as e:
        return False, str(e)

SERVER_OK, SERVER_INFO = start_own_web_server(8505)

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                for k, v in (("threads", {}), ("sites", []), ("videos", []), ("books", []), ("prompts", []), ("events", []), ("social_queue", []), ("ai_bundles", [])):
                    d.setdefault(k, v)
                return d
        except Exception:
            pass
    return {"threads": {}, "sites": [], "videos": [], "books": [], "prompts": [], "events": [], "social_queue": [], "ai_bundles": []}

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

def strip_fences(txt, lang=""):
    fence = "`" * 3
    pat = rf"^{fence}{lang}\s*|\s*{fence}$"
    return re.sub(pat, "", txt, flags=re.MULTILINE).strip()
def fast_generate(prompt_text, gem_key, model_name, groq_key="", attachments=None):
    if groq_key and not attachments:
        try:
            from groq import Groq
            gclient = Groq(api_key=groq_key.strip())
            resp = gclient.chat.completions.create(model="llama-3.3-70b-versatile", messages=[{"role": "user", "content": prompt_text}], temperature=0.6, max_tokens=8192)
            return resp.choices[0].message.content.strip()
        except Exception:
            pass
    client = genai.Client(api_key=gem_key.strip())
    return client.models.generate_content(model=model_name, contents=[prompt_text] + (attachments or [])).text.strip()
   

def render_html_to_mp4(html_code, out_path, width=720, height=1280, scroll_mode=True, duration_ms=7000):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "Playwright not installed. Add playwright to requirements.txt!"
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_code)
        html_path = tf.name
    vid_dir = tempfile.mkdtemp()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": width, "height": height}, record_video_dir=vid_dir, record_video_size={"width": width, "height": height})
            page = ctx.new_page()
            page.goto(f"file://{html_path}", wait_until="networkidle", timeout=25000)
            page.wait_for_timeout(1000)
            if scroll_mode:
                total_h = page.evaluate("document.body.scrollHeight")
                for y in range(0, min(total_h, 4500), 180):
                    page.evaluate(f"window.scrollTo({{top: {y}, behavior: 'smooth'}})")
                    page.wait_for_timeout(200)
                page.wait_for_timeout(600)
                page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                page.wait_for_timeout(800)
            else:
                page.wait_for_timeout(duration_ms)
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
        return False, f"Video engine note: {e}"
    finally:
        if os.path.exists(html_path):
            os.remove(html_path)

def publish_social_safe(platform, caption, media_url, ig_id="", ig_token="", pin_board="", pin_token="", yt_webhook=""):
    try:
        if platform == "Instagram Reels" and ig_id and ig_token and media_url.startswith("http"):
            create_url = f"https://facebook.com{ig_id}/media?media_type=REELS&video_url={urllib.request.quote(media_url)}&caption={urllib.request.quote(caption)}&access_token={ig_token}"
            req = urllib.request.Request(create_url, method="POST")
            with urllib.request.urlopen(req, timeout=15) as resp:
                cid = json.loads(resp.read().decode()).get("id")
            if cid:
                pub_url = f"https://facebook.com{ig_id}/media_publish?creation_id={cid}&access_token={ig_token}"
                urllib.request.urlopen(urllib.request.Request(pub_url, method="POST"), timeout=15)
                return True, f"Published Reel to Instagram (Container {cid})"
            return False, "Instagram media container failed (check public MP4 URL & token)."
        elif platform == "Pinterest Pin" and pin_board and pin_token and media_url.startswith("http"):
            payload = json.dumps({
                "board_id": pin_board,
                "title": caption[:95],
                "description": caption[:490],
                "media_source": {"source_type": "image_url", "url": media_url}
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://pinterest.com",
                data=payload,
                headers={"Authorization": f"Bearer {pin_token}", "Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                return True, f"Published Pin to Pinterest ({resp.status})"
        elif platform == "YouTube Shorts" and yt_webhook.startswith("http"):
            payload = json.dumps({"platform": "youtube_shorts", "title": caption[:95], "description": caption, "video_url": media_url}).encode("utf-8")
            req = urllib.request.Request(yt_webhook, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=15)
            return True, "Dispatched to YouTube Shorts OAuth Bridge!"
        return False, "Queued in Safe Daily Scheduler (add public HTTPS media URL + API token in Sidebar to push live)."
    except Exception as e:
        return False, f"API note: {e}"

def novel_to_docx_bytes(title, content):
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    doc.add_heading(title, level=0)
    for line in content.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("## "):
            doc.add_heading(s[3:], level=2)
        elif s.startswith("# "):
            doc.add_heading(s[2:], level=1)
        else:
            p = doc.add_paragraph(s.replace("**", ""))
            p.paragraph_format.space_after = Pt(8)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
DEFAULT_SIG_PATH = os.path.join(os.getcwd(), "IMG_6830.jpeg")

def _stamp_real_signature(pdf, sig_img_bytes, sig_text, x=112, y=212):
    raw_sig = sig_img_bytes
    if not raw_sig and os.path.exists(DEFAULT_SIG_PATH):
        with open(DEFAULT_SIG_PATH, "rb") as sf:
            raw_sig = sf.read()
    if raw_sig:
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(raw_sig)).convert("RGBA")
            px = im.getdata()
            cleaned = [
                (255, 255, 255, 0) if (r > 135 and g > 135 and abs(r - g) < 25) else (r, g, b, 255)
                for (r, g, b, a) in px
            ]
            im.putdata(cleaned)
            bbox = im.getbbox()
            if bbox:
                im = im.crop(bbox)
            tmp_sig = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            im.save(tmp_sig.name, "PNG")
            tmp_sig.close()
            pdf.image(tmp_sig.name, x=x, y=y - 5, h=15)
            os.remove(tmp_sig.name)
            return y + 11
        except Exception:
            pass
    c = lambda t: str(t or "").replace("—", "-").replace("•", "-").encode("latin-1", "replace").decode("latin-1")
    pdf.set_xy(x, y)
    pdf.set_font("Times", "I", 22)
    pdf.set_text_color(42, 54, 48)
    pdf.cell(75, 10, c(sig_text or "Priyanka Duggal"), ln=1)
    return pdf.get_y()

def build_aura_invoice_pdf(clinic, person, email, domain, tier, price, pay_link, sig_text, sig_img_bytes=None):
    from fpdf import FPDF
    c = lambda t: str(t or "").replace("—", "-").replace("•", "-").encode("latin-1", "replace").decode("latin-1")
    pdf = FPDF("P", "mm", "A4")
    pdf.add_page()
    pdf.set_fill_color(246, 248, 246)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_fill_color(255, 255, 255)
    pdf.rect(12, 12, 186, 273, "F")
    pdf.set_draw_color(184, 198, 188)
    pdf.rect(12, 12, 186, 273, "D")

    pdf.set_xy(20, 20)
    pdf.set_font("Times", "I", 32)
    pdf.set_text_color(61, 82, 71)
    pdf.cell(90, 14, "Invoice", ln=0)
    pdf.set_xy(115, 22)
    pdf.set_font("Times", "B", 13)
    pdf.set_text_color(26, 26, 46)
    pdf.cell(75, 6, "STUDIO AURA", align="R", ln=1)

    pdf.set_xy(20, 42)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(61, 82, 71)
    pdf.cell(90, 5, f"DATE: {datetime.date.today().strftime('%B %d, %Y')}", ln=0)
    pdf.cell(80, 5, "48-HOUR SPRINT DELIVERY", align="R", ln=1)

    pdf.set_xy(20, 54)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(26, 26, 46)
    pdf.cell(90, 6, c(f"Billed To: {clinic or 'Client Brand'}"), ln=0)
    pdf.cell(80, 6, "Issued By: Studio Aura", align="R", ln=1)

    pdf.set_xy(20, 61)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(75, 85, 99)
    pdf.cell(90, 5, c(f"Attn: {person} | {email} | {domain}"), ln=0)
    pdf.cell(80, 5, "Priyanka Duggal | studioaura.delhi@gmail.com", align="R", ln=1)

    pdf.set_xy(20, 76)
    pdf.set_fill_color(61, 82, 71)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(102, 8, "  PACKAGE & SERVICE", fill=True, ln=0)
    pdf.cell(34, 8, "TOTAL", align="R", fill=True, ln=0)
    pdf.cell(34, 8, "50% DEPOSIT  ", align="R", fill=True, ln=1)

    dep = price / 2.0
    pdf.set_xy(20, 87)
    pdf.set_text_color(26, 26, 46)
    pdf.set_font("Helvetica", "B", 9)
    pdf.multi_cell(100, 5, c(tier))
    end_y = pdf.get_y()

    pdf.set_xy(122, 87)
    pdf.cell(34, 6, f"${price:,.2f}", align="R", ln=0)
    pdf.cell(34, 6, f"${dep:,.2f}  ", align="R", ln=1)

    terms_y = max(end_y + 8, 106)
    pdf.set_draw_color(220, 226, 221)
    pdf.line(20, terms_y - 3, 190, terms_y - 3)
    pdf.set_xy(20, terms_y)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(75, 85, 99)
    pdf.multi_cell(170, 5, c(
        f"Payment Link: {pay_link or 'Official payment link attached.'}\n"
        "Terms: 50% deposit initiates your 48-hour build. Remaining 50% due upon final staging review before custom domain launch."
    ))

    y = _stamp_real_signature(pdf, sig_img_bytes, sig_text, x=112, y=215)
    pdf.set_draw_color(139, 111, 71)
    pdf.line(112, y, 174, y)
    pdf.set_xy(112, y + 2)
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_text_color(107, 114, 128)
    pdf.cell(75, 4, "PRIYANKA DUGGAL | FOUNDER & CEO, STUDIO AURA", ln=1)
    return bytes(pdf.output())

def build_custom_pdf(title, body, sig_text="", sig_img_bytes=None):
    from fpdf import FPDF
    c = lambda t: str(t or "").replace("—", "-").replace("•", "-").encode("latin-1", "replace").decode("latin-1")
    pdf = FPDF("P", "mm", "A4")
    pdf.add_page()
    pdf.set_margins(20, 20, 20)
    pdf.set_font("Times", "B", 16)
    pdf.multi_cell(170, 8, c(title))
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(170, 5.5, c(body))
    if sig_img_bytes or sig_text.strip():
        pdf.ln(10)
        y = _stamp_real_signature(pdf, sig_img_bytes, sig_text, x=20, y=pdf.get_y())
        pdf.set_xy(20, y + 2)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(80, 4, "PRIYANKA DUGGAL | FOUNDER & CEO, STUDIO AURA", ln=1)
    return bytes(pdf.output())


if "memory" not in st.session_state or not isinstance(st.session_state.memory, dict):
    st.session_state.memory = load_memory()
for k, v in (("threads", {}), ("sites", []), ("videos", []), ("books", []), ("prompts", []), ("events", []), ("social_queue", []), ("ai_bundles", [])):
    st.session_state.memory.setdefault(k, v)
if "active_thread" not in st.session_state or st.session_state.active_thread not in st.session_state.memory["threads"]:
    if st.session_state.memory["threads"]:
        st.session_state.active_thread = list(st.session_state.memory["threads"].keys())[-1]
    else:
        tid = str(uuid.uuid4())[:8]
        st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
        st.session_state.active_thread = tid
if "active_site_idx" not in st.session_state:
    st.session_state.active_site_idx = len(st.session_state.memory["sites"]) - 1 if st.session_state.memory["sites"] else 0

HERO = '<div class="hero-card"><svg class="cookie-mascot" width="74" height="74" viewBox="0 0 140 140"><path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/><path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/><path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/><circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/><circle class="cookie-eye" cx="57" cy="66" r="4.5" fill="#000"/><circle class="cookie-eye" cx="83" cy="66" r="4.5" fill="#000"/><ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/><path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg><div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I\'m Cookie! 🍪☁️✨</div><div style="font-size:0.95rem;color:#000;font-weight:700;">Self-Hosted Web/App Server, Auto Reels/Shorts/Pins Publisher, Roblox .rbxmx & Code Lab, AI Voice & Enterprise Portal Suite</div></div></div>'
st.markdown(HERO, unsafe_allow_html=True)

TABS = [
    "💗 1. Chat & Tutor",
    "☕ 2. Own-Server Web & Apps",
    "🩶 3. Free Video & Reel Studio",
    "💜 4. Roblox & Code Lab",
    "🎨 5. Coloring Books & Novels",
    "📅 6. Business Calendar",
    "💼 7. Studio Aura Suite"
]
nav = st.radio("Workspace", TABS, horizontal=True, label_visibility="collapsed")

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your Gemini API key...")
    groq_api_key = st.text_input("Groq Ultra-Fast Key (Optional • 500+ tok/s)", type="password", placeholder="gsk_... (free at https://groq.com)")

    model_choice = st.selectbox("Speed Model", ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview"), index=0)

    with st.expander("🌐 Own Domain & Built-In Server"):
        custom_domain = st.text_input("Your Custom Domain / Tunnel URL", value="http://localhost:8505", placeholder="https://yourdomain.com")
        if SERVER_OK:
            st.success(f"🟢 Built-in Web Server Active (Port {SERVER_INFO})")
        else:
            st.warning(f"Server note: {SERVER_INFO}")

    with st.expander("📲 Social Auto-Publisher APIs (2–4/Day Safe)"):
        ig_biz_id = st.text_input("Instagram Business Account ID", placeholder="178414...")
        ig_access_token = st.text_input("Meta Graph Access Token", type="password")
        pin_board_id = st.text_input("Pinterest Board ID", placeholder="Board ID...")
        pin_access_token = st.text_input("Pinterest API v5 Token", type="password")
        yt_webhook_url = st.text_input("YouTube Shorts OAuth Webhook URL", placeholder="https://...")

    st.markdown("### ⏱️ Focus Study Timer")
    tm = st.selectbox("Session Length", (25, 45, 60, 10), format_func=lambda m: f"{m} min {'Break ☕' if m==10 else 'Focus 📚'}")
    components.html(f'<div style="background:rgba(255,255,255,0.92);border:2px solid #9333ea;border-radius:20px;padding:10px;text-align:center;"><div id="td" style="font-size:1.7rem;font-weight:900;color:#000;">{tm:02d}:00</div><div style="display:flex;gap:6px;justify-content:center;margin-top:6px;"><button onclick="sT()" style="background:#ec4899;color:#000;border:none;border-radius:99px;padding:5px 12px;font-weight:800;cursor:pointer;">▶ Start</button><button onclick="pT()" style="background:#e9d5ff;color:#000;border:1px solid #9333ea;border-radius:99px;padding:5px 10px;font-weight:800;cursor:pointer;">⏸</button><button onclick="rT()" style="background:#fff;color:#000;border:1px solid #9333ea;border-radius:99px;padding:5px 10px;font-weight:800;cursor:pointer;">↺</button></div></div><script>let t={tm}*60,l=t,iv=null;function u(){{document.getElementById("td").innerText=String(Math.floor(l/60)).padStart(2,"0")+":"+String(l%60).padStart(2,"0");}}function sT(){{if(iv)return;iv=setInterval(()=>{{if(l>0){{l--;u();}}else{{clearInterval(iv);iv=null;document.getElementById("td").innerText="🎉 Done!";}}}},1000);}}function pT(){{clearInterval(iv);iv=null;}}function rT(){{pT();l=t;u();}}</script>', height=96)
    if "1." in nav:
        st.markdown("### 💬 Study & Chat History")
        if st.button("➕ New Chat", type="primary", use_container_width=True):
            tid = str(uuid.uuid4())[:8]
            st.session_state.memory["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
            st.session_state.active_thread = tid
            save_memory(st.session_state.memory)
            st.rerun()
        for tid, tdata in reversed(list(st.session_state.memory["threads"].items())):
            if st.button(f"{'💖 ' if tid == st.session_state.active_thread else '💭 '}{tdata.get('title', 'Chat')}", key=f"th_{tid}", use_container_width=True):
                st.session_state.active_thread = tid
                st.rerun()
    elif "2." in nav:
        st.markdown("### 🌐 Live Hosted Websites")
        for idx in range(len(st.session_state.memory["sites"]) - 1, -1, -1):
            s = st.session_state.memory["sites"][idx]
            if st.button(f"{'🌐 ' if idx == st.session_state.active_site_idx else '📄 '}{s['brand']} ({s['city']})", key=f"site_{idx}", use_container_width=True):
                st.session_state.active_site_idx = idx
                st.rerun()
    elif "3." in nav:
        st.markdown("### 🎬 Created Videos & Social Queue")
        st.caption(f"📲 {len(st.session_state.memory['social_queue'])} scheduled posts")
        for v in reversed(st.session_state.memory["videos"][-5:]):
            st.caption(f"🎞️ {v['prompt'][:32]}...")
    elif "4." in nav:
        st.markdown("### ⚡ Saved Roblox & Code")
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
        st.caption(f"📅 {len(evs)} deliverables • 🎙️ {len(st.session_state.memory['ai_bundles'])} AI builds")

    accent = st.color_picker("Custom Accent Glow", "#ec4899")
    low_data = st.toggle("📶 Low-Data Mode", value=False)
    if st.button("🧹 Clear Current Tab History", use_container_width=True):
        if "1." in nav:
            st.session_state.memory["threads"][st.session_state.active_thread]["messages"] = []
        elif "2." in nav:
            st.session_state.memory["sites"] = []
            st.session_state.active_site_idx = 0
        elif "3." in nav:
            st.session_state.memory["videos"] = []
            st.session_state.memory["social_queue"] = []
        elif "4." in nav:
            st.session_state.memory["prompts"] = []
        elif "5." in nav:
            st.session_state.memory["books"] = []
        else:
            st.session_state.memory["events"] = []
            st.session_state.memory["ai_bundles"] = []
        save_memory(st.session_state.memory)
        st.rerun()

tab_color = {
    "💗 1. Chat & Tutor": "#f8d7f0",
    "☕ 2. Own-Server Web & Apps": "#e6d5c3",
    "🩶 3. Free Video & Reel Studio": "#d1d5db",
    "💜 4. Roblox & Code Lab": "#e9d5ff",
    "🎨 5. Coloring Books & Novels": "#d1fae5",
    "📅 6. Business Calendar": "#fbcfe8",
    "💼 7. Studio Aura Suite": "#e2ece5"
}[nav]
prev_color = st.session_state.get("prev_color", tab_color)
st.session_state["prev_color"] = tab_color
fade_id = st.session_state.get("fade_id", 0) + 1
st.session_state["fade_id"] = fade_id
CLOUDS = "radial-gradient(circle at 12% 18%,rgba(255,255,255,0.92) 0 42px,transparent 44px),radial-gradient(circle at 16% 15%,rgba(255,255,255,0.92) 0 54px,transparent 56px),radial-gradient(circle at 21% 18%,rgba(255,255,255,0.92) 0 40px,transparent 42px),radial-gradient(circle at 72% 28%,rgba(255,255,255,0.88) 0 38px,transparent 40px),radial-gradient(circle at 76% 25%,rgba(255,255,255,0.88) 0 50px,transparent 52px),radial-gradient(circle at 81% 28%,rgba(255,255,255,0.88) 0 36px,transparent 38px),radial-gradient(circle at 38% 76%,rgba(255,255,255,0.88) 0 44px,transparent 46px),radial-gradient(circle at 43% 73%,rgba(255,255,255,0.88) 0 56px,transparent 58px),radial-gradient(circle at 48% 76%,rgba(255,255,255,0.88) 0 40px,transparent 42px)"
anim = "none" if low_data else "cloudMove 18s ease-in-out infinite alternate"

st.markdown(
    f"{chr(60)}style>"
    f"html,body,[class*='css'],.stApp,p,label,span,h1,h2,h3,div,input,textarea,button{{font-family:'Arial Rounded MT Bold','Comic Sans MS','Segoe UI',sans-serif!important;font-weight:800!important}}"
    f"span[data-testid='stIconMaterial']{{font-family:'Material Symbols Rounded'!important;font-weight:400!important}}"
    f"@keyframes bubblePop{{0%{{opacity:0;transform:scale(0.86) translateY(18px);border-radius:50%}}65%{{opacity:1;transform:scale(1.015) translateY(-3px);border-radius:28px}}100%{{opacity:1;transform:scale(1) translateY(0)}}}}"
    f"@keyframes ringBurst{{0%{{box-shadow:0 0 0 0 rgba(244,114,182,0.75)}}100%{{box-shadow:0 0 0 28px rgba(244,114,182,0)}}}}"
    f"@keyframes cloudMove{{0%{{background-position:0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0,0 0}}100%{{background-position:120px 30px,120px 30px,120px 30px,-100px 20px,-100px 20px,-100px 20px,90px -25px,90px -25px,90px -25px}}}}"
    f"@keyframes bob{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-4px)}}}}"
    f"@keyframes blink{{0%,92%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(0.1)}}}}"
    f"@keyframes colorFade_{fade_id}{{0%{{background-color:{prev_color}}}100%{{background-color:{tab_color}}}}}"
    f".block-container{{max-width:96%!important;padding:1rem 2rem 4rem 2rem!important}}header[data-testid='stHeader']{{background:transparent!important}}"
    f"[data-testid='stAppViewContainer']{{background-color:{tab_color}!important;background-image:{CLOUDS}!important;animation:colorFade_{fade_id} 0.95s ease-in-out forwards,{anim}!important}}"
    f"section[data-testid='stSidebar']{{background-image:{CLOUDS},linear-gradient(180deg,#e9d5ff 0%,#d8b4fe 100%)!important;border-right:2px solid #9333ea}}"
    f".stApp,.stApp p,.stApp label,.stApp span,.stApp h1,.stApp h2,.stApp h3,.stApp div{{color:#000!important}}"
    f"input,textarea,div[data-baseweb='select']>div{{background:#fff!important;color:#000!important;border:1.5px solid #4b5563!important;border-radius:14px!important}}"
    f"button{{background:#fff!important;color:#000!important;border:1.5px solid #4b5563!important;border-radius:99px!important;font-weight:800!important}}"
    f"button[kind='primary']{{background:linear-gradient(90deg,{accent},#c084fc)!important;color:#000!important;border:none!important}}"
    f".hero-card{{display:flex;align-items:center;gap:16px;background:rgba(255,255,255,0.94);padding:10px 22px;border-radius:32px;border:2px solid #f472b6;margin-bottom:12px}}"
    f".cookie-mascot{{animation:bob 2.8s ease-in-out infinite}}.cookie-eye{{animation:blink 4.2s infinite;transform-origin:center 66px}}"
    f"div[role='radiogroup']{{background:#000!important;padding:8px 14px!important;border-radius:99px!important;justify-content:center;gap:8px;margin-bottom:16px;flex-wrap:wrap}}"
    f"div[role='radiogroup'] label{{background:transparent!important;padding:6px 14px!important;border-radius:99px!important;transition:all 0.35s cubic-bezier(0.34,1.56,0.64,1)!important}}"
    f"div[role='radiogroup'] label p{{color:#fff!important;font-weight:800!important;font-size:0.88rem!important}}"
    f"div[role='radiogroup'] label:has(input:checked){{background:linear-gradient(90deg,{accent},#c084fc)!important;animation:ringBurst 0.55s ease-out!important;transform:scale(1.04)}}"
    f"section.main .block-container>div>div>div:nth-child(n+4){{animation:bubblePop 0.5s cubic-bezier(0.34,1.56,0.64,1)!important}}"
    f".think{{display:inline-block;background:linear-gradient(90deg,{accent},#c084fc);color:#000!important;font-weight:900;padding:10px 22px;border-radius:99px;animation:bob 1s infinite}}"
    f"div[data-testid='stChatMessage']{{background:rgba(255,255,255,0.95)!important;border-radius:22px!important;border:2px solid #f472b6!important;padding:12px 18px!important;margin:8px 0!important}}"
    f"{chr(60)}/style>",
    unsafe_allow_html=True
)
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
            chat_box.error("Paste your API key in the lavender sidebar first, bestie!")
        else:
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
                box.markdown('<div class="think">☁️🍪 Cookie is thinking... ✨</div>', unsafe_allow_html=True)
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

elif nav == "☕ 2. Own-Server Web & Apps":
    st.subheader("☕ Mocha & Latte Studio — Self-Hosted GSAP Websites & VIP Apps")
    m1, m2 = st.columns(2)
    with m1:
        b_name = st.text_input("Brand / App Name", value="AURA Medical Spa")
        b_city = st.text_input("Target Market / City", value="Beverly Hills • London • Dubai")
    with m2:
        b_type = st.selectbox("Build Type", ("Luxury Kinetic Website + 15s AI Voice/WhatsApp", "Installable VIP Patient PWA App", "Enterprise Revenue & Workflow Portal"))
        b_theme = st.selectbox("Animation & Color Theme", ("Warm Mocha, Latte & Gold (GSAP 3D Scroll & Swipe)", "Editorial Dark Luxury + 3D Scroll", "Lilac Pink Clouds", "Clean Medical White"))

    p1, p2, p3 = st.columns([0.08, 0.72, 0.20])
    with p1:
        with st.popover("📷+"):
            up2 = st.file_uploader("Add brand logo, PDF menu, or video", type=["png", "jpg", "jpeg", "pdf", "txt", "mp4"], key="u2")
    b_info = p2.text_input("Services, Pricing Tiers & Contact Details", value="Tier 01 ($2,800), Tier 02 Speed-to-Cash Voice + WhatsApp ($6,500), Tier 03 Enterprise OS ($18,000+), 48H Delivery", label_visibility="collapsed")
    if up2:
        preview_uploaded_media(up2, "🖼️ Brand Reference Popup")

    if p3.button("Build & Host Live ✨", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your API key in the sidebar first!")
        else:
            st.info("☁️🍪 Cookie is building and hosting your GSAP 3D flagship on its own server...")
            try:
                client = genai.Client(api_key=api_key.strip())
                slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
                p = (
                    f"Create a complete, award-winning single-file HTML5+CSS3+JS {b_type} for {b_name} ({b_city}). "
                    f"Details & Pricing: {b_info}. Theme: {b_theme}. "
                    f"MANDATORY: Include GSAP 3.12.5 + ScrollTrigger CDNs (https://cloudflare.com and ScrollTrigger.min.js), "
                    f"an interactive full-viewport hero showcase with swipe/arrow controls + bottom switcher dock, oversized kinetic typography, 3D floating tilt cards, "
                    f"an interactive 'Test Live 15-Second AI Voice & WhatsApp Speed-to-Lead' phone input simulator widget, scroll-triggered section reveals, glassmorphic pricing cards, and a working floating 24/7 AI Concierge chat widget. "
                    f"Use real high-resolution imagery (from https://unsplash.com). Return ONLY raw HTML starting with <!DOCTYPE html>."
                )
                contents = [p]
                if up2:
                    contents.append(types.Part.from_bytes(data=up2.getvalue(), mime_type=up2.type or "text/plain"))
                raw_out = client.models.generate_content(model=model_choice, contents=contents).text.strip()
                html = strip_fences(raw_out, "html")
                folder = os.path.join(SITES_DIR, slug)
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                    f.write(html)
                base_url = custom_domain.rstrip("/")
                own_url = f"{base_url}/{slug}/index.html"
                st.session_state.memory["sites"].append({"brand": b_name, "city": b_city, "slug": slug, "html": html, "live_url": own_url})
                st.session_state.active_site_idx = len(st.session_state.memory["sites"]) - 1
                save_memory(st.session_state.memory)
                st.rerun()
            except Exception as e:
                st.error(f"Build error: {e}")

    saved_sites = st.session_state.memory["sites"]
    if saved_sites:
        active_site = saved_sites[min(st.session_state.active_site_idx, len(saved_sites) - 1)]
        folder = os.path.join(SITES_DIR, active_site["slug"])
        if not os.path.exists(os.path.join(folder, "index.html")):
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                f.write(active_site["html"])
        own_live = f"{custom_domain.rstrip('/')}/{active_site['slug']}/index.html"
        st.success(f"🌐 **HOSTED ON COOKIE'S OWN SERVER:** `{own_live}`")
        d1, d2 = st.columns(2)
        d1.download_button("⬇️ Download Standalone index.html", data=active_site["html"], file_name=f"{active_site['slug']}.html", mime="text/html", use_container_width=True)
        if d2.button("📱 Record Free 9:16 Reel Walkthrough", use_container_width=True):
            out_mp4 = os.path.join(VIDEOS_DIR, f"{active_site['slug']}_reel_{int(time.time())}.mp4")
            with st.spinner("🎬 Recording 9:16 mobile showcase Reel..."):
                ok, msg = render_html_to_mp4(active_site["html"], out_mp4, width=430, height=932, scroll_mode=True)
                if ok:
                    st.session_state.memory["videos"].append({"prompt": f"9:16 Reel: {active_site['brand']}", "path": out_mp4})
                    save_memory(st.session_state.memory)
                    st.success("✅ Reel saved! Open Tab 3 to watch & download.")
                else:
                    st.warning(msg)
        if not low_data:
            components.html(active_site["html"], height=660, scrolling=True)
elif nav == "🩶 3. Free Video & Reel Studio":
    st.subheader("🩶 Cloud Grey Studio — Video, Reels & Safe Daily Auto-Publisher (2–4 Posts/Day)")
    v_mode = st.radio(
        "Studio Mode",
        (
            "📲 Daily Idea Generator & Safe Auto-Publisher (Insta / YouTube Shorts / Pinterest)",
            "✨ Free Kinetic Motion-Graphics Video (Built-In — No Video API)",
            "📱 Free 9:16 Website Scroll Reel",
            "🎬 Veo 2 External API (Optional)"
        ),
        horizontal=True
    )

    if "Daily Idea Generator" in v_mode:
        st.info("🛡️ **Account-Safe Mode Active:** Caps automated posting at **2–4 high-converting posts/day** across Instagram Reels, YouTube Shorts, and Pinterest so your accounts grow organically without spam flags.")
        sc1, sc2, sc3 = st.columns([0.4, 0.35, 0.25])
        brand_pillar = sc1.selectbox("Content Pillar", ("Studio Aura (AI Voice & 48H Flagships)", "Roblox Games (Storytelling, Updates & Clips)", "Dark Romance Novels (Dramatic Teasers & Quotes)", "Luxury Real Estate (Goa & Dubai Villa ROI)"))
        platforms_sel = sc2.multiselect("Target Platforms", ["Instagram Reels", "YouTube Shorts", "Pinterest Pin"], default=["Instagram Reels", "YouTube Shorts", "Pinterest Pin"])
        posts_per_day = sc3.slider("Daily Post Cadence (Safe Limit)", 1, 4, 3)

        custom_hook = st.text_input("Optional Topic / Prompt Override", placeholder="e.g., How clinics lose 60% of ad leads without a 15-second AI Voice agent, OR Roblox Dino island secret cave teaser...")
        public_media = st.text_input("Public HTTPS Video/Image URL for Instant API Push (Optional)", placeholder="https://yourdomain.com")

        if st.button("Generate Today's Content Pack & Queue Safe Posts 🚀✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("🎬 Cookie is writing hooks, scripts, captions & queuing your safe daily posts..."):
                    try:
                        client = genai.Client(api_key=api_key.strip())
                        sp = (
                            f"You are an elite viral short-form content director. Generate {posts_per_day} high-converting daily posts for '{brand_pillar}'. "
                            f"Focus prompt: '{custom_hook or 'Auto-pick top trending hook for today'}'. "
                            f"For each post, output valid JSON list of objects with keys: 'title', 'video_script_15s', 'caption_with_hashtags', 'visual_prompt'. "
                            f"Return ONLY raw JSON array."
                        )
                        raw_j = strip_fences(client.models.generate_content(model=model_choice, contents=sp).text.strip(), "json")
                        items = json.loads(raw_j)
                        for it in items[:posts_per_day]:
                            for plat in platforms_sel:
                                ok, status_msg = publish_social_safe(
                                    plat,
                                    f"{it.get('title', '')}\n\n{it.get('caption_with_hashtags', '')}",
                                    public_media,
                                    ig_biz_id,
                                    ig_access_token,
                                    pin_board_id,
                                    pin_access_token,
                                    yt_webhook_url
                                )
                                st.session_state.memory["social_queue"].append({
                                    "date": str(datetime.date.today()),
                                    "pillar": brand_pillar,
                                    "platform": plat,
                                    "title": it.get("title", "Post"),
                                    "script": it.get("video_script_15s", ""),
                                    "caption": it.get("caption_with_hashtags", ""),
                                    "status": f"✅ {status_msg}" if ok else f"🕒 {status_msg}"
                                })
                        save_memory(st.session_state.memory)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Content engine note: {e}")

        for idx, sq in enumerate(reversed(st.session_state.memory["social_queue"][-12:])):
            with st.expander(f"📲 [{sq['platform']}] {sq['title']} — {sq['status']}", expanded=(idx == 0)):
                st.markdown(f"**🎬 15-Sec Reel/Short Script:**\n{sq['script']}")
                st.code(sq["caption"])
    elif "Kinetic Motion-Graphics" in v_mode:
        vc1, vc2, vc3 = st.columns([0.5, 0.25, 0.25])
        mg_prompt = vc1.text_input("Describe Your Video Scene / Ad", value="Luxury MedSpa 48-Hour Digital Suite Reveal — Floating 3D Gold Cards, Glowing Rose Particles & Bold Kinetic Typography")
        mg_ratio = vc2.selectbox("Aspect Ratio", ("9:16 (Reels / TikTok)", "16:9 (YouTube / Web)"))
        mg_secs = vc3.slider("Duration (Seconds)", 4, 12, 7)
        up_mg = st.file_uploader("Upload Logo / Reference Image (Optional)", type=["png", "jpg", "jpeg", "webp"], key="umg")
        if up_mg:
            preview_uploaded_media(up_mg, "🖼️ Motion Graphic Reference")
        if st.button("Render Free Motion-Graphics MP4 🎬✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("🎬 Cookie is choreographing GSAP motion graphics and rendering your MP4 video..."):
                    try:
                        client = genai.Client(api_key=api_key.strip())
                        w, h = (720, 1280) if "9:16" in mg_ratio else (1280, 720)
                        anim_p = (
                            f"Create a self-contained, full-screen ({w}x{h}px, overflow:hidden) HTML5 + CSS3 + GSAP 3.12.5 motion-graphics commercial video animation for: '{mg_prompt}'. "
                            f"Include GSAP CDN (https://cloudflare.com). "
                            f"Auto-play a {mg_secs}-second multi-scene timeline (gsap.timeline()) with animated glowing mesh gradients, floating 3D glassmorphic cards, particle sparkles, "
                            f"kinetic split-text headlines, and smooth camera zoom/pan transitions. Zero scrollbars, zero buttons. Return ONLY raw HTML starting with <!DOCTYPE html>."
                        )
                        contents = [anim_p]
                        if up_mg:
                            contents.append(types.Part.from_bytes(data=up_mg.getvalue(), mime_type=up_mg.type or "image/png"))
                        raw_scene = client.models.generate_content(model=model_choice, contents=contents).text.strip()
                        scene_html = strip_fences(raw_scene, "html")
                        out_mp4 = os.path.join(VIDEOS_DIR, f"cookie_motion_{int(time.time())}.mp4")
                        ok, msg = render_html_to_mp4(scene_html, out_mp4, width=w, height=h, scroll_mode=False, duration_ms=mg_secs * 1000)
                        if ok:
                            st.session_state.memory["videos"].append({"prompt": f"[Motion MP4] {mg_prompt}", "path": out_mp4})
                            save_memory(st.session_state.memory)
                            st.rerun()
                        else:
                            st.error(msg)
                    except Exception as e:
                        st.error(f"Motion studio note: {e}")

    elif "Website Scroll Reel" in v_mode:
        saved_sites = st.session_state.memory["sites"]
        if not saved_sites:
            st.info("Create a website in Tab 2 first, then record a 9:16 Reel here!")
        else:
            names = [f"{i+1}. {s['brand']} ({s['city']})" for i, s in enumerate(saved_sites)]
            chosen = saved_sites[names.index(st.selectbox("Choose Website", names, index=len(names) - 1))]
            if st.button("Record Free 9:16 Reel 🎬✨", type="primary", use_container_width=True):
                out_mp4 = os.path.join(VIDEOS_DIR, f"{chosen['slug']}_reel_{int(time.time())}.mp4")
                with st.spinner("🎬 Recording vertical Reel walkthrough..."):
                    ok, msg = render_html_to_mp4(chosen["html"], out_mp4, width=430, height=932, scroll_mode=True)
                    if ok:
                        st.session_state.memory["videos"].append({"prompt": f"9:16 Reel: {chosen['brand']}", "path": out_mp4})
                        save_memory(st.session_state.memory)
                        st.rerun()
                    else:
                        st.error(msg)
    else:
        v_ratio = st.selectbox("Video Aspect Ratio", ("9:16", "16:9"))
        v1, v2, v3 = st.columns([0.08, 0.72, 0.20])
        with v1:
            with st.popover("📷+"):
                up3 = st.file_uploader("Add reference image", type=["png", "jpg", "jpeg", "mp4", "txt"], key="u3")
        v_prompt = v2.text_input("Video Prompt", value="Luxury aesthetic medspa interior in warm mocha, rose-gold light, floating silk ribbons and soft sparkles, cinematic 4k", label_visibility="collapsed")
        if up3:
            preview_uploaded_media(up3, "🖼️ Video Reference Popup")
        if v3.button("Generate Veo Video 🎬✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your API key in the sidebar first!")
            else:
                st.info("☁️🍪 Cookie is generating your Veo 2 AI video...")
                try:
                    client = genai.Client(api_key=api_key.strip())
                    op = client.models.generate_videos(model="veo-2.0-generate-001", prompt=v_prompt.strip(), config=types.GenerateVideosConfig(aspect_ratio=v_ratio))
                    while not op.done:
                        time.sleep(5)
                        op = client.operations.get(op)
                    if op.response and op.response.generated_videos:
                        vid = op.response.generated_videos[0]
                        path = os.path.join(VIDEOS_DIR, f"cookie_veo_{int(time.time())}.mp4")
                        client.files.download(file=vid.video)
                        vid.video.save(path)
                        st.session_state.memory["videos"].append({"prompt": v_prompt.strip(), "path": path})
                        save_memory(st.session_state.memory)
                        st.rerun()
                except Exception as e:
                    st.error(f"Veo API note (use Free Kinetic Motion-Graphics mode above for $0 videos): {e}")

    for v in reversed(st.session_state.memory["videos"]):
        st.markdown(f"**🎬 {v['prompt']}**")
        if os.path.exists(v["path"]):
            st.video(v["path"])
            with open(v["path"], "rb") as vf:
                st.download_button("⬇️ Download MP4", data=vf.read(), file_name=os.path.basename(v["path"]), mime="video/mp4", key=f"dl_{v['path']}")
elif nav == "💜 4. Roblox & Code Lab":
    st.subheader("💜 Royal Lavender Lab — Direct Roblox Studio .rbxmx File Builder & Software Generator")
    lc1, lc2 = st.columns([0.65, 0.35])
    with lc1:
        lab_goal = st.text_area(
            "Describe the full Roblox game, map/system, or paste existing code to expand:",
            height=120,
            placeholder="e.g., Complete Roblox Egg Hatching + Pet Inventory + Coin Shop + DataStore save system (Prompt + Code mode)..."
        )
    with lc2:
        code_lang = st.selectbox(
            "Target Output Engine",
            (
                "📦 Roblox Studio Direct Import File (.rbxmx — Drag & Drop)",
                "🎮 Full Roblox Luau Game Architecture (Server + Client + GUI)",
                "🔮 Master AI Prompt (Copy-Paste)",
                "🐍 Python / Streamlit Software",
                "🌐 HTML5 + GSAP + Tailwind",
                "⚛️ React / Next.js Enterprise App"
            )
        )
        up4 = st.file_uploader("Upload Existing Script / Error Log (Optional)", type=["lua", "luau", "rbxmx", "py", "js", "html", "txt", "png", "pdf"], key="u4")
    if up4:
        preview_uploaded_media(up4, "📎 Script / Reference Popup")

    if st.button("Generate & Package Game / Software ⚡✨", type="primary", use_container_width=True):
        if not api_key or not lab_goal.strip():
            st.error("Paste your API key in the sidebar and describe your game or software!")
        else:
            with st.spinner("🎮🔮 Cookie is engineering your Roblox Studio package / software..."):
                try:
                    client = genai.Client(api_key=api_key.strip())
                    if ".rbxmx" in code_lang:
                        sys_inst = (
                            "You are an expert Roblox Studio XML (.rbxmx) & Luau Systems Architect. "
                            "Generate a 100% valid Roblox Studio XML model file (<roblox version=\"4\">...</roblox>) that can be saved as .rbxmx and imported directly into Roblox Studio via 'Insert from File'. "
                            "Inside the <roblox> XML tree, include a root <Item class=\"Folder\" referent=\"RBX0\"> named 'StudioAura_GameSystem' containing:\n"
                            "1. <Item class=\"Script\"> with complete, runnable server-side Luau code inside <ProtectedString name=\"Source\"><![CDATA]></ProtectedString> (using DataStoreService with pcall, RemoteEvents, server validation, and leaderstats).\n"
                            "2. <Item class=\"LocalScript\"> with complete client-side UI/interaction Luau code inside CDATA.\n"
                            "3. <Item class=\"ModuleScript\"> with shared config/items inside CDATA.\n"
                            "Return ONLY valid raw XML starting with <roblox version=\"4\"> and ending with </roblox> (no markdown fences)."
                            f"\nGame Request: {lab_goal.strip()}"
                        )
                    elif "Roblox Luau" in code_lang:
                        sys_inst = (
                            "You are a Senior Roblox Studio Luau Lead Engineer. Build a complete, multi-script playable Roblox game system (Server + Client + UI + DataStore). "
                            "Separate every script by exact Roblox Studio Explorer path (ServerScriptService, ReplicatedStorage, StarterPlayerScripts, StarterGui) with zero placeholders or TODOs. "
                            f"Game Request: {lab_goal.strip()}"
                        )
                    else:
                        sys_inst = (
                            f"You are an elite Principal Software Architect. Target format: {code_lang}. "
                            f"Produce complete, zero-placeholder, production-ready code with full error handling and clean structure. "
                            f"User goal: {lab_goal.strip()}"
                        )
                    contents = [sys_inst]
                    if up4:
                        contents.append(types.Part.from_bytes(data=up4.getvalue(), mime_type=up4.type or "text/plain"))
                    out_txt = client.models.generate_content(model=model_choice, contents=contents).text.strip()
                    if ".rbxmx" in code_lang:
                        out_txt = strip_fences(out_txt, "xml")
                    st.session_state.memory["prompts"].append({"title": lab_goal.strip()[:36], "type": code_lang, "output": out_txt})
                    save_memory(st.session_state.memory)
                    st.rerun()
                except Exception as e:
                    st.error(f"Lab error: {e}")

    for idx, item in enumerate(reversed(st.session_state.memory["prompts"])):
        with st.expander(f"⚡ {item['type']} — {item['title']}", expanded=(idx == 0)):
            if ".rbxmx" in item["type"]:
                st.success("✅ **Ready for Roblox Studio:** Download the `.rbxmx` file below -> open Roblox Studio -> right-click `Workspace` or `ServerScriptService` -> **Insert from File...** -> drag scripts into their labeled folders and hit **Play**!")
                st.download_button("⬇️ Download Direct Roblox Studio File (.rbxmx)", data=item["output"], file_name=f"Cookie_Roblox_Game_{idx}.rbxmx", mime="application/xml", type="primary", key=f"rbx_dl_{idx}")
                st.code(item["output"][:4500], language="xml")
            elif "Roblox Luau" in item["type"]:
                st.markdown(item["output"])
                st.download_button("⬇️ Download Full Game Scripts (.lua)", data=item["output"], file_name=f"cookie_roblox_game_{idx}.lua", key=f"lua_dl_{idx}")
            else:
                st.code(item["output"])
                ext = "py" if "Python" in item["type"] else ("html" if "HTML" in item["type"] else "txt")
                st.download_button(f"⬇️ Download .{ext}", data=item["output"], file_name=f"cookie_build_{idx}.{ext}", key=f"pr_dl_{idx}")
elif nav == "🎨 5. Coloring Books & Novels":
    st.subheader("🎨 Mint Matcha Publishing — Coloring Book & 30+ Chapter Novel Studio")
    book_mode = st.radio("Creative Format", ("🖍️ Printable Coloring Book Pack (SVG Line Art)", "📖 Full-Length Novel Writer (Up to 40 Chapters • Word .docx)"), horizontal=True)
    bc1, bc2 = st.columns([0.75, 0.25])
    book_topic = bc1.text_area(
        "Book Premise, Characters, Tropes & Outline",
        height=95,
        value="Enchanted Parisian Tea Shop & Cloud Kittens" if "Coloring" in book_mode else "Title: The Bratva's Vow — Dark mafia romance trilogy, slow burn, possessive anti-hero, fierce heroine, high-stakes tension and dramatic twists"
    )
    page_count = bc2.slider("Pages / Chapters", 1, 40, 3 if "Coloring" in book_mode else 30)

    if st.button("Create & Render Full Book ✨📚", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your API key in the sidebar first!")
        else:
            try:
                client = genai.Client(api_key=api_key.strip())
                if "Coloring" in book_mode:
                    with st.spinner("🎨 Cookie is illustrating your printable coloring book..."):
                        bp = (
                            f"Create a printable {page_count}-page coloring book titled '{book_topic}' as a single self-contained HTML document. "
                            f"Each page must be a clean white A4 printable container (page-break-after: always) with a bold title, decorative border, and an intricate, "
                            f"crisp black-and-white line-art SVG illustration (stroke='#000', fill='none' or '#fff', stroke-width='2.5') designed specifically for coloring. "
                            f"Include a '🖨️ Print / Save as PDF' button at the top. Return ONLY raw HTML starting with <!DOCTYPE html>."
                        )
                        raw_book = client.models.generate_content(model=model_choice, contents=bp).text.strip()
                        book_out = strip_fences(raw_book, "html")
                        st.session_state.memory["books"].append({"title": f"Coloring Book: {book_topic[:45]}", "kind": "coloring", "content": book_out})
                else:
                    full_chapters = []
                    batch_size = 5
                    prog = st.progress(0, text="📖 Cookie is outlining & writing your full-length novel...")
                    for start_ch in range(1, page_count + 1, batch_size):
                        end_ch = min(start_ch + batch_size - 1, page_count)
                        prog.progress(int((start_ch - 1) / page_count * 100), text=f"✍️ Writing Chapters {start_ch}–{end_ch} of {page_count}...")
                        prev_summary = full_chapters[-1][-1500:] if full_chapters else "Beginning of the novel."
                        np = (
                            f"You are a bestselling fiction author writing a full-length {page_count}-chapter novel based on:\n{book_topic}\n\n"
                            f"Write Chapters {start_ch} through {end_ch} in full, rich, immersive prose (at least 800-1,200 words per chapter). "
                            f"Use '# Book Title' before Chapter 1 and '## Chapter X: Chapter Title' for every chapter. "
                            f"Include vivid sensory details, emotional depth, sharp dialogue, and cliffhangers.\n"
                            f"Story context so far: {prev_summary}"
                        )
                        chunk = client.models.generate_content(model=model_choice, contents=np).text.strip()
                        full_chapters.append(chunk)
                    prog.progress(100, text="✅ Full novel complete!")
                    book_out = "\n\n".join(full_chapters)
                    st.session_state.memory["books"].append({"title": f"Novel ({page_count} Ch): {book_topic[:40]}", "kind": "novel", "content": book_out})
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
                dc1, dc2 = st.columns(2)
                dc1.download_button(
                    "⬇️ Download Full Novel as Word (.docx)",
                    data=novel_to_docx_bytes(bk["title"], bk["content"]),
                    file_name=f"cookie_novel_{idx}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key=f"nv_docx_{idx}"
                )
                dc2.download_button("⬇️ Download Novel (.md)", data=bk["content"], file_name=f"novel_{idx}.md", mime="text/markdown", key=f"nv_dl_{idx}")
                st.markdown(bk["content"])

elif nav == "📅 6. Business Calendar":
    st.subheader("📅 Champagne Gold Command — Business Calendar, Client Launches & Closer Tracker")
    today = datetime.date.today()
    cal_c1, cal_c2 = st.columns([0.38, 0.62])

    with cal_c1:
        st.markdown("### ➕ Log Client / Business Record")
        with st.form("biz_cal_form", clear_on_submit=True):
            ev_date = st.date_input("Date", value=today)
            ev_title = st.text_input("Client / Deliverable", placeholder="e.g., Beverly Hills MedSpa 48H Launch")
            ev_cat = st.selectbox("Category", ("Client Build (48H Delivery)", "Enterprise OS Deployment", "Closer Payout / Commission", "Agency Partner Call", "Content / Reel Drop"))
            ev_amt = st.number_input("Deal / Payout Value ($)", min_value=0.0, value=6500.0, step=100.0)
            ev_status = st.selectbox("Status", ("🟡 In Progress (48H Clock)", "🟢 Completed / Paid", "🔵 Scheduled"))
            ev_notes = st.text_input("Notes / Closer Name", placeholder="e.g., Closer: Indrani • 50% deposit received")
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
        grid_html = "<table style='width:100%;border-collapse:collapse;background:#fff;border-radius:16px;overflow:hidden;border:2px solid #9d174d;'><tr>"
        for dh in days_hdr:
            grid_html += f"<th style='padding:8px;background:#9d174d;color:#fff;border:1px solid #831843;'>{dh}</th>"
        grid_html += "</tr>"
        for week in cal_matrix:
            grid_html += "<tr>"
            for day in week:
                if day == 0:
                    grid_html += "<td style='padding:10px;background:#fdf2f8;border:1px solid #f9a8d4;height:62px;'></td>"
                else:
                    d_str = f"{month_prefix}-{day:02d}"
                    day_items = [e for e in month_evs if e.get("date") == d_str]
                    bg = "#fbcfe8" if day_items else "#fff"
                    badge = f"<div style='font-size:0.72rem;background:#be185d;color:#fff;border-radius:8px;padding:2px 5px;margin-top:3px;'>{len(day_items)} deal(s)</div>" if day_items else ""
                    grid_html += f"<td style='padding:6px;background:{bg};border:1px solid #f9a8d4;vertical-align:top;height:62px;width:14.2%;'><div>{day}</div>{badge}</td>"
            grid_html += "</tr>"
        grid_html += "</table>"
        st.markdown(grid_html, unsafe_allow_html=True)

        st.markdown(f"### 📋 Scheduled Records ({calendar.month_name[int(sel_month)]} {sel_year})")
        if not month_evs:
            st.info("No records logged for this month yet. Add your first client build or closer payout on the left!")
        else:
            for e in sorted(month_evs, key=lambda x: x["date"]):
                ec1, ec2 = st.columns([0.88, 0.12])
                ec1.markdown(f"**{e['date']}** • {e['status']} — **{e['title']}** (`{e['category']}`) • **${float(e.get('amount', 0)):,.0f}**  \n_{e.get('notes', '')}_")
                if ec2.button("🗑️", key=f"del_ev_{e['id']}"):
                    st.session_state.memory["events"] = [x for x in st.session_state.memory["events"] if x["id"] != e["id"]]
                    save_memory(st.session_state.memory)
                    st.rerun()
    if nav == "💼 7. Studio Aura Suite":
          st.subheader("💼 Studio Aura Suite — AI Voice & Enterprise Portal Builder, Invoices & Direct Leads")
    tool = st.radio(
        "Choose Tool",
        (
            "🎙️ 15s AI Voice + WhatsApp & Enterprise Portal Generator",
            "🧾 Invoice & Cursive Signature",
            "🎯 Direct Decision-Maker Lead Generator",
            "📄 Custom PDF Generator"
        ),
        horizontal=True
    )

     if "AI Voice" in tool:
        st.markdown("### 🎙️ Self-Contained Live Browser Voice + Built-In Booking Portal Generator ($0/Min)")
        ac1, ac2 = st.columns(2)
        with ac1:
            c_brand = st.text_input("Client Company / Agency Name", value="Harley Street Aesthetics")
            c_niche = st.selectbox("Target Vertical", ("Aesthetic & Dental Clinic", "Luxury Real Estate Developer / Brokerage", "Law Firm / Legal Intake", "Marketing / SEO Agency Partner (White-Label)"))
        with ac2:
            c_build_scope = st.selectbox("Deployment Package", ("Tier 02: 15-Sec AI Voice + WhatsApp Speed-to-Cash Engine ($6,500)", "Tier 03: Full Enterprise Workflow, CRM & Security Portal ($18,000+)"))
            c_escalation = st.text_input("Human Handover Phone / WhatsApp", value="+44 7700 900077")

        if st.button("Generate Self-Contained Voice + Booking Portal ⚡✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("🎙️ Cookie is building your self-contained live voice & booking portal..."):
                    try:
                        client = genai.Client(api_key=api_key.strip())
                        fence = "`" * 3
                        ap = (
                            f"Build a complete standalone HTML5 dark-luxury Enterprise Portal for '{c_brand}' ({c_niche}) under '{c_build_scope}' (Handover: {c_escalation}).\n"
                            f"MANDATORY FEATURES INSIDE THE HTML (ZERO EXTERNAL APPS):\n"
                            f"1. **Built-In Live Browser Voice Concierge:** Uses native Web Speech API (window.speechSynthesis + SpeechRecognition) so when the user clicks 'Speak With AI Concierge Live', it greets them out loud in an executive voice, listens to their microphone response, and answers naturally about {c_brand} services and consultation booking.\n"
                            f"2. **Interactive 15-Second Lead-to-Cash Simulator:** Lets the user type their name & mobile (+44/+971/+1/+91) and animates the 15-second Voice + WhatsApp + Deposit link dispatch.\n"
                            f"3. **Built-In Consultation Calendar Modal:** Clicking 'Book Priority Consultation' opens a sleek date/time slot modal right inside the page (zero external links).\n"
                            f"Return ONLY raw HTML inside {fence}html ... {fence}."
                        )
                        res_txt = client.models.generate_content(model=model_choice, contents=ap).text.strip()
                        html_match = re.search(rf"{fence}html\s*(.*?){fence}", res_txt, flags=re.DOTALL)
                        portal_html = html_match.group(1).strip() if html_match else ""
                        slug = re.sub(r"[^a-z0-9]+", "-", f"{c_brand}-portal".lower()).strip("-")
                        live_url = ""
                        if portal_html:
                            folder = os.path.join(SITES_DIR, slug)
                            os.makedirs(folder, exist_ok=True)
                            with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                                f.write(portal_html)
                            live_url = f"{custom_domain.rstrip('/')}/{slug}/index.html"
                        st.session_state.memory["ai_bundles"].append({
                            "brand": c_brand,
                            "scope": c_build_scope,
                            "full_spec": f"Self-contained Web Speech Voice + 15s Speed-to-Cash Portal generated for **{c_brand}**.",
                            "portal_html": portal_html,
                            "live_url": live_url
                        })
                        save_memory(st.session_state.memory)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Generator error: {e}")

        for idx, b in enumerate(reversed(st.session_state.memory["ai_bundles"])):
            with st.expander(f"🎙️ {b['brand']} — {b['scope']}", expanded=(idx == 0)):
                if b.get("live_url"):
                    st.success(f"🌐 **LIVE PORTAL HOSTED ON COOKIE:** `{b['live_url']}`")
                st.markdown(b["full_spec"])
                if b.get("portal_html"):
                    st.download_button("⬇️ Download Portal (.html)", data=b["portal_html"], file_name=f"{b['brand'].replace(' ', '_')}_Portal.html", mime="text/html", key=f"ep_dl_{idx}")
                    if not low_data:
                        components.html(b["portal_html"], height=560, scrolling=True)

    elif "Invoice" in tool:
        c_sig, c_inv = st.columns([0.9, 1.4], gap="large")
        with c_sig:
            st.markdown("### ✍️ Real Signature Studio")
            sig_up = st.file_uploader("Upload Photo/Scan of Your Real Signature (PNG/JPG)", type=["png", "jpg", "jpeg", "webp"], key="real_sig_up")
            if sig_up:
                st.session_state["saved_real_sig"] = sig_up.getvalue()
            real_sig_bytes = st.session_state.get("saved_real_sig")
            if not real_sig_bytes and os.path.exists(DEFAULT_SIG_PATH):
                real_sig_bytes = open(DEFAULT_SIG_PATH, "rb").read()
            sig_text = st.text_input("Fallback Typed Signature", value="Priyanka Duggal")
            if real_sig_bytes:
                st.image(real_sig_bytes, caption="✅ Real Signature Loaded (Auto-Stamped on Every PDF)", width=210)
            else:
                st.markdown(
                    f'<div style="background:#F6F8F6;border:1.5px solid #8B6F47;border-radius:14px;padding:18px;text-align:center;">'
                    f'<div style="font-family:cursive;font-style:italic;font-size:32px;color:#2A3630;">{sig_text}</div>'
                    f'<div style="font-size:11px;color:#555;">FOUNDER & CEO • STUDIO AURA</div></div>',
                    unsafe_allow_html=True
                )

        with c_inv:
            st.markdown("### 🧾 1-Second Luxury Invoice")
            ic1, ic2 = st.columns(2)
            with ic1:
                clinic = st.text_input("Brand / Agency Name", placeholder="Harley Street Aesthetics")
                email = st.text_input("Client Email", placeholder="doctor@clinic.co.uk")
            with ic2:
                person = st.text_input("Client Name", placeholder="Dr. Sarah Smith")
                domain = st.text_input("Custom Domain", placeholder="clinic.co.uk")

            t1, t2 = st.columns([0.65, 0.35])
            tier = t1.selectbox("Select Package Tier", [
                "Tier 01 — Digital Flagship + 24/7 AI Concierge ($2,800)",
                "Tier 02 — 15s Speed-to-Cash AI Voice + WhatsApp Suite ($6,500)",
                "Tier 03 — Enterprise Multi-Location & Custom Workflow OS ($18,000+)",
                "Tier 04 — Custom Enterprise Software & Security Portal ($35,000+)",
                "Tier 05 — White-Label Agency Partner Build (50/50 Split)"
            ])
            price = t2.number_input("Total Amount ($)", min_value=0.0, value=6500.0, step=100.0)
            deposit_due = price * 0.50

            m1, m2, m3 = st.columns(3)
            m1.metric("Total Amount", f"${price:,.2f}")
            m2.metric("50% Deposit Due Now", f"${deposit_due:,.2f}")
            m3.metric("50% Balance on Launch", f"${deposit_due:,.2f}")

            pay_link = st.text_input("Wise / Stripe / PayPal Payment Link", placeholder="https://...")
            st.download_button(
                f"⬇️ Download Luxury Invoice PDF (${deposit_due:,.2f} Deposit)",
                data=build_aura_invoice_pdf(clinic, person, email, domain, tier, price, pay_link, sig_text, real_sig_bytes),
                file_name=f"Studio_Aura_Invoice_{(clinic or 'Client').replace(' ', '_')}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True
            )



    elif "Lead Generator" in tool:
        st.markdown("### 🎯 Direct Decision-Maker Mobile Lead Generator (Zero Receptionists)")
        niche = st.text_input("Target Niche", value="Owner-Operated Aesthetic Clinics, Luxury Real Estate Firms & Boutique Ad Agencies")
        region = st.text_input("Target Cities", value="London (UK), Dubai (UAE), New York & Miami (USA)")
        count = st.slider("Number of Leads", 10, 50, 25)
        if st.button("Generate Direct-Mobile Lead Pack 🎯", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("Generating decision-maker leads..."):
                    client = genai.Client(api_key=api_key.strip())
                    prompt_l = (
                        f"Create a clean markdown table of {count} real owner-operated {niche} in {region}. "
                        f"CRITICAL RULE: Include ONLY direct founder/principal names and mobile/WhatsApp contact paths (NO generic front-desk receptionists). "
                        f"Columns: | # | Company Name | City | Decision-Maker (Founder/CEO) | Direct Mobile / WhatsApp | Website | 15s Speed-to-Lead Pitch Angle |. Return ONLY the table."
                    )
                    st.session_state["last_leads"] = client.models.generate_content(model=model_choice, contents=prompt_l).text.strip()
        if st.session_state.get("last_leads"):
            st.markdown(st.session_state["last_leads"])
            st.download_button(
                "⬇️ Download Leads as Word (.docx)",
                data=novel_to_docx_bytes(f"Studio Aura Direct Leads — {region}", st.session_state["last_leads"]),
                file_name="studio_aura_direct_leads.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

    else:
        st.markdown("### 📄 1-Click PDF Generator")
        p_title = st.text_input("PDF Title", value="Studio Aura — Enterprise Proposal")
        p_body = st.text_area("PDF Text Content", height=200)
        p_sig = st.text_input("Signature Text (leave blank for none)", value="Priyanka Duggal")
        if p_body.strip():
            st.download_button(
                "⬇️ Download PDF",
                data=build_custom_pdf(p_title, p_body, p_sig),
                file_name="studio_aura_document.pdf",
                mime="application/pdf",
                type="primary"
            )
