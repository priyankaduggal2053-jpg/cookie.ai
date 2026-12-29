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

AWWWARDS_ENGINE_SPEC = """
AWWWARDS 3D KINETIC & SCROLL-MORPH ENGINE (MANDATORY IN EVERY BUILD):
1. Load GSAP 3.12.5 (`https://cloudflare.com`), ScrollTrigger (`https://cloudflare.com`), and Lenis (`https://unpkg.com`) and sync Lenis with ScrollTrigger.
2. Build an interactive 3D swipeable stage ("01 / 05") with spring physics (`cubic-bezier(0.34, 1.56, 0.64, 1)`), reactive ambient background lighting, giant backdrop display typography, 3D mouse-tilt centerpiece product renders (`rotateX/rotateY`), orbiting detail badges, and a frosted-glass "Quick Craft / Customize" panel.
3. Include a pinned scroll-scrubbed scene showcase (`ScrollTrigger` with `pin: true, scrub: 1`) where scrolling cross-dissolves lighting auras and kinetic headlines.
4. Generate bespoke studio product renders inside `<img>` tags via `https://pollinations.ai{URL_ENCODED_STUDIO_PROMPT}?width=900&height=1100&nologo=true&seed={UNIQUE_INT}` with clean `onerror` fallback styling. Prioritize any user-uploaded images.
5. Include working slide-out WhatsApp order carts (`https://wa.me...`), Web Speech API voice concierges, or instant booking modals with zero dead links.
"""

TAB_MEMORY_DEFAULTS = {
    "tab1_chat": {"threads": {}, "mock_quizzes": [], "notes": ""},
    "tab2_web": {"sites": [], "active_site_idx": 0},
    "tab3_video": {"videos": [], "social_queue": []},
    "tab4_lab": {"builds": []},
    "tab5_books": {"books": []},
    "tab6_calendar": {"events": []},
    "tab7_suite": {"ai_bundles": [], "pitches": [], "last_leads": ""}
}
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

def _ensure_tab_schemas(d):
    if not isinstance(d, dict):
        d = {}
    if "threads" in d and "tab1_chat" not in d:
        d.setdefault("tab1_chat", {})["threads"] = d.pop("threads", {})
    if "sites" in d and "tab2_web" not in d:
        d.setdefault("tab2_web", {})["sites"] = d.pop("sites", [])
    if ("videos" in d or "social_queue" in d) and "tab3_video" not in d:
        d["tab3_video"] = {"videos": d.pop("videos", []), "social_queue": d.pop("social_queue", [])}
    if "prompts" in d and "tab4_lab" not in d:
        d["tab4_lab"] = {"builds": d.pop("prompts", [])}
    if "books" in d and "tab5_books" not in d:
        d["tab5_books"] = {"books": d.pop("books", [])}
    if "events" in d and "tab6_calendar" not in d:
        d["tab6_calendar"] = {"events": d.pop("events", [])}
    if ("ai_bundles" in d or "pitches" in d) and "tab7_suite" not in d:
        d["tab7_suite"] = {"ai_bundles": d.pop("ai_bundles", []), "pitches": d.pop("pitches", []), "last_leads": ""}
    for tab_key, defaults in TAB_MEMORY_DEFAULTS.items():
        d.setdefault(tab_key, {})
        for sub_k, sub_v in defaults.items():
            d[tab_key].setdefault(sub_k, list(sub_v) if isinstance(sub_v, list) else (dict(sub_v) if isinstance(sub_v, dict) else sub_v))
    return d

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return _ensure_tab_schemas(json.load(f))
        except Exception:
            pass
    return _ensure_tab_schemas({})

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
            payload = json.dumps({"board_id": pin_board, "title": caption[:95], "description": caption[:490], "media_source": {"source_type": "image_url", "url": media_url}}).encode("utf-8")
            req = urllib.request.Request("https://pinterest.com", data=payload, headers={"Authorization": f"Bearer {pin_token}", "Content-Type": "application/json"}, method="POST")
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
            cleaned = [(255, 255, 255, 0) if (r > 135 and g > 135 and abs(r - g) < 25) else (r, g, b, 255) for (r, g, b, a) in px]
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
    pdf.multi_cell(170, 5, c(f"Payment Link: {pay_link or 'Official payment link attached.'}\nTerms: 50% deposit initiates your 48-hour build. Remaining 50% due upon final staging review before custom domain launch."))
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
else:
    st.session_state.memory = _ensure_tab_schemas(st.session_state.memory)

t1_mem = st.session_state.memory["tab1_chat"]
t2_mem = st.session_state.memory["tab2_web"]
t3_mem = st.session_state.memory["tab3_video"]
t4_mem = st.session_state.memory["tab4_lab"]
t5_mem = st.session_state.memory["tab5_books"]
t6_mem = st.session_state.memory["tab6_calendar"]
t7_mem = st.session_state.memory["tab7_suite"]

if "active_thread" not in st.session_state or st.session_state.active_thread not in t1_mem["threads"]:
    if t1_mem["threads"]:
        st.session_state.active_thread = list(t1_mem["threads"].keys())[-1]
    else:
        tid = str(uuid.uuid4())[:8]
        t1_mem["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
        st.session_state.active_thread = tid

HERO = '<div class="hero-card"><svg class="cookie-mascot" width="74" height="74" viewBox="0 0 140 140"><path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/><path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/><path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/><circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/><circle class="cookie-eye" cx="57" cy="66" r="4.5" fill="#000"/><circle class="cookie-eye" cx="83" cy="66" r="4.5" fill="#000"/><ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/><path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg><div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I\'m Cookie! 🍪☁️✨</div><div style="font-size:0.95rem;color:#000;font-weight:700;">Per-Tab Memory • Objective MCQ Mocks • Awwwards 3D Web/Apps • Viral POV Reels • AAA 3D Games & Enterprise SaaS</div></div></div>'
st.markdown(HERO, unsafe_allow_html=True)

TABS = ["💗 1. Chat & Tutor", "☕ 2. Own-Server Web & Apps", "🩶 3. Free Video & Reel Studio", "💜 4. Roblox & Code Lab", "🎨 5. Coloring Books & Novels", "📅 6. Business Calendar", "💼 7. Studio Aura Suite"]
nav = st.radio("Workspace", TABS, horizontal=True, label_visibility="collapsed")
with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your Gemini API key...")
    groq_api_key = st.text_input("Groq Ultra-Fast Key (Optional • 500+ tok/s)", type="password", placeholder="gsk_... (free at https://groq.com)")
    model_choice = st.selectbox("Speed Model", ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview"), index=0)


    with st.expander("🌐 Own Domain & Built-In Server"):
        custom_domain = st.text_input("Your Custom Domain / Tunnel URL", value="http://localhost:8505", placeholder="https://yourdomain.com")
        st.success(f"🟢 Built-in Web Server Active (Port {SERVER_INFO})") if SERVER_OK else st.warning(f"Server note: {SERVER_INFO}")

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
        st.markdown("### 💗 Tab 1 Memory: Chats & Mocks")
        st.caption(f"💬 {len(t1_mem['threads'])} chat threads • 📝 {len(t1_mem['mock_quizzes'])} MCQ mocks")
        if st.button("➕ New Chat", type="primary", use_container_width=True):
            tid = str(uuid.uuid4())[:8]
            t1_mem["threads"][tid] = {"title": "New Bestie Chat ✨", "messages": []}
            st.session_state.active_thread = tid
            save_memory(st.session_state.memory)
            st.rerun()
        for tid, tdata in reversed(list(t1_mem["threads"].items())):
            if st.button(f"{'💖 ' if tid == st.session_state.active_thread else '💭 '}{tdata.get('title', 'Chat')}", key=f"th_{tid}", use_container_width=True):
                st.session_state.active_thread = tid
                st.rerun()
    elif "2." in nav:
        st.markdown("### ☕ Tab 2 Memory: Hosted Websites")
        for idx in range(len(t2_mem["sites"]) - 1, -1, -1):
            s = t2_mem["sites"][idx]
            if st.button(f"{'🌐 ' if idx == t2_mem.get('active_site_idx', 0) else '📄 '}{s['brand']} ({s['city'][:16]})", key=f"site_{idx}", use_container_width=True):
                t2_mem["active_site_idx"] = idx
                save_memory(st.session_state.memory)
                st.rerun()
    elif "3." in nav:
        st.markdown("### 🩶 Tab 3 Memory: Videos & Queue")
        st.caption(f"🎬 {len(t3_mem['videos'])} MP4s • 📲 {len(t3_mem['social_queue'])} queued")
    elif "4." in nav:
        st.markdown("### 💜 Tab 4 Memory: Games & SaaS")
        st.caption(f"🕹️ {len(t4_mem['builds'])} saved 3D games, .rbxmx & SaaS builds")
    elif "5." in nav:
        st.markdown("### 🎨 Tab 5 Memory: Books & Coloring")
        st.caption(f"📚 {len(t5_mem['books'])} saved books")
    elif "6." in nav:
        st.markdown("### 📅 Tab 6 Memory: Calendar")
        st.metric("Tracked Pipeline / Revenue", f"${sum(float(e.get('amount', 0) or 0) for e in t6_mem['events']):,.0f}")
    else:
        st.markdown("### 💼 Tab 7 Memory: Studio Aura")
        st.caption(f"🎙️ {len(t7_mem['ai_bundles'])} Portals • 🚀 {len(t7_mem['pitches'])} pitches")

    accent = st.color_picker("Custom Accent Glow", "#ec4899")
    low_data = st.toggle("📶 Low-Data Mode", value=False)
    if st.button("🧹 Clear ONLY Current Tab Memory", use_container_width=True):
        if "1." in nav:
            t1_mem["threads"] = {st.session_state.active_thread: {"title": "New Bestie Chat ✨", "messages": []}}
            t1_mem["mock_quizzes"] = []
        elif "2." in nav:
            t2_mem["sites"] = []
            t2_mem["active_site_idx"] = 0
        elif "3." in nav:
            t3_mem["videos"] = []
            t3_mem["social_queue"] = []
        elif "4." in nav:
            t4_mem["builds"] = []
        elif "5." in nav:
            t5_mem["books"] = []
        elif "6." in nav:
            t6_mem["events"] = []
        else:
            t7_mem["ai_bundles"] = []
            t7_mem["pitches"] = []
            t7_mem["last_leads"] = ""
        save_memory(st.session_state.memory)
        st.rerun()
tab_color = {"💗 1. Chat & Tutor": "#f8d7f0", "☕ 2. Own-Server Web & Apps": "#e6d5c3", "🩶 3. Free Video & Reel Studio": "#d1d5db", "💜 4. Roblox & Code Lab": "#e9d5ff", "🎨 5. Coloring Books & Novels": "#d1fae5", "📅 6. Business Calendar": "#fbcfe8", "💼 7. Studio Aura Suite": "#e2ece5"}[nav]
prev_color = st.session_state.get("prev_color", tab_color)
st.session_state["prev_color"] = tab_color
fade_id = st.session_state.get("fade_id", 0) + 1
st.session_state["fade_id"] = fade_id
CLOUDS = "radial-gradient(circle at 12% 18%,rgba(255,255,255,0.92) 0 42px,transparent 44px),radial-gradient(circle at 16% 15%,rgba(255,255,255,0.92) 0 54px,transparent 56px),radial-gradient(circle at 21% 18%,rgba(255,255,255,0.92) 0 40px,transparent 42px),radial-gradient(circle at 72% 28%,rgba(255,255,255,0.88) 0 38px,transparent 40px),radial-gradient(circle at 76% 25%,rgba(255,255,255,0.88) 0 50px,transparent 52px),radial-gradient(circle at 81% 28%,rgba(255,255,255,0.88) 0 36px,transparent 38px)"
anim = "none" if low_data else "cloudMove 18s ease-in-out infinite alternate"

st.markdown(
    f"{chr(60)}style>"
    f"html,body,[class*='css'],.stApp,p,label,span,h1,h2,h3,div,input,textarea,button{{font-family:'Arial Rounded MT Bold','Comic Sans MS','Segoe UI',sans-serif!important;font-weight:800!important}}"
    f"span[data-testid='stIconMaterial']{{font-family:'Material Symbols Rounded'!important;font-weight:400!important}}"
    f"@keyframes bubblePop{{0%{{opacity:0;transform:scale(0.86) translateY(18px);border-radius:50%}}65%{{opacity:1;transform:scale(1.015) translateY(-3px);border-radius:28px}}100%{{opacity:1;transform:scale(1) translateY(0)}}}}"
    f"@keyframes ringBurst{{0%{{box-shadow:0 0 0 0 rgba(244,114,182,0.75)}}100%{{box-shadow:0 0 0 28px rgba(244,114,182,0)}}}}"
    f"@keyframes cloudMove{{0%{{background-position:0 0,0 0,0 0,0 0,0 0,0 0}}100%{{background-position:120px 30px,120px 30px,120px 30px,-100px 20px,-100px 20px,-100px 20px}}}}"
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
    curr_thread = t1_mem["threads"][st.session_state.active_thread]
    mode = st.selectbox("Cookie Mode", ("Best-Friend Chat (Warm & Fun)", "📝 Teacher Mode — Objective MCQ Mock Test Studio", "Step-by-Step Teacher & Concept Tutor", "Python & Coding Bestie", "Luxury Agency Strategist"))
    if "Objective MCQ Mock" in mode:
        st.markdown("### 📝 Interactive Objective MCQ Mock Test Generator (Tab 1 Memory)")
        mc1, mc2, mc3 = st.columns([0.55, 0.20, 0.25])
        quiz_topic = mc1.text_input("Subject / Topic / Exam Syllabus", placeholder="e.g., Class 12 Business Studies Marketing, Python OOPs, CUET Economics...")
        quiz_count = mc2.slider("Number of MCQs", 5, 25, 10)
        quiz_diff = mc3.selectbox("Difficulty Level", ("Board / Exam Standard", "Foundation / Warmup", "Hard / Competitive Mock"))
        up_quiz = st.file_uploader("Optional: Upload Notes / PDF / Image", type=["pdf", "png", "jpg", "jpeg", "txt", "md"], key="uqz")
        if up_quiz:
            preview_uploaded_media(up_quiz, "📄 Study Material Attached")
        if st.button("Generate Interactive Objective Mock Test 📝✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            elif not quiz_topic.strip() and not up_quiz:
                st.error("Enter a topic or upload notes/PDF!")
            else:
                with st.spinner("📚 Creating your objective MCQ mock test..."):
                    try:
                        client = genai.Client(api_key=api_key.strip())
                        qp = f"Create an objective multiple-choice mock test with {quiz_count} questions on '{quiz_topic or 'Uploaded Study Material'}' ({quiz_diff}). Return ONLY a valid JSON array of objects with keys: 'q', 'options' (array of 4 strings), 'answer_idx' (int 0-3), and 'explanation'."
                        q_contents = [qp] + ([types.Part.from_bytes(data=up_quiz.getvalue(), mime_type=up_quiz.type or "text/plain")] if up_quiz else [])
                        questions = json.loads(strip_fences(client.models.generate_content(model=model_choice, contents=q_contents).text.strip(), "json"))
                        t1_mem["mock_quizzes"].append({"id": str(uuid.uuid4())[:8], "title": f"{quiz_topic or up_quiz.name} ({quiz_diff})", "date": str(datetime.date.today()), "questions": questions, "last_score": None})
                        save_memory(st.session_state.memory)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Mock test error: {e}")

        for q_idx, mock in enumerate(reversed(t1_mem["mock_quizzes"])):
            score_tag = f" • Last Score: {mock['last_score']}" if mock.get("last_score") else " • Ready to Attempt"
            with st.expander(f"📝 Mock Test: {mock['title']} ({len(mock['questions'])} MCQs{score_tag})", expanded=(q_idx == 0)):
                with st.form(f"mock_form_{mock['id']}"):
                    user_picks = []
                    for i, item in enumerate(mock["questions"]):
                        st.markdown(f"**Q{i+1}. {item['q']}**")
                        user_picks.append(st.radio(f"Q{i+1}", item["options"], index=None, key=f"ans_{mock['id']}_{i}", label_visibility="collapsed"))
                    submitted = st.form_submit_button("✅ Submit Mock Test & Check Score", type="primary", use_container_width=True)
                if submitted:
                    correct, total = 0, len(mock["questions"])
                    for i, item in enumerate(mock["questions"]):
                        opts, ans_idx = item["options"], int(item.get("answer_idx", 0))
                        right_opt = opts[ans_idx] if 0 <= ans_idx < len(opts) else opts[0]
                        if user_picks[i] == right_opt:
                            correct += 1
                            st.success(f"**Q{i+1}: Correct!** ({right_opt}) — {item.get('explanation', '')}")
                        else:
                            st.error(f"**Q{i+1}: Incorrect** (Yours: {user_picks[i] or 'None'} | Correct: **{right_opt}**) — {item.get('explanation', '')}")
                    pct = round((correct / max(total, 1)) * 100, 1)
                    mock["last_score"] = f"{correct}/{total} ({pct}%)"
                    save_memory(st.session_state.memory)
                    st.info(f"🏆 **Final Mock Score: {correct} / {total} ({pct}%)** — Saved in Tab 1 Memory!")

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
            chat_box.error("Paste your API key in the sidebar first!")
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
                    contents = [f"Mode: {mode}. Reply warmly as Cookie:\n" + "\n".join([f"{x['role']}: {x['content']}" for x in curr_thread["messages"][-8:]])] + ([types.Part.from_bytes(data=up1.getvalue(), mime_type=up1.type or "text/plain")] if up1 else [])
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
    st.subheader("☕ Awwwards 3D Web, Scroll-Morph & VIP App Studio (Tab 2 Memory)")
    m1, m2 = st.columns(2)
    b_name = m1.text_input("Brand / App Name", value="QUINN — Cocktail • Food • Stories")
    b_city = m1.text_input("Target Market / City", value="Ground Floor, 1/6, Opp. Metro Pillar 178, East Patel Nagar, New Delhi")
    b_type = m2.selectbox("Build Type", ("Awwwards 3D Swipe & Scroll-Morph Cafe/Retail QR Ordering Flagship", "Luxury Kinetic MedSpa / Real Estate Flagship + 15s AI Voice/WhatsApp", "Installable VIP Client PWA App", "Enterprise Revenue & Workflow Portal"))
    b_theme = m2.selectbox("Animation & Color Theme", ("Industry-Adaptive Reactive Studio Lighting (3D Swipe + Scroll Morph)", "Warm Mocha, Latte & Gold (GSAP 3D Scroll & Swipe)", "Noir Obsidian, Gallery Ivory & Liquid Champagne Gold", "Botanical Emerald, Alabaster & Champagne Gold"))
    p1, p2, p3 = st.columns([0.08, 0.72, 0.20])
    with p1:
        with st.popover("📷+"):
            up2 = st.file_uploader("Add brand logo, menu PDF, or product renders", type=["png", "jpg", "jpeg", "webp", "pdf", "txt", "mp4"], key="u2")
    b_info = p2.text_area("Full Menu, Services, Pricing & WhatsApp Details", height=85, value="Direct WhatsApp: +91 98115 30181 | Signature Rocher Shake (₹345), Mountain Mint Mojito (₹295), Chocolate Thunder Shake (₹355), Espresso Caramel Affogato (₹325), Velvet Berry & Rose Fizz (₹315) | Continental Affaire Veg Platter (₹1595), Rosé Penne Pasta (₹375), Mushroom & Caramelised Onion Pizza (₹495), Dark Temptation Brownie Sundae (₹325) | Scan-at-Table QR Ordering (Table 01-16) with 0% Zomato/Swiggy commission.")
    if up2:
        preview_uploaded_media(up2, "🖼️ Brand / Product Reference Popup")
    if p3.button("Build & Host Live ✨", type="primary", use_container_width=True):
    if not api_key:
st.error("Paste your API key in the sidebar first!")
else:
st.info("🎨🍪 Step 1/2: Generating 4 transparent studio product/drink cutouts automatically...")
try:
client = genai.Client(api_key=api_key.strip())
slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
cutout_b64_list = []
try:
from PIL import Image
plan_p = f"Extract 4 hero drinks or flagship products from: '{b_name} — {b_info}'. Return ONLY a JSON list of 4 short studio photography prompts on a pure solid #FFFFFF white background with floating ingredients/splashes (no text)."
item_prompts = json.loads(strip_fences(client.models.generate_content(model=model_choice, contents=plan_p).text.strip(), "json"))[:4]
for idx_img, ip in enumerate(item_prompts):
img_resp = client.models.generate_images(model="imagen-3.0-generate-002", prompt=f"{ip}, isolated on pure solid #FFFFFF white background, commercial studio product photography, 8k", config=types.GenerateImagesConfig(number_of_images=1, aspect_ratio="3:4"))
if img_resp.generated_images:
raw_b = img_resp.generated_images.image.image_bytes
im = Image.open(io.BytesIO(raw_b)).convert("RGBA")
px = im.getdata()
im.putdata([(255, 255, 255, 0) if (r > 238 and g > 238 and b > 238) else (r, g, b, 255) for (r, g, b, a) in px])
buf = io.BytesIO()
im.save(buf, "PNG")
cutout_b64_list.append(f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode('utf-8')}")
except Exception:
pass
    st.info("⚡🍪 Step 2/2: Assembling Awwwards 3D swipe & scroll-morph flagship...")
    img_tokens = " ".join([f"IMG_CUTOUT_{i+1}" for i in range(len(cutout_b64_list))])
    p = (
        f"Create an Awwwards-winning, production-ready single-file HTML5+CSS3+JS {b_type} for {b_name} ({b_city}).\n"
        f"Details & Menu: {b_info}\nTheme: {b_theme}\n{AWWWARDS_ENGINE_SPEC}\n"
        f"CRITICAL VISUAL & MATH RULES:\n"
        f"1. NEVER render rectangular photo boxes or borders around centerpiece products/drinks — float borderless PNG cutouts directly over giant screen-spanning backdrop typography.\n"
        f"2. If IMG_CUTOUT tokens are provided ({img_tokens or 'none'}), use exact src='IMG_CUTOUT_1', src='IMG_CUTOUT_2', etc. for the 4 hero slides.\n"
        f"3. Ensure all price calculations use strict `Number()` parsing so `Add • ₹295` NEVER shows `NaN`.\n"
        f"Return ONLY raw HTML5 starting with <!DOCTYPE html>."
    )
    contents = [p] + ([types.Part.from_bytes(data=up2.getvalue(), mime_type=up2.type or "text/plain")] if up2 else [])
    html = strip_fences(client.models.generate_content(model=model_choice, contents=contents).text.strip(), "html")
    for i, b64_uri in enumerate(cutout_b64_list):
        html = html.replace(f"IMG_CUTOUT_{i+1}", b64_uri)

    folder = os.path.join(SITES_DIR, slug)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    t2_mem["sites"].append({"brand": b_name, "city": b_city, "slug": slug, "html": html, "live_url": f"{custom_domain.rstrip('/')}/{slug}/index.html"})
    t2_mem["active_site_idx"] = len(t2_mem["sites"]) - 1
    save_memory(st.session_state.memory)
    st.rerun()
except Exception as e:
    st.error(f"Build error: {e}")
elif nav == "🩶 3. Free Video & Reel Studio":
    st.subheader("🩶 Viral Reel, Roblox POV & Safe Auto-Publisher Studio (Tab 3 Memory)")
    v_mode = st.radio("Studio Mode", ("🎮 Viral Roblox POV & Cafe 9:16 Reel Factory", "📲 Daily Idea Generator & Safe Auto-Publisher", "✨ Free Kinetic Motion-Graphics Video", "📱 Free 9:16 Website Scroll Reel", "🎬 Veo 2 External API"), horizontal=True)
    if "Viral Roblox POV" in v_mode:
        rc1, rc2 = st.columns(2)
        pov_top = rc1.text_input("Top POV Hook Text (With Emoji)", value="you come home from work just to find yo baby like this 🥺")
        pov_bottom = rc1.text_input("Bottom Question / Comment-Bait Text", value="Does your baby also sleep like this? 😭")
        pov_niche = rc2.selectbox("Canvas Theme", ("Roblox Storyline POV (Dark Obsidian)", "QUINN Cafe Aesthetic Walk-In (Warm Espresso Gold)", "Studio Aura 15s AI Voice Reveal (Noir Champagne)"))
        pov_media = rc2.file_uploader("Upload Gameplay Clip / Cafe Photo (Optional)", type=["png", "jpg", "jpeg", "webp", "mp4"], key="upov")
        if pov_media:
            preview_uploaded_media(pov_media, "🎬 Uploaded Clip / Visual")
        if st.button("Render Viral 9:16 POV Reel MP4 🚀🎬", type="primary", use_container_width=True):
            with st.spinner("🎬 Rendering viral 9:16 POV Reel..."):
                if pov_media:
                    b64_m = base64.b64encode(pov_media.getvalue()).decode("utf-8")
                    media_tag = f'<video src="data:{pov_media.type};base64,{b64_m}" autoplay muted loop playsinline style="width:100%;height:100%;object-fit:cover;border-radius:18px;"></video>' if (pov_media.type or "").startswith("video/") else f'<img src="data:{pov_media.type};base64,{b64_m}" style="width:100%;height:100%;object-fit:cover;border-radius:18px;"/>'
                else:
                    seed = int(time.time()) % 9999
                    ai_img = f"https://pollinations.ai{seed}" if "Roblox" in pov_niche else f"https://pollinations.ai{seed}"
                    media_tag = f'<img src="{ai_img}" style="width:100%;height:100%;object-fit:cover;border-radius:18px;"/>'
                bg_hex = "#050507" if "Roblox" in pov_niche else ("#160E0A" if "QUINN" in pov_niche else "#0B0C10")
                reel_html = f'<!DOCTYPE html><html><head><style>*{{box-sizing:border-box;margin:0;padding:0;font-family:"Arial Rounded MT Bold",sans-serif}}body{{width:720px;height:1280px;background:{bg_hex};color:#fff;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:48px 36px;overflow:hidden}}.top{{font-size:38px;font-weight:900;text-align:center;margin-bottom:34px}}.frame{{width:648px;height:365px;border-radius:22px;overflow:hidden;border:2px solid rgba(255,255,255,0.18)}}.bot{{font-size:30px;font-weight:800;text-align:center;margin-top:34px}}</style></head><body><div class="top">{pov_top}</div><div class="frame">{media_tag}</div><div class="bot">{pov_bottom}</div></body></html>'
                out_mp4 = os.path.join(VIDEOS_DIR, f"cookie_pov_reel_{int(time.time())}.mp4")
                ok, msg = render_html_to_mp4(reel_html, out_mp4, width=720, height=1280, scroll_mode=False, duration_ms=6000)
                if ok:
                    t3_mem["videos"].append({"prompt": f"[Viral POV 9:16] {pov_top[:42]}", "path": out_mp4})
                    save_memory(st.session_state.memory)
                    st.rerun()
                else:
                    st.error(msg)

    elif "Daily Idea Generator" in v_mode:
        sc1, sc2, sc3 = st.columns([0.4, 0.35, 0.25])
        brand_pillar = sc1.selectbox("Content Pillar", ("Roblox Games (POV Storylines & Clips)", "QUINN Cafe & Local Hospitality (Walk-In Reels)", "Studio Aura (AI Voice & 48H Flagships)", "Dark Romance Novels (Teasers & Quotes)"))
        platforms_sel = sc2.multiselect("Platforms", ["Instagram Reels", "YouTube Shorts", "Pinterest Pin"], default=["Instagram Reels", "YouTube Shorts", "Pinterest Pin"])
        posts_per_day = sc3.slider("Daily Post Cadence (Safe Limit)", 1, 4, 3)
        custom_hook = st.text_input("Optional Topic Override", placeholder="e.g., In This World Roblox storyline POV hooks...")
        public_media = st.text_input("Public HTTPS Video/Image URL (Optional)", placeholder="https://yourdomain.com")
        if st.button("Generate Today's Content Pack & Queue Safe Posts 🚀✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("🎬 Writing hooks, scripts & queuing safe daily posts..."):
                    try:
                        client = genai.Client(api_key=api_key.strip())
                        sp = f"Generate {posts_per_day} high-converting daily posts for '{brand_pillar}'. Topic: '{custom_hook or 'Top trending hook'}'. Return ONLY raw JSON array of objects with keys: 'title', 'video_script_15s', 'caption_with_hashtags'."
                        items = json.loads(strip_fences(client.models.generate_content(model=model_choice, contents=sp).text.strip(), "json"))
                        for it in items[:posts_per_day]:
                            for plat in platforms_sel:
                                ok, msg = publish_social_safe(plat, f"{it.get('title', '')}\n\n{it.get('caption_with_hashtags', '')}", public_media, ig_biz_id, ig_access_token, pin_board_id, pin_access_token, yt_webhook_url)
                                t3_mem["social_queue"].append({"date": str(datetime.date.today()), "platform": plat, "title": it.get("title", "Post"), "script": it.get("video_script_15s", ""), "caption": it.get("caption_with_hashtags", ""), "status": f"✅ {msg}" if ok else f"🕒 {msg}"})
                        save_memory(st.session_state.memory)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Content note: {e}")
        for idx, sq in enumerate(reversed(t3_mem["social_queue"][-10:])):
            with st.expander(f"📲 [{sq['platform']}] {sq['title']} — {sq['status']}", expanded=(idx == 0)):
                st.markdown(f"**🎬 Script:**\n{sq['script']}")
                st.code(sq["caption"])
    else:
        mg_prompt = st.text_input("Describe Motion-Graphics Video / Ad", value="QUINN East Patel Nagar 3D Drink Reveal — Floating Iced Rocher Shake & Bold Kinetic Typography")
        if st.button("Render Free 9:16 Motion MP4 🎬✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("🎬 Rendering GSAP motion MP4..."):
                    client = genai.Client(api_key=api_key.strip())
                    anim_p = f"Create a self-contained 720x1280px HTML5+GSAP 3.12.5 (`https://cloudflare.com`) auto-playing 6-second commercial animation for '{mg_prompt}'. Return ONLY raw HTML starting with <!DOCTYPE html>."
                    scene_html = strip_fences(client.models.generate_content(model=model_choice, contents=anim_p).text.strip(), "html")
                    out_mp4 = os.path.join(VIDEOS_DIR, f"cookie_motion_{int(time.time())}.mp4")
                    ok, msg = render_html_to_mp4(scene_html, out_mp4, width=720, height=1280, scroll_mode=False, duration_ms=6000)
                    if ok:
                        t3_mem["videos"].append({"prompt": f"[Motion MP4] {mg_prompt[:40]}", "path": out_mp4})
                        save_memory(st.session_state.memory)
                        st.rerun()
                    else:
                        st.error(msg)
    for v in reversed(t3_mem["videos"]):
        st.markdown(f"**🎬 {v['prompt']}**")
        if os.path.exists(v["path"]):
            st.video(v["path"])
            with open(v["path"], "rb") as vf:
                st.download_button("⬇️ Download MP4", data=vf.read(), file_name=os.path.basename(v["path"]), mime="video/mp4", key=f"dl_{v['path']}")

elif nav == "💜 4. Roblox & Code Lab":
    st.subheader("💜 Royal Lavender Lab — AAA 3D Mobile/PC Game Engine, Roblox .rbxmx & ₹50L SaaS (Tab 4 Memory)")
    lc1, lc2 = st.columns([0.65, 0.35])
    lab_goal = lc1.text_area("Describe the AAA 3D Mobile/PC game, Roblox game, or ₹50L enterprise SaaS:", height=110, placeholder="e.g., 3D Cyberpunk Hoverbike Runner with PBR textures, UnrealBloom glow, Mobile touch joystick + PC WASD controls, Web Audio synth music...")
    code_lang = lc2.selectbox("Output Engine", ("🕹️ Playable AAA 3D WebGL Mobile & PC Game (Three.js PBR + Bloom + Touch/WASD)", "🏢 Full-Stack Enterprise SaaS Software (Multi-Module Production App)", "📦 Roblox Studio Direct Import File (.rbxmx — Drag & Drop)", "🎮 Full Roblox Luau Game Architecture (Server + Client + GUI)"))
    up4 = lc2.file_uploader("Upload Script / Spec (Optional)", type=["lua", "luau", "rbxmx", "py", "js", "html", "txt", "png", "pdf"], key="u4")
    if st.button("Generate & Package Game / Enterprise Software ⚡✨", type="primary", use_container_width=True):
        if not api_key or not lab_goal.strip():
            st.error("Paste your API key in the sidebar and enter your concept!")
        else:
            with st.spinner("🕹️🏢 Engineering your AAA 3D game / enterprise software..."):
                client = genai.Client(api_key=api_key.strip())
                if "Playable AAA 3D" in code_lang:
                    sys_inst = f"Build a 100% playable, self-contained HTML5 + Three.js r128 (`https://cloudflare.com` + `EffectComposer` + `UnrealBloomPass`) 3D Mobile & PC game with PBR procedural canvas textures, `PCFSoftShadowMap` shadows, ACESFilmic lighting, `FogExp2`, Web Audio API procedural SFX, PC WASD/Space controls, and responsive Mobile Touch Virtual Joystick. Return ONLY raw HTML starting with <!DOCTYPE html>. Concept: {lab_goal.strip()}"
                elif ".rbxmx" in code_lang:
                    sys_inst = f"Generate a valid Roblox Studio XML model file (`<roblox version=\"4\">...</roblox>`) with Folder, Script (DataStore + RemoteEvents), LocalScript, and ModuleScript inside CDATA. Return ONLY raw XML. Request: {lab_goal.strip()}"
                elif "Enterprise SaaS" in code_lang:
                    sys_inst = f"Build a complete ₹50 Lakh+ multi-module enterprise SaaS web application with database schema, role-based auth, interactive dashboard, analytics, and reports. Request: {lab_goal.strip()}"
                else:
                    sys_inst = f"Build complete multi-script Roblox Luau game architecture (ServerScriptService, ReplicatedStorage, StarterPlayerScripts, StarterGui). Request: {lab_goal.strip()}"
                contents = [sys_inst] + ([types.Part.from_bytes(data=up4.getvalue(), mime_type=up4.type or "text/plain")] if up4 else [])
                out_txt = client.models.generate_content(model=model_choice, contents=contents).text.strip()
                out_txt = strip_fences(out_txt, "xml" if ".rbxmx" in code_lang else ("html" if "Playable AAA 3D" in code_lang else ""))
                t4_mem["builds"].append({"title": lab_goal.strip()[:36], "type": code_lang, "output": out_txt})
                save_memory(st.session_state.memory)
                st.rerun()

    for idx, item in enumerate(reversed(t4_mem["builds"])):
        with st.expander(f"⚡ {item['type']} — {item['title']}", expanded=(idx == 0)):
            if "Playable AAA 3D" in item["type"]:
                st.download_button("⬇️ Download Playable AAA 3D Mobile/PC Game (.html)", data=item["output"], file_name=f"cookie_aaa_3d_game_{idx}.html", mime="text/html", type="primary", key=f"g3d_{idx}")
                if not low_data:
                    components.html(item["output"], height=640, scrolling=False)
            elif ".rbxmx" in item["type"]:
                st.download_button("⬇️ Download Direct Roblox Studio File (.rbxmx)", data=item["output"], file_name=f"Cookie_Roblox_Game_{idx}.rbxmx", mime="application/xml", type="primary", key=f"rbx_{idx}")
                st.code(item["output"][:4500], language="xml")
            else:
                st.code(item["output"])
                st.download_button("⬇️ Download Build (.txt)", data=item["output"], file_name=f"cookie_build_{idx}.txt", key=f"pr_{idx}")

elif nav == "🎨 5. Coloring Books & Novels":
    st.subheader("🎨 Mint Matcha Publishing — Coloring Book & 30+ Chapter Novel Studio (Tab 5 Memory)")
    book_mode = st.radio("Creative Format", ("🖍️ Printable Coloring Book Pack (SVG Line Art)", "📖 Full-Length Novel Writer (Up to 40 Chapters • Word .docx)"), horizontal=True)
    bc1, bc2 = st.columns([0.75, 0.25])
    book_topic = bc1.text_area("Book Premise & Outline", height=90, value="Enchanted Parisian Tea Shop & Cloud Kittens" if "Coloring" in book_mode else "Title: The Bratva's Vow — Dark mafia romance trilogy, slow burn, possessive anti-hero, fierce heroine")
    page_count = bc2.slider("Pages / Chapters", 1, 40, 3 if "Coloring" in book_mode else 30)
    if st.button("Create & Render Full Book ✨📚", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your Gemini API key in the sidebar first!")
        else:
            client = genai.Client(api_key=api_key.strip())
            if "Coloring" in book_mode:
                bp = f"Create a printable {page_count}-page A4 SVG line-art coloring book titled '{book_topic}' as a single self-contained HTML document with a Print button. Return ONLY raw HTML starting with <!DOCTYPE html>."
                t5_mem["books"].append({"title": f"Coloring Book: {book_topic[:45]}", "kind": "coloring", "content": strip_fences(client.models.generate_content(model=model_choice, contents=bp).text.strip(), "html")})
            else:
                full_chapters = []
                for start_ch in range(1, page_count + 1, 5):
                    end_ch = min(start_ch + 4, page_count)
                    prev = full_chapters[-1][-1200:] if full_chapters else "Start of novel."
                    np = f"Write Chapters {start_ch} to {end_ch} of {page_count} in rich prose (800+ words/ch) for:\n{book_topic}\nContext: {prev}"
                    full_chapters.append(client.models.generate_content(model=model_choice, contents=np).text.strip())
                t5_mem["books"].append({"title": f"Novel ({page_count} Ch): {book_topic[:40]}", "kind": "novel", "content": "\n\n".join(full_chapters)})
            save_memory(st.session_state.memory)
            st.rerun()
    for idx, bk in enumerate(reversed(t5_mem["books"])):
        with st.expander(f"📖 {bk['title']}", expanded=(idx == 0)):
            if bk["kind"] == "coloring":
                st.download_button("⬇️ Download Coloring Book (.html)", data=bk["content"], file_name=f"coloring_{idx}.html", mime="text/html", key=f"bk_{idx}")
                components.html(bk["content"], height=600, scrolling=True)
            else:
                st.download_button("⬇️ Download Novel (.docx)", data=novel_to_docx_bytes(bk["title"], bk["content"]), file_name=f"novel_{idx}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", key=f"nv_{idx}")
                st.markdown(bk["content"][:5000])
elif nav == "📅 6. Business Calendar":
    st.subheader("📅 Champagne Gold Command — Business Calendar & Closer Tracker (Tab 6 Memory)")
    today = datetime.date.today()
    cal_c1, cal_c2 = st.columns([0.4, 0.6])
    with cal_c1, st.form("biz_cal_form", clear_on_submit=True):
        ev_date = st.date_input("Date", value=today)
        ev_title = st.text_input("Client / Deliverable", placeholder="e.g., QUINN East Patel Nagar QR + Reels Launch")
        ev_cat = st.selectbox("Category", ("Client Build (48H Delivery)", "Enterprise OS Deployment", "Closer Payout / Commission", "Agency Partner Call"))
        ev_amt = st.number_input("Deal Value ($ or ₹)", min_value=0.0, value=6500.0, step=100.0)
        ev_notes = st.text_input("Notes / Closer Name")
        if st.form_submit_button("Save to Business Calendar 📅✨", type="primary", use_container_width=True) and ev_title.strip():
            t6_mem["events"].append({"id": str(uuid.uuid4())[:8], "date": str(ev_date), "title": ev_title.strip(), "category": ev_cat, "amount": ev_amt, "notes": ev_notes.strip()})
            save_memory(st.session_state.memory)
            st.rerun()
    with cal_c2:
        for e in sorted(t6_mem["events"], key=lambda x: x["date"]):
            st.markdown(f"**{e['date']}** — **{e['title']}** (`{e['category']}`) • **${float(e.get('amount', 0)):,.0f}** — _{e.get('notes', '')}_")

if nav == "💼 7. Studio Aura Suite":
    st.subheader("💼 Studio Aura Suite — Daily 10-Pitch Co-Pilot, AI Voice Portals, Invoices & Leads (Tab 7 Memory)")
    tool = st.radio("Choose Tool", ("🚀 Daily 10-Pitch Co-Pilot", "🎙️ 15s AI Voice + Enterprise Portal", "🧾 Invoice & Signature", "🎯 Direct Lead Generator"), horizontal=True)
    if "Daily 10-Pitch" in tool:
        prospect_raw = st.text_area("Paste Up to 10 Prospects (1 per line: Founder | Company | City | Note)", height=130, value="Joseph C. | dr LASER | Santa Monica, CA | Active Meta ads, needs sub-15s AI Voice\nAlex Rosman | Metrostudio | Miami, FL | 50/50 white-label agency split\nArvind | Axvionel Digital | Delhi NCR | 50/50 white-label clinic agency split")
        pitch_angle = st.selectbox("Offer Angle", ("White-Label Agency Partner (50/50 Split)", "Direct Clinic/Founder Permission Hook (Custom Prototype + 15s AI Voice)", "₹50L+ Custom Enterprise Software & Workflow OS"))
        if st.button("Generate 10 Personalized Pitches ⚡✨", type="primary", use_container_width=True) and api_key:
            client = genai.Client(api_key=api_key.strip())
            pp = f"Write short, natural permission-first WhatsApp/LinkedIn pitches (<60 words) for Studio Aura (`https://vercel.app`) under '{pitch_angle}' for:\n{prospect_raw}\nReturn ONLY JSON array with keys 'prospect' and 'message'."
            t7_mem["pitches"] = json.loads(strip_fences(client.models.generate_content(model=model_choice, contents=pp).text.strip(), "json"))
            save_memory(st.session_state.memory)
            st.rerun()
        for idx, pt in enumerate(t7_mem.get("pitches", [])):
            st.markdown(f"**#{idx+1} — {pt.get('prospect', 'Prospect')}**")
            st.code(pt.get("message", ""))
    elif "AI Voice" in tool:
        c_brand = st.text_input("Client Brand", value="Harley Street Aesthetics")
        c_scope = st.selectbox("Package", ("Tier 02: 15s AI Voice + WhatsApp ($6,500)", "Tier 03: Enterprise OS ($18,000+)"))
        if st.button("Generate Live Voice + Booking Portal ⚡✨", type="primary", use_container_width=True) and api_key:
            client = genai.Client(api_key=api_key.strip())
            ap = f"Build a standalone dark-luxury HTML5 portal for '{c_brand}' ({c_scope}) with native Web Speech API voice concierge + 15s lead simulator + consultation modal. {AWWWARDS_ENGINE_SPEC} Return ONLY raw HTML starting with <!DOCTYPE html>."
            p_html = strip_fences(client.models.generate_content(model=model_choice, contents=ap).text.strip(), "html")
            t7_mem["ai_bundles"].append({"brand": c_brand, "scope": c_scope, "portal_html": p_html})
            save_memory(st.session_state.memory)
            st.rerun()
        for idx, b in enumerate(reversed(t7_mem["ai_bundles"])):
            with st.expander(f"🎙️ {b['brand']} — {b['scope']}", expanded=(idx == 0)):
                st.download_button("⬇️ Download Portal (.html)", data=b["portal_html"], file_name=f"{b['brand'].replace(' ', '_')}_Portal.html", mime="text/html", key=f"ep_{idx}")
                components.html(b["portal_html"], height=540, scrolling=True)
    elif "Invoice" in tool:
        clinic = st.text_input("Client Brand", placeholder="Harley Street Aesthetics")
        person = st.text_input("Client Name", placeholder="Dr. Sarah Smith")
        email = st.text_input("Email", placeholder="doctor@clinic.co.uk")
        domain = st.text_input("Domain", placeholder="clinic.co.uk")
        tier = st.selectbox("Tier", ["Tier 01 ($2,800)", "Tier 02 ($6,500)", "Tier 03 ($18,000+)"])
        price = st.number_input("Total ($)", min_value=0.0, value=6500.0, step=100.0)
        pay_link = st.text_input("Payment Link", placeholder="https://...")
        st.download_button(f"⬇️ Download Invoice PDF (${price/2:,.2f} Deposit)", data=build_aura_invoice_pdf(clinic, person, email, domain, tier, price, pay_link, "Priyanka Duggal"), file_name="Studio_Aura_Invoice.pdf", mime="application/pdf", type="primary", use_container_width=True)
    else:
        niche = st.text_input("Target Niche", value="Owner-Operated Aesthetic Clinics & Boutique Ad Agencies")
        region = st.text_input("Target Cities", value="London, Dubai, New York & Miami")
        if st.button("Generate Direct-Mobile Lead Pack 🎯", type="primary", use_container_width=True) and api_key:
            client = genai.Client(api_key=api_key.strip())
            t7_mem["last_leads"] = client.models.generate_content(model=model_choice, contents=f"Create a markdown table of 20 real owner-operated {niche} in {region} with direct founder/CEO names and mobile/WhatsApp contact paths.").text.strip()
            save_memory(st.session_state.memory)
        if t7_mem.get("last_leads"):
            st.markdown(t7_mem["last_leads"])

