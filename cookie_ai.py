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
1. Load GSAP 3.12.5, ScrollTrigger, and Lenis and sync Lenis with ScrollTrigger.
2. Build an interactive 3D swipeable stage ("01 / 05") with spring physics, reactive ambient background lighting, giant backdrop display typography, 3D mouse-tilt centerpiece product renders, and a frosted-glass Quick Customize panel.
3. Generate bespoke 3D studio product renders inside <img> tags via https://pollinations.ai{URL_ENCODED_3D_STUDIO_PROMPT}?width=900&height=1100&nologo=true&seed={UNIQUE_INT} with zero stock photos.
4. Include working slide-out WhatsApp order carts (https://wa.me...), Web Speech API voice concierges, and instant booking modals.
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

def strip_fences(txt, lang=""):
    fence = "`" * 3
    pat = rf"^{fence}{lang}\s*|\s*{fence}$"
    return re.sub(pat, "", txt, flags=re.MULTILINE).strip()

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
def render_html_to_mp4(html_code, out_path, width=720, height=1280, scroll_mode=True, duration_ms=6000):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "Playwright not installed."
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
                return False, "Instagram media container failed."
            time.sleep(15)
            r2 = requests.post(f"https://facebook.com{ig_id}/media_publish", data={"creation_id": cid, "access_token": ig_token}, timeout=30)
            r2.raise_for_status()
            return True, f"Published Reel to Instagram ({cid})"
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

def build_aura_invoice_pdf(clinic, person, email, domain, tier, price, pay_link, sig_text):
    from fpdf import FPDF
    c = lambda t: str(t or "").replace("—", "-").replace("•", "-").encode("latin-1", "replace").decode("latin-1")
    pdf = FPDF("P", "mm", "A4")
    pdf.add_page()
    pdf.set_xy(20, 20)
    pdf.set_font("Times", "B", 24)
    pdf.cell(90, 12, "STUDIO AURA INVOICE", ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(90, 6, c(f"Billed To: {clinic} ({person}) | {email} | {domain}"), ln=1)
    pdf.cell(90, 6, c(f"Package: {tier} | Total: ${price:,.2f} | 50% Deposit: ${price/2:,.2f}"), ln=1)
    pdf.multi_cell(170, 6, c(f"Payment Link: {pay_link}\nAuthorized By: {sig_text} - Founder & CEO, Studio Aura"))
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

st.markdown('<div style="background:rgba(255,255,255,0.94);padding:12px 22px;border-radius:28px;border:2px solid #f472b6;margin-bottom:12px;"><b>Hey bestie, I\'m Cookie! 🍪☁️✨</b> — 3D Web + QR Menus • Self-Publishing Reels • Software & Games • KDP Print Books • Cozy Porsche House & Meta Lead AI</div>', unsafe_allow_html=True)

TABS = ["💗 1. Chat & Tutor", "☕ 2. 3D Web & QR Menus", "🩶 3. Reel Preview & Publisher", "💜 4. Software & Game Lab", "🎨 5. KDP Books & Novels", "🏠 6. Cozy House & Calendar", "💼 7. Aura Suite & Meta API"]
nav = st.radio("Workspace", TABS, horizontal=True, label_visibility="collapsed")

with st.sidebar:
    st.markdown("## ☁️🍪 Cookie Cloud")
    api_key = st.text_input("Google AI Studio API Key", type="password", placeholder="Paste Gemini API key...")
    model_choice = st.selectbox("Speed Model", ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-3-flash-preview"), index=0)
    with st.expander("🌐 Own Domain & Built-In Server"):
        custom_domain = st.text_input("Your Custom Domain / Tunnel URL", value="http://localhost:8505")
        st.success(f"🟢 Server Active (Port {SERVER_INFO})") if SERVER_OK else st.warning(f"Note: {SERVER_INFO}")
    with st.expander("📲 Social & Meta Graph APIs", expanded=True):
        ig_biz_id = st.text_input("Instagram Business Account ID", placeholder="178414...")
        ig_access_token = st.text_input("Meta Graph Access Token", type="password")
        pin_board_id = st.text_input("Pinterest Board ID", placeholder="Optional...")
        pin_access_token = st.text_input("Pinterest API v5 Token", type="password")
        yt_webhook_url = st.text_input("YouTube Shorts Make.com Webhook URL", placeholder="https://make.com...")
    if "1." in nav:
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

tab_color = {"💗 1. Chat & Tutor": "#f8d7f0", "☕ 2. 3D Web & QR Menus": "#e6d5c3", "🩶 3. Reel Preview & Publisher": "#d1d5db", "💜 4. Software & Game Lab": "#e9d5ff", "🎨 5. KDP Books & Novels": "#d1fae5", "🏠 6. Cozy House & Calendar": "#fbcfe8", "💼 7. Aura Suite & Meta API": "#e2ece5"}[nav]
st.markdown(f"<style>[data-testid='stAppViewContainer']{{background-color:{tab_color}!important}}.stApp,.stApp p,.stApp label,.stApp span,.stApp h1,.stApp h2,.stApp h3,.stApp div{{color:#000!important}}</style>", unsafe_allow_html=True)

if nav == "💗 1. Chat & Tutor":
    curr_thread = t1_mem["threads"][st.session_state.active_thread]
    mode = st.selectbox("Cookie Mode", ("Best-Friend Chat (Warm & Fun)", "Step-by-Step Teacher & Concept Tutor", "Python & Coding Bestie", "Luxury Agency Strategist"))
    for m in curr_thread["messages"]:
        with st.chat_message(m["role"], avatar=("🍪" if m["role"] == "assistant" else "💖")):
            st.markdown(m["content"])
    with st.form("f1", clear_on_submit=True):
        ic1, ic2 = st.columns([0.84, 0.16])
        prompt = ic1.text_input("Chat", label_visibility="collapsed", placeholder="Message Cookie...")
        sent = ic2.form_submit_button("Send 🍪", use_container_width=True)
    if sent and prompt.strip() and api_key:
        if not curr_thread["messages"]:
            curr_thread["title"] = prompt.strip()[:26]
        curr_thread["messages"].append({"role": "user", "content": prompt.strip()})
        reply = gemini_generate_safe(api_key, model_choice, f"Mode: {mode}. Reply warmly as Cookie:\n" + "\n".join([f"{x['role']}: {x['content']}" for x in curr_thread["messages"][-8:]]))
        curr_thread["messages"].append({"role": "assistant", "content": reply})
        save_memory(st.session_state.memory)
        st.rerun()
elif nav == "☕ 2. 3D Web & QR Menus":
    st.subheader("☕ 3D Studio Web & Standalone QR Menu Builder")
    m1, m2 = st.columns(2)
    b_name = m1.text_input("Brand / App Name", value="QUINN — Cocktail • Food • Stories")
    b_city = m1.text_input("Target Market / City", value="East Patel Nagar, New Delhi")
    b_type = m2.selectbox("Build Type", ("3D Swipe & Scroll-Morph Cafe/Retail QR Ordering Flagship", "Luxury Kinetic MedSpa / Real Estate Flagship + 15s AI Voice/WhatsApp", "Installable VIP Client PWA App"))
    b_theme = m2.selectbox("3D Lighting & Color Theme", ("Higgsfield Studio 3D Product Renders + Reactive Lighting", "Warm Mocha, Latte & Gold", "Noir Obsidian & Liquid Champagne Gold"))
    b_info = st.text_area("Full Menu, Services, Pricing & WhatsApp Details", height=85, value="Direct WhatsApp: +91 98115 30181 | Signature Rocher Shake (₹345), Mountain Mint Mojito (₹295), Continental Affaire Veg Platter (₹1595), Rosé Penne Pasta (₹375) | Scan-at-Table QR Ordering (Table 01-16).")
    if st.button("Build 3D Site + Standalone QR Menu ✨", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your Gemini API key in the sidebar first!")
        else:
            with st.spinner("Engineering 3D studio site & standalone QR table menu..."):
                slug = re.sub(r"[^a-z0-9]+", "-", b_name.lower()).strip("-") or "cookie-site"
                p = f"Create a production-ready single-file HTML5+CSS3+JS {b_type} for {b_name} ({b_city}).\nDetails: {b_info}\nTheme: {b_theme}\n{AWWWARDS_ENGINE_SPEC}\nReturn ONLY raw HTML5 starting with <!DOCTYPE html>."
                html = strip_fences(gemini_generate_safe(api_key, model_choice, p), "html")
                folder = os.path.join(SITES_DIR, slug)
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                    f.write(html)
                live_url = f"{custom_domain.rstrip('/')}/{slug}/index.html"
                t2_mem["sites"].append({"brand": b_name, "city": b_city, "slug": slug, "html": html, "live_url": live_url})
                t2_mem["active_site_idx"] = len(t2_mem["sites"]) - 1
                save_memory(st.session_state.memory)
                st.rerun()

    if t2_mem["sites"]:
        cur_site = t2_mem["sites"][t2_mem.get("active_site_idx", 0)]
        sc1, sc2, sc3 = st.columns([0.55, 0.25, 0.20])
        qr_target_url = sc1.text_input("QR Menu Destination URL (Auto-updates QR code)", value=cur_site["live_url"])
        qr_png = make_qr_png_bytes(qr_target_url)
        sc2.image(qr_png, caption=f"Scan QR: {cur_site['brand']}", width=150)
        sc3.download_button("⬇️ Download Standalone QR PNG", data=qr_png, file_name=f"{cur_site['slug']}_QR_Menu.png", mime="image/png", type="primary")
        sc3.download_button("⬇️ Download 3D Site (.html)", data=cur_site["html"], file_name=f"{cur_site['slug']}.html", mime="text/html")
        components.html(cur_site["html"], height=600, scrolling=True)

elif nav == "🩶 3. Reel Preview & Publisher":
    st.subheader("🩶 Viral Reel Preview & 1-Click YouTube Shorts + Instagram Auto-Publisher")
    rc1, rc2 = st.columns(2)
    pov_top = rc1.text_input("Top POV Hook Text", value="you come home from work just to find yo baby like this 🥺")
    pov_bottom = rc1.text_input("Bottom Question Text", value="Does your baby also sleep like this? 😭")
    pov_niche = rc2.selectbox("Canvas Theme", ("Roblox Storyline POV (Dark Obsidian)", "QUINN Cafe Aesthetic Walk-In (Warm Espresso Gold)", "Studio Aura 15s AI Voice Reveal (Noir Champagne)"))
    pov_media = rc2.file_uploader("Upload Gameplay Clip / Cafe Photo (Optional)", type=["png", "jpg", "jpeg", "webp", "mp4"], key="upov")
    if st.button("Render 9:16 Reel Preview MP4 🚀🎬", type="primary", use_container_width=True):
        with st.spinner("Rendering 9:16 MP4 preview..."):
            if pov_media:
                b64_m = base64.b64encode(pov_media.getvalue()).decode("utf-8")
                media_tag = f'<video src="data:{pov_media.type};base64,{b64_m}" autoplay muted loop playsinline style="width:100%;height:100%;object-fit:cover;border-radius:18px;"></video>' if (pov_media.type or "").startswith("video/") else f'<img src="data:{pov_media.type};base64,{b64_m}" style="width:100%;height:100%;object-fit:cover;border-radius:18px;"/>'
            else:
                ai_p = urllib.request.quote("cute 3D roblox character cozy aesthetic bedroom cinematic lighting" if "Roblox" in pov_niche else "luxury cocktail lounge aesthetic drink pour golden hour")
                ai_img = f"https://pollinations.ai{ai_p}?width=720&height=720&nologo=true&seed={int(time.time()) % 9999}"
                media_tag = f'<img src="{ai_img}" style="width:100%;height:100%;object-fit:cover;border-radius:18px;"/>'
            bg_hex = "#050507" if "Roblox" in pov_niche else ("#160E0A" if "QUINN" in pov_niche else "#0B0C10")
            reel_html = f'<!DOCTYPE html><html><head><style>*{{box-sizing:border-box;margin:0;padding:0;font-family:"Arial Rounded MT Bold",sans-serif}}body{{width:720px;height:1280px;background:{bg_hex};color:#fff;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:48px 36px;overflow:hidden}}.top{{font-size:38px;font-weight:900;text-align:center;margin-bottom:34px}}.frame{{width:648px;height:420px;border-radius:22px;overflow:hidden;border:2px solid rgba(255,255,255,0.18)}}.bot{{font-size:30px;font-weight:800;text-align:center;margin-top:34px}}</style></head><body><div class="top">{pov_top}</div><div class="frame">{media_tag}</div><div class="bot">{pov_bottom}</div></body></html>'
            out_mp4 = os.path.join(VIDEOS_DIR, f"cookie_pov_reel_{int(time.time())}.mp4")
            ok, msg = render_html_to_mp4(reel_html, out_mp4, width=720, height=1280, scroll_mode=False, duration_ms=6000)
            if ok:
                t3_mem["videos"].append({"prompt": pov_top[:48], "path": out_mp4})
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
                    ok, msg = publish_social_safe("YouTube Shorts", v["prompt"], f"{v['prompt']} #roblox #robloxshorts #officialeggbound", v["path"], yt_webhook=yt_webhook_url)
                    st.success(msg) if ok else st.error(msg)
            if vc3.button("📲 Publish to Instagram Reels", key=f"ig_{idx_v}_{v['path']}"):
                with st.spinner("Publishing to Instagram Reels..."):
                    ok, msg = publish_social_safe("Instagram Reels", v["prompt"], f"{v['prompt']} #roblox #robloxreels #officialeggbound", v["path"], ig_id=ig_biz_id, ig_token=ig_access_token)
                    st.success(msg) if ok else st.error(msg)
            if vc4.button("⚡ Publish to BOTH Now", key=f"both_{idx_v}_{v['path']}"):
                with st.spinner("Publishing to BOTH YouTube Shorts & Instagram Reels..."):
                    ok1, msg1 = publish_social_safe("YouTube Shorts", v["prompt"], f"{v['prompt']} #roblox #robloxshorts #officialeggbound", v["path"], yt_webhook=yt_webhook_url)
                    ok2, msg2 = publish_social_safe("Instagram Reels", v["prompt"], f"{v['prompt']} #roblox #robloxreels #officialeggbound", v["path"], ig_id=ig_biz_id, ig_token=ig_access_token)
                    st.info(f"YouTube: {msg1} | Instagram: {msg2}")
elif nav == "💜 4. Software & Game Lab":
    st.subheader("💜 Full-Stack Working Software & 3D Game Engine (Downloadable .zip / .html / .rbxmx)")
    lc1, lc2 = st.columns([0.65, 0.35])
    lab_goal = lc1.text_area("Describe the working software or 3D game:", height=110, placeholder="e.g., Complete Restaurant POS + Inventory + Accounting Software in Python/Streamlit OR 3D Cyberpunk Hoverbike Game...")
    code_lang = lc2.selectbox("Output Engine", ("🏢 Full Working Multi-File Software Project (.zip Bundle)", "🕹️ Playable 3D WebGL Mobile & PC Game (.html)", "📦 Roblox Studio Direct Import File (.rbxmx)", "🎮 Full Roblox Luau Game Scripts"))
    if st.button("Build & Package Working Software / Game ⚡✨", type="primary", use_container_width=True):
        if not api_key or not lab_goal.strip():
            st.error("Paste your Gemini API key in the sidebar and enter your concept!")
        else:
            with st.spinner("Engineering complete working software / game..."):
                if "Multi-File Software" in code_lang:
                    sp = f"Build a complete, working multi-file software application for: {lab_goal.strip()}. Return ONLY valid JSON mapping filenames (e.g. 'app.py', 'database.py', 'requirements.txt', 'README.md') to complete runnable code strings."
                    files_dict = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, sp), "json"))
                    zbuf = io.BytesIO()
                    import zipfile
                    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                        for fname, fcontent in files_dict.items():
                            zf.writestr(fname, str(fcontent))
                    t4_mem["builds"].append({"title": lab_goal.strip()[:40], "type": code_lang, "zip_b64": base64.b64encode(zbuf.getvalue()).decode("utf-8"), "files": list(files_dict.keys()), "preview": next(iter(files_dict.values()), "")[:3000]})
                elif "Playable 3D" in code_lang:
                    gp = f"Build a 100% playable single-file HTML5 + Three.js r128 3D Mobile & PC game with WASD + touch controls and Web Audio SFX. Return ONLY raw HTML starting with <!DOCTYPE html>. Concept: {lab_goal.strip()}"
                    out_txt = strip_fences(gemini_generate_safe(api_key, model_choice, gp), "html")
                    t4_mem["builds"].append({"title": lab_goal.strip()[:40], "type": code_lang, "output": out_txt})
                else:
                    rp = f"Build complete production code for: {lab_goal.strip()} ({code_lang})."
                    out_txt = strip_fences(gemini_generate_safe(api_key, model_choice, rp))
                    t4_mem["builds"].append({"title": lab_goal.strip()[:40], "type": code_lang, "output": out_txt})
                save_memory(st.session_state.memory)
                st.rerun()

    for idx, item in enumerate(reversed(t4_mem["builds"])):
        with st.expander(f"⚡ {item['type']} — {item['title']}", expanded=(idx == 0)):
            if "zip_b64" in item:
                st.download_button("⬇️ Download Complete Working Software (.zip)", data=base64.b64decode(item["zip_b64"]), file_name=f"cookie_software_{idx}.zip", mime="application/zip", type="primary", key=f"zip_{idx}")
                st.caption(f"Files included: {', '.join(item.get('files', []))}")
                st.code(item.get("preview", ""), language="python")
            elif "Playable 3D" in item["type"]:
                st.download_button("⬇️ Download Playable 3D Game (.html)", data=item["output"], file_name=f"cookie_3d_game_{idx}.html", mime="text/html", type="primary", key=f"g3d_{idx}")
                components.html(item["output"], height=600, scrolling=False)
            else:
                st.download_button("⬇️ Download Build", data=item["output"], file_name=f"cookie_build_{idx}.txt", key=f"pr_{idx}")
                st.code(item["output"])

elif nav == "🎨 5. KDP Books & Novels":
    st.subheader("🎨 Amazon KDP 8.5x11 Print Books (With Cover + Bleed Rules) & Word Novels")
    book_mode = st.radio("Creative Format", ("🖍️ KDP Coloring Book PDF (8.5x11 Cover + Single-Sided Bleed Pages)", "📖 KDP Children's Story Book PDF (8.5x11 Full-Bleed Illustrated)", "📚 Full-Length Novel Writer (Word .docx)"), horizontal=True)
    bc1, bc2 = st.columns([0.7, 0.3])
    book_topic = bc1.text_area("Book Title & Premise", height=90, value="Pastel Paws & Cozy Cafes Coloring Book" if "Coloring" in book_mode else "Title: The Bratva's Vow — Dark mafia romance trilogy, slow burn, possessive anti-hero, fierce heroine")
    author_name = bc2.text_input("Author Name", value="Priyanka Duggal")
    page_count = bc2.slider("Pages / Chapters", 2, 40, 4 if "Coloring" in book_mode or "Story" in book_mode else 15)
    if st.button("Create & Render KDP Book / Novel ✨📚", type="primary", use_container_width=True):
        if not api_key:
            st.error("Paste your Gemini API key in the sidebar first!")
        else:
            with st.spinner("Generating KDP-compliant print pages, cover & layout..."):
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
                st.download_button("⬇️ Download Novel (.docx)", data=novel_to_docx_bytes(bk["title"], bk["content"]), file_name=f"Novel_{idx}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", type="primary", key=f"nv_{idx}")
                st.markdown(bk["content"][:5000])
elif nav == "🏠 6. Cozy House & Calendar":
    st.subheader("🌸 Mia's Place Style Cozy Planner • Pastel Pink Porsche 911 GT3 RS & Business Calendar")
    house = t6_mem.setdefault("house", {"wall": "#ffe4e6", "outfit": "#f472b6", "porsche": True, "water": 4, "move": 15, "focus": 45, "read": 10})
    hc1, hc2 = st.columns([0.62, 0.38])
    with hc1:
        rc_a, rc_b, rc_c = st.columns(3)
        wall_pick = rc_a.selectbox("Room Wallpaper", ("Blush Pink Cozy", "Lavender Dream", "Vanilla Cream"))
        outfit_pick = rc_b.selectbox("Pink Outfit Style", ("Pastel Pink Couture Dress", "Cute Pink Hoodie & Skirt", "CEO Pink Blazer Set"))
        porsche_parked = rc_c.toggle("Pastel Pink Porsche GT3 RS", value=house.get("porsche", True))
        house["wall"] = "#ffe4e6" if "Blush" in wall_pick else ("#f3e8ff" if "Lavender" in wall_pick else "#fef3c7")
        house["outfit"] = "#f472b6" if "Couture" in outfit_pick else ("#fb7185" if "Hoodie" in outfit_pick else "#ec4899")
        house["porsche"] = porsche_parked
        save_memory(st.session_state.memory)

        porsche_svg = '<g transform="translate(265,205)"><ellipse cx="95" cy="68" rx="88" ry="14" fill="rgba(0,0,0,0.16)"/><path d="M18 52 Q28 24 72 22 L122 22 Q155 24 172 46 L178 56 L12 56 Z" fill="#f9a8d4" stroke="#db2777" stroke-width="2.5"/><path d="M58 25 L116 25 L134 40 L48 40 Z" fill="#1e1b4b"/><path d="M16 32 L16 48 M8 32 L26 32" stroke="#db2777" stroke-width="3.5" stroke-linecap="round"/><circle cx="48" cy="58" r="15" fill="#111827" stroke="#f472b6" stroke-width="3"/><circle cx="142" cy="58" r="15" fill="#111827" stroke="#f472b6" stroke-width="3"/><text x="68" y="51" font-size="9" font-weight="900" fill="#831843">GT3 RS</text></g>' if porsche_parked else ""
        room_svg = f'''
        <svg viewBox="0 0 480 310" width="100%" style="background:#2d1f27;border-radius:26px;border:3px solid #f472b6;">
          <polygon points="240,25 445,125 240,225 35,125" fill="{house['wall']}" stroke="#f472b6" stroke-width="3"/>
          <polygon points="35,125 240,25 240,120 35,215" fill="#fbcfe8" opacity="0.85"/>
          <polygon points="240,25 445,125 445,215 240,120" fill="#f9a8d4" opacity="0.65"/>
          <ellipse cx="185" cy="145" rx="52" ry="26" fill="#fff" stroke="#ec4899" stroke-width="2.5"/>
          <rect x="85" y="105" width="64" height="42" rx="8" fill="#fff" stroke="#db2777" stroke-width="2"/>
          <rect x="88" y="108" width="58" height="22" rx="6" fill="#f472b6"/>
          <circle cx="185" cy="108" r="14" fill="#fde68a" stroke="#78350f" stroke-width="2"/>
          <path d="M171 106 Q185 86 199 106" fill="#3b1d14"/>
          <path d="M172 123 L198 123 L204 152 L166 152 Z" fill="{house['outfit']}" stroke="#831843" stroke-width="2"/>
          <text x="52" y="48" font-size="15" font-weight="900" fill="#fff">Priyanka's Cozy House ✨</text>
          <text x="52" y="66" font-size="11" font-weight="700" fill="#fbcfe8">{outfit_pick}</text>
          {porsche_svg}
        </svg>'''
        st.markdown(room_svg, unsafe_allow_html=True)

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
elif nav == "💼 7. Aura Suite & Meta API":
    st.subheader("💼 Studio Aura Suite — Live Meta Ad Library API Filter, AI Portals & Invoices")
    tool = st.radio("Choose Tool", ("🔍 Live Meta Ad Library API Lead Filter", "🚀 Daily 10-Pitch Co-Pilot", "🎙️ 15s AI Voice + Enterprise Portal", "🧾 Invoice & Signature"), horizontal=True)
    if "Meta Ad Library API" in tool:
        mc1, mc2, mc3 = st.columns([0.3, 0.45, 0.25])
        ad_country = mc1.selectbox("Country", ("GB", "US", "TR", "IN", "AE"), index=0)
        ad_kw = mc2.text_input("Exact Niche Keyword", value="aesthetic clinic")
        ad_limit = mc3.slider("Max Ads", 5, 25, 10)
        if st.button("🔍 Fetch & Filter Exact Active Meta Ad Leads", type="primary", use_container_width=True):
            if not ig_access_token:
                st.error("Paste your Meta Graph Access Token in the left sidebar under Social & Meta Graph APIs first!")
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
        prospect_raw = st.text_area("Paste Up to 10 Prospects (1 per line)", height=130, value="Tom | Pure Aesthetics Marketing | London, UK | 50/50 white-label agency split\nMetin Akay Emshape | Istanbul, TR | Active Meta ads, no website")
        pitch_angle = st.selectbox("Offer Angle", ("White-Label Agency Partner (50/50 Split)", "Direct Clinic/Founder Pain-Point Hook (48H Portal + 11s AI Voice)"))
        if st.button("Generate Pitches ⚡✨", type="primary", use_container_width=True) and api_key:
            pp = f"Write short permission-first WhatsApp pitches (<60 words) for Studio Aura (`https://vercel.app`) under '{pitch_angle}' for:\n{prospect_raw}\nReturn ONLY JSON array with keys 'prospect' and 'message'."
            t7_mem["pitches"] = json.loads(strip_fences(gemini_generate_safe(api_key, model_choice, pp), "json"))
            save_memory(st.session_state.memory)
            st.rerun()
        for idx, pt in enumerate(t7_mem.get("pitches", [])):
            st.markdown(f"**#{idx+1} — {pt.get('prospect', 'Prospect')}**")
            st.code(pt.get("message", ""))
    elif "AI Voice" in tool:
        c_brand = st.text_input("Client Brand", value="Harley Street Aesthetics")
        c_scope = st.selectbox("Package", ("Tier 01: 48H Portal + 11s AI Closer ($2,800)", "Tier 02: 11s AI Voice + Multilingual CRM ($6,500)", "Tier 03: Enterprise OS ($18,000+)"))
        if st.button("Generate Live Voice + Booking Portal ⚡✨", type="primary", use_container_width=True) and api_key:
            ap = f"Build a standalone dark-luxury HTML5 portal for '{c_brand}' ({c_scope}) with native Web Speech API voice concierge + 11s lead simulator + consultation modal. {AWWWARDS_ENGINE_SPEC} Return ONLY raw HTML starting with <!DOCTYPE html>."
            p_html = strip_fences(gemini_generate_safe(api_key, model_choice, ap), "html")
            t7_mem["ai_bundles"].append({"brand": c_brand, "scope": c_scope, "portal_html": p_html})
            save_memory(st.session_state.memory)
            st.rerun()
        for idx, b in enumerate(reversed(t7_mem["ai_bundles"])):
            with st.expander(f"🎙️ {b['brand']} — {b['scope']}", expanded=(idx == 0)):
                st.download_button("⬇️ Download Portal (.html)", data=b["portal_html"], file_name=f"{b['brand'].replace(' ', '_')}_Portal.html", mime="text/html", key=f"ep_{idx}")
                components.html(b["portal_html"], height=540, scrolling=True)
    else:
        clinic = st.text_input("Client Brand", placeholder="Harley Street Aesthetics")
        person = st.text_input("Client Name", placeholder="Dr. Sarah Smith")
        email = st.text_input("Email", placeholder="doctor@clinic.co.uk")
        domain = st.text_input("Domain", placeholder="clinic.co.uk")
        tier = st.selectbox("Tier", ["Tier 01 ($2,800)", "Tier 02 ($6,500)", "Tier 03 ($18,000+)"])
        price = st.number_input("Total ($)", min_value=0.0, value=6500.0, step=100.0)
        pay_link = st.text_input("Payment Link", placeholder="https://...")
        st.download_button(f"⬇️ Download Invoice PDF (${price/2:,.2f} Deposit)", data=build_aura_invoice_pdf(clinic, person, email, domain, tier, price, pay_link, "Priyanka Duggal"), file_name="Studio_Aura_Invoice.pdf", mime="application/pdf", type="primary", use_container_width=True)
