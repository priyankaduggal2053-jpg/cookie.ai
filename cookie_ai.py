import os, re, io, json, time, uuid, base64, socket, threading, calendar, datetime, subprocess, tempfile, urllib.request, zipfile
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
4. Generate bespoke Higgsfield-style 3D studio product renders inside `<img>` tags via `https://pollinations.ai{URL_ENCODED_3D_STUDIO_PROMPT}?width=900&height=1100&nologo=true&seed={UNIQUE_INT}` with clean `onerror` fallback styling and ZERO stock images. Prioritize any user-uploaded images.
5. Include working slide-out WhatsApp order carts (`https://wa.me...`), Web Speech API voice concierges, or instant booking modals with zero dead links.
"""

TAB_MEMORY_DEFAULTS = {
    "tab1_chat": {"threads": {}, "mock_quizzes": [], "notes": ""},
    "tab2_web": {"sites": [], "active_site_idx": 0},
    "tab3_video": {"videos": [], "social_queue": []},
    "tab4_lab": {"builds": []},
    "tab5_books": {"books": []},
    "tab6_calendar": {"events": [], "house": {"wall": "#ffe4e6", "outfit": "#f472b6", "porsche": True, "water": 4, "move": 15, "focus": 45, "read": 10}},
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

def gemini_generate_safe(api_key, model_name, contents):
    client = genai.Client(api_key=api_key.strip())
    for attempt in range(3):
        try:
            m = model_name if attempt < 2 else "gemini-2.5-flash"
            return client.models.generate_content(model=m, contents=contents).text.strip()
        except Exception as e:
            if attempt == 2:
                raise e
            time.sleep(2 * (attempt + 1))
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

def upload_local_mp4_to_public_url(local_mp4_path):
    import requests
    with open(local_mp4_path, "rb") as f:
        resp = requests.post("https://catbox.moe", data={"reqtype": "fileupload"}, files={"fileToUpload": (os.path.basename(local_mp4_path), f, "video/mp4")}, timeout=60)
    resp.raise_for_status()
    url = resp.text.strip()
    if not url.startswith("https://"):
        raise RuntimeError(f"Public MP4 upload failed: {url}")
    return url

def publish_social_safe(platform, title, caption, media_url, ig_id="", ig_token="", pin_board="", pin_token="", yt_webhook=""):
    import requests
    try:
        if media_url and os.path.exists(media_url):
            media_url = upload_local_mp4_to_public_url(media_url)
        if platform == "Instagram Reels" and ig_id and ig_token and media_url.startswith("http"):
            r1 = requests.post(f"https://facebook.com{ig_id}/media", data={"media_type": "REELS", "video_url": media_url, "caption": caption, "share_to_feed": "true", "access_token": ig_token}, timeout=30)
            r1.raise_for_status()
            cid = r1.json().get("id")
            if not cid:
                return False, "Instagram media container failed (check public MP4 URL & token)."
            time.sleep(15)
            r2 = requests.post(f"https://facebook.com{ig_id}/media_publish", data={"creation_id": cid, "access_token": ig_token}, timeout=30)
            r2.raise_for_status()
            return True, f"Published Reel to Instagram (Container {cid})"
        elif platform == "Pinterest Pin" and pin_board and pin_token and media_url.startswith("http"):
            resp = requests.post("https://pinterest.com", json={"board_id": pin_board, "title": title[:95], "description": caption[:490], "media_source": {"source_type": "image_url", "url": media_url}}, headers={"Authorization": f"Bearer {pin_token}", "Content-Type": "application/json"}, timeout=20)
            resp.raise_for_status()
            return True, f"Published Pin to Pinterest ({resp.status_code})"
        elif platform == "YouTube Shorts" and yt_webhook.startswith("http") and media_url.startswith("http"):
            resp = requests.post(yt_webhook, json={"platform": "youtube_shorts", "title": title[:90], "caption": caption, "media_url": media_url}, timeout=30)
            resp.raise_for_status()
            return True, "Uploaded & Dispatched to Official Eggbound YouTube Shorts!"
        return False, "Queued in Safe Daily Scheduler (add MP4 / API token in Sidebar to push live)."
    except Exception as e:
        return False, f"API note: {e}"

def make_qr_png_bytes(url_text):
    import qrcode
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(url_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1a1a2e", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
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

def build_kdp_book_pdf(title, author, book_kind, pages_data):
    from fpdf import FPDF
    c = lambda t: str(t or "").replace("—", "-").replace("•", "-").encode("latin-1", "replace").decode("latin-1")
    pdf = FPDF("P", "in", (8.5, 11.0))
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()
    pdf.set_fill_color(253, 242, 248) if "Story" in book_kind else pdf.set_fill_color(255, 255, 255)
    pdf.rect(0, 0, 8.5, 11.0, "F")
    pdf.set_draw_color(236, 72, 153)
    pdf.set_line_width(0.04)
    pdf.rect(0.5, 0.5, 7.5, 10.0, "D")
    pdf.set_xy(0.75, 2.2)
    pdf.set_font("Times", "B", 30)
    pdf.set_text_color(26, 26, 46)
    pdf.multi_cell(7.0, 0.55, c(title), align="C")
    pdf.ln(0.3)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(157, 23, 77)
    pdf.cell(7.0, 0.4, c(f"Created by {author} - Amazon KDP Print Edition"), align="C", ln=1)
    for idx, pg in enumerate(pages_data):
        pdf.add_page()
        pdf.set_draw_color(180, 180, 180)
        pdf.set_line_width(0.02)
        pdf.rect(0.625, 0.625, 7.25, 9.75, "D")
        art_prompt = urllib.request.quote(pg.get("art_prompt", title))
        style_tag = "clean black and white coloring book line art white background no shading" if "Coloring" in book_kind else "children storybook pastel watercolor illustration"
        img_url = f"https://pollinations.ai{art_prompt}%20{urllib.request.quote(style_tag)}?width=800&height=950&nologo=true&seed={1000 + idx}"
        try:
            tmp_img = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
            urllib.request.urlretrieve(img_url, tmp_img.name)
            pdf.image(tmp_img.name, x=0.85, y=0.85, w=6.8, h=7.8)
            os.remove(tmp_img.name)
        except Exception:
            pass
        pdf.set_xy(0.85, 8.85)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(26, 26, 46)
        pdf.multi_cell(6.8, 0.32, c(pg.get("caption", f"Page {idx+1}")), align="C")
        if "Coloring" in book_kind:
            pdf.add_page()
            pdf.set_xy(0.85, 5.2)
            pdf.set_font("Helvetica", "I", 9)
            pdf.set_text_color(180, 180, 180)
            pdf.cell(6.8, 0.3, "Blank reverse page - prevents marker bleed-through (Amazon KDP Standard)", align="C")
    return bytes(pdf.output())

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

HERO = '<div class="hero-card"><svg class="cookie-mascot" width="74" height="74" viewBox="0 0 140 140"><path d="M32 72 Q12 58 16 42" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="16" cy="41" r="5" fill="#78350f"/><path d="M108 72 Q126 84 122 98" stroke="#78350f" stroke-width="6" stroke-linecap="round" fill="none"/><circle cx="122" cy="99" r="5" fill="#78350f"/><path d="M55 106 L52 128 L42 128 M85 106 L88 128 L98 128" stroke="#78350f" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="70" cy="70" r="42" fill="#d99b52" stroke="#92400e" stroke-width="4"/><circle cx="70" cy="70" r="37" fill="#e6b16a"/><circle cx="48" cy="52" r="4.5" fill="#451a03"/><circle cx="92" cy="50" r="4" fill="#451a03"/><circle cx="46" cy="84" r="4" fill="#451a03"/><circle cx="93" cy="82" r="4.5" fill="#451a03"/><circle class="cookie-eye" cx="57" cy="66" r="4.5" fill="#000"/><circle class="cookie-eye" cx="83" cy="66" r="4.5" fill="#000"/><ellipse cx="49" cy="74" rx="5" ry="3" fill="#f472b6"/><ellipse cx="91" cy="74" rx="5" ry="3" fill="#f472b6"/><path d="M58 77 Q70 90 82 77" stroke="#451a03" stroke-width="4" stroke-linecap="round" fill="none"/></svg><div><div style="font-size:1.4rem;font-weight:900;color:#000;">Hey bestie, I\'m Cookie! 🍪☁️✨</div><div style="font-size:0.95rem;color:#000;font-weight:700;">Per-Tab Memory • Objective MCQ Mocks • Awwwards 3D Web + QR Menus • Viral POV Reels • Games, KDP Books & Cozy House</div></div></div>'
st.markdown(HERO, unsafe_allow_html=True)

TABS = ["💗 1. Chat & Tutor", "☕ 2. Own-Server Web & Apps", "🩶 3. Free Video & Reel Studio", "💜 4. Roblox & Code Lab", "🎨 5. Coloring Books & Novels", "📅 6. Business Calendar", "💼 7. Studio Aura Suite"]
nav = st.radio("Workspace", TABS, horizontal=True, label_visibility="collapsed")

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste your Gemini API key...")
    groq_api_key = st.text_input("Groq Ultra-Fast Key (Optional • 500+ tok/s)", type="password", placeholder="gsk_... (free at https://groq.com)")
    model_choice = st.selectbox("Speed Model", ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-3-flash-preview"), index=0)

    with st.expander("🌐 Own Domain & Built-In Server"):
        custom_domain = st.text_input("Your Custom Domain / Tunnel URL", value="http://localhost:8505", placeholder="https://yourdomain.com")
        st.success(f"🟢 Built-in Web Server Active (Port {SERVER_INFO})") if SERVER_OK else st.warning(f"Server note: {SERVER_INFO}")

    with st.expander("📲 Social Auto-Publisher & Meta APIs"):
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
        st.markdown("### 📅 Tab 6 Memory: Cozy House & Calendar")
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
                        qp = f"Create an objective multiple-choice mock test with {quiz_count} questions on '{quiz_topic or 'Uploaded Study Material'}' ({quiz_diff}). Return ONLY a valid JSON array of objects with keys: 'q', 'options' (array of 4 strings), 'answer_idx' (int 0-3), and 'explanation'."
                        q_contents = [qp] + ([types.Part.from_bytes(data=up_quiz.getvalue(), mime_type=up_quiz.type or "text/plain")] if up_quiz else [])
                        questions = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, q_contents), "json"))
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
                    contents = [f"Mode: {mode}. Reply warmly as Cookie:\n" + "\n".join([f"{x['role']}: {x['content']}" for x in curr_thread["messages"][-8:]])] + ([types.Part.from_bytes(data=up1.getvalue(), mime_type=up1.type or "text/plain")] if up1 else [])
                    reply = gemini_generate_safe(api_key, model_choice, contents)
                    box.markdown(reply)
                    curr_thread["messages"].append({"role": "assistant", "content": reply})
                    save_memory(st.session_state.memory)
                    st.rerun()
                except Exception as e:
                    box.empty()
                    st.error(f"Error: {e}")
elif nav == "☕ 2. Own-Server Web & Apps":
    st.subheader("☕ Awwwards 3D Web, Scroll-Morph & Standalone QR Menu Studio (Tab 2 Memory)")
    m1, m2 = st.columns(2)
    b_name = m1.text_input("Brand / App Name", value="QUINN — Cocktail • Food • Stories")
    b_city = m1.text_input("Target Market / City", value="Ground Floor, 1/6, Opp. Metro Pillar 178, East Patel Nagar, New Delhi")
    b_type = m2.selectbox("Build Type", ("Awwwards 3D Swipe & Scroll-Morph Cafe/Retail QR Ordering Flagship", "Luxury Kinetic MedSpa / Real Estate Flagship + 15s AI Voice/WhatsApp", "Installable VIP Client PWA App", "Enterprise Revenue & Workflow Portal"))
    b_theme = m2.selectbox("Animation & Color Theme", ("Higgsfield Studio 3D Product Renders + Reactive Lighting", "Warm Mocha, Latte & Gold (GSAP 3D Scroll & Swipe)", "Noir Obsidian, Gallery Ivory & Liquid Champagne Gold", "Botanical Emerald, Alabaster & Champagne Gold"))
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
            st.info("☁️🍪 Cookie is engineering your Awwwards 3D swipe & scroll-morph flagship...")
            try:
                slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
                p = f"Create an Awwwards-winning, production-ready single-file HTML5+CSS3+JS {b_type} for {b_name} ({b_city}).\nDetails & Menu: {b_info}\nTheme: {b_theme}\n{AWWWARDS_ENGINE_SPEC}\nReturn ONLY raw HTML5 starting with <!DOCTYPE html>."
                contents = [p] + ([types.Part.from_bytes(data=up2.getvalue(), mime_type=up2.type or "text/plain")] if up2 else [])
                html = strip_fences(gemini_generate_safe(api_key, model_choice, contents), "html")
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

    if t2_mem["sites"]:
        cur_site = t2_mem["sites"][t2_mem.get("active_site_idx", 0)]
        sc1, sc2, sc3 = st.columns([0.55, 0.25, 0.20])
        qr_target_url = sc1.text_input("QR Menu Destination URL (Auto-updates QR code)", value=cur_site["live_url"])
        qr_png = make_qr_png_bytes(qr_target_url)
        sc2.image(qr_png, caption=f"Scan QR: {cur_site['brand']}", width=150)
        sc3.download_button("⬇️ Download Standalone QR PNG", data=qr_png, file_name=f"{cur_site['slug']}_QR_Menu.png", mime="image/png", type="primary")
        sc3.download_button("⬇️ Download 3D Site (.html)", data=cur_site["html"], file_name=f"{cur_site['slug']}.html", mime="text/html")
        components.html(cur_site["html"], height=600, scrolling=True)
elif nav == "🩶 3. Free Video & Reel Studio":
    st.subheader("🩶 Viral Reel Preview & 1-Click YouTube Shorts + Instagram Auto-Publisher (Tab 3 Memory)")
    v_mode = st.radio("Studio Mode", ("🎮 Viral Roblox POV & Cafe 9:16 Reel Factory", "📲 Daily Idea Generator & Safe Auto-Publisher", "✨ Free Kinetic Motion-Graphics Video", "📱 Free 9:16 Website Scroll Reel"), horizontal=True)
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
                    ai_p = urllib.request.quote("cute 3D roblox character cozy aesthetic bedroom cinematic lighting" if "Roblox" in pov_niche else "luxury cocktail lounge aesthetic drink pour golden hour")
                    ai_img = f"https://pollinations.ai{ai_p}?width=720&height=720&nologo=true&seed={seed}"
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
        platforms_sel = sc2.multiselect("Platforms", ["Instagram Reels", "YouTube Shorts", "Pinterest Pin"], default=["Instagram Reels", "YouTube Shorts"])
        posts_per_day = sc3.slider("Daily Post Cadence (Safe Limit)", 1, 4, 2)
        custom_hook = st.text_input("Optional Topic Override", placeholder="e.g., Official Eggbound Roblox storyline POV hooks...")
        public_media = st.text_input("Public HTTPS Video/Image URL (Optional)", placeholder="https://...")
        if st.button("Generate Today's Content Pack & Queue Safe Posts 🚀✨", type="primary", use_container_width=True):
            if not api_key:
                st.error("Paste your Gemini API key in the sidebar first!")
            else:
                with st.spinner("🎬 Writing hooks, scripts & queuing safe daily posts..."):
                    try:
                        sp = f"Generate {posts_per_day} high-converting daily posts for '{brand_pillar}'. Topic: '{custom_hook or 'Top trending hook'}'. Return ONLY raw JSON array of objects with keys: 'title', 'video_script_15s', 'caption_with_hashtags'."
                        items = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, sp), "json"))
                        for it in items[:posts_per_day]:
                            for plat in platforms_sel:
                                ok, msg = publish_social_safe(plat, it.get("title", "Post"), f"{it.get('title', '')}\n\n{it.get('caption_with_hashtags', '')}", public_media, ig_biz_id, ig_access_token, pin_board_id, pin_access_token, yt_webhook_url)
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
                    anim_p = f"Create a self-contained 720x1280px HTML5+GSAP 3.12.5 (`https://cloudflare.com`) auto-playing 6-second commercial animation for '{mg_prompt}'. Return ONLY raw HTML starting with <!DOCTYPE html>."
                    scene_html = strip_fences(gemini_generate_safe(api_key, model_choice, anim_p), "html")
                    out_mp4 = os.path.join(VIDEOS_DIR, f"cookie_motion_{int(time.time())}.mp4")
                    ok, msg = render_html_to_mp4(scene_html, out_mp4, width=720, height=1280, scroll_mode=False, duration_ms=6000)
                    if ok:
                        t3_mem["videos"].append({"prompt": f"[Motion MP4] {mg_prompt[:40]}", "path": out_mp4})
                        save_memory(st.session_state.memory)
                        st.rerun()
                    else:
                        st.error(msg)

    for idx_v, v in enumerate(reversed(t3_mem["videos"])):
        st.markdown(f"**🎬 Live Preview: {v['prompt']}**")
        if os.path.exists(v["path"]):
            st.video(v["path"])
            vc1, vc2, vc3, vc4 = st.columns(4)
            with open(v["path"], "rb") as vf:
                vc1.download_button("⬇️ Download MP4", data=vf.read(), file_name=os.path.basename(v["path"]), mime="video/mp4", key=f"dl_{idx_v}_{v['path']}")
            if vc2.button("🚀 Publish to YouTube Shorts", key=f"yt_{idx_v}_{v['path']}", type="primary"):
                with st.spinner("Publishing to Official Eggbound YouTube Shorts..."):
                    ok, msg = publish_social_safe("YouTube Shorts", v["prompt"].replace("[Viral POV 9:16] ", ""), f"{v['prompt']} #roblox #robloxshorts #officialeggbound", v["path"], yt_webhook=yt_webhook_url)
                    st.success(msg) if ok else st.error(msg)
            if vc3.button("📲 Publish to Instagram Reels", key=f"ig_{idx_v}_{v['path']}"):
                with st.spinner("Publishing to Instagram Reels..."):
                    ok, msg = publish_social_safe("Instagram Reels", v["prompt"], f"{v['prompt']} #roblox #robloxreels #officialeggbound", v["path"], ig_id=ig_biz_id, ig_token=ig_access_token)
                    st.success(msg) if ok else st.error(msg)
            if vc4.button("⚡ Publish to BOTH Now", key=f"both_{idx_v}_{v['path']}"):
                with st.spinner("Publishing to BOTH YouTube Shorts & Instagram Reels..."):
                    ok1, msg1 = publish_social_safe("YouTube Shorts", v["prompt"].replace("[Viral POV 9:16] ", ""), f"{v['prompt']} #roblox #robloxshorts #officialeggbound", v["path"], yt_webhook=yt_webhook_url)
                    ok2, msg2 = publish_social_safe("Instagram Reels", v["prompt"], f"{v['prompt']} #roblox #robloxreels #officialeggbound", v["path"], ig_id=ig_biz_id, ig_token=ig_access_token)
                    st.info(f"YouTube: {msg1} | Instagram: {msg2}")
elif nav == "💜 4. Roblox & Code Lab":
    st.subheader("💜 Royal Lavender Lab — Working Software (.zip), AAA 3D Games & Roblox .rbxmx (Tab 4 Memory)")
    lc1, lc2 = st.columns([0.65, 0.35])
    lab_goal = lc1.text_area("Describe the working software, AAA 3D game, or Roblox game:", height=110, placeholder="e.g., Complete Restaurant POS + Inventory + Accounting Software OR 3D Cyberpunk Hoverbike Runner...")
    code_lang = lc2.selectbox("Output Engine", ("🏢 Full Working Multi-File Software Project (.zip Bundle)", "🕹️ Playable AAA 3D WebGL Mobile & PC Game (Three.js PBR + Bloom + Touch/WASD)", "📦 Roblox Studio Direct Import File (.rbxmx — Drag & Drop)", "🎮 Full Roblox Luau Game Architecture (Server + Client + GUI)"))
    up4 = lc2.file_uploader("Upload Script / Spec (Optional)", type=["lua", "luau", "rbxmx", "py", "js", "html", "txt", "png", "pdf"], key="u4")
    if st.button("Generate & Package Working Software / Game ⚡✨", type="primary", use_container_width=True):
        if not api_key or not lab_goal.strip():
            st.error("Paste your API key in the sidebar and enter your concept!")
        else:
            with st.spinner("🕹️🏢 Engineering your complete working software / 3D game..."):
                if "Multi-File Software" in code_lang:
                    sp = f"Build a complete, working multi-file software application for: {lab_goal.strip()}. Return ONLY valid JSON mapping filenames (e.g. 'app.py', 'database.py', 'requirements.txt', 'README.md') to complete runnable code strings."
                    files_dict = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, sp), "json"))
                    zbuf = io.BytesIO()
                    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                        for fname, fcontent in files_dict.items():
                            zf.writestr(fname, str(fcontent))
                    t4_mem["builds"].append({"title": lab_goal.strip()[:36], "type": code_lang, "zip_b64": base64.b64encode(zbuf.getvalue()).decode("utf-8"), "files": list(files_dict.keys()), "output": next(iter(files_dict.values()), "")[:4000]})
                else:
                    if "Playable AAA 3D" in code_lang:
                        sys_inst = f"Build a 100% playable, self-contained HTML5 + Three.js r128 (`https://cloudflare.com`) 3D Mobile & PC game with PBR procedural textures, Web Audio API SFX, PC WASD/Space controls, and Mobile Touch Virtual Joystick. Return ONLY raw HTML starting with <!DOCTYPE html>. Concept: {lab_goal.strip()}"
                    elif ".rbxmx" in code_lang:
                        sys_inst = f"Generate a valid Roblox Studio XML model file (`<roblox version=\"4\">...</roblox>`) with Folder, Script, LocalScript, and ModuleScript inside CDATA. Return ONLY raw XML. Request: {lab_goal.strip()}"
                    else:
                        sys_inst = f"Build complete multi-script Roblox Luau game architecture (ServerScriptService, ReplicatedStorage, StarterPlayerScripts, StarterGui). Request: {lab_goal.strip()}"
                    contents = [sys_inst] + ([types.Part.from_bytes(data=up4.getvalue(), mime_type=up4.type or "text/plain")] if up4 else [])
                    out_txt = gemini_generate_safe(api_key, model_choice, contents)
                    out_txt = strip_fences(out_txt, "xml" if ".rbxmx" in code_lang else ("html" if "Playable AAA 3D" in code_lang else ""))
                    t4_mem["builds"].append({"title": lab_goal.strip()[:36], "type": code_lang, "output": out_txt})
                save_memory(st.session_state.memory)
                st.rerun()

    for idx, item in enumerate(reversed(t4_mem["builds"])):
        with st.expander(f"⚡ {item['type']} — {item['title']}", expanded=(idx == 0)):
            if "zip_b64" in item:
                st.download_button("⬇️ Download Complete Working Software (.zip)", data=base64.b64decode(item["zip_b64"]), file_name=f"cookie_software_{idx}.zip", mime="application/zip", type="primary", key=f"zip_{idx}")
                st.caption(f"Files included: {', '.join(item.get('files', []))}")
                st.code(item["output"], language="python")
            elif "Playable AAA 3D" in item["type"]:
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
    st.subheader("🎨 Mint Matcha Publishing — Amazon KDP 8.5x11 Print PDFs & Word Novels (Tab 5 Memory)")
    book_mode = st.radio("Creative Format", ("🖍️ KDP Coloring Book PDF (8.5x11 Cover + Single-Sided Bleed Pages)", "📖 KDP Children's Story Book PDF (8.5x11 Full-Bleed Illustrated)", "📚 Full-Length Novel Writer (Up to 40 Chapters • Word .docx)"), horizontal=True)
    bc1, bc2 = st.columns([0.72, 0.28])
    book_topic = bc1.text_area("Book Premise & Outline", height=90, value="Enchanted Parisian Tea Shop & Cloud Kittens" if "Coloring" in book_mode else "Title: The Bratva's Vow — Dark mafia romance trilogy, slow burn, possessive anti-hero, fierce heroine")
    author_name = bc2.text_input("Author Name", value="Priyanka Duggal")
    page_count = bc2.slider("Pages / Chapters", 2, 40, 4 if "Coloring" in book_mode or "Story" in book_mode else 20)
    if st.button("Create & Render Full Book ✨📚", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your Gemini API key in the sidebar first!")
        else:
            with st.spinner("📚 Generating Amazon KDP print pages, cover & layout..."):
                if "Novel" in book_mode:
                    full_chapters = []
                    for start_ch in range(1, page_count + 1, 5):
                        end_ch = min(start_ch + 4, page_count)
                        prev = full_chapters[-1][-1200:] if full_chapters else "Start of novel."
                        np = f"Write Chapters {start_ch} to {end_ch} of {page_count} in rich prose (800+ words/ch) for:\n{book_topic}\nContext: {prev}"
                        full_chapters.append(gemini_generate_safe(api_key, model_choice, np))
                    t5_mem["books"].append({"title": f"Novel ({page_count} Ch): {book_topic[:40]}", "kind": "novel", "content": "\n\n".join(full_chapters)})
                else:
                    kp = f"Create {page_count} illustrated page prompts for '{book_topic}'. Return ONLY raw JSON array of objects with keys 'caption' and 'art_prompt'."
                    pages_data = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, kp), "json"))
                    pdf_bytes = build_kdp_book_pdf(book_topic[:55], author_name, book_mode, pages_data)
                    t5_mem["books"].append({"title": f"KDP Print PDF: {book_topic[:42]}", "kind": "kdp_pdf", "pdf_b64": base64.b64encode(pdf_bytes).decode("utf-8")})
                save_memory(st.session_state.memory)
                st.rerun()
    for idx, bk in enumerate(reversed(t5_mem["books"])):
        with st.expander(f"📖 {bk['title']}", expanded=(idx == 0)):
            if bk["kind"] == "kdp_pdf":
                pdf_raw = base64.b64decode(bk["pdf_b64"])
                st.download_button("⬇️ Download Amazon KDP 8.5x11 Print PDF", data=pdf_raw, file_name=f"KDP_Print_{idx}.pdf", mime="application/pdf", type="primary", key=f"kdp_{idx}")
                components.html(f'<iframe src="data:application/pdf;base64,{bk["pdf_b64"]}" width="100%" height="560" style="border:none;border-radius:14px;"></iframe>', height=570)
            else:
                st.download_button("⬇️ Download Novel (.docx)", data=novel_to_docx_bytes(bk["title"], bk["content"]), file_name=f"novel_{idx}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", key=f"nv_{idx}")
                st.markdown(bk["content"][:5000])
elif nav == "📅 6. Business Calendar":
    st.subheader("🌸 Pihu's 3D Luxury Villa • Pastel Pink Porsche GT3 RS & Business Calendar (Tab 6 Memory)")
    house = t6_mem.setdefault("house", {"wall": "#fbcfe8", "outfit": "#ec4899", "porsche": True, "water": 4, "move": 15, "focus": 45, "read": 10, "action": "Chill on Rug"})
    hc1, hc2 = st.columns([0.62, 0.38])
    with hc1:
        rt1, rt2, rt3, rt4 = st.columns(4)
        room_view = rt1.selectbox("Room View", ("Today (Full House)", "Closet & Outfit", "Porsche GT3 RS", "Cozy Desk"))
        wall_pick = rt2.selectbox("Wall Glow", ("Warm Blush Fairy Lights", "Lavender Sunset", "Vanilla Cream"))
        outfit_pick = rt3.selectbox("Pink Outfit", ("Pastel Pink Couture Dress", "Cute Pink Hoodie & Skirt", "CEO Pink Blazer Set"))
        porsche_parked = rt4.toggle("Porsche GT3 RS", value=house.get("porsche", True))
        house["wall"] = "#f9a8d4" if "Blush" in wall_pick else ("#d8b4fe" if "Lavender" in wall_pick else "#fde68a")
        house["outfit"] = "#f472b6" if "Couture" in outfit_pick else ("#fb7185" if "Hoodie" in outfit_pick else "#db2777")
        house["porsche"] = porsche_parked
        save_memory(st.session_state.memory)

        act_c1, act_c2, act_c3, act_c4 = st.columns(4)
        if act_c1.button("🚶‍♀️ Walk & Chill", use_container_width=True):
            house["action"] = "Chill on Rug"
            save_memory(st.session_state.memory)
            st.rerun()
        if act_c2.button("😴 Sleep in Bed", use_container_width=True):
            house["action"] = "Sleeping peacefully in bed"
            save_memory(st.session_state.memory)
            st.rerun()
        if act_c3.button("💻 Work at Desk", use_container_width=True):
            house["action"] = "Working at vanity desk"
            save_memory(st.session_state.memory)
            st.rerun()
        if act_c4.button("🏎️ Pose by GT3 RS", use_container_width=True):
            house["action"] = "Posing beside Porsche GT3 RS"
            save_memory(st.session_state.memory)
            st.rerun()

        action_state = house.get("action", "Chill on Rug")
                three_house_html = f"""<!DOCTYPE html><html><head><style>
        *{{margin:0;padding:0;box-sizing:border-box;font-family:'Segoe UI',sans-serif}}
        body{{background:#140b10;height:435px;overflow:hidden;border-radius:24px;position:relative;color:#fff}}
        #hud{{position:absolute;top:14px;left:16px;background:rgba(20,11,16,0.82);backdrop-filter:blur(12px);padding:8px 16px;border-radius:16px;border:1px solid rgba(244,114,182,0.5);z-index:10;pointer-events:none}}
        #pills{{position:absolute;bottom:12px;left:50%;transform:translateX(-50%);display:flex;gap:8px;background:rgba(20,11,16,0.88);backdrop-filter:blur(12px);padding:6px 14px;border-radius:99px;border:1px solid rgba(244,114,182,0.45);font-size:11px;font-weight:800;white-space:nowrap;z-index:10;pointer-events:none}}
        .pill{{padding:4px 10px;border-radius:99px;background:rgba(255,255,255,0.1);color:#fbcfe8}}
        .pill.active{{background:linear-gradient(90deg,#ec4899,#f472b6);color:#fff}}
        </style></head><body>
        <div id="hud"><div style="font-weight:900;font-size:15px;">Pihu's 3D Luxury Villa ✨</div><div style="font-size:11px;color:#fbcfe8;">{outfit_pick} • {action_state} • Drag to Orbit • Scroll to Zoom</div></div>
        <div id="pills"><span class="pill active">🏠 {room_view.split()[0]}</span><span class="pill">👗 {outfit_pick.split()[0]} Pink</span><span class="pill">🏎️ {'Porsche GT3 RS Showroom' if porsche_parked else 'Garage Open'}</span><span class="pill">💧 {house['water']}/8</span><span class="pill">💻 {house['focus']}m</span></div>
        <script>
        (function(){{
          const s1=document.createElement('script');
          s1.src='https://cdn.jsdelivr.'+'net/npm/three@0.128.0/build/three.min.js';
          s1.onload=()=>{{
            const s2=document.createElement('script');
            s2.src='https://cdn.jsdelivr.'+'net/npm/three@0.128.0/examples/js/controls/OrbitControls.js';
            s2.onload=()=>launchVilla();
            document.head.appendChild(s2);
          }};
          document.head.appendChild(s1);
        }})();

        function makeWoodTex(){{
          const c=document.createElement('canvas');c.width=256;c.height=256;const x=c.getContext('2d');
          x.fillStyle='#a8744f';x.fillRect(0,0,256,256);
          for(let i=0;i<8;i++){{x.fillStyle=i%2?'rgba(90,52,28,0.2)':'rgba(255,220,190,0.09)';x.fillRect(0,i*32,256,30);}}
          const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(4,4);return t;
        }}
        function makeMarbleTex(){{
          const c=document.createElement('canvas');c.width=256;c.height=256;const x=c.getContext('2d');
          x.fillStyle='#1c1d24';x.fillRect(0,0,256,256);
          x.strokeStyle='rgba(244,114,182,0.22)';x.lineWidth=2;
          for(let i=0;i<7;i++){{x.beginPath();x.moveTo(0,i*40);x.bezierCurveTo(90,i*40+24,170,i*40-24,256,i*40+12);x.stroke();}}
          const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(3,3);return t;
        }}

        function launchVilla(){{
          const scene=new THREE.Scene();scene.fog=new THREE.FogExp2(0x140b10,0.018);
          const camera=new THREE.PerspectiveCamera(30,window.innerWidth/window.innerHeight,0.1,100);
          const rv="{room_view}";
          if(rv.includes("Closet"))camera.position.set(1.5,4.2,6.4);
          else if(rv.includes("Porsche"))camera.position.set(9.4,3.4,7.4);
          else if(rv.includes("Desk"))camera.position.set(3.2,4.6,4.8);
          else camera.position.set(13.0,9.0,13.0);

          const renderer=new THREE.WebGLRenderer({{antialias:true}});
          renderer.setSize(window.innerWidth,window.innerHeight);
          renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
          renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
          renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.26;
          document.body.appendChild(renderer.domElement);

          const controls=new THREE.OrbitControls(camera,renderer.domElement);
          controls.target.set(0.4,1.1,0);controls.enableDamping=true;controls.maxPolarAngle=Math.PI/2.05;controls.minDistance=4;controls.maxDistance=22;

          scene.add(new THREE.HemisphereLight(0xffe4f0,0x2a1620,0.95));
          const sun=new THREE.DirectionalLight(0xfff6fa,1.25);sun.position.set(-8,15,10);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);scene.add(sun);
          const fairyLight=new THREE.PointLight(0xffa6d2,1.6,15);fairyLight.position.set(-2.6,3.8,-1.5);scene.add(fairyLight);
          const carSpot=new THREE.SpotLight(0xffffff,2.2,16,0.52,0.38);carSpot.position.set(3.4,6.4,2.0);carSpot.target.position.set(3.4,0.3,0.3);scene.add(carSpot);scene.add(carSpot.target);

          const plinth=new THREE.Mesh(new THREE.BoxGeometry(11.6,0.45,7.2),new THREE.MeshStandardMaterial({{color:0x26141d,roughness:0.6}}));
          plinth.position.set(0.3,-0.22,0);plinth.receiveShadow=true;scene.add(plinth);
          const woodFloor=new THREE.Mesh(new THREE.BoxGeometry(6.4,0.12,6.8),new THREE.MeshStandardMaterial({{map:makeWoodTex(),roughness:0.35}}));
          woodFloor.position.set(-2.2,0.06,0);woodFloor.receiveShadow=true;scene.add(woodFloor);
          const marbleFloor=new THREE.Mesh(new THREE.BoxGeometry(4.8,0.12,6.8),new THREE.MeshStandardMaterial({{map:makeMarbleTex(),roughness:0.12,metalness:0.45}}));
          marbleFloor.position.set(3.4,0.06,0);marbleFloor.receiveShadow=true;scene.add(marbleFloor);

          const wallMat=new THREE.MeshStandardMaterial({{color:"{house['wall']}",roughness:0.65}});
          const wBack=new THREE.Mesh(new THREE.BoxGeometry(11.2,4.2,0.22),wallMat);wBack.position.set(0.3,2.15,-3.3);wBack.receiveShadow=true;scene.add(wBack);
          const wLeft=new THREE.Mesh(new THREE.BoxGeometry(0.22,4.2,6.8),wallMat);wLeft.position.set(-5.3,2.15,0);wLeft.receiveShadow=true;scene.add(wLeft);
          const glassWall=new THREE.Mesh(new THREE.BoxGeometry(0.08,4.0,6.6),new THREE.MeshPhysicalMaterial({{color:0xfce7f3,transparent:true,opacity:0.22,roughness:0.04}}));
          glassWall.position.set(1.0,2.05,0);scene.add(glassWall);

          // Crystal Chandelier + Sunlit Arched Window + Pastel Bookshelf
          const chand=new THREE.Group();chand.position.set(-2.2,3.95,0.2);
          const ring=new THREE.Mesh(new THREE.TorusGeometry(0.55,0.03,12,32),new THREE.MeshStandardMaterial({{color:0xfbbf24,metalness:0.9,roughness:0.15}}));ring.rotation.x=Math.PI/2;chand.add(ring);
          for(let a=0;a<8;a++){{const ang=a*Math.PI/4;const drop=new THREE.Mesh(new THREE.OctahedronGeometry(0.07,0),new THREE.MeshBasicMaterial({{color:0xfef9c3}}));drop.position.set(Math.cos(ang)*0.55,-0.12,Math.sin(ang)*0.55);chand.add(drop);}}
          scene.add(chand);

          const winFrame=new THREE.Mesh(new THREE.BoxGeometry(0.1,2.2,1.6),new THREE.MeshStandardMaterial({{color:0xffffff}}));winFrame.position.set(-5.16,2.2,1.2);scene.add(winFrame);
          const winGlass=new THREE.Mesh(new THREE.BoxGeometry(0.12,2.0,1.4),new THREE.MeshBasicMaterial({{color:0xfde68a}}));winGlass.position.set(-5.15,2.2,1.2);scene.add(winGlass);

          for(let i=-4.9;i<=0.7;i+=0.52){{const b=new THREE.Mesh(new THREE.SphereGeometry(0.065,12,12),new THREE.MeshBasicMaterial({{color:0xfef08a}}));b.position.set(i,3.9,-3.14);scene.add(b);}}
          const mirrorFrame=new THREE.Mesh(new THREE.CylinderGeometry(0.72,0.72,0.06,36),new THREE.MeshStandardMaterial({{color:0xfbbf24,metalness:0.85,roughness:0.2}}));mirrorFrame.rotation.x=Math.PI/2;mirrorFrame.position.set(-4.3,2.1,-3.16);scene.add(mirrorFrame);
          const mirrorGlass=new THREE.Mesh(new THREE.CylinderGeometry(0.64,0.64,0.07,36),new THREE.MeshStandardMaterial({{color:0xe0f2fe,metalness:0.95,roughness:0.05}}));mirrorGlass.rotation.x=Math.PI/2;mirrorGlass.position.set(-4.3,2.1,-3.15);scene.add(mirrorGlass);

          const rug=new THREE.Mesh(new THREE.CylinderGeometry(1.7,1.7,0.04,40),new THREE.MeshStandardMaterial({{color:0xfbcfe8,roughness:0.95}}));rug.position.set(-2.0,0.13,0.7);rug.receiveShadow=true;scene.add(rug);
          const bedFrame=new THREE.Mesh(new THREE.BoxGeometry(2.5,0.45,1.85),new THREE.MeshStandardMaterial({{color:0xffffff,roughness:0.4}}));bedFrame.position.set(-3.6,0.34,-2.1);bedFrame.castShadow=true;scene.add(bedFrame);
          const headboard=new THREE.Mesh(new THREE.BoxGeometry(0.16,1.2,1.9),new THREE.MeshStandardMaterial({{color:0xf472b6,roughness:0.6}}));headboard.position.set(-4.82,0.75,-2.1);scene.add(headboard);
          const duvet=new THREE.Mesh(new THREE.BoxGeometry(1.85,0.48,1.88),new THREE.MeshStandardMaterial({{color:0xf472b6,roughness:0.75}}));duvet.position.set(-3.25,0.36,-2.1);scene.add(duvet);
          [-2.55,-1.65].forEach(pz=>{{const pil=new THREE.Mesh(new THREE.SphereGeometry(0.32,16,12),new THREE.MeshStandardMaterial({{color:0xffe4e6}}));pil.scale.set(0.8,0.45,1.3);pil.position.set(-4.45,0.65,pz);scene.add(pil);}});

          const desk=new THREE.Mesh(new THREE.BoxGeometry(1.75,0.1,0.88),new THREE.MeshStandardMaterial({{color:0xfef3c7}}));desk.position.set(-0.4,1.05,-2.68);desk.castShadow=true;scene.add(desk);
          [[-1.15,-3.0],[0.35,-3.0],[-1.15,-2.35],[0.35,-2.35]].forEach(l=>{{const leg=new THREE.Mesh(new THREE.CylinderGeometry(0.035,0.035,0.92,10),new THREE.MeshStandardMaterial({{color:0xfbbf24,metalness:0.8}}));leg.position.set(l[0],0.58,l[1]);scene.add(leg);}});
          const mac=new THREE.Mesh(new THREE.BoxGeometry(0.6,0.4,0.03),new THREE.MeshStandardMaterial({{color:0xf472b6,emissive:0x9d174d,emissiveIntensity:0.4}}));mac.position.set(-0.4,1.3,-2.72);scene.add(mac);
                    const pihu=new THREE.Group();
          const skin=new THREE.MeshStandardMaterial({{color:0xffdbac,roughness:0.35}});
          const dress=new THREE.MeshStandardMaterial({{color:"{house['outfit']}",roughness:0.35}});
          const hair=new THREE.MeshStandardMaterial({{color:0x1f110b,roughness:0.45}});
          [-0.085,0.085].forEach(lx=>{{
            const leg=new THREE.Mesh(new THREE.CylinderGeometry(0.052,0.042,0.48,14),skin);leg.position.set(lx,0.28,0);pihu.add(leg);
            const shoe=new THREE.Mesh(new THREE.SphereGeometry(0.072,14,14),new THREE.MeshStandardMaterial({{color:0xffffff}}));shoe.scale.set(0.9,0.6,1.5);shoe.position.set(lx,0.06,0.03);pihu.add(shoe);
          }});
          const skirt=new THREE.Mesh(new THREE.ConeGeometry(0.36,0.48,28),dress);skirt.position.y=0.66;skirt.castShadow=true;pihu.add(skirt);
          const bodice=new THREE.Mesh(new THREE.CylinderGeometry(0.14,0.17,0.38,18),dress);bodice.position.y=0.98;bodice.castShadow=true;pihu.add(bodice);
          const head=new THREE.Mesh(new THREE.SphereGeometry(0.24,32,32),skin);head.position.y=1.38;head.castShadow=true;pihu.add(head);
          const hairCap=new THREE.Mesh(new THREE.SphereGeometry(0.255,32,32),hair);hairCap.position.set(0,1.42,-0.03);pihu.add(hairCap);
          const hairFlow=new THREE.Mesh(new THREE.CylinderGeometry(0.24,0.30,0.78,24),hair);hairFlow.position.set(0,1.10,-0.09);pihu.add(hairFlow);
          [-0.08,0.08].forEach(ex=>{{
            const eye=new THREE.Mesh(new THREE.SphereGeometry(0.032,12,12),new THREE.MeshBasicMaterial({{color:0x111827}}));eye.position.set(ex,1.39,0.22);pihu.add(eye);
            const glint=new THREE.Mesh(new THREE.SphereGeometry(0.011,8,8),new THREE.MeshBasicMaterial({{color:0xffffff}}));glint.position.set(ex+0.01,1.40,0.245);pihu.add(glint);
            const blush=new THREE.Mesh(new THREE.SphereGeometry(0.035,10,10),new THREE.MeshBasicMaterial({{color:0xf472b6,transparent:true,opacity:0.55}}));blush.scale.set(1.2,0.6,0.3);blush.position.set(ex*1.6,1.33,0.21);pihu.add(blush);
          }});
          const armL=new THREE.Mesh(new THREE.CylinderGeometry(0.042,0.038,0.42,12),skin);armL.position.set(-0.21,0.96,0.02);armL.rotation.z=0.18;pihu.add(armL);
          const armR=new THREE.Mesh(new THREE.CylinderGeometry(0.042,0.038,0.42,12),skin);armR.position.set(0.21,0.96,0.02);armR.rotation.z=-0.18;pihu.add(armR);

          const act="{action_state}";
          let sleeping=false;
          if(act.includes("Sleeping")){{pihu.position.set(-3.5,0.72,-2.1);pihu.rotation.z=Math.PI/2;pihu.rotation.y=Math.PI/2;sleeping=true;}}
          else if(act.includes("desk")){{pihu.position.set(-0.4,0.12,-2.05);pihu.rotation.y=Math.PI;}}
          else if(act.includes("Porsche")){{pihu.position.set(1.7,0.12,1.5);pihu.rotation.y=1.1;armR.rotation.z=-2.3;}}
          else{{pihu.position.set(-2.0,0.12,0.7);pihu.rotation.y=0.35;}}
          scene.add(pihu);

          if({str(porsche_parked).lower()}){{
            const gt3=new THREE.Group();gt3.position.set(3.45,0.12,0.25);gt3.rotation.y=-0.22;
            const pinkPaint=new THREE.MeshPhysicalMaterial({{color:0xf9a8d4,metalness:0.38,roughness:0.09,clearcoat:1.0,clearcoatRoughness:0.04}});
            const carbonMat=new THREE.MeshStandardMaterial({{color:0x111827,metalness:0.65,roughness:0.25}});
            const shape=new THREE.Shape();
            shape.moveTo(-1.88,0.16);
            shape.quadraticCurveTo(-1.95,0.50,-1.56,0.58);
            shape.lineTo(-0.92,0.62);
            shape.quadraticCurveTo(-0.34,1.05,0.34,1.00);
            shape.quadraticCurveTo(0.88,0.64,1.65,0.52);
            shape.quadraticCurveTo(1.96,0.44,1.94,0.18);
            shape.lineTo(1.84,0.12);shape.lineTo(-1.80,0.12);shape.closePath();

            const bodyGeo=new THREE.ExtrudeGeometry(shape,{{steps:3,depth:1.30,bevelEnabled:true,bevelThickness:0.16,bevelSize:0.12,bevelSegments:10}});
            bodyGeo.center();
            const bodyMesh=new THREE.Mesh(bodyGeo,pinkPaint);bodyMesh.position.y=0.58;bodyMesh.castShadow=true;gt3.add(bodyMesh);

            // GT3 RS Hood NACA Vents & Side Intake Scoops
            [-0.28,0.28].forEach(vz=>{{const vent=new THREE.Mesh(new THREE.BoxGeometry(0.32,0.03,0.18),carbonMat);vent.position.set(1.25,0.58,vz);vent.rotation.z=-0.22;gt3.add(vent);}});
            [-0.76,0.76].forEach(fz=>{{
              const fender=new THREE.Mesh(new THREE.SphereGeometry(0.48,20,16),pinkPaint);fender.scale.set(1.45,0.65,0.42);fender.position.set(-1.12,0.44,fz);gt3.add(fender);
              const scoop=new THREE.Mesh(new THREE.BoxGeometry(0.34,0.22,0.06),carbonMat);scoop.position.set(-0.68,0.42,fz);gt3.add(scoop);
            }});
            const splitter=new THREE.Mesh(new THREE.BoxGeometry(0.45,0.05,1.56),carbonMat);splitter.position.set(1.84,0.18,0);gt3.add(splitter);

            const glassRoof=new THREE.Mesh(new THREE.SphereGeometry(0.68,28,20),new THREE.MeshPhysicalMaterial({{color:0x0f172a,metalness:0.2,roughness:0.04,clearcoat:1.0}}));
            glassRoof.scale.set(1.38,0.52,0.92);glassRoof.position.set(-0.08,0.88,0);gt3.add(glassRoof);

            const wingBlade=new THREE.Mesh(new THREE.BoxGeometry(0.40,0.05,1.54),carbonMat);wingBlade.position.set(-1.70,1.16,0);wingBlade.rotation.z=0.09;gt3.add(wingBlade);
            [-0.77,0.77].forEach(ez=>{{const ep=new THREE.Mesh(new THREE.BoxGeometry(0.46,0.24,0.04),pinkPaint);ep.position.set(-1.70,1.16,ez);gt3.add(ep);}});
            [-0.42,0.42].forEach(sz=>{{const pylon=new THREE.Mesh(new THREE.BoxGeometry(0.08,0.36,0.05),carbonMat);pylon.position.set(-1.64,0.96,sz);gt3.add(pylon);}});

            [-0.48,0.48].forEach(hz=>{{
              const hl=new THREE.Mesh(new THREE.SphereGeometry(0.11,16,16),new THREE.MeshBasicMaterial({{color:0xfef9c3}}));
              hl.scale.set(1.35,0.72,0.9);hl.position.set(1.80,0.54,hz);gt3.add(hl);
            }});
            const tailBar=new THREE.Mesh(new THREE.BoxGeometry(0.05,0.05,1.36),new THREE.MeshBasicMaterial({{color:0xf43f5e}}));
            tailBar.position.set(-1.92,0.62,0);gt3.add(tailBar);

            const wheels=[[-1.12,0.29,0.74],[1.15,0.29,0.74],[-1.12,0.29,-0.74],[1.15,0.29,-0.74]];
            wheels.forEach(w=>{{
              const tire=new THREE.Mesh(new THREE.CylinderGeometry(0.31,0.31,0.25,32),new THREE.MeshStandardMaterial({{color:0x090d16,roughness:0.42}}));
              tire.rotation.x=Math.PI/2;tire.position.set(...w);gt3.add(tire);
              const rim=new THREE.Mesh(new THREE.CylinderGeometry(0.21,0.21,0.26,24),new THREE.MeshStandardMaterial({{color:0x475569,metalness:0.9,roughness:0.15}}));
              rim.rotation.x=Math.PI/2;rim.position.set(...w);gt3.add(rim);
              const caliper=new THREE.Mesh(new THREE.BoxGeometry(0.11,0.14,0.27),new THREE.MeshBasicMaterial({{color:0xec4899}}));
              caliper.position.set(w[0]+0.06,w[1]+0.05,w[2]);gt3.add(caliper);
              const lock=new THREE.Mesh(new THREE.CylinderGeometry(0.06,0.06,0.28,12),new THREE.MeshBasicMaterial({{color:0xf472b6}}));
              lock.rotation.x=Math.PI/2;lock.position.set(...w);gt3.add(lock);
            }});
            scene.add(gt3);
          }}

          function loop(){{
            requestAnimationFrame(loop);
            controls.update();
            chand.rotation.y+=0.004;
            if(!sleeping)pihu.position.y=0.12+Math.abs(Math.sin(Date.now()*0.0045))*0.04;
            renderer.render(scene,camera);
          }}
          loop();
        }}
        </script></body></html>"""
        components.html(three_house_html, height=440, scrolling=False)
    with hc2:
        st.markdown("### 💧 Cozy Daily Trackers")
        house["water"] = st.slider("Water Glasses 💧", 0, 8, house.get("water", 4))
        house["move"] = st.slider("Move (mins) 🩰", 0, 90, house.get("move", 15), step=5)
        house["focus"] = st.slider("Focus (mins) 💻", 0, 180, house.get("focus", 45), step=15)
        house["read"] = st.slider("Read (pages) 📖", 0, 50, house.get("read", 10))
        save_memory(st.session_state.memory)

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
    st.subheader("💼 Studio Aura Suite — Live Meta Ad Library API Filter, AI Portals, Invoices & Leads (Tab 7 Memory)")
    tool = st.radio("Choose Tool", ("🔍 Live Meta Ad Library API Lead Filter", "🚀 Daily 10-Pitch Co-Pilot", "🎙️ 15s AI Voice + Enterprise Portal", "🧾 Invoice & Signature", "🎯 Direct Lead Generator"), horizontal=True)
    if "Meta Ad Library API" in tool:
        mc1, mc2, mc3 = st.columns([0.3, 0.45, 0.25])
        ad_country = mc1.selectbox("Country", ("GB", "US", "TR", "IN", "AE"), index=0)
        ad_kw = mc2.text_input("Exact Niche Keyword", value="aesthetic clinic")
        ad_limit = mc3.slider("Max Ads", 5, 25, 10)
        if st.button("🔍 Fetch & Filter Exact Active Meta Ad Leads", type="primary", use_container_width=True):
            if not ig_access_token:
                st.error("Paste your Meta Graph Access Token in the left sidebar under Social Auto-Publisher & Meta APIs first!")
            else:
                import requests
                with st.spinner(f"Querying Meta Ad Library API for '{ad_kw}' in {ad_country}..."):
                    try:
                        r = requests.get("https://facebook.com", params={"access_token": ig_access_token, "search_terms": ad_kw, "ad_reached_countries": json.dumps([ad_country]), "ad_active_status": "ACTIVE", "fields": "id,page_name,page_id,ad_creative_bodies,ad_snapshot_url", "limit": ad_limit}, timeout=25)
                        r.raise_for_status()
                        t7_mem["last_leads"] = json.dumps(r.json().get("data", []), indent=2)
                        save_memory(st.session_state.memory)
                    except Exception as e:
                        st.error(f"Meta API note: {e}")
        if t7_mem.get("last_leads"):
            st.code(t7_mem["last_leads"], language="json")
    elif "Daily 10-Pitch" in tool:
        prospect_raw = st.text_area("Paste Up to 10 Prospects (1 per line: Founder | Company | City | Note)", height=130, value="Joseph C. | dr LASER | Santa Monica, CA | Active Meta ads, needs sub-15s AI Voice\nAlex Rosman | Metrostudio | Miami, FL | 50/50 white-label agency split\nArvind | Axvionel Digital | Delhi NCR | 50/50 white-label clinic agency split")
        pitch_angle = st.selectbox("Offer Angle", ("White-Label Agency Partner (50/50 Split)", "Direct Clinic/Founder Permission Hook (Custom Prototype + 15s AI Voice)", "₹50L+ Custom Enterprise Software & Workflow OS"))
        if st.button("Generate 10 Personalized Pitches ⚡✨", type="primary", use_container_width=True) and api_key:
            pp = f"Write short, natural permission-first WhatsApp/LinkedIn pitches (<60 words) for Studio Aura (`https://vercel.app`) under '{pitch_angle}' for:\n{prospect_raw}\nReturn ONLY JSON array with keys 'prospect' and 'message'."
            t7_mem["pitches"] = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, pp), "json"))
            save_memory(st.session_state.memory)
            st.rerun()
        for idx, pt in enumerate(t7_mem.get("pitches", [])):
            st.markdown(f"**#{idx+1} — {pt.get('prospect', 'Prospect')}**")
            st.code(pt.get("message", ""))
    elif "AI Voice" in tool:
        c_brand = st.text_input("Client Brand", value="Harley Street Aesthetics")
        c_scope = st.selectbox("Package", ("Tier 02: 15s AI Voice + WhatsApp ($6,500)", "Tier 03: Enterprise OS ($18,000+)"))
        if st.button("Generate Live Voice + Booking Portal ⚡✨", type="primary", use_container_width=True) and api_key:
            ap = f"Build a standalone dark-luxury HTML5 portal for '{c_brand}' ({c_scope}) with native Web Speech API voice concierge + 15s lead simulator + consultation modal. {AWWWARDS_ENGINE_SPEC} Return ONLY raw HTML starting with <!DOCTYPE html>."
            p_html = strip_fences(gemini_generate_safe(api_key, model_choice, ap), "html")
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
            t7_mem["last_leads"] = gemini_generate_safe(api_key, model_choice, f"Create a markdown table of 20 real owner-operated {niche} in {region} with direct founder/CEO names and mobile/WhatsApp contact paths.")
            save_memory(st.session_state.memory)
        if t7_mem.get("last_leads"):
            st.markdown(t7_mem["last_leads"])

