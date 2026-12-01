import streamlit as st
import streamlit.components.v1 as components
import sqlite3
import hashlib
import secrets
import html
import csv
import io
import json
from datetime import datetime
from template_catalog import TEMPLATE_CATALOG, PHOTO_PREVIEW_ASSETS, DEFAULT_LAYER_POSITIONS, DEFAULT_IMAGE_LAYER, DEFAULT_SHAPE_LAYERS, DEFAULT_LAYER_ORDER, normalize_image_layer, normalize_shape_layers, normalize_layer_order, render_preview_data_uri, render_preview_svg, customize_template, get_template_photo_preview, fetch_photo_preview_bytes, search_templates, template_page_state_key
from project_store import initialize_projects_table, save_project, list_projects, format_media_attribution
from media_library import MediaLibraryError, search_commons_media
from png_export import build_png_export_html
from canvas_editor import render_canvas_editor
from canvas_drag import apply_canvas_drag
from canvas_resize import apply_canvas_resize

# =====================================
# NUMBER ONE - AI AD STUDIO
# =====================================

st.set_page_config(
    page_title="NUMBER ONE | استوديو الإعلانات",
    page_icon="👑",
    layout="wide"
)

DB = "number_one.db"


@st.cache_data(ttl=3600, show_spinner=False)
def cached_commons_search(query, media_type, limit):
    """Cache Commons searches for one hour to reduce external requests."""
    return search_commons_media(query, media_type=media_type, limit=limit)


@st.cache_data(ttl=600, max_entries=32, show_spinner=False)
def cached_template_photo(url):
    """Cache small, validated Wikimedia preview bytes for ten minutes."""
    return fetch_photo_preview_bytes(url)


# =====================================
# قاعدة البيانات
# =====================================

def connect_db():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def template_details_text(template):
    """Build editable Arabic brief text from a selected catalog template."""
    headline = template.get("headline") or template.get("topic", "")
    subtitle = template.get("subtitle") or (
        f"{template.get('format', '')} · {template.get('style', '')}"
    )
    lines = [
        f"القالب المختار: {template.get('title', '')}",
        f"رقم القالب: {template.get('id', '')}",
        f"المجال: {template.get('category', '')}",
        f"العنوان الظاهر: {headline}",
        f"النص المساعد: {subtitle}",
        f"المقاس: {template.get('format', '')}",
        f"الأسلوب: {template.get('style', '')}",
        f"فكرة التصميم: {template.get('description', '')}",
    ]
    if template.get("price"):
        lines.append(f"السعر أو العرض: {template['price']}")
    if template.get("call_to_action"):
        lines.append(f"الدعوة للإجراء: {template['call_to_action']}")
    lines.append("أضف اسم مشروعك والتفاصيل التي تريد ظهورها في الإعلان.")
    return chr(10).join(lines)


def template_editor_state_key(template, field):
    """Return a stable Streamlit widget key for one selected template field."""
    return f"template_editor_{template.get('id', 'selected')}_{field}"


def initialize_template_editor_state(template):
    """Load saved/default editor values before the editor widgets are created."""
    format_name = str(template.get("format") or "").strip()
    style_name = str(template.get("style") or "").strip()
    defaults = {
        "headline": template.get("headline") or template.get("topic") or "",
        "subtitle": template.get("subtitle") or " · ".join(
            part for part in (format_name, style_name) if part
        ),
        "price": template.get("price") or "",
        "call_to_action": template.get("call_to_action") or "اكتشف العرض",
        "accent": template.get("accent") or "#F0CC70",
        "deep": template.get("deep") or "#243B53",
        "symbol": template.get("symbol") or "✦",
    }
    for field, value in defaults.items():
        st.session_state[template_editor_state_key(template, field)] = str(value)

    saved_visibility = template.get("layer_visibility")
    if not isinstance(saved_visibility, dict):
        saved_visibility = {}
    for layer_name in ("headline", "subtitle", "price", "call_to_action", "symbol"):
        st.session_state[
            template_editor_state_key(template, f"layer_{layer_name}")
        ] = bool(saved_visibility.get(layer_name, True))

    saved_positions = template.get("layer_positions")
    if not isinstance(saved_positions, dict):
        saved_positions = {}
    for layer_name, default_position in DEFAULT_LAYER_POSITIONS.items():
        position = saved_positions.get(layer_name)
        if not isinstance(position, dict):
            position = default_position
        for axis in ("x", "y"):
            coordinate = position.get(axis, default_position[axis])
            if isinstance(coordinate, bool) or not isinstance(coordinate, int) or not 0 <= coordinate <= 100:
                coordinate = default_position[axis]
            st.session_state[
                template_editor_state_key(template, f"position_{layer_name}_{axis}")
            ] = coordinate
    saved_image_layer = normalize_image_layer(template.get("image_layer"))
    for field, value in saved_image_layer.items():
        st.session_state[
            template_editor_state_key(template, f"image_{field}")
        ] = value

    saved_shapes = normalize_shape_layers(template.get("shape_layers"))
    for shape_name, settings in saved_shapes.items():
        for field, value in settings.items():
            st.session_state[
                template_editor_state_key(template, f"shape_{shape_name}_{field}")
            ] = value
    st.session_state[template_editor_state_key(template, "layer_order")] = (
        normalize_layer_order(template.get("layer_order"))
    )


def rows_to_csv(rows):
    """تحويل نتائج قاعدة البيانات إلى ملف CSV مناسب لبرنامج الجداول."""
    if not rows:
        return "".encode("utf-8-sig")

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()

    # منع تفسير القيم التي أدخلها المستخدم كمعادلات عند فتح CSV في برامج الجداول.
    safe_rows = []
    for row in rows:
        safe_row = {}
        for key, value in dict(row).items():
            cell = "" if value is None else str(value)
            if cell.lstrip().startswith(("=", "+", "-", "@")):
                cell = "'" + cell
            safe_row[key] = cell
        safe_rows.append(safe_row)

    writer.writerows(safe_rows)
    return output.getvalue().encode("utf-8-sig")


def setup_db():
    con = connect_db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            plan TEXT DEFAULT 'Free',
            created TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            method TEXT NOT NULL,
            amount TEXT NOT NULL,
            reference TEXT NOT NULL,
            status TEXT DEFAULT 'قيد المراجعة',
            created TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            category TEXT NOT NULL,
            details TEXT NOT NULL,
            contact TEXT NOT NULL,
            created TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'جديد'
        )
    """)

    # إنشاء جدول المشاريع دون المساس بجداول المستخدمين أو المدفوعات أو الطلبات.
    initialize_projects_table(con)

    # ترقية قواعد البيانات القديمة دون حذف الطلبات السابقة.
    order_columns = {
        row["name"] for row in cur.execute("PRAGMA table_info(orders)").fetchall()
    }
    if "status" not in order_columns:
        cur.execute(
            "ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'جديد'"
        )

    con.commit()
    con.close()


setup_db()


# =====================================
# كلمات المرور
# =====================================

def password_hash(password):
    salt = st.secrets.get(
        "NUMBER_ONE_PASSWORD_SALT",
        "change-this-salt-before-production"
    )

    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()


def register_user(username, password):
    con = connect_db()

    try:
        con.execute("""
            INSERT INTO users
            (username, password, plan, created)
            VALUES (?, ?, 'Free', ?)
        """, (
            username.strip(),
            password_hash(password),
            datetime.now().strftime("%Y-%m-%d %H:%M")
        ))

        con.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        con.close()


def login_user(username, password):
    con = connect_db()

    user = con.execute(
        "SELECT username, password, plan FROM users WHERE username=?",
        (username.strip(),)
    ).fetchone()

    con.close()

    if user and secrets.compare_digest(
        user[1],
        password_hash(password)
    ):
        return {"username": user[0], "plan": user[2]}

    return None


# =====================================
# التصميم والألوان
# =====================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: Cairo, sans-serif;
}

.stApp {
    background:
        radial-gradient(circle at top right, #1b3157, transparent 38%),
        linear-gradient(135deg, #070b16, #111a2e);
    color: #f5f7ff;
}

/* إلغاء القائمة الجانبية بالكامل */
section[data-testid="stSidebar"],
[data-testid="stSidebar"],
button[kind="header"] {
    display: none !important;
}
[data-testid="stAppViewContainer"] > .main {
    margin-left: 0 !important;
}
.block-container {
    max-width: 1440px;
    padding-top: 1.4rem;
    padding-bottom: 3rem;
}
.top-brand {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 18px 22px;
    margin: 0 0 18px;
    border: 1px solid rgba(215,180,93,.45);
    border-radius: 20px;
    background: linear-gradient(110deg, rgba(28,45,75,.96), rgba(10,17,32,.96));
    box-shadow: 0 12px 35px rgba(0,0,0,.18);
}
.brand-mark { font-size: 35px; }
.brand-name { color: #f0cc70; font-size: 25px; font-weight: 800; letter-spacing: 1px; }
.brand-caption { color: #b9c6dc; font-size: 12px; }
.brand-status { margin-right: auto; color: #8ee0b0; font-size: 12px; }
.welcome-strip {
    padding: 10px 15px;
    margin-bottom: 12px;
    border-radius: 12px;
    color: #e7edf8;
    background: rgba(31,49,77,.7);
    border: 1px solid #344663;
}
div[role="radiogroup"] {
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    padding: 10px;
    border: 1px solid #344663;
    border-radius: 16px;
    background: rgba(12,21,38,.92);
    margin-bottom: 22px;
}
div[role="radiogroup"] label {
    background: #192943;
    border: 1px solid #344663;
    border-radius: 11px;
    padding: 7px 12px;
}
div[role="radiogroup"] label p { color: #eaf0fb; font-size: 13px; }


.hero {
    background: linear-gradient(135deg, #192a49, #0b1221);
    border: 1px solid #d7b45d;
    border-radius: 22px;
    padding: 28px 16px;
    text-align: center;
    margin-bottom: 25px;
}

.hero h1 {
    color: #f0cc70;
    font-size: 40px;
    font-weight: 800;
}

.hero p {
    color: #d7dfef;
    font-size: 16px;
}

.card {
    background: linear-gradient(145deg, #19243a, #0d1526);
    border: 1px solid #344663;
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 15px;
}

.gold {
    color: #f0cc70;
}

div.stButton > button {
    background: linear-gradient(135deg, #f0cc70, #b78a35);
    color: #111827;
    font-weight: 800;
    border: none;
    border-radius: 10px;
    min-height: 42px;
    width: 100%;
}

div.stButton > button:hover {
    background: #ffe6a0;
    color: #111827;
}

.stTextInput input, .stTextArea textarea {
    background: #111c30;
    color: white;
    border: 1px solid #344663;
}

hr {
    border-color: #344663;
}

/* واجهة سطح المكتب الاحترافية */
@media (min-width: 1100px) {
    .block-container {
        max-width: 1680px;
        padding: 2.1rem 3.2rem 4rem;
    }
    .top-brand {
        min-height: 112px;
        padding: 24px 34px;
        border-radius: 24px;
        margin-bottom: 24px;
    }
    .brand-mark { font-size: 48px; }
    .brand-name { font-size: 32px; letter-spacing: 2px; }
    .brand-caption { font-size: 14px; }
    .brand-status { font-size: 14px; }
    .welcome-strip {
        padding: 15px 22px;
        margin-bottom: 18px;
        font-size: 15px;
    }
    div[role="radiogroup"] {
        display: grid !important;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 10px;
        padding: 14px;
        margin-bottom: 30px;
        border-radius: 20px;
    }
    div[role="radiogroup"] label {
        display: flex;
        justify-content: center;
        align-items: center;
        min-height: 52px;
        padding: 10px 14px;
        border-radius: 13px;
        transition: all .2s ease;
        text-align: center;
    }
    div[role="radiogroup"] label:hover {
        border-color: #d7b45d;
        background: #243958;
        transform: translateY(-2px);
    }
    div[role="radiogroup"] label p {
        font-size: 14px;
        font-weight: 700;
        margin: 0;
    }
    .hero {
        padding: 52px 36px;
        border-radius: 28px;
        margin-bottom: 34px;
    }
    .hero h1 { font-size: 52px; }
    .hero p { font-size: 19px; }
    .card {
        padding: 28px;
        border-radius: 22px;
        min-height: 150px;
        box-shadow: 0 14px 34px rgba(0,0,0,.16);
        transition: transform .2s ease, border-color .2s ease;
    }
    .card:hover {
        transform: translateY(-4px);
        border-color: rgba(240,204,112,.75);
    }
    h1 { font-size: 2.25rem !important; }
    h2 { font-size: 1.8rem !important; }
    h3 { font-size: 1.3rem !important; }
    p, li, label, .stMarkdown { line-height: 1.85; }
    div.stButton > button, .stDownloadButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        min-height: 50px;
        border-radius: 13px;
        font-size: 15px;
    }
    .stTextInput input, .stTextArea textarea,
    div[data-baseweb="select"] > div {
        min-height: 48px;
        border-radius: 12px;
    }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #192a45, #101a2d);
        border: 1px solid #344663;
        border-radius: 18px;
        padding: 20px 22px;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid #344663;
        border-radius: 14px;
        overflow: hidden;
    }
}
/* توازن العرض على الأجهزة المتوسطة والهواتف */
@media (max-width: 1099px) {
    .block-container {
        padding-left: 1.2rem;
        padding-right: 1.2rem;
    }
    div[role="radiogroup"] {
        display: flex;
        overflow-x: auto;
        flex-wrap: nowrap;
        white-space: nowrap;
        scrollbar-width: thin;
    }
    div[role="radiogroup"] label { flex: 0 0 auto; }
}
@media (max-width: 640px) {
    .top-brand { padding: 14px; gap: 9px; }
    .brand-mark { font-size: 27px; }
    .brand-name { font-size: 20px; }
    .brand-caption { font-size: 10px; }
    .brand-status { display: none; }
    .hero h1 { font-size: 29px; }
    .card { padding: 16px; }
}

</style>
""", unsafe_allow_html=True)


# =====================================
# رأس الموقع
# =====================================

# =====================================
# القائمة الرئيسية
# =====================================

username = st.session_state.get("username")

pages = [
    "🏠 الرئيسية",
    "🎨 قوالب الإعلانات",
    "🖼️ مكتبة الوسائط",
    "🤖 صانع الإعلان",
    "🎬 طلب تصميم",
    "💎 الاشتراكات",
    "💳 طلب الدفع",
    "👤 حسابي",
    "📞 التواصل",
    "🛡️ الإدارة"
]

if not username:
    pages.extend(["🔐 تسجيل الدخول", "📝 إنشاء حساب"])
else:
    pages = [p for p in pages if p not in ("🔐 تسجيل الدخول", "📝 إنشاء حساب")]

# شريط تنقل علوي بدل القائمة الجانبية
st.markdown("""
<div class="top-brand">
  <div class="brand-mark">👑</div>
  <div>
    <div class="brand-name">NUMBER ONE</div>
    <div class="brand-caption">منصتك الإبداعية للتصميم والتجارة الرقمية</div>
  </div>
  <div class="brand-status">● المنصة متاحة</div>
</div>
""", unsafe_allow_html=True)

if username:
    st.markdown(
        f'<div class="welcome-strip">مرحبًا، <b>{html.escape(str(username))}</b> · يسعدنا وجودك في NUMBER ONE</div>',
        unsafe_allow_html=True
    )

if st.session_state.pop("template_navigation_pending", False):
    st.session_state["main_navigation"] = "🤖 صانع الإعلان"

page = st.radio(
    "التنقل الرئيسي",
    pages,
    horizontal=True,
    label_visibility="collapsed",
    key="main_navigation"
)

nav_left, nav_right = st.columns([5, 1])
with nav_right:
    if username and st.button("تسجيل الخروج", key="top_logout"):
        st.session_state.pop("username", None)
        st.session_state["admin_ok"] = False
        st.rerun()


# =====================================
# الرئيسية
# =====================================

if page == "🏠 الرئيسية":

    st.subheader("مرحبًا بك في NUMBER ONE")

    st.write(
        "منصة تساعدك على إعداد أفكار الإعلانات "
        "وكتابة أوصاف جاهزة لأدوات التصميم."
    )

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("""
        <div class="card">
            <h3 class="gold">🎨 القوالب</h3>
            <p>أفكار إعلانية لمجالات متنوعة.</p>
        </div>
        """, unsafe_allow_html=True)

    with c2:
        st.markdown("""
        <div class="card">
            <h3 class="gold">🤖 صانع الإعلان</h3>
            <p>أنشئ وصفًا إعلانيًا يناسب مشروعك.</p>
        </div>
        """, unsafe_allow_html=True)

    with c3:
        st.markdown("""
        <div class="card">
            <h3 class="gold">💎 Pro</h3>
            <p>نظام اشتراكات قابل للتطوير.</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("### كيف تستخدم الموقع؟")

    st.write("1. اختر مجال الإعلان.")
    st.write("2. أدخل اسم مشروعك.")
    st.write("3. أنشئ وصف الإعلان.")
    st.write("4. نزّل الوصف واستخدمه في أداة التصميم.")

    st.info("🎬 توليد الصور والفيديوهات مباشرة داخل المنصة: قريبًا.") 
    st.caption("يمكنك حاليًا إنشاء وصف إعلاني وتجهيزه لاستخدامه في أدوات التصميم.")


# =====================================
# قوالب الإعلانات
# =====================================

elif page == "🎨 قوالب الإعلانات":

    st.subheader("🎨 مكتبة قوالب NUMBER ONE")
    photo_preview_count = sum(
        1 for template in TEMPLATE_CATALOG
        if get_template_photo_preview(template) is not None
    )
    st.caption(
        f"تضم المكتبة 400 صيغة بداية موزعة على 10 مجالات و5 مقاسات. "
        f"أضيفت {len(PHOTO_PREVIEW_ASSETS)} صور فوتوغرافية مرخصة تغطي "
        f"{photo_preview_count} صيغة قالب، وتبقى بقية المعاينات SVG أصلية. "
        "ليست ملفات PSD أو Canva متعددة الطبقات."
    )

    filter_col1, filter_col2, filter_col3 = st.columns([2, 1, 1])
    with filter_col1:
        search_query = st.text_input(
            "ابحث باسم القالب أو المجال أو المقاس",
            placeholder="مثال: قهوة، عقارات، قصة عمودية...",
            key="template_search"
        )
    with filter_col2:
        category_options = ["كل المجالات"] + sorted(
            {item["category"] for item in TEMPLATE_CATALOG}
        )
        selected_category = st.selectbox(
            "المجال",
            category_options,
            key="template_category_filter"
        )
    with filter_col3:
        format_options = ["كل المقاسات"] + sorted(
            {item["format"] for item in TEMPLATE_CATALOG}
        )
        selected_format = st.selectbox(
            "المقاس",
            format_options,
            key="template_format_filter"
        )

    filtered_templates = search_templates(
        query=search_query,
        category=None if selected_category == "كل المجالات" else selected_category,
        format_name=None if selected_format == "كل المقاسات" else selected_format,
    )

    metric_a, metric_b, metric_c = st.columns(3)
    metric_a.metric("إجمالي الصيغ", f"{len(TEMPLATE_CATALOG):,}")
    metric_b.metric("نتائج البحث", f"{len(filtered_templates):,}")
    metric_c.metric("المجالات", len(category_options) - 1)

    if not filtered_templates:
        st.warning("لم نعثر على قالب يطابق البحث. جرّب كلمة أخرى أو غيّر المجال.")
    else:
        page_size = st.selectbox(
            "عدد القوالب في الصفحة",
            [6, 9, 12],
            index=1,
            key="template_page_size"
        )
        total_pages = max(
            1,
            (len(filtered_templates) + page_size - 1) // page_size
        )
        page_options = list(range(1, total_pages + 1))
        page_number = st.selectbox(
            f"صفحة النتائج (من {total_pages})",
            page_options,
            key=template_page_state_key(filtered_templates, page_size)
        )

        first_item = (page_number - 1) * page_size
        visible_templates = filtered_templates[first_item:first_item + page_size]
        st.caption(
            f"عرض {first_item + 1}–{first_item + len(visible_templates)} "
            f"من أصل {len(filtered_templates)} نتيجة."
        )

        preview_columns = st.columns(3)
        for index, item in enumerate(visible_templates):
            with preview_columns[index % 3]:
                photo_preview = get_template_photo_preview(item)
                safe_title = html.escape(item["title"])
                safe_category = html.escape(item["category"])
                safe_format = html.escape(item["format"])
                safe_style = html.escape(item["style"])

                photo_bytes = (
                    cached_template_photo(photo_preview["preview_url"])
                    if photo_preview
                    else None
                )
                if photo_preview and photo_bytes:
                    st.image(
                        photo_bytes,
                        caption=f"معاينة فوتوغرافية: {photo_preview['title']}",
                        use_container_width=True,
                    )
                    st.markdown(
                        f"""
                        <div class="card" style="padding:10px;min-height:0">
                            <div style="padding:10px 4px 2px">
                                <div style="color:#f0cc70;font-size:12px">{safe_category}</div>
                                <h4 style="margin:5px 0;color:#ffffff">{safe_title}</h4>
                                <div style="color:#c7d2e5;font-size:12px">
                                    {safe_format} · {safe_style}
                                </div>
                                <div style="color:#8fa2bf;font-size:11px;margin-top:7px">
                                    {item["id"]} · صورة فوتوغرافية من Wikimedia Commons
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.caption(
                        f"المؤلف: {photo_preview['artist']} · "
                        f"الترخيص: {photo_preview['license_name']} — "
                        f"{photo_preview['license_notice']}"
                    )
                    st.link_button(
                        "صفحة المصدر والترخيص",
                        photo_preview["page_url"],
                        key=f"template_photo_source_{item['id']}",
                        use_container_width=True,
                    )
                else:
                    preview_uri = render_preview_data_uri(item)
                    st.markdown(
                        f"""
                        <div class="card" style="padding:10px;min-height:0">
                            <img
                                src="{preview_uri}"
                                alt="{safe_title}"
                                loading="lazy"
                                style="display:block;width:100%;height:auto;border-radius:12px"
                            >
                            <div style="padding:10px 4px 2px">
                                <div style="color:#f0cc70;font-size:12px">{safe_category}</div>
                                <h4 style="margin:5px 0;color:#ffffff">{safe_title}</h4>
                                <div style="color:#c7d2e5;font-size:12px">
                                    {safe_format} · {safe_style}
                                </div>
                                <div style="color:#8fa2bf;font-size:11px;margin-top:7px">
                                    {item["id"]} · معاينة SVG أصلية
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if photo_preview:
                        st.caption("تعذر تحميل الصورة الخارجية مؤقتًا؛ عُرضت معاينة SVG بدلًا منها.")
                        st.link_button(
                            "فتح صفحة الصورة والترخيص",
                            photo_preview["page_url"],
                            key=f"template_photo_fallback_source_{item['id']}",
                            use_container_width=True,
                        )

                if st.button(
                    "استخدام هذا القالب",
                    key=f"use_template_{item['id']}",
                    use_container_width=True
                ):
                    selected_template = dict(item)
                    if photo_preview:
                        selected_template["photo_preview"] = dict(photo_preview)
                    st.session_state["selected_template"] = selected_template
                    initialize_template_editor_state(selected_template)
                    st.session_state["template"] = item["title"]
                    st.session_state["selected_template_id"] = item["id"]
                    st.session_state["ad_details_input"] = template_details_text(
                        selected_template
                    )
                    st.session_state["template_selected_notice"] = item["title"]
                    st.session_state["template_navigation_pending"] = True
                    st.rerun()

    st.caption(
        "الصور الفوتوغرافية المعروضة عينة خارجية من Wikimedia Commons مع رابط المصدر والترخيص. "
        "بقية القوالب تستخدم معاينات SVG أصلية، ولا يتوفر بعد محرر طبقات كامل."
    )


# =====================================
# مكتبة الصور والفيديوهات المرخصة
# =====================================

elif page == "🖼️ مكتبة الوسائط":

    st.subheader("🖼️ مكتبة الصور والفيديوهات")
    st.caption(
        "بحث مباشر في ملفات ويكيميديا كومنز. نعرض فقط الملفات التي تحمل ترخيصًا واضحًا "
        "يسمح مبدئيًا بالاستخدام التجاري، مع إظهار صفحة المصدر وشروط الترخيص."
    )

    search_col, type_col = st.columns([3, 1])
    with search_col:
        media_query = st.text_input(
            "ابحث عن صورة أو فيديو",
            placeholder="مثال: قهوة، طبيعة، هاتف، مطعم...",
            key="commons_media_query_input",
        )
    with type_col:
        media_type_label = st.selectbox(
            "نوع الوسائط",
            ["صور", "فيديوهات"],
            key="commons_media_type_input",
        )

    selected_media_type = "image" if media_type_label == "صور" else "video"
    if st.button("🔎 البحث في مكتبة الوسائط", key="commons_media_search_button"):
        st.session_state.pop("commons_media_results", None)
        if len(media_query.strip()) < 2:
            st.warning("اكتب حرفين على الأقل للبحث.")
        else:
            result_limit = 8 if selected_media_type == "image" else 4
            try:
                with st.spinner("جارٍ البحث عن ملفات مرخصة..."):
                    found_media = cached_commons_search(
                        media_query.strip(),
                        selected_media_type,
                        result_limit,
                    )
                st.session_state["commons_media_results"] = found_media
                st.session_state["commons_media_results_type"] = selected_media_type
                st.session_state["commons_media_results_query"] = media_query.strip()
            except ValueError as exc:
                st.warning(str(exc))
            except MediaLibraryError as exc:
                st.error(str(exc))

    media_results = st.session_state.get("commons_media_results", [])
    saved_media_type = st.session_state.get("commons_media_results_type")
    if saved_media_type == selected_media_type:
        st.caption(
            f"نتائج البحث عن «{html.escape(str(st.session_state.get('commons_media_results_query', '')))}» "
            f"— {len(media_results)} ملفًا اجتاز فحص الترخيص."
        )
        if not media_results:
            st.info(
                "لا توجد نتائج مطابقة بترخيص واضح في هذه الصفحة. جرّب كلمة أخرى؛ "
                "ولا نعرض الملفات ذات الترخيص المجهول أو غير التجاري أو التي تمنع التعديل."
            )
        else:
            media_columns = st.columns(2)
            for index, asset in enumerate(media_results):
                with media_columns[index % 2]:
                    safe_title = html.escape(asset["title"])
                    safe_license = html.escape(asset["license_name"])
                    safe_artist = html.escape(asset["artist"] or asset["credit"] or "غير مذكور في بيانات الملف")
                    if asset["media_type"] == "image":
                        st.image(
                            asset["preview_url"],
                            caption=asset["title"],
                            use_container_width=True,
                        )
                    else:
                        if asset["preview_url"] and asset["preview_url"] != asset["media_url"]:
                            st.image(
                                asset["preview_url"],
                                caption=f"معاينة: {asset['title']}",
                                use_container_width=True,
                            )
                        if asset["mime"] in {"video/webm", "video/mp4", "video/ogg"}:
                            st.video(
                                asset["media_url"],
                                format=asset["mime"],
                                autoplay=False,
                                muted=True,
                            )
                        else:
                            st.info("صيغة الفيديو قد لا تعمل داخل المتصفح؛ افتح الملف من صفحة المصدر.")

                    st.markdown(f"**{safe_title}**")
                    st.caption(f"الترخيص: {safe_license} · المؤلف/المصدر: {safe_artist}")
                    st.info(asset["license_notice"])
                    link_col1, link_col2 = st.columns(2)
                    with link_col1:
                        st.link_button(
                            "صفحة الملف والمصدر",
                            asset["page_url"],
                            use_container_width=True,
                        )
                    with link_col2:
                        if asset["license_url"]:
                            st.link_button(
                                "نص الترخيص",
                                asset["license_url"],
                                use_container_width=True,
                            )
                    if asset["attribution_required"]:
                        attribution = (
                            f"المؤلف: {asset['artist'] or asset['credit'] or asset['title']}\n"
                            f"الترخيص: {asset['license_name']}\n"
                            f"المصدر: {asset['page_url']}"
                        )
                        st.code(attribution, language=None)

                    if st.button(
                        "➕ إضافة هذا الوسيط إلى مشروعي",
                        key=f"attach_media_{selected_media_type}_{index}",
                        use_container_width=True,
                    ):
                        st.session_state["selected_media_asset"] = {
                            field: asset.get(field)
                            for field in (
                                "title", "media_type", "mime", "media_url",
                                "preview_url", "page_url", "license_name",
                                "license_url", "license_notice", "artist",
                                "credit", "description", "attribution_required",
                            )
                        }
                        st.success("تم اختيار الوسيط. انتقل إلى صانع الإعلان لإرفاقه بالمشروع.")
    elif media_results:
        st.caption("غيّرت نوع الوسائط؛ اضغط زر البحث لعرض نتائج النوع الجديد.")

    selected_asset = st.session_state.get("selected_media_asset")
    if selected_asset:
        st.markdown("### الوسيط المحدد لمشروعك")
        st.write(selected_asset.get("title", "وسيط محدد"))
        st.caption(
            f"النوع: {selected_asset.get('media_type', '')} · "
            f"الترخيص: {selected_asset.get('license_name', '')}"
        )
        st.link_button("فتح صفحة المصدر", selected_asset["page_url"])

    st.warning(
        "تنبيه: الترخيص لا يلغي حقوق العلامات التجارية أو الخصوصية أو حقوق الأشخاص الظاهرين. "
        "افتح صفحة كل ملف وراجع شروطه قبل استخدامه في إعلان تجاري. "
        "ملفات CC BY-SA تتطلب مراعاة شرط المشاركة بالمثل عند إعداد عمل مشتق."
    )


# =====================================
# صانع الإعلان
# =====================================

elif page == "🤖 صانع الإعلان":

    st.subheader("🤖 صانع وصف الإعلان")

    selected_notice = st.session_state.pop("template_selected_notice", None)
    if selected_notice:
        st.success(f"تم تحميل القالب «{selected_notice}» في نموذج الإعلان. أكمل بيانات مشروعك.")

    active_template = st.session_state.get("selected_template")
    pending_canvas_drag = st.session_state.pop("_pending_canvas_drag", None)
    if isinstance(active_template, dict) and isinstance(pending_canvas_drag, dict):
        pending_token = str(pending_canvas_drag.get("token") or "")
        if pending_token:
            st.session_state["_last_canvas_drag_token"] = pending_token
            if str(pending_canvas_drag.get("template_id") or "") == str(active_template.get("id") or ""):
                try:
                    active_template = apply_canvas_drag(active_template, pending_canvas_drag)
                except ValueError as exc:
                    st.warning(f"تعذر تطبيق حركة العنصر: {exc}")
                else:
                    st.session_state["selected_template"] = active_template
                    for layer_name, position in active_template["layer_positions"].items():
                        for axis in ("x", "y"):
                            st.session_state[
                                template_editor_state_key(active_template, f"position_{layer_name}_{axis}")
                            ] = int(position[axis])
                    image_settings = normalize_image_layer(active_template.get("image_layer"))
                    for axis in ("x", "y"):
                        st.session_state[
                            template_editor_state_key(active_template, f"image_{axis}")
                        ] = int(image_settings[axis])
                    shape_settings = normalize_shape_layers(active_template.get("shape_layers"))
                    for shape_name, settings in shape_settings.items():
                        for axis in ("x", "y"):
                            st.session_state[
                                template_editor_state_key(active_template, f"shape_{shape_name}_{axis}")
                            ] = int(settings[axis])


    pending_canvas_resize = st.session_state.pop("_pending_canvas_resize", None)
    if isinstance(active_template, dict) and isinstance(pending_canvas_resize, dict):
        resize_token = str(pending_canvas_resize.get("token") or "")
        if resize_token and resize_token != st.session_state.get("_last_canvas_resize_token"):
            st.session_state["_last_canvas_resize_token"] = resize_token
            if str(pending_canvas_resize.get("template_id") or "") == str(active_template.get("id") or ""):
                try:
                    active_template = apply_canvas_resize(active_template, pending_canvas_resize)
                except ValueError as exc:
                    st.warning(f"تعذر تغيير حجم العنصر: {exc}")
                else:
                    st.session_state["selected_template"] = active_template
                    resized_layer = pending_canvas_resize.get("layer")
                    if resized_layer == "image":
                        resized_settings = normalize_image_layer(active_template.get("image_layer"))
                        for field in ("x", "y", "width", "height"):
                            st.session_state[
                                template_editor_state_key(active_template, f"image_{field}")
                            ] = int(resized_settings[field])
                    elif resized_layer in DEFAULT_SHAPE_LAYERS:
                        resized_settings = normalize_shape_layers(
                            active_template.get("shape_layers")
                        )[resized_layer]
                        for field in ("x", "y", "width", "height"):
                            st.session_state[
                                template_editor_state_key(
                                    active_template, f"shape_{resized_layer}_{field}"
                                )
                            ] = int(resized_settings[field])

    if active_template:
        st.markdown("### ✏️ محرر معاينة القالب")
        st.caption(
            "عدّل العنوان والنص والسعر والدعوة للإجراء والألوان. "
            "تُحفظ هذه التعديلات مع بيانات القالب عند حفظ المشروع."
        )

        editor_defaults = {
            "headline": active_template.get("headline") or active_template.get("topic") or "",
            "subtitle": active_template.get("subtitle") or (
                f"{active_template.get('format', '')} · {active_template.get('style', '')}"
            ),
            "price": active_template.get("price") or "",
            "call_to_action": active_template.get("call_to_action") or "اكتشف العرض",
            "accent": active_template.get("accent") or "#F0CC70",
            "deep": active_template.get("deep") or "#243B53",
            "symbol": active_template.get("symbol") or "✦",
        }
        for field, default_value in editor_defaults.items():
            st.session_state.setdefault(
                template_editor_state_key(active_template, field),
                str(default_value),
            )

        saved_visibility = active_template.get("layer_visibility")
        if not isinstance(saved_visibility, dict):
            saved_visibility = {}
        for layer_name in ("headline", "subtitle", "price", "call_to_action", "symbol"):
            st.session_state.setdefault(
                template_editor_state_key(active_template, f"layer_{layer_name}"),
                bool(saved_visibility.get(layer_name, True)),
            )

        saved_positions = active_template.get("layer_positions")
        if not isinstance(saved_positions, dict):
            saved_positions = {}
        for layer_name, default_position in DEFAULT_LAYER_POSITIONS.items():
            position = saved_positions.get(layer_name)
            if not isinstance(position, dict):
                position = default_position
            for axis in ("x", "y"):
                state_key = template_editor_state_key(
                    active_template, f"position_{layer_name}_{axis}"
                )
                coordinate = position.get(axis, default_position[axis])
                if (
                    isinstance(coordinate, bool)
                    or not isinstance(coordinate, int)
                    or not 0 <= coordinate <= 100
                ):
                    coordinate = default_position[axis]
                st.session_state.setdefault(state_key, coordinate)

        saved_image_layer = normalize_image_layer(active_template.get("image_layer"))
        for field, value in saved_image_layer.items():
            st.session_state.setdefault(
                template_editor_state_key(active_template, f"image_{field}"),
                value,
            )

        saved_shapes = normalize_shape_layers(active_template.get("shape_layers"))
        for shape_name, settings in saved_shapes.items():
            for field, value in settings.items():
                st.session_state.setdefault(
                    template_editor_state_key(active_template, f"shape_{shape_name}_{field}"),
                    value,
                )
        order_state_key = template_editor_state_key(active_template, "layer_order")
        st.session_state.setdefault(
            order_state_key,
            normalize_layer_order(active_template.get("layer_order")),
        )

        with st.expander("فتح أدوات تعديل القالب", expanded=True):
            edit_col1, edit_col2 = st.columns(2)
            with edit_col1:
                edited_headline = st.text_input(
                    "العنوان الرئيسي",
                    max_chars=44,
                    key=template_editor_state_key(active_template, "headline"),
                )
                edited_price = st.text_input(
                    "السعر أو العرض (اختياري)",
                    max_chars=28,
                    key=template_editor_state_key(active_template, "price"),
                )
                edited_accent = st.color_picker(
                    "لون التمييز",
                    key=template_editor_state_key(active_template, "accent"),
                )
            with edit_col2:
                edited_subtitle = st.text_input(
                    "النص المساعد",
                    max_chars=70,
                    key=template_editor_state_key(active_template, "subtitle"),
                )
                edited_cta = st.text_input(
                    "نص زر الدعوة للإجراء",
                    max_chars=28,
                    key=template_editor_state_key(active_template, "call_to_action"),
                )
                edited_deep = st.color_picker(
                    "لون الخلفية الداخلية",
                    key=template_editor_state_key(active_template, "deep"),
                )
            edited_symbol = st.text_input(
                "الرمز أو الأيقونة النصية",
                max_chars=8,
                key=template_editor_state_key(active_template, "symbol"),
            )

            st.markdown("#### إظهار وإخفاء عناصر التصميم")
            layer_col1, layer_col2 = st.columns(2)
            with layer_col1:
                show_headline = st.checkbox(
                    "إظهار العنوان الرئيسي",
                    key=template_editor_state_key(active_template, "layer_headline"),
                )
                show_subtitle = st.checkbox(
                    "إظهار النص المساعد",
                    key=template_editor_state_key(active_template, "layer_subtitle"),
                )
                show_price = st.checkbox(
                    "إظهار السعر أو العرض",
                    key=template_editor_state_key(active_template, "layer_price"),
                )
            with layer_col2:
                show_cta = st.checkbox(
                    "إظهار زر الدعوة للإجراء",
                    key=template_editor_state_key(active_template, "layer_call_to_action"),
                )
                show_symbol = st.checkbox(
                    "إظهار الرمز أو الأيقونة",
                    key=template_editor_state_key(active_template, "layer_symbol"),
                )

            st.markdown("#### تحريك مواضع عناصر التصميم")
            position_labels = {
                "headline": "العنوان الرئيسي",
                "subtitle": "النص المساعد",
                "price": "السعر أو العرض",
                "call_to_action": "زر الدعوة للإجراء",
                "symbol": "الرمز أو الأيقونة",
            }
            selected_position_layer = st.selectbox(
                "اختر العنصر الذي تريد تحريكه",
                options=list(DEFAULT_LAYER_POSITIONS),
                format_func=lambda layer_name: position_labels[layer_name],
                key=template_editor_state_key(active_template, "position_layer"),
            )
            position_col1, position_col2 = st.columns(2)
            with position_col1:
                edited_position_x = st.slider(
                    "الموضع الأفقي",
                    min_value=0,
                    max_value=100,
                    step=1,
                    key=template_editor_state_key(
                        active_template, f"position_{selected_position_layer}_x"
                    ),
                    help="حرّك العنصر أفقيًا داخل المساحة الآمنة للقالب.",
                )
            with position_col2:
                edited_position_y = st.slider(
                    "الموضع العمودي",
                    min_value=0,
                    max_value=100,
                    step=1,
                    key=template_editor_state_key(
                        active_template, f"position_{selected_position_layer}_y"
                    ),
                    help="حرّك العنصر عموديًا داخل المساحة الآمنة للقالب.",
                )

            st.markdown("#### التحكم في طبقة الصورة")
            current_media = st.session_state.get("selected_media_asset")
            if not (
                isinstance(current_media, dict)
                and current_media.get("media_type") == "image"
            ):
                st.caption("اختر صورة من «مكتبة الوسائط» لإظهارها داخل القالب.")
            image_col1, image_col2 = st.columns(2)
            with image_col1:
                show_editor_image = st.checkbox(
                    "إظهار الصورة داخل التصميم",
                    key=template_editor_state_key(active_template, "image_visible"),
                )
                edited_image_x = st.slider(
                    "موضع الصورة أفقيًا",
                    min_value=0,
                    max_value=100,
                    step=1,
                    key=template_editor_state_key(active_template, "image_x"),
                )
                edited_image_width = st.slider(
                    "عرض الصورة",
                    min_value=10,
                    max_value=80,
                    step=1,
                    key=template_editor_state_key(active_template, "image_width"),
                )
            with image_col2:
                edited_image_y = st.slider(
                    "موضع الصورة عموديًا",
                    min_value=0,
                    max_value=100,
                    step=1,
                    key=template_editor_state_key(active_template, "image_y"),
                )
                edited_image_height = st.slider(
                    "ارتفاع الصورة",
                    min_value=10,
                    max_value=80,
                    step=1,
                    key=template_editor_state_key(active_template, "image_height"),
                )
                edited_image_rotation = st.slider(
                    "تدوير الصورة (درجة)",
                    min_value=-180,
                    max_value=180,
                    step=5,
                    key=template_editor_state_key(active_template, "image_rotation"),
                    help="دوّر الصورة حول مركزها دون تغيير موضعها أو أبعادها.",
                )

            st.markdown("#### الأشكال الهندسية كطبقات مستقلة")
            shape_labels = {
                "rectangle": "مستطيل",
                "circle": "دائرة",
                "line": "خط",
            }
            selected_shape_layer = st.selectbox(
                "اختر الشكل الذي تريد تعديله",
                options=list(DEFAULT_SHAPE_LAYERS),
                format_func=lambda shape_name: shape_labels[shape_name],
                key=template_editor_state_key(active_template, "selected_shape_layer"),
            )
            shape_defaults = DEFAULT_SHAPE_LAYERS[selected_shape_layer]
            show_shape = st.checkbox(
                "إظهار الشكل داخل التصميم",
                key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_visible"),
            )
            shape_col1, shape_col2 = st.columns(2)
            with shape_col1:
                edited_shape_x = st.slider(
                    "موضع الشكل أفقيًا", 0, 100, step=1,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_x"),
                )
                edited_shape_width = st.slider(
                    "عرض الشكل", 1 if selected_shape_layer == "line" else 2, 80, step=1,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_width"),
                )
            with shape_col2:
                edited_shape_y = st.slider(
                    "موضع الشكل عموديًا", 0, 100, step=1,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_y"),
                )
                edited_shape_height = st.slider(
                    "ارتفاع الشكل أو امتداده", 0 if selected_shape_layer == "line" else 2, 80, step=1,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_height"),
                )
            shape_color_col, shape_stroke_col = st.columns(2)
            with shape_color_col:
                edited_shape_color = st.color_picker(
                    "لون الشكل",
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_color"),
                )
            with shape_stroke_col:
                edited_shape_stroke = st.slider(
                    "سماكة الحد", 1 if selected_shape_layer == "line" else 0, 12, step=1,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_stroke_width"),
                )
                edited_shape_rotation = st.slider(
                    "تدوير الشكل (درجة)",
                    min_value=-180,
                    max_value=180,
                    step=5,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_rotation"),
                    help="دوّر الشكل حول مركزه دون تغيير موضعه أو أبعاده.",
                )
                edited_shape_opacity = st.slider(
                    "شفافية الشكل (%)",
                    min_value=0,
                    max_value=100,
                    step=5,
                    key=template_editor_state_key(active_template, f"shape_{selected_shape_layer}_opacity"),
                    help="0 يخفي الشكل بصريًا و100 يعرضه بكامل الوضوح.",
                )

            st.markdown("#### ترتيب الطبقات من الخلف إلى الأمام")
            layer_order_labels = {
                "image": "الصورة",
                "rectangle": "المستطيل",
                "circle": "الدائرة",
                "line": "الخط",
                "headline": "العنوان الرئيسي",
                "subtitle": "النص المساعد",
                "price": "السعر أو العرض",
                "call_to_action": "زر الدعوة للإجراء",
                "symbol": "الرمز أو الأيقونة",
            }
            current_layer_order = normalize_layer_order(
                st.session_state.get(order_state_key)
            )
            st.session_state[order_state_key] = current_layer_order
            selected_order_layer = st.selectbox(
                "اختر الطبقة التي تريد تغيير ترتيبها",
                options=list(DEFAULT_LAYER_ORDER),
                format_func=lambda name: layer_order_labels[name],
                key=template_editor_state_key(active_template, "order_selected_layer"),
            )
            order_back_col, order_front_col = st.columns(2)
            with order_back_col:
                if st.button(
                    "إرسال إلى الخلف",
                    key=template_editor_state_key(active_template, "layer_send_back"),
                    use_container_width=True,
                ):
                    order = list(st.session_state[order_state_key])
                    index = order.index(selected_order_layer)
                    if index > 0:
                        order[index - 1], order[index] = order[index], order[index - 1]
                        st.session_state[order_state_key] = order
                    st.rerun()
            with order_front_col:
                if st.button(
                    "تقديم إلى الأمام",
                    key=template_editor_state_key(active_template, "layer_bring_forward"),
                    use_container_width=True,
                ):
                    order = list(st.session_state[order_state_key])
                    index = order.index(selected_order_layer)
                    if index < len(order) - 1:
                        order[index + 1], order[index] = order[index], order[index + 1]
                        st.session_state[order_state_key] = order
                    st.rerun()
            st.caption(
                "ترتيب القائمة من الخلف إلى الأمام. يمكنك تقديم الصورة أو الأشكال أو النصوص "
                "لتظهر فوق الطبقات الأخرى، أو إرسالها إلى الخلف."
            )

        edited_layer_visibility = {
            "headline": show_headline,
            "subtitle": show_subtitle,
            "price": show_price,
            "call_to_action": show_cta,
            "symbol": show_symbol,
        }
        edited_layer_positions = {
            layer_name: {
                "x": int(st.session_state[
                    template_editor_state_key(active_template, f"position_{layer_name}_x")
                ]),
                "y": int(st.session_state[
                    template_editor_state_key(active_template, f"position_{layer_name}_y")
                ]),
            }
            for layer_name in DEFAULT_LAYER_POSITIONS
        }
        edited_layer_positions[selected_position_layer] = {
            "x": edited_position_x,
            "y": edited_position_y,
        }
        edited_image_layer = {
            "visible": show_editor_image,
            "x": edited_image_x,
            "y": edited_image_y,
            "width": edited_image_width,
            "height": edited_image_height,
            "rotation": edited_image_rotation,
        }
        edited_shape_layers = {}
        for shape_name, shape_defaults in DEFAULT_SHAPE_LAYERS.items():
            edited_shape_layers[shape_name] = {
                "visible": bool(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_visible")
                ]),
                "x": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_x")
                ]),
                "y": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_y")
                ]),
                "width": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_width")
                ]),
                "height": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_height")
                ]),
                "color": str(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_color")
                ]),
                "stroke_width": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_stroke_width")
                ]),
                "rotation": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_rotation")
                ]),
                "opacity": int(st.session_state[
                    template_editor_state_key(active_template, f"shape_{shape_name}_opacity")
                ]),
            }
        edited_layer_order = normalize_layer_order(
            st.session_state.get(order_state_key)
        )
        edited_template = customize_template(
            active_template,
            headline=edited_headline,
            subtitle=edited_subtitle,
            price=edited_price,
            call_to_action=edited_cta,
            accent=edited_accent,
            deep=edited_deep,
            symbol=edited_symbol,
            layer_visibility=edited_layer_visibility,
            layer_positions=edited_layer_positions,
            image_layer=edited_image_layer,
            shape_layers=edited_shape_layers,
            layer_order=edited_layer_order,
        )
        st.session_state["selected_template"] = edited_template

        preview_col, reference_col = st.columns([2, 1])
        with preview_col:
            st.markdown("#### معاينة التصميم بعد التعديل")
            selected_media_for_editor = st.session_state.get("selected_media_asset")
            editor_photo_bytes = None
            if (
                isinstance(selected_media_for_editor, dict)
                and selected_media_for_editor.get("media_type") == "image"
            ):
                editor_photo_bytes = cached_template_photo(
                    selected_media_for_editor.get("preview_url") or ""
                )
            export_svg = render_preview_svg(
                edited_template,
                photo_bytes=editor_photo_bytes,
            )
            canvas_template_id = str(edited_template.get("id", "selected"))
            selected_layer_state_key = f"canvas_selected_layer_{canvas_template_id}"
            selected_canvas_layer = st.session_state.get(selected_layer_state_key)
            drag_event = render_canvas_editor(
                export_svg,
                template_id=canvas_template_id,
                key=f"number_one_canvas_{canvas_template_id}",
                selected_layer=selected_canvas_layer,
            )
            if isinstance(drag_event, dict):
                event_token = str(drag_event.get("token") or "")
                event_action = str(drag_event.get("action") or "drag")
                event_layer = drag_event.get("layer")
                valid_canvas_layers = (
                    set(DEFAULT_LAYER_POSITIONS)
                    | set(DEFAULT_SHAPE_LAYERS)
                    | {"image"}
                )
                valid_resize_layers = {"image", "rectangle", "circle"}
                valid_resize_anchors = {"nw", "ne", "sw", "se"}
                if event_token and event_action == "select":
                    if event_token != st.session_state.get("_last_canvas_selection_token"):
                        st.session_state["_last_canvas_selection_token"] = event_token
                        if event_layer is None or event_layer in valid_canvas_layers:
                            st.session_state[selected_layer_state_key] = event_layer
                            st.rerun()
                elif event_token and event_action == "resize":
                    if event_token != st.session_state.get("_last_canvas_resize_token"):
                        if (
                            event_layer in valid_resize_layers
                            and drag_event.get("anchor") in valid_resize_anchors
                        ):
                            st.session_state[selected_layer_state_key] = event_layer
                            st.session_state["_pending_canvas_resize"] = dict(drag_event)
                            st.rerun()
                elif event_token and event_action == "drag":
                    if event_token != st.session_state.get("_last_canvas_drag_token"):
                        if event_layer in valid_canvas_layers:
                            st.session_state[selected_layer_state_key] = event_layer
                        st.session_state["_pending_canvas_drag"] = dict(drag_event)
                        st.rerun()
            canvas_layer_labels = {
                "image": "الصورة",
                "rectangle": "المستطيل",
                "circle": "الدائرة",
                "line": "الخط",
                "headline": "العنوان الرئيسي",
                "subtitle": "النص المساعد",
                "price": "السعر أو العرض",
                "call_to_action": "زر الدعوة للإجراء",
                "symbol": "الرمز أو الأيقونة",
            }
            if selected_canvas_layer:
                st.caption(
                    f"العنصر المحدد بإطار أزرق: "
                    f"{canvas_layer_labels.get(selected_canvas_layer, selected_canvas_layer)}. "
                    "اسحب العنصر لتحريكه، واستخدم مقابض الزوايا الزرقاء لتغيير حجم الصور والمستطيلات والدوائر غير المدورة. "
                    "اضغط خارج العناصر أو زر Escape لإلغاء التحديد."
                )
            else:
                st.caption(
                    "المس عنصرًا لتحديده بإطار أزرق، ثم اسحبه لتغيير موضعه باللمس أو الماوس."
                )
            st.download_button(
                "تنزيل معاينة التصميم SVG",
                data=export_svg,
                file_name="number_one_template.svg",
                mime="image/svg+xml",
                key=f"download_edited_template_{edited_template.get('id', 'selected')}",
                use_container_width=True,
            )
            components.html(
                build_png_export_html(
                    export_svg,
                    filename=f"NUMBER_ONE_{edited_template.get('id', 'design')}.png",
                    scale=2,
                ),
                height=76,
                scrolling=False,
            )
            st.caption(
                "يُحوَّل التصميم إلى PNG داخل متصفحك بدقة مضاعفة 2×؛ "
                "لا تُرسل بيانات التصميم إلى خدمة تحويل خارجية."
            )
            if selected_media_for_editor and selected_media_for_editor.get("media_type") == "image":
                if editor_photo_bytes:
                    st.caption(
                        "أُدرجت الصورة المختارة من مكتبة الوسائط كطبقة داخل معاينة SVG. "
                        "بيانات المصدر والترخيص محفوظة منفصلة مع المشروع."
                    )
                else:
                    st.caption(
                        "تعذر إدراج الصورة في المعاينة الآن؛ سيظل ملف الوسائط ومصدره محفوظين مع المشروع."
                    )
        with reference_col:
            photo_reference = edited_template.get("photo_preview")
            if photo_reference:
                reference_bytes = cached_template_photo(photo_reference.get("preview_url", ""))
                if reference_bytes:
                    st.image(
                        reference_bytes,
                        caption=f"الصورة المرجعية: {photo_reference.get('title', '')}",
                        use_container_width=True,
                    )
                else:
                    st.caption("تعذر تحميل الصورة المرجعية الآن؛ بيانات المصدر والترخيص ما زالت محفوظة.")
                st.link_button(
                    "صفحة الصورة والترخيص",
                    photo_reference["page_url"],
                    use_container_width=True,
                )
            else:
                st.info("هذا القالب يستخدم معاينة SVG أصلية ولا يرتبط بصورة فوتوغرافية محددة.")
        st.caption(
            "يمكنك تعديل النصوص وتحريكها، والتحكم في الصورة والأشكال الهندسية كطبقات مستقلة. "
            "تُحفظ إعدادات الطبقات مع المشروع؛ تصدير PNG متاح من زر التنزيل أعلاه، "
            "والسحب المباشر باللمس ما زال قيد التطوير."
        )

    selected_media_asset = st.session_state.get("selected_media_asset")
    if selected_media_asset:
        st.markdown("### 🖼️ الوسيط المرفق بالمشروع")
        st.write(selected_media_asset.get("title", "وسيط محدد"))
        st.caption(
            f"{selected_media_asset.get('media_type', '')} · "
            f"{selected_media_asset.get('license_name', '')}"
        )
        st.link_button("صفحة الملف والترخيص", selected_media_asset["page_url"])
        if st.button("إزالة الوسيط من المشروع", key="remove_selected_media"):
            st.session_state.pop("selected_media_asset", None)
            st.rerun()

    business = st.text_input(
        "اسم المشروع",
        placeholder="مثال: مطعم النخبة"
    )

    category = st.selectbox(
        "نوع الإعلان",
        ["مطاعم", "عقارات", "متاجر", "خدمات", "تقنية", "تعليم", "عام"]
    )

    audience = st.selectbox(
        "الجمهور المستهدف",
        ["الجميع", "الشباب", "العائلات", "أصحاب الأعمال", "العملاء المحليون"]
    )

    style = st.selectbox(
        "أسلوب التصميم",
        [
            "فاخر وهادئ",
            "عصري وجريء",
            "سينمائي",
            "بسيط وأنيق",
            "ملون وجذاب",
            "تقني ومستقبلي"
        ]
    )

    details = st.text_area(
        "تفاصيل المنتج أو العرض",
        placeholder="اكتب السعر والخصومات ومميزات المنتج...",
        key="ad_details_input"
    )

    if st.button("✨ إنشاء وصف الإعلان"):

        if not business.strip() or not details.strip():
            st.warning("أدخل اسم المشروع وتفاصيل الإعلان.")
        else:
            prompt = f"""
NUMBER ONE — ADVERTISEMENT BRIEF

Business: {business}
Category: {category}
Audience: {audience}
Style: {style}

Details:
{details}

Create a professional advertising concept for social media.
Use an attractive composition, readable typography,
appropriate colors, beautiful lighting and a clear call to action.
Make the business name prominent.
Avoid spelling mistakes and unnecessary visual clutter.
"""

            selected_template_for_prompt = st.session_state.get("selected_template")
            if selected_template_for_prompt:
                prompt += (
                    "\nSelected NUMBER ONE template: "
                    + str(selected_template_for_prompt.get("title", ""))
                    + "\nEditable headline: "
                    + str(selected_template_for_prompt.get("headline", ""))
                    + "\nEditable subtitle: "
                    + str(selected_template_for_prompt.get("subtitle", ""))
                    + "\nPrice or offer: "
                    + str(selected_template_for_prompt.get("price", ""))
                    + "\nCall to action: "
                    + str(selected_template_for_prompt.get("call_to_action", ""))
                )
            st.session_state["prompt"] = prompt

    st.info("🖼️ إنشاء الصور والفيديوهات تلقائيًا داخل NUMBER ONE: قريبًا.")

    if st.session_state.get("prompt"):

        st.markdown("### وصف الإعلان الناتج")

        st.text_area(
            "يمكنك نسخ الوصف",
            value=st.session_state["prompt"],
            height=250
        )

        st.download_button(
            "📥 تنزيل الوصف",
            data=st.session_state["prompt"],
            file_name="number_one_ad.txt",
            mime="text/plain"
        )

        st.markdown("### 💾 حفظ المشروع")
        st.caption("يُحفظ وصف الإعلان والقالب المرتبط به داخل حسابك؛ حفظ ملف تصميم متعدد الطبقات غير متاح بعد.")
        st.text_input(
            "اسم المشروع المحفوظ",
            placeholder="مثال: إعلان افتتاح المطعم",
            key="project_title_input"
        )

        if st.button("💾 حفظ المشروع في حسابي", key="save_ad_project"):
            if not username:
                st.warning("سجّل الدخول أولًا حتى يُحفظ المشروع في حسابك.")
            else:
                project_title = st.session_state.get("project_title_input", "").strip()
                if not project_title:
                    project_title = (
                        f"مشروع {business.strip()}"
                        if business.strip()
                        else "مشروع إعلاني"
                    )

                con = connect_db()
                try:
                    project_id = save_project(
                        con,
                        username=username,
                        title=project_title,
                        prompt=st.session_state["prompt"],
                        template_id=st.session_state.get("selected_template_id"),
                        media=st.session_state.get("selected_media_asset"),
                        template=st.session_state.get("selected_template"),
                    )
                except (sqlite3.Error, ValueError):
                    st.error("تعذر حفظ المشروع. تحقق من تسجيل الدخول وحاول مرة أخرى.")
                else:
                    st.success(f"تم حفظ المشروع رقم {project_id} في حسابك.")
                finally:
                    con.close()


# =====================================
# طلب تصميم
# =====================================

elif page == "🎬 طلب تصميم":

    st.subheader("🎬 طلب تصميم إعلان")

    if not username:
        st.warning("سجّل الدخول أولًا.")
    else:
        category = st.selectbox(
            "نوع التصميم",
            ["إعلان صورة", "فيديو موشن جرافيك", "مطعم", "عقارات", "متجر", "أخرى"]
        )

        details = st.text_area("اشرح التصميم المطلوب")
        contact = st.text_input("رقم واتساب أو وسيلة التواصل")

        if st.button("إرسال طلب التصميم"):

            if not details.strip() or not contact.strip():
                st.error("أكمل تفاصيل الطلب ووسيلة التواصل.")
            else:
                con = connect_db()

                con.execute("""
                    INSERT INTO orders
                    (username, category, details, contact, created)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    username,
                    category,
                    details,
                    contact,
                    datetime.now().strftime("%Y-%m-%d %H:%M")
                ))

                con.commit()
                con.close()

                st.success("تم حفظ طلبك في الموقع.")
                st.info("إرسال الطلب تلقائيًا إلى مصمم أو واتساب ومتابعة التنفيذ المباشر: قريبًا.")


# =====================================
# الاشتراكات
# =====================================

elif page == "💎 الاشتراكات":

    st.subheader("💎 خطط الاشتراك")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("""
        <div class="card">
            <h2 class="gold">🆓 Free</h2>
            <h3>مجانية</h3>
            <hr>
            <p>✔ تصفح القوالب</p>
            <p>✔ كتابة أوصاف الإعلانات</p>
            <p>✔ تنزيل النصوص</p>
        </div>
        """, unsafe_allow_html=True)

    with c2:
        st.markdown("""
        <div class="card">
            <h2 class="gold">👑 Pro</h2>
            <h3>اشتراك مدفوع</h3>
            <hr>
            <p>✔ مزايا الخطة المجانية</p>
            <p>⏳ القوالب الحصرية: قريبًا</p>
            <p>⏳ أدوات الذكاء الاصطناعي المتقدمة: قريبًا</p>
        </div>
        """, unsafe_allow_html=True)

    st.info("تفعيل مزايا Pro المدفوعة وبيع الاشتراكات تلقائيًا: قريبًا. لن يتم تحصيل أي مبلغ تلقائيًا حاليًا.")


# =====================================
# طلب الدفع
# =====================================

elif page == "💳 طلب الدفع":

    st.subheader("💳 طلب اشتراك Pro")

    if not username:
        st.warning("سجّل الدخول أولًا.")
    else:
        st.info("الدفع الإلكتروني المباشر وربط المحافظ والبنوك: قريبًا. طلب الدفع الحالي يُرسل للمراجعة اليدوية فقط.")

        method = st.selectbox(
            "طريقة الدفع",
            ["محفظة محلية", "تحويل بنكي", "طريقة أخرى"]
        )

        amount = st.text_input("المبلغ والعملة")
        reference = st.text_input("رقم العملية أو مرجع التحويل")

        if st.button("إرسال طلب الدفع"):

            if not amount.strip() or not reference.strip():
                st.error("أدخل المبلغ ورقم العملية.")
            else:
                con = connect_db()

                con.execute("""
                    INSERT INTO payments
                    (username, method, amount, reference, status, created)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    username,
                    method,
                    amount,
                    reference,
                    "قيد المراجعة",
                    datetime.now().strftime("%Y-%m-%d %H:%M")
                ))

                con.commit()
                con.close()

                st.success("تم إرسال طلب الدفع للمراجعة.")
                st.info("سيحتاج المسؤول إلى التحقق من التحويل يدويًا.")


# =====================================
# حساب المستخدم
# =====================================

elif page == "👤 حسابي":

    if not username:
        st.warning("سجّل الدخول لعرض حسابك.")
    else:
        con = connect_db()

        user = con.execute(
            "SELECT username, plan, created FROM users WHERE username=?",
            (username,)
        ).fetchone()

        payments = con.execute("""
            SELECT method, amount, status, created
            FROM payments
            WHERE username=?
            ORDER BY id DESC
        """, (username,)).fetchall()

        orders = con.execute("""
            SELECT category, details, contact, created, status
            FROM orders
            WHERE username=?
            ORDER BY id DESC
        """, (username,)).fetchall()

        projects = list_projects(con, username)

        con.close()

        if user:
            st.subheader("👤 حسابي")

            safe_username = html.escape(str(user[0]))
            safe_plan = html.escape(str(user[1]))
            safe_created = html.escape(str(user[2]))
            st.markdown(f"""
            <div class="card">
                <h3 class="gold">مرحبًا {safe_username}</h3>
                <p>الخطة الحالية: {safe_plan}</p>
                <p>تاريخ التسجيل: {safe_created}</p>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("### 💾 مشاريعي المحفوظة")
        if projects:
            for project in projects:
                with st.expander(
                    f"#{project['id']} · {project['title']} · {project['created']}"
                ):
                    if project["template_id"]:
                        st.caption(f"القالب المرتبط: {project['template_id']}")

                    saved_template = None
                    if project["template_json"]:
                        try:
                            saved_template = json.loads(project["template_json"])
                        except (TypeError, ValueError):
                            st.warning("تعذر قراءة بيانات القالب المحفوظ لهذا المشروع.")

                    saved_media = None
                    if project["media_json"]:
                        try:
                            saved_media = json.loads(project["media_json"])
                        except (TypeError, ValueError):
                            st.warning("تعذر قراءة بيانات الوسيط المحفوظ لهذا المشروع.")

                    if saved_template:
                        saved_photo_bytes = None
                        if (
                            isinstance(saved_media, dict)
                            and saved_media.get("media_type") == "image"
                        ):
                            saved_photo_bytes = cached_template_photo(
                                saved_media.get("preview_url") or ""
                            )
                        st.markdown("#### بيانات القالب المحفوظة")
                        st.caption(
                            f"{saved_template.get('title', 'قالب')} · "
                            f"{saved_template.get('category', '')} · "
                            f"{saved_template.get('format', '')} · "
                            f"{saved_template.get('style', '')}"
                        )
                        saved_preview_uri = render_preview_data_uri(
                            saved_template,
                            photo_bytes=saved_photo_bytes,
                        )
                        st.markdown(
                            f'<img src="{saved_preview_uri}" alt="معاينة المشروع المحفوظ" '
                            'style="display:block;width:100%;max-width:720px;height:auto;border-radius:12px">',
                            unsafe_allow_html=True,
                        )
                        st.download_button(
                            "تنزيل معاينة القالب المحفوظ SVG",
                            data=render_preview_svg(saved_template, photo_bytes=saved_photo_bytes),
                            file_name=f"number_one_project_{project['id']}.svg",
                            mime="image/svg+xml",
                            key=f"download_saved_template_{project['id']}",
                        )
                        saved_template_photo = saved_template.get("photo_preview")
                        if saved_template_photo:
                            st.caption(
                                f"معاينة القالب: {saved_template_photo.get('title', '')} · "
                                f"المؤلف: {saved_template_photo.get('artist', '')} · "
                                f"الترخيص: {saved_template_photo.get('license_name', '')}"
                            )
                            st.link_button(
                                "مصدر معاينة القالب وترخيصها",
                                saved_template_photo["page_url"],
                                key=f"saved_template_source_{project['id']}",
                            )

                        if st.button(
                            "إعادة استخدام هذا القالب في صانع الإعلان",
                            key=f"reuse_saved_template_{project['id']}",
                            use_container_width=True,
                        ):
                            st.session_state["selected_template"] = saved_template
                            if saved_media:
                                st.session_state["selected_media_asset"] = saved_media
                            else:
                                st.session_state.pop("selected_media_asset", None)
                            initialize_template_editor_state(saved_template)
                            st.session_state["selected_template_id"] = saved_template["id"]
                            st.session_state["template"] = saved_template["title"]
                            st.session_state["ad_details_input"] = template_details_text(
                                saved_template
                            )
                            st.session_state["template_selected_notice"] = saved_template["title"]
                            st.session_state["template_navigation_pending"] = True
                            st.session_state.pop("prompt", None)
                            st.rerun()

                    if saved_media:
                        st.markdown("#### الوسيط والترخيص المحفوظان")
                        st.caption(
                            f"{saved_media.get('title', 'وسيط')} · "
                            f"{saved_media.get('license_name', 'ترخيص غير محدد')}"
                        )
                        if saved_media.get("media_type") == "image" and saved_media.get("preview_url"):
                            st.image(saved_media["preview_url"], use_container_width=True)
                        elif saved_media.get("media_type") == "video":
                            if saved_media.get("mime") in {"video/webm", "video/mp4", "video/ogg"}:
                                st.video(saved_media["media_url"], format=saved_media["mime"], autoplay=False, muted=True)
                            else:
                                st.info("صيغة الفيديو غير مدعومة للعرض المباشر؛ استخدم صفحة المصدر.")
                        st.link_button("صفحة ملف الوسائط", saved_media["page_url"])
                        if saved_media.get("license_url"):
                            st.link_button("شروط الترخيص", saved_media["license_url"])
                        if saved_media.get("attribution_required"):
                            st.caption("إسناد المؤلف والترخيص مطلوب عند استخدام هذا الوسيط.")
                        else:
                            st.caption("بيانات المصدر محفوظة للرجوع إليها؛ الإسناد غير مطلوب بموجب CC0/الملكية العامة.")
                        # Keep source/license details visible for every saved asset,
                        # including CC0 media whose attribution is not legally required.
                        st.code(
                            format_media_attribution(saved_media),
                            language=None,
                        )

                    st.text_area(
                        "وصف المشروع",
                        value=project["prompt"],
                        height=180,
                        key=f"saved_project_prompt_{project['id']}"
                    )
                    st.download_button(
                        "تنزيل وصف المشروع",
                        data=project["prompt"],
                        file_name=f"number_one_project_{project['id']}.txt",
                        mime="text/plain",
                        key=f"download_saved_project_{project['id']}"
                    )
        else:
            st.info("لا توجد مشاريع محفوظة بعد. أنشئ وصف إعلان ثم احفظه من صانع الإعلان.")

        st.markdown("### طلبات الدفع السابقة")

        if payments:
            st.dataframe(
                [dict(p) for p in payments],
                use_container_width=True
            )
        else:
            st.info("لا توجد طلبات دفع حتى الآن.")

        st.markdown("### طلبات التصميم الخاصة بي")
        if orders:
            st.dataframe(
                [
                    {
                        "نوع الطلب": o["category"],
                        "التفاصيل": o["details"],
                        "وسيلة التواصل": o["contact"],
                        "تاريخ الطلب": o["created"],
                        "حالة الطلب": o["status"]
                    }
                    for o in orders
                ],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("لم ترسل أي طلبات تصميم بعد.")


# =====================================
# تسجيل الدخول
# =====================================

elif page == "🔐 تسجيل الدخول":

    st.subheader("🔐 تسجيل الدخول")

    with st.form("login_form"):
        login_name = st.text_input("اسم المستخدم")
        login_password = st.text_input("كلمة المرور", type="password")
        submitted = st.form_submit_button("دخول")

    if submitted:
        user = login_user(login_name, login_password)

        if user:
            st.session_state["username"] = user["username"]
            st.success("تم تسجيل الدخول.")
            st.rerun()
        else:
            st.error("اسم المستخدم أو كلمة المرور غير صحيحة.")


# =====================================
# إنشاء حساب
# =====================================

elif page == "📝 إنشاء حساب":

    st.subheader("📝 إنشاء حساب جديد")

    with st.form("register_form"):
        new_name = st.text_input("اسم المستخدم")
        new_password = st.text_input("كلمة المرور", type="password")
        confirm_password = st.text_input("تأكيد كلمة المرور", type="password")

        submitted = st.form_submit_button("إنشاء الحساب")

    if submitted:

        if len(new_name.strip()) < 3:
            st.error("اسم المستخدم يجب أن يكون 3 أحرف على الأقل.")

        elif len(new_password) < 8:
            st.error("كلمة المرور يجب أن تكون 8 أحرف على الأقل.")

        elif new_password != confirm_password:
            st.error("كلمتا المرور غير متطابقتين.")

        elif register_user(new_name, new_password):
            st.success("تم إنشاء الحساب. انتقل إلى تسجيل الدخول.")

        else:
            st.error("اسم المستخدم موجود مسبقًا.")


# =====================================
# التواصل
# =====================================

elif page == "📞 التواصل":

    st.subheader("📞 تواصل معنا")

    name = st.text_input("اسمك")
    contact = st.text_input("رقم التواصل")
    message = st.text_area("رسالتك")

    st.info("إرسال الرسائل مباشرة إلى فريق الدعم وحفظ سجل المحادثات: قريبًا.")

    if st.button("تجهيز الرسالة"):

        if not name.strip() or not message.strip():
            st.warning("أدخل اسمك ورسالتك.")
        else:
            text = (
                f"الاسم: {name}\n"
                f"التواصل: {contact}\n"
                f"الرسالة: {message}"
            )

            st.text_area("رسالتك الجاهزة", value=text, height=150)

            st.download_button(
                "تنزيل الرسالة",
                data=text,
                file_name="number_one_message.txt"
            )


# =====================================
# لوحة الإدارة
# =====================================

elif page == "🛡️ الإدارة":

    st.subheader("🛡️ لوحة الإدارة")

    # يدعم أسماء الأسرار القديمة والجديدة حتى لا تتعطل إعدادات المالك الحالية
    admin_name = st.secrets.get(
        "NUMBER_ONE_OWNER_USERNAME",
        st.secrets.get("ADMIN_USERNAME", "")
    )
    admin_password = st.secrets.get(
        "NUMBER_ONE_OWNER_PASSWORD",
        st.secrets.get("ADMIN_PASSWORD", "")
    )

    if not admin_name or not admin_password:
        st.error(
            "لوحة الإدارة تحتاج إلى إعداد NUMBER_ONE_OWNER_USERNAME "
            "و NUMBER_ONE_OWNER_PASSWORD في أسرار الاستضافة."
        )

    else:

        if not st.session_state.get("admin_ok"):

            with st.form("admin_form"):
                entered_name = st.text_input("اسم المسؤول")
                entered_password = st.text_input(
                    "كلمة مرور المسؤول",
                    type="password"
                )

                submitted = st.form_submit_button("دخول الإدارة")

            if submitted:

                if (
                    secrets.compare_digest(entered_name, admin_name)
                    and secrets.compare_digest(entered_password, admin_password)
                ):
                    st.session_state["admin_ok"] = True
                    st.rerun()
                else:
                    st.error("بيانات المسؤول غير صحيحة.")

        if st.session_state.get("admin_ok"):

            if st.button("خروج المسؤول"):
                st.session_state["admin_ok"] = False
                st.rerun()

            con = connect_db()

            users = con.execute("""
                SELECT id, username, plan, created
                FROM users ORDER BY id DESC
            """).fetchall()
            payments = con.execute("""
                SELECT * FROM payments ORDER BY id DESC
            """).fetchall()
            orders = con.execute("""
                SELECT * FROM orders ORDER BY id DESC
            """).fetchall()

            st.markdown("### المستخدمون")

            users = con.execute("""
                SELECT id, username, plan, created
                FROM users ORDER BY id DESC
            """).fetchall()

            if users:
                st.dataframe(
                    [dict(u) for u in users],
                    use_container_width=True
                )
            else:
                st.info("لا يوجد مستخدمون حتى الآن.")

            st.markdown("### طلبات الدفع")

            if payments:
                st.dataframe(
                    [dict(p) for p in payments],
                    use_container_width=True
                )
            else:
                st.info("لا توجد طلبات دفع.")

            con.close()

            st.markdown("### إضافة عملية دفع يدويًا")
            st.caption("يمكن للمالك تسجيل عملية دفع استلمها خارج الموقع بعد التأكد منها بنفسه.")
            with st.form("owner_add_payment_form"):
                manual_username = st.selectbox(
                    "اختر حساب المستخدم",
                    [u["username"] for u in users],
                    index=None,
                    placeholder="اختر المستخدم"
                )
                manual_method = st.selectbox(
                    "طريقة استلام الدفع",
                    ["محفظة محلية", "تحويل بنكي", "نقدًا", "طريقة أخرى"]
                )
                manual_amount = st.text_input("المبلغ والعملة")
                manual_reference = st.text_input("رقم العملية أو وصفها")
                manual_status = st.selectbox(
                    "حالة العملية",
                    ["تم التحقق من الدفع", "قيد المراجعة", "مرفوض"]
                )
                add_manual_payment = st.form_submit_button(
                    "إضافة عملية الدفع إلى حساب المستخدم"
                )

            if add_manual_payment:
                if not users:
                    st.error("لا يوجد مستخدمون لإضافة عملية دفع لهم.")
                elif not manual_username or not manual_amount.strip() or not manual_reference.strip():
                    st.error("اختر المستخدم وأدخل المبلغ ومرجع العملية.")
                else:
                    con = connect_db()
                    con.execute("""
                        INSERT INTO payments
                        (username, method, amount, reference, status, created)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        manual_username,
                        manual_method,
                        manual_amount.strip(),
                        manual_reference.strip(),
                        manual_status,
                        datetime.now().strftime("%Y-%m-%d %H:%M")
                    ))
                    if manual_status == "تم التحقق من الدفع":
                        con.execute(
                            "UPDATE users SET plan='Pro' WHERE username=?",
                            (manual_username,)
                        )
                    con.commit()
                    con.close()
                    st.success("تمت إضافة عملية الدفع إلى سجل المستخدم.")
                    st.rerun()

            st.markdown("### تحديث حالة طلب التصميم")
            if orders:
                order_options = {
                    f'طلب #{o["id"]} — {o["username"]} — {o["category"]}': o["id"]
                    for o in orders
                }
                selected_order_label = st.selectbox(
                    "اختر طلب التصميم",
                    list(order_options.keys())
                )
                order_status = st.selectbox(
                    "حالة طلب التصميم",
                    ["جديد", "قيد التنفيذ", "بانتظار مراجعة العميل", "مكتمل", "مرفوض"]
                )
                if st.button("حفظ حالة التصميم"):
                    con = connect_db()
                    con.execute(
                        "UPDATE orders SET status=? WHERE id=?",
                        (order_status, order_options[selected_order_label])
                    )
                    con.commit()
                    con.close()
                    st.success("تم تحديث حالة طلب التصميم.")
                    st.rerun()
            else:
                st.info("لا توجد طلبات لتحديث حالتها.")

            st.markdown("### مراجعة الدفع")

            payment_id = st.number_input(
                "رقم طلب الدفع",
                min_value=1,
                step=1
            )

            status = st.selectbox(
                "حالة الطلب",
                ["قيد المراجعة", "تم التحقق من الدفع", "مرفوض"]
            )

            if st.button("حفظ حالة الطلب"):

                con = connect_db()

                payment = con.execute(
                    "SELECT username FROM payments WHERE id=?",
                    (int(payment_id),)
                ).fetchone()

                if payment:

                    con.execute(
                        "UPDATE payments SET status=? WHERE id=?",
                        (status, int(payment_id))
                    )

                    if status == "تم التحقق من الدفع":
                        con.execute(
                            "UPDATE users SET plan='Pro' WHERE username=?",
                            (payment[0],)
                        )

                    con.commit()
                    st.success("تم تحديث الطلب.")
                    st.rerun()

                else:
                    st.error("رقم الطلب غير موجود.")

                con.close()

            st.markdown("### طلبات التصميم")

            # ملخص سريع ونسخ احتياطية قابلة للتنزيل من لوحة المالك
            st.markdown("### ملخص المنصة")
            metric_a, metric_b, metric_c = st.columns(3)
            metric_a.metric("عدد المستخدمين", len(users))
            metric_b.metric("طلبات الدفع", len(payments))
            metric_c.metric("طلبات التصميم", len(orders))

            st.markdown("### تنزيل التقارير")
            export_a, export_b, export_c = st.columns(3)
            with export_a:
                st.download_button(
                    "تنزيل المستخدمين",
                    data=rows_to_csv(users),
                    file_name="number_one_users.csv",
                    mime="text/csv",
                    disabled=not users
                )
            with export_b:
                st.download_button(
                    "تنزيل المدفوعات",
                    data=rows_to_csv(payments),
                    file_name="number_one_payments.csv",
                    mime="text/csv",
                    disabled=not payments
                )
            with export_c:
                st.download_button(
                    "تنزيل طلبات التصميم",
                    data=rows_to_csv(orders),
                    file_name="number_one_orders.csv",
                    mime="text/csv",
                    disabled=not orders
                )

            if orders:
                st.dataframe(
                    [dict(o) for o in orders],
                    use_container_width=True
                )
            else:
                st.info("لا توجد طلبات تصميم.")


# =====================================
# نهاية الموقع
# =====================================

st.markdown("---")

st.markdown("""
<div style="text-align:center;color:#aab6ce;padding:12px">
    <h3 style="color:#f0cc70">👑 NUMBER ONE</h3>
    <p>من فكرتك تبدأ الحكاية.</p>
</div>
""", unsafe_allow_html=True)
