import base64
import os
import re
import tempfile
from io import BytesIO
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as _stc
from PIL import Image

# ─── Custom drag-and-drop component ──────────────────────────────────────────
_SORTABLE_DIR = Path(__file__).parent / "_sortable_comp"
_sortable_media = _stc.declare_component("sortable_media_v1", path=str(_SORTABLE_DIR))

try:
    from streamlit_extras.metric_cards import style_metric_cards
    HAS_EXTRAS = True
except ImportError:
    HAS_EXTRAS = False

from beat_detector import get_beat_times, get_clip_durations_variable, get_durations_mixed
from video_builder import build_video, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS

# ─── Page config ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="יוצר סרטונים לילדי החורש",
    page_icon="🌿",
    layout="wide",
)

# ─── CSS ─────────────────────────────────────────────────────────────────────

# טעינת גופן Mauritius מהקובץ המקומי
_font_path = Path(__file__).parent / "mauritius-regular-fm.otf"
_font_b64 = base64.b64encode(_font_path.read_bytes()).decode() if _font_path.exists() else ""
st.markdown(
    f"<style>@font-face {{font-family:'Mauritius';src:url('data:font/otf;base64,{_font_b64}') format('opentype');font-display:block;}}</style>",
    unsafe_allow_html=True,
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Frank+Ruhl+Libre:wght@300;400;500;700;900&family=Heebo:wght@300;400;500;600;700;800;900&display=swap');

/* ── tokens ── */
:root {
    --bg:         #0d1117;
    --surface:    rgba(255,255,255,0.035);
    --surface-2:  rgba(255,255,255,0.06);
    --border:     rgba(255,255,255,0.07);
    --border-hi:  rgba(255,255,255,0.14);
    --green:      #4d9e7c;
    --green-dim:  rgba(77,158,124,0.15);
    --orange:     #e15f09;
    --orange-dim: rgba(225,95,9,0.14);
    --orange-glow:rgba(225,95,9,0.32);
    --pink:       #f5d4ca;
    --pink-glow:  rgba(245,212,202,0.18);
    --cream:      #e8e0d0;
    --muted:      rgba(255,255,255,0.38);
    --radius:     14px;
    --t:          0.2s ease;
}

/* ── global ── */
html, body, * {
    font-family: 'Heebo', sans-serif !important;
    direction: rtl;
    text-align: right;
    box-sizing: border-box;
}

/* ── background with top-center spotlight ── */
.stApp {
    background-color: var(--bg);
    background-image:
        radial-gradient(ellipse 80% 40% at 50% -4%,
            rgba(225,95,9,0.07) 0%, transparent 60%),
        radial-gradient(ellipse 50% 30% at 15% 0%,
            rgba(77,124,78,0.09) 0%, transparent 55%),
        radial-gradient(ellipse 40% 25% at 85% 5%,
            rgba(66,80,77,0.15) 0%, transparent 50%);
    color: var(--cream);
    min-height: 100vh;
}

[data-testid="stAppViewContainer"] > .main > .block-container {
    padding-top: 2.5rem;
    padding-bottom: 6rem;
    padding-left: 4rem;
    padding-right: 4rem;
    max-width: 1280px;
    width: 100%;
    margin-left: auto;
    margin-right: auto;
    position: relative;
    z-index: 1;
}

/* ── tablet ── */
@media (max-width: 1024px) {
    [data-testid="stAppViewContainer"] > .main > .block-container {
        padding-left: 2rem;
        padding-right: 2rem;
    }
}

/* ── mobile ── */
@media (max-width: 640px) {
    [data-testid="stAppViewContainer"] > .main > .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
        padding-top: 1.2rem;
        padding-bottom: 4rem;
    }
    /* stack 2-col upload layout */
    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        min-width: 100% !important;
        flex: 1 1 100% !important;
    }
    /* smaller title */
    h1 { font-size: 2rem !important; letter-spacing: -0.8px !important; }
    /* media row: tighter columns */
    [data-testid="stVerticalBlockBorderWrapper"] .stButton > button {
        min-width: 26px !important;
        min-height: 26px !important;
        padding: 0.15rem 0.3rem !important;
        font-size: 0.75rem !important;
    }
    /* timeline: smaller thumbs */
    .tl-cell { width: 42px !important; }
    .tl-cell img, .tl-vid { width: 42px !important; height: 42px !important; }
    /* metric values smaller */
    [data-testid="stMetricValue"] { font-size: 1.3rem !important; }
    /* steps compact */
    .step-line { width: 20px !important; }
    .steps { gap: 0; }
}

/* ── typography ── */
h1 {
    font-family: 'Mauritius', 'Frank Ruhl Libre', serif !important;
    color: #ffffff !important;
    font-weight: normal !important;
    letter-spacing: -1px !important;
    line-height: 1.0 !important;
    margin: 0 !important;
    -webkit-text-fill-color: #ffffff !important;
    white-space: nowrap;
}
h2, h3 {
    font-family: 'Heebo', sans-serif !important;
    color: rgba(255,255,255,0.85) !important;
    font-weight: 700 !important;
}

/* ── divider ── */
hr {
    border: none;
    height: 1px;
    background: var(--border);
    margin: 2rem 0;
}

/* ── section label ── */
.sec-label {
    font-size: 1.05rem !important;
    font-weight: 700 !important;
    color: var(--cream) !important;
    letter-spacing: 0.5px !important;
    margin: 0 0 0.7rem 0 !important;
    display: block;
}

/* ── info pill ── */
.info-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    background: var(--green-dim);
    border: 1px solid rgba(77,158,124,0.25);
    border-radius: 50px;
    padding: 0.28rem 0.85rem;
    font-size: 0.95rem;
    font-weight: 600;
    color: rgba(255,255,255,0.55);
    margin-top: 0.35rem;
}
.info-pill strong { color: var(--pink); font-weight: 700; }

/* ── file uploader ── */
[data-testid="stFileUploader"] {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    padding: 0.2rem;
    transition: border-color var(--t), background var(--t);
}
[data-testid="stFileUploader"]:hover,
[data-testid="stFileUploader"]:focus-within {
    border-color: rgba(77,158,124,0.5) !important;
    background: rgba(77,158,124,0.04) !important;
}
[data-testid="stFileUploaderDropzone"] { background: transparent !important; }
[data-testid="stFileUploaderDropzone"] button {
    background: rgba(255,255,255,0.06) !important;
    border: 1px solid var(--border-hi) !important;
    border-radius: 10px !important;
    width: 100% !important;
    padding: 0.5rem 1rem !important;
}
[data-testid="stFileUploaderDropzone"] button p,
[data-testid="stFileUploaderDropzone"] button span,
[data-testid="stFileUploaderDropzone"] button small { font-size: 0 !important; line-height: 0 !important; }
[data-testid="stFileUploaderDropzone"] button::before {
    content: "📁 בחרי קבצים";
    font-size: 0.95rem !important;
    font-family: 'Heebo', sans-serif !important;
    color: rgba(255,255,255,0.65) !important;
    line-height: 1.5 !important;
}

/* ── media row cards ── */
[data-testid="stVerticalBlockBorderWrapper"] > div {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    box-shadow: none;
    transition: border-color var(--t), background var(--t);
}
[data-testid="stVerticalBlockBorderWrapper"] > div:hover {
    border-color: var(--border-hi) !important;
    background: var(--surface-2) !important;
}
/* row icon buttons */
[data-testid="stVerticalBlockBorderWrapper"] .stButton > button {
    background: transparent !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    color: var(--muted) !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    padding: 0.22rem 0.4rem !important;
    min-height: 30px !important;
    min-width: 30px !important;
    box-shadow: none !important;
    transform: none !important;
    animation: none !important;
    transition: color var(--t), border-color var(--t) !important;
}
[data-testid="stVerticalBlockBorderWrapper"] .stButton > button:hover {
    border-color: var(--border-hi) !important;
    color: var(--pink) !important;
    background: transparent !important;
    transform: none !important;
    box-shadow: none !important;
    animation: none !important;
}

/* ── inputs ── */
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input,
.stSelectbox > div > div {
    background: #151c28 !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--cream) !important;
    -webkit-text-fill-color: var(--cream) !important;
    font-family: 'Heebo', sans-serif !important;
    transition: border-color var(--t);
}
[data-testid="stNumberInput"] input { text-align: center !important; }
[data-testid="stNumberInput"] input:focus,
[data-testid="stTextInput"] input:focus,
.stSelectbox > div > div:focus-within {
    border-color: rgba(77,158,124,0.55) !important;
    outline: none;
    box-shadow: 0 0 0 3px rgba(77,158,124,0.1) !important;
}
[data-testid="stNumberInput"] label,
[data-testid="stNumberInput"] [data-testid="stWidgetLabel"] p,
.stSelectbox label,
.stSelectbox [data-testid="stWidgetLabel"] p {
    color: var(--muted) !important;
    font-weight: 600 !important;
    font-size: 1rem !important;
}
[data-testid="stNumberInput"] button {
    background: var(--surface) !important;
    border-color: var(--border) !important;
    color: var(--muted) !important;
}
[data-testid="stNumberInput"] button:hover {
    background: var(--surface-2) !important;
    color: white !important;
}

/* ── main CTA button ── */
.stButton > button {
    background: #e15f09;
    color: #ffffff !important;
    border: none !important;
    border-radius: 50px;
    padding: 0.9rem 2rem;
    font-size: 1rem !important;
    font-weight: 800 !important;
    font-family: 'Frank Ruhl Libre', serif !important;
    letter-spacing: -0.2px;
    width: 100%;
    cursor: pointer;
    touch-action: manipulation;
    box-shadow: 0 0 40px rgba(225,95,9,0.3);
    transition: transform 0.18s ease, box-shadow 0.18s ease, background 0.15s ease;
}
.stButton > button:hover {
    background: #f06a12;
    transform: translateY(-2px);
    box-shadow: 0 6px 50px rgba(225,95,9,0.45);
}
.stButton > button:active {
    transform: translateY(0) scale(0.98);
    box-shadow: 0 0 20px rgba(225,95,9,0.25);
}
/* ── secondary button ── */
.stButton > button[kind="secondary"] {
    background: var(--surface-2) !important;
    color: var(--muted) !important;
    border: 1px solid var(--border-hi) !important;
    box-shadow: none !important;
    font-family: 'Heebo', sans-serif !important;
    font-weight: 600 !important;
}
.stButton > button[kind="secondary"]:hover {
    background: rgba(255,255,255,0.08) !important;
    color: var(--cream) !important;
    transform: none !important;
    box-shadow: none !important;
}
/* ── multiselect ── */
[data-testid="stMultiSelect"] > div > div {
    background: #151c28 !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--cream) !important;
}
[data-testid="stMultiSelect"] label,
[data-testid="stMultiSelect"] [data-testid="stWidgetLabel"] p {
    color: var(--muted) !important;
    font-weight: 600 !important;
}

/* ── metric cards ── */
[data-testid="stMetric"] {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    padding: 1.1rem 0.8rem !important;
    text-align: center !important;
    direction: rtl;
    box-shadow: none;
    transition: border-color var(--t), transform 0.2s ease;
    position: relative;
    overflow: hidden;
}
[data-testid="stMetric"]::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, var(--green), transparent);
}
[data-testid="stMetric"]:hover {
    border-color: var(--border-hi) !important;
    transform: translateY(-3px);
}
[data-testid="stMetricLabel"] p {
    color: var(--muted) !important;
    font-size: 0.85rem !important;
    text-align: center !important;
    font-weight: 700 !important;
    letter-spacing: 1.2px !important;
    text-transform: uppercase !important;
    margin-bottom: 0.35rem !important;
}
[data-testid="stMetricValue"] {
    color: #ffffff !important;
    font-size: 1.65rem !important;
    font-weight: 900 !important;
    font-family: 'Frank Ruhl Libre', serif !important;
    text-align: center !important;
    line-height: 1.1;
}
[data-testid="stMetricDelta"] { display: none !important; }

/* ── messages ── */
.stSuccess { background: rgba(20,50,35,0.6) !important; border: 1px solid rgba(77,158,124,0.3) !important; border-radius: var(--radius) !important; }
.stInfo    { background: rgba(20,30,55,0.6) !important; border-radius: var(--radius) !important; }
.stWarning { background: rgba(55,38,14,0.6) !important; border-radius: var(--radius) !important; }
.stError   { background: rgba(55,15,15,0.6) !important; border-radius: var(--radius) !important; }
.stSuccess, .stInfo, .stWarning, .stError { direction: rtl; text-align: right; }

/* ── progress bar ── */
@keyframes shimmer {
    0%   { background-position:  200% center; }
    100% { background-position: -200% center; }
}
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, var(--green), #7fcfaa, var(--pink), #7fcfaa, var(--green)) !important;
    background-size: 200% auto !important;
    animation: shimmer 2.5s linear infinite !important;
    border-radius: 8px;
}
.stProgress > div > div {
    background: var(--surface) !important;
    border-radius: 8px;
}

/* ── spinner + caption ── */
.stSpinner { direction: rtl; }
[data-testid="stSpinner"] p { color: var(--muted) !important; }
.stCaption, .stCaption p { color: var(--muted) !important; font-size: 0.95rem !important; }

/* ── rtl labels ── */
[data-testid="stFileUploader"], .stSelectbox, .stTextInput,
.stMarkdown, label, .stCaption, [data-testid="stWidgetLabel"] {
    direction: rtl; text-align: right;
}

/* ── audio ── */
audio { width: 100%; border-radius: 8px; }

/* ── film timeline ── */
.tl-wrap { margin: 0.8rem 0 0.3rem; }
.tl-bar {
    display: flex;
    height: 5px;
    border-radius: 8px;
    overflow: hidden;
    background: var(--surface-2);
    gap: 2px;
    margin-bottom: 10px;
}
.tl-seg {
    height: 100%;
    border-radius: 3px;
    min-width: 4px;
    opacity: 0.75;
    transition: opacity var(--t);
}
.tl-seg:hover { opacity: 1; }
.tl-grid {
    display: flex;
    gap: 5px;
    overflow-x: auto;
    padding-bottom: 4px;
}
.tl-cell { flex-shrink: 0; width: 52px; text-align: center; }
.tl-cell img {
    width: 52px; height: 52px;
    object-fit: cover;
    border-radius: 8px;
    border: 1px solid var(--border);
    display: block;
}
.tl-vid {
    width: 52px; height: 52px;
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.3rem;
}
.tl-dur {
    font-size: 0.75rem;
    font-weight: 700;
    color: var(--green);
    margin-top: 3px;
    letter-spacing: 0.2px;
}

/* ── idx badge ── */
.idx-b {
    display: inline-flex; align-items: center; justify-content: center;
    width: 22px; height: 22px;
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 50%;
    font-size: 0.82rem; font-weight: 700;
    color: var(--muted);
    flex-shrink: 0;
}

/* ── volume sliders ── */
/* RTL: 0% on right, fills right→left */
[data-testid="stSlider"] {
    direction: rtl !important;
}
[data-testid="stSlider"] [data-testid="stWidgetLabel"] {
    direction: rtl !important;
    text-align: right !important;
}
/* red fill */
[data-testid="stSlider"] [role="slider"] + div,
[data-testid="stSlider"] .rc-slider-track {
    background: #e05050 !important;
}
[data-testid="stSlider"] [role="slider"],
[data-testid="stSlider"] .rc-slider-handle {
    background: #e05050 !important;
    border-color: #e05050 !important;
    box-shadow: 0 0 0 3px rgba(224,80,80,0.2) !important;
}

/* ── step row ── */
.steps {
    display: flex;
    align-items: center;
    gap: 0;
    justify-content: center;
    margin: 1.4rem 0 0.5rem;
}
.step-item {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.92rem;
    font-weight: 600;
    color: var(--muted);
}
.step-item.active { color: rgba(255,255,255,0.75); }
.step-item.done   { color: var(--green); }
.step-dot {
    width: 22px; height: 22px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 0.78rem; font-weight: 700;
    background: var(--surface-2);
    border: 1px solid var(--border);
    color: var(--muted);
    flex-shrink: 0;
}
.step-item.active .step-dot {
    background: var(--green);
    border-color: var(--green);
    color: #0d1117;
}
.step-item.done .step-dot {
    background: var(--green-dim);
    border-color: var(--green);
    color: var(--green);
}
.step-line {
    width: 40px; height: 1px;
    background: var(--border);
    margin: 0 0.3rem;
}

/* ── hide Streamlit header toolbar (black bar at top) ── */
header[data-testid="stHeader"] {
    display: none !important;
}
[data-testid="stToolbar"] {
    display: none !important;
}

/* ── hero banner via ::before on the app container ── */
/* stAppViewContainer spans the full viewport - ::before is always full-width */
[data-testid="stAppViewContainer"] {
    position: relative;
}
[data-testid="stAppViewContainer"]::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 750px;
    background-size: cover;
    background-position: center top;
    background-repeat: no-repeat;
    z-index: 0;
    pointer-events: none;
    opacity: var(--hero-opacity, 1);
    transition: opacity 0.06s linear;
}
/* hero title rendered as first block-container element, floated up into the image */
.hero-title-block {
    position: relative;
    z-index: 2;
    /* margin-top: -(400 hero height - 320 desired y-position) = -80px */
    margin-top: -80px;
    padding-bottom: 1.6rem;
    direction: rtl;
    text-align: right;
    pointer-events: none;
}
.hero-h1 {
    font-family: 'Mauritius', serif !important;
    font-size: 4.5rem !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    line-height: 1.0 !important;
    margin: 0 !important;
    white-space: nowrap;
    text-shadow: 0 2px 30px rgba(0,0,0,0.55);
}
.hero-sub {
    font-size: 0.88rem;
    color: rgba(255,255,255,0.38);
    margin-top: 0.3rem;
    letter-spacing: 0.2px;
}
@media (max-width: 640px) {
    [data-testid="stAppViewContainer"]::before { height: 270px; }
    .hero-title-block { margin-top: calc(-270px + 2.5rem); }
    .hero-h1 { font-size: 2.6rem !important; }
}
</style>
""", unsafe_allow_html=True)

# ─── Session State ────────────────────────────────────────────────────────────

if "media_order"         not in st.session_state: st.session_state.media_order         = []
if "deleted_files"       not in st.session_state: st.session_state.deleted_files       = set()
if "rendered_video"      not in st.session_state: st.session_state.rendered_video      = None
if "compressed_videos"   not in st.session_state: st.session_state.compressed_videos   = {}
if "result_log"          not in st.session_state: st.session_state.result_log          = []
if "yt_audio_bytes"      not in st.session_state: st.session_state.yt_audio_bytes      = None
if "yt_audio_title"      not in st.session_state: st.session_state.yt_audio_title      = None
if "yt_audio_ext"        not in st.session_state: st.session_state.yt_audio_ext        = "m4a"
if "yt_cached_url"       not in st.session_state: st.session_state.yt_cached_url       = None

# ─── Helpers ──────────────────────────────────────────────────────────────────

def sec(label: str):
    st.markdown(f'<span class="sec-label">{label}</span>', unsafe_allow_html=True)


def get_thumbnail(file) -> bytes | None:
    if Path(file.name).suffix.lower() in IMAGE_EXTENSIONS:
        try:
            img = Image.open(BytesIO(file.getvalue()))
            img.thumbnail((160, 160))
            buf = BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
        except Exception:
            pass
    return None


def get_b64(file) -> str | None:
    t = get_thumbnail(file)
    return base64.b64encode(t).decode() if t else None


@st.cache_data(show_spinner=False)
def cached_dur(ab: bytes, fn: str) -> float:
    import soundfile as sf
    with tempfile.NamedTemporaryFile(suffix=Path(fn).suffix, delete=False) as f:
        f.write(ab); tmp = f.name
    try:    return sf.info(tmp).duration
    except: return 0.0
    finally:
        try: os.unlink(tmp)
        except: pass


@st.cache_data(show_spinner=False)
def compress_video_cached(ab: bytes, fn: str) -> bytes:
    """Compress video to max 720p with ffmpeg. Falls back to original on error."""
    import subprocess
    import imageio_ffmpeg
    suffix = Path(fn).suffix.lower() or ".mp4"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(ab); inp = f.name
    out = inp + "_cmp.mp4"
    try:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run([
            ffmpeg, "-y", "-i", inp,
            "-vf", "scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease",
            "-c:v", "libx264", "-crf", "28", "-preset", "fast",
            "-c:a", "aac", "-b:a", "128k",
            out,
        ], capture_output=True, check=True, timeout=120)
        return Path(out).read_bytes()
    except Exception:
        return ab  # fallback — original unchanged
    finally:
        for p in [inp, out]:
            try: os.unlink(p)
            except: pass


@st.cache_data(show_spinner=False)
def cached_beats(ab: bytes, fn: str, off: float = 0.0) -> list[float]:
    with tempfile.NamedTemporaryFile(suffix=Path(fn).suffix, delete=False) as f:
        f.write(ab); tmp = f.name
    try:    return get_beat_times(tmp, offset=off)
    finally:
        try: os.unlink(tmp)
        except: pass


def sync_order(files):
    deleted = st.session_state.deleted_files
    curr  = [f.name for f in files if f.name not in deleted]
    kept  = [n for n in st.session_state.media_order if n in curr]
    for n in curr:
        if n not in kept: kept.append(n)
    st.session_state.media_order = kept


def ordered(files):
    deleted  = st.session_state.deleted_files
    fm = {f.name: f for f in files if f.name not in deleted}
    return [fm[n] for n in st.session_state.media_order if n in fm]


# ─── YouTube audio helpers ────────────────────────────────────────────────────

class _FakeAudioFile:
    """Wraps downloaded YouTube audio so it behaves like st.UploadedFile."""
    def __init__(self, data: bytes, name: str):
        self._data = data
        self.name  = name
    def getvalue(self) -> bytes: return self._data
    def read(self)    -> bytes: return self._data
    def __bool__(self)         : return bool(self._data)


def _is_youtube_url(url: str) -> bool:
    return bool(re.search(r"(youtube\.com/watch|youtu\.be/|youtube\.com/shorts)", url))


def download_youtube_audio(url: str):
    """Download best audio from YouTube URL → (bytes, title, ext).
    Downloads native m4a/aac — no FFmpeg conversion needed."""
    import yt_dlp

    with tempfile.TemporaryDirectory() as tmpdir:
        outtmpl = os.path.join(tmpdir, "audio.%(ext)s")
        ydl_opts = {
            # prefer m4a (AAC) — no conversion needed; fall back to any audio
            "format":         "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
            "outtmpl":        outtmpl,
            "socket_timeout": 20,
            "quiet":          True,
            "no_warnings":    True,
            # bypass YouTube 403 bot-detection by using the Android API client
            "extractor_args": {"youtube": {"player_client": ["ios", "android", "web"]}},
            "http_headers": {
                "User-Agent": (
                    "Mozilla/5.0 (Linux; Android 13; Pixel 7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Mobile Safari/537.36"
                ),
            },
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info  = ydl.extract_info(url, download=True)
            title = info.get("title", "YouTube Audio")
            ext   = info.get("ext", "m4a")

        audio_path = Path(tmpdir) / f"audio.{ext}"
        if not audio_path.exists():
            # find whatever file was written
            files = [f for f in Path(tmpdir).iterdir() if f.is_file()]
            if not files:
                raise RuntimeError("ההורדה הסתיימה אך לא נמצא קובץ אודיו")
            audio_path = files[0]
            ext = audio_path.suffix.lstrip(".")

        audio_bytes = audio_path.read_bytes()

    return audio_bytes, title, ext


def blist(files, bi, bv):
    return [bv if Path(f.name).suffix.lower() in VIDEO_EXTENSIONS else bi for f in files]


def steps_bar(s1, s2, s3):
    def cls(s): return f"step-item {s}"
    html = (
        f'<div class="steps">'
        f'<div class="{cls(s1)}"><div class="step-dot">1</div>העלאה</div>'
        f'<div class="step-line"></div>'
        f'<div class="{cls(s2)}"><div class="step-dot">2</div>הגדרות</div>'
        f'<div class="step-line"></div>'
        f'<div class="{cls(s3)}"><div class="step-dot">3</div>ייצוא</div>'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def timeline(pairs, total):
    if not pairs or total <= 0: return
    P = ["#4d9e7c","#62b891","#3a7a60","#74c9a4","#2e6050","#5aaf88"]
    bar = "".join(
        f'<div class="tl-seg" style="width:{max(d/total*100,.4):.2f}%;background:{P[i%len(P)]};"></div>'
        for i,(_, d) in enumerate(pairs)
    )
    cells = ""
    for i,(f,dur) in enumerate(pairs):
        b = get_b64(f)
        img = f'<img src="data:image/png;base64,{b}"/>' if b else '<div class="tl-vid">🎬</div>'
        cells += f'<div class="tl-cell">{img}<div class="tl-dur">{dur:.1f}s</div></div>'
    st.markdown(
        f'<div class="tl-wrap"><div class="tl-bar">{bar}</div>'
        f'<div class="tl-grid">{cells}</div></div>',
        unsafe_allow_html=True,
    )


# ─── HEADER ──────────────────────────────────────────────────────────────────

def _load_hero_b64(path, max_w: int = 1400, quality: int = 82) -> str | None:
    try:
        img = Image.open(path).convert("RGB")
        w, h = img.size
        if w > max_w:
            img = img.resize((max_w, int(h * max_w / w)), Image.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None

_hero_b64 = _load_hero_b64(Path(__file__).parent / "hero_image.jpg")

if _hero_b64:
    # Set the hero background via ::before on stAppViewContainer
    # This is the only reliable way to get truly full-width in Streamlit
    st.markdown(
        f"<style>"
        f"[data-testid='stAppViewContainer']::before {{"
        f"  background-image:"
        f"    linear-gradient(to bottom, rgba(13,17,23,0.05) 0%, rgba(13,17,23,0.35) 35%,"
        f"                    rgba(13,17,23,0.80) 60%, #0d1117 80%),"
        f"    url('data:image/jpeg;base64,{_hero_b64}');"
        f"  background-position: center top, center top;"
        f"}}"
        f"[data-testid='stAppViewContainer'] > .main > .block-container {{"
        f"  padding-top: 750px !important;"
        f"}}"
        f"@media (max-width: 640px) {{"
        f"  [data-testid='stAppViewContainer'] > .main > .block-container {{"
        f"    padding-top: 300px !important;"
        f"  }}"
        f"}}"
        f"</style>",
        unsafe_allow_html=True,
    )
    # Title block floated up into the hero area
    st.markdown(
        '<div class="hero-title-block">'
        '<div class="hero-h1">ילדי החורש</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    # Scroll-fade: Streamlit scrolls inside section.main, not on window
    _stc.html(
        """<style>body{margin:0;padding:0;overflow:hidden;height:0}</style>
<script>
(function() {
    var heroH = 200, minOp = 0.15;
    function getScrollY(win) {
        var selectors = [
            'section.main',
            '[data-testid="stAppViewContainer"]',
            '[data-testid="stMainBlockContainer"]',
            '.main',
            'section[tabindex="0"]',
        ];
        var best = 0;
        for (var i = 0; i < selectors.length; i++) {
            var el = win.document.querySelector(selectors[i]);
            if (el && el.scrollTop > best) best = el.scrollTop;
        }
        if (best > 0) return best;
        return win.scrollY || win.pageYOffset
            || win.document.documentElement.scrollTop
            || win.document.body.scrollTop || 0;
    }
    function update() {
        try {
            var win = window.parent;
            var sy = getScrollY(win);
            var op = Math.max(minOp, 1 - (sy / heroH) * (1 - minOp));
            win.document.documentElement.style.setProperty('--hero-opacity', op);
        } catch(e) {}
    }
    // attach scroll listeners to all candidates
    var win = window.parent;
    var candidates = [
        win, win.document, win.document.body,
        win.document.querySelector('section.main'),
        win.document.querySelector('[data-testid="stAppViewContainer"]'),
        win.document.querySelector('[data-testid="stMainBlockContainer"]'),
        win.document.querySelector('section[tabindex="0"]'),
    ];
    candidates.filter(Boolean).forEach(function(el) {
        el.addEventListener('scroll', update, {passive: true});
    });
    setInterval(update, 80);
    update();
})();
</script>""",
        height=1,
        scrolling=False,
    )
else:
    st.markdown(
        "<h1 style=\"font-size:4.5rem;font-family:'Mauritius',serif !important;\">"
        "ילדי החורש</h1>",
        unsafe_allow_html=True,
    )

st.markdown('<div class="hero-spacer" style="height:300px"></div><style>@media(max-width:640px){.hero-spacer{height:20px!important}}</style>', unsafe_allow_html=True)
st.divider()

# ─── UPLOAD ───────────────────────────────────────────────────────────────────

col1, col2 = st.columns(2)

with col1:
    sec("📸 תמונות וסרטונים")
    media_files = st.file_uploader(
        "מדיה", type=["jpg","jpeg","png","webp","mp4","mov","avi","m4v"],
        accept_multiple_files=True, label_visibility="collapsed", key="media_uploader",
    )
    if media_files:
        unames = {f.name for f in media_files}
        known  = set(st.session_state.media_order) | st.session_state.deleted_files
        if unames.isdisjoint(known):
            st.session_state.deleted_files = set()
        sync_order(media_files)

        # כווץ סרטונים חדשים אוטומטית ל-720p
        _new_vids = [f for f in media_files
                     if Path(f.name).suffix.lower() in VIDEO_EXTENSIONS
                     and f.name not in st.session_state.compressed_videos
                     and f.name not in st.session_state.deleted_files]
        for _vf in _new_vids:
            with st.spinner(f"🗜️ מכווץ {_vf.name}…"):
                _orig = _vf.getvalue()
                _cmp  = compress_video_cached(_orig, _vf.name)
                st.session_state.compressed_videos[_vf.name] = _cmp
                _saved = len(_orig) - len(_cmp)
                if _saved > 50_000:
                    st.caption(f"✅ {_vf.name} — חסכנו {_saved/1_048_576:.1f} MB")

        imgs = [f for f in media_files if Path(f.name).suffix.lower() in IMAGE_EXTENSIONS
                and f.name not in st.session_state.deleted_files]
        vids = [f for f in media_files if Path(f.name).suffix.lower() in VIDEO_EXTENSIONS
                and f.name not in st.session_state.deleted_files]
        st.markdown(
            f'<div class="info-pill">📸 <strong>{len(imgs)}</strong>&nbsp;תמונות'
            f'&nbsp;·&nbsp;🎥 <strong>{len(vids)}</strong>&nbsp;סרטונים</div>',
            unsafe_allow_html=True,
        )

with col2:
    sec("🎵 שיר")
    audio_file = st.file_uploader(
        "שיר", type=["mp3","wav","m4a","aac"],
        accept_multiple_files=False, label_visibility="collapsed", key="audio_uploader",
    )
    if audio_file:
        st.audio(audio_file)

    # ── YouTube option ──
    st.markdown(
        '<p style="text-align:center;color:rgba(255,255,255,0.3);'
        'margin:0.4rem 0 0.2rem;font-size:0.8rem;letter-spacing:1px;">— או —</p>',
        unsafe_allow_html=True,
    )
    _yt_col1, _yt_col2 = st.columns([5, 1])
    with _yt_col1:
        _yt_input = st.text_input(
            "YouTube", placeholder="🎬 הדביקי לינק יוטיוב לשיר…",
            label_visibility="collapsed", key="yt_url_input",
        )
    with _yt_col2:
        _yt_btn = st.button("⬇️", key="yt_dl_btn", help="הורד שיר מיוטיוב")

    if _yt_btn and _yt_input:
        if not _is_youtube_url(_yt_input):
            st.error("נא להכניס לינק YouTube תקין")
        elif _yt_input != st.session_state.yt_cached_url:
            with st.spinner("⬇️ מוריד שיר מיוטיוב… (עשוי לקחת כ-30 שניות)"):
                try:
                    _ab, _title, _ext = download_youtube_audio(_yt_input)
                    st.session_state.yt_audio_bytes = _ab
                    st.session_state.yt_audio_title = _title
                    st.session_state.yt_audio_ext   = _ext
                    st.session_state.yt_cached_url  = _yt_input
                    st.rerun()
                except Exception as _e:
                    st.error(f"שגיאה בהורדה: {_e}")

    if st.session_state.yt_audio_bytes and not audio_file:
        _yt_ext  = st.session_state.yt_audio_ext or "m4a"
        _yt_mime = "audio/mp4" if _yt_ext == "m4a" else f"audio/{_yt_ext}"
        st.success(f"🎵 {st.session_state.yt_audio_title}")
        st.audio(st.session_state.yt_audio_bytes, format=_yt_mime)
        if st.button("🗑️ הסר שיר יוטיוב", key="yt_clear_btn", type="secondary"):
            st.session_state.yt_audio_bytes = None
            st.session_state.yt_audio_title = None
            st.session_state.yt_audio_ext   = "m4a"
            st.session_state.yt_cached_url  = None
            st.rerun()
        audio_file = _FakeAudioFile(st.session_state.yt_audio_bytes, f"youtube_audio.{_yt_ext}")

# step bar
_s1 = "done"   if (media_files and audio_file) else "active"
_s2 = "active" if (media_files and audio_file) else "inactive"
steps_bar(_s1, _s2, "inactive")

# ─── REORDER ──────────────────────────────────────────────────────────────────

_DND_KEY = "dnd_media_order"

if media_files:
    st.divider()
    sec("🗂️ סדר הקטעים — גרור לסידור מחדש")

    od = ordered(media_files)
    items_data = [{"name": f.name, "thumb": get_b64(f)} for f in od]

    result = _sortable_media(items=items_data, key=_DND_KEY, default=None)

    if result:
        action = result.get("action")
        if action == "reorder":
            new_order = result.get("order", [])
            current = st.session_state.media_order
            if new_order and new_order != current:
                st.session_state.media_order = new_order
                st.session_state[_DND_KEY] = None
                st.rerun()
        elif action == "delete":
            name = result.get("name", "")
            if name:
                st.session_state.deleted_files.add(name)
                if name in st.session_state.media_order:
                    st.session_state.media_order.remove(name)
                st.session_state[_DND_KEY] = None
                st.rerun()


# ─── SETTINGS ─────────────────────────────────────────────────────────────────

st.divider()
sec("⚙️ הגדרות")

ca, cb = st.columns(2)
with ca:
    beats_per_clip = st.number_input(
        "ביטים לכל תמונה", min_value=1, max_value=8, value=2, step=1,
        help="1 = מהיר · 4 = איטי",
    )
with cb:
    order_opt = st.selectbox("סדר", options=["כפי שהוגדר", "ערבוב אקראי"])

_hv = bool(media_files and any(
    Path(f.name).suffix.lower() in VIDEO_EXTENSIONS for f in ordered(media_files)
))
video_dur_sec = float(st.number_input(
    "⏱️ שניות לכל סרטון", min_value=1.0, max_value=60.0, value=3.0, step=0.5,
    help="כמה שניות להציג כל קליפ וידאו",
)) if _hv else 3.0

if _hv and media_files:
    _vid_files = [f for f in ordered(media_files) if Path(f.name).suffix.lower() in VIDEO_EXTENSIONS]
    if _vid_files:
        sec("🔊 עוצמת שמע לסרטונים")
        _vcols = st.columns(min(len(_vid_files), 4))
        for _ci, _vf in enumerate(_vid_files):
            with _vcols[_ci % len(_vcols)]:
                _short = _vf.name if len(_vf.name) <= 20 else _vf.name[:17] + "…"
                st.number_input(
                    _short,
                    min_value=0, max_value=100,
                    value=0, step=5,
                    key=f"vol_{_vf.name}",
                )

audio_start = 0.0
if audio_file:
    adur = cached_dur(audio_file.getvalue(), audio_file.name)
    if adur > 5:
        sec("🎵 שיר רקע")
        def fmt(s): return f"{int(s)//60}:{int(s)%60:02d}"
        raw = st.number_input(
            "התחל שיר מ- (שניות)",
            min_value=0, max_value=int(adur)-3, value=0, step=1,
            help="דלג על האינטרו",
        )
        audio_start = float(raw)
        if audio_start > 0:
            st.caption(f"מתחיל ב-**{fmt(audio_start)}** · אורך: {fmt(adur)}")

# ─── PREVIEW ──────────────────────────────────────────────────────────────────

if media_files and audio_file:
    st.divider()
    sec("🎬 תצוגה מקדימה")

    with st.spinner("מנתח ביטים..."):
        try:
            bt = cached_beats(audio_file.getvalue(), audio_file.name, off=audio_start)
        except Exception as e:
            st.warning(f"שגיאה בניתוח ביטים: {e}"); bt = None

    if bt:
        op   = ordered(media_files)
        durs = get_durations_mixed(bt, op, beats_per_clip, video_dur_sec)
        tot  = sum(durs)
        bpm  = len(bt) / (bt[-1] / 60) if bt else 0
        m, s = int(tot // 60), int(tot % 60)

        mc1, mc2, mc3 = st.columns(3)
        mc1.metric("BPM",    f"~{bpm:.0f}")
        mc2.metric("ביטים",  len(bt))
        mc3.metric("אורך",   f"{m}:{s:02d}")

        st.write("")
        timeline(list(zip(op, durs))[:14], tot)
        if len(op) > 14:
            st.caption(f"... ועוד {len(op)-14} קטעים")

st.divider()

# ─── GENERATE ─────────────────────────────────────────────────────────────────


if media_files and audio_file and st.button("🎬  צרי את הסרטון"):
    with tempfile.TemporaryDirectory() as tmpdir:
        tp = Path(tmpdir)

        od = ordered(media_files)
        if order_opt == "ערבוב אקראי":
            import random; od = od.copy(); random.shuffle(od)

        mpaths = []
        for f in od:
            if Path(f.name).suffix.lower() in VIDEO_EXTENSIONS:
                data = st.session_state.compressed_videos.get(f.name, f.getvalue())
            else:
                data = f.getvalue()
            p = tp / f.name; p.write_bytes(data); mpaths.append(str(p))

        ap = str(tp / audio_file.name)
        Path(ap).write_bytes(audio_file.getvalue())

        pb   = st.progress(0, text="🎵 מזהה ביטים...")
        stxt = st.empty()

        try:
            bt = get_beat_times(ap, offset=audio_start)
        except Exception as e:
            st.error(f"שגיאה: {e}"); st.stop()

        bpm_e = len(bt) / (bt[-1] / 60) if bt else 0
        stxt.markdown(f"✅ {len(bt)} ביטים · ~{bpm_e:.0f} BPM")
        pb.progress(0.15, text="מחשב אורכים...")

        durs = get_durations_mixed(bt, od, beats_per_clip, video_dur_sec)
        tot  = sum(durs); m, s = int(tot//60), int(tot%60)
        stxt.markdown(f"✅ {len(mpaths)} קטעים · {m}:{s:02d}")
        pb.progress(0.2, text="בונה סרטון...")

        out = str(tp / "reel.mp4")

        # אסוף עוצמות שמע לסרטונים
        _vvols = {
            f.name: st.session_state.get(f"vol_{f.name}", 0) / 100.0
            for f in od
            if Path(f.name).suffix.lower() in VIDEO_EXTENSIONS
        }

        # אם יש סרטונים בפרויקט — הנמך מוסיקה ל-20%
        _music_vol = 0.2 if _vvols else 1.0

        # Debug: show what was computed
        _dbg = " | ".join(f"{k}: {int(v*100)}%" for k, v in _vvols.items()) or "אין סרטונים"
        if _music_vol < 1.0:
            st.info(f"🔉 מוסיקת רקע: **{int(_music_vol*100)}%** — {_dbg}")
        else:
            st.caption(f"🎵 מוסיקת רקע: 100% — {_dbg}")

        def on_p(v, msg):
            pb.progress(min(v, 1.0), text=msg)
            stxt.markdown(f"⏳ {msg}")

        try:
            build_video(mpaths, ap, durs, out, on_p, audio_start, _vvols, _music_vol)
        except Exception as e:
            st.error(f"שגיאה: {e}")
            import traceback; st.code(traceback.format_exc())
            st.stop()

        pb.progress(1.0, text="✅ מוכן!")
        stxt.markdown("🎉 **הסרטון מוכן!**")
        with open(out, "rb") as f:
            st.session_state.rendered_video = f.read()

# ─── RESULT ───────────────────────────────────────────────────────────────────

if st.session_state.rendered_video:
    st.success("הסרטון נוצר בהצלחה!")
    st.video(st.session_state.rendered_video)
    st.download_button(
        "⬇️  הורדי את הסרטון",
        data=st.session_state.rendered_video,
        file_name="reel_beat_sync.mp4",
        mime="video/mp4",
        use_container_width=True,
    )
