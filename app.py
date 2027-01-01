import streamlit as st
import qrcode
import hashlib
import json
import math
from io import BytesIO
from wifi_core import parse_wifi_qr
from template_catalog import TEMPLATES, get_categories, get_catalog_summary, search_templates
from template_preview import render_template_preview
from template_editor import build_project, load_project, preview_html, render_editable_svg, upsert_project

st.set_page_config(page_title="NUMBER ONE WiFi", page_icon="📶", layout="centered")

st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp { background: #0b1220; }
.block-container { max-width: 820px; padding-top: 1.2rem; padding-bottom: 2.5rem; }
.hero { background: linear-gradient(135deg,#172943,#101827); border: 1px solid #806b3d; border-radius: 18px; padding: 22px; margin-bottom: 18px; }
.hero h1 { color: #e8c66b; font-size: 28px; margin: 0; }
.hero p { color: #d8e0ed; margin: 6px 0 0 0; }
.tile { background: linear-gradient(145deg,#17263b,#111b2b); border: 1px solid #344762; border-radius: 14px; padding: 16px; min-height: 92px; box-shadow: 0 5px 16px rgba(0,0,0,.16); }\n.tile .ico { font-size: 25px; display: block; margin-bottom: 7px; }\n.tile small { color: #aebbd0; }
div.stButton > button, .stDownloadButton > button { border-radius: 11px; min-height: 44px; }
div[role="radiogroup"] { gap: 7px; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>📶 NUMBER ONE WiFi</h1>
  <p>أدوات بسيطة لإدارة شبكتك وتحليل بيانات الإشارات المصرّح بها</p>
</div>
""", unsafe_allow_html=True)

page = st.radio(
    "القائمة الرئيسية",
    ["🏠 الرئيسية", "🎨 القوالب", "🔐 استعادة Wi-Fi", "📱 أجهزتي", "▦ إنشاء QR", "🔑 كلمات المرور", "📡 إعداد الراوتر", "🛡️ أمان الشبكة", "🧰 حل المشاكل", "🗂️ سجلاتي", "〰️ مختبر الإشارات"],
    horizontal=True,
    label_visibility="collapsed",
    key="main_page",
)

def has_permission(key, question):
    answer = st.radio(question, ["لا", "نعم، لدي إذن"], index=0, horizontal=True, key=key)
    return answer == "نعم، لدي إذن"

if page == "🏠 الرئيسية":
    st.subheader("👋 مرحبًا بك")
    st.write("اختر الأداة التي تريد استخدامها من القائمة بالأعلى.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="tile"><span class="ico">🔐</span><b>استعادة Wi-Fi</b><br><small>قراءة بيانات رمز مشاركة الشبكة</small></div>', unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="tile"><span class="ico">📱</span><b>أجهزتي</b><br><small>إرشادات استعادة كلمات المرور المحفوظة</small></div>', unsafe_allow_html=True)
    c3, c4 = st.columns(2)
    with c3:
        st.markdown('<div class="tile"><span class="ico">▦</span><b>إنشاء QR</b><br><small>مشاركة شبكتك بسهولة</small></div>', unsafe_allow_html=True)
    with c4:
        st.markdown('<div class="tile"><span class="ico">〰️</span><b>مختبر الإشارات</b><br><small>تحليل بيانات ومحاكاة محلية</small></div>', unsafe_allow_html=True)
    st.info("ابدأ باختيار إحدى الأدوات. لا يحاول التطبيق اختراق الشبكات أو تعطيل الاتصالات.")

elif page == "🔐 استعادة Wi-Fi":
    st.subheader("🔐 استعادة بيانات Wi-Fi")
    ssid = st.text_input("اسم الشبكة (SSID)", placeholder="اكتب اسم شبكتك")
    allowed = has_permission("wifi_restore_permission", "هل تملك الشبكة أو لديك إذن صريح باستعادة بياناتها؟")
    if not allowed or not ssid.strip():
        st.info("أدخل اسم الشبكة وأكّد الصلاحية لفتح أداة القراءة.")
    else:
        payload = st.text_area("الصق نص رمز QR الخاص بالشبكة", placeholder="WIFI:T:WPA;S:اسم الشبكة;P:كلمة المرور;;", height=110)
        if st.button("تحليل رمز الشبكة", type="primary", use_container_width=True):
            try:
                data = parse_wifi_qr(payload)
                if data["ssid"] and data["ssid"] != ssid.strip():
                    st.error("اسم الشبكة داخل الرمز لا يطابق الاسم الذي أدخلته.")
                else:
                    st.success("تم تحليل الرمز.")
                    st.write("**اسم الشبكة:**", data["ssid"] or "غير محدد")
                    st.write("**نوع الحماية:**", data["security"] or "غير محدد")
                    if data["hidden"]:
                        st.info("هذه شبكة مخفية.")
                    if data["password"]:
                        st.write("**كلمة المرور:**")
                        st.code(data["password"])
                    else:
                        st.info("الرمز لا يحتوي على كلمة مرور.")
            except ValueError as exc:
                st.error(str(exc))

elif page == "📱 أجهزتي":
    st.subheader("📱 أجهزتي واستعادة كلمات المرور")
    ssid = st.text_input("اسم الشبكة", placeholder="اكتب اسم الشبكة", key="device_ssid")
    allowed = has_permission("device_permission", "هل تملك الجهاز أو لديك إذن باستخدامه؟")
    if not allowed or not ssid.strip():
        st.info("أدخل اسم الشبكة وأكّد الصلاحية لعرض الخطوات.")
    else:
        device = st.selectbox("نوع الجهاز", ["Android", "iPhone / iPad", "Windows", "macOS", "Linux"])
        if device == "Android":
            st.markdown("1. افتح **الإعدادات ← Wi-Fi**.\n2. اختر الشبكة أو الشبكات المحفوظة.\n3. اضغط **مشاركة** وأكّد قفل الشاشة.\n4. امسح رمز QR الناتج ثم استخدم أداة استعادة Wi-Fi.")
        elif device == "iPhone / iPad":
            st.markdown("1. افتح **الإعدادات ← Wi-Fi**.\n2. اضغط علامة المعلومات بجانب الشبكة.\n3. اضغط **كلمة السر** وأكّد هويتك.\n4. انسخ كلمة المرور.")
        elif device == "Windows":
            st.code(f'netsh wlan show profile name="{ssid.strip()}" key=clear', language="powershell")
            st.caption("نفّذ الأمر على جهاز Windows الذي تملكه أو تديره.")
        elif device == "macOS":
            st.code(f'security find-generic-password -D "AirPort network password" -a "{ssid.strip()}" -w', language="bash")
            st.caption("قد يطلب macOS إذن الوصول إلى سلسلة المفاتيح.")
        else:
            st.code(f'nmcli --show-secrets connection show "{ssid.strip()}"', language="bash")
            st.caption("نفّذ الأمر محليًا على جهاز Linux المصرّح لك بإدارته.")

elif page == "▦ إنشاء QR":
    st.subheader("▦ إنشاء رمز QR لشبكتك")
    ssid = st.text_input("اسم الشبكة")
    security = st.selectbox("نوع الحماية", ["WPA", "WEP", "nopass"])
    password = st.text_input("كلمة المرور", type="password", disabled=(security == "nopass"))
    hidden = st.checkbox("الشبكة مخفية")
    if st.button("إنشاء رمز QR", type="primary", use_container_width=True):
        if not ssid.strip():
            st.error("أدخل اسم الشبكة.")
        elif security != "nopass" and not password:
            st.error("أدخل كلمة المرور.")
        else:
            def esc(value):
                return str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
            qr_text = f"WIFI:T:{security};S:{esc(ssid)};P:{esc(password)};H:{str(hidden).lower()};;"
            image = qrcode.make(qr_text)
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            st.image(buffer.getvalue(), caption="رمز مشاركة شبكة Wi-Fi", use_container_width=False)
            st.download_button("تنزيل صورة QR", buffer.getvalue(), "number-one-wifi-qr.png", "image/png", use_container_width=True)
            st.caption("شارك الرمز مع أشخاص تثق بهم فقط.")

elif page == "〰️ مختبر الإشارات":
    st.subheader("〰️ مختبر تحليل الإشارات")
    st.warning("تحليل بيانات وصفية ومحاكاة مرئية محلية فقط؛ لا يوجد التقاط أو نسخ أو إعادة بث لإشارات لاسلكية حقيقية.")
    allowed = has_permission("signal_permission", "هل تملك الجهاز أو لديك إذن صريح من مالكه لتحليل بياناته؟")
    if not allowed:
        st.info("أكد الصلاحية لفتح المختبر.")
    else:
        categories = ["أجهزة التحكم والشاشات", "إشارات السيارات", "إشارات الهواتف", "أجهزة المنزل الذكي", "إشارات Wi-Fi وBluetooth", "أنواع أخرى"]
        category = st.selectbox("نوع الجهاز", categories)
        device = st.text_input("اسم الجهاز أو وصفه", placeholder="مثال: شاشة أو حساس تملكه")
        notes = st.text_area("بيانات تقنية غير سرية أو ملاحظات التحليل", height=100)
        mode = st.selectbox("نمط المحاكاة", ["موجة دورية", "نبضات تجريبية", "موجة متغيرة"])
        if st.button("تحليل وإنشاء محاكاة", type="primary", use_container_width=True):
            if not device.strip() or not notes.strip():
                st.error("أدخل وصف الجهاز وبيانات التحليل.")
            else:
                record = {"category": category, "device": device.strip(), "notes": notes.strip(), "mode": mode}
                fingerprint = hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
                samples = []
                for i in range(80):
                    x = i / 10
                    if mode == "نبضات تجريبية":
                        y = 1.0 if i % 20 < 5 else 0.08
                    elif mode == "موجة متغيرة":
                        y = 0.5 + 0.35 * math.sin(x) + 0.12 * math.sin(3 * x)
                    else:
                        y = 0.5 + 0.4 * math.sin(x)
                    samples.append({"العينة": i, "القيمة التجريبية": y})
                record["fingerprint_sha256"] = fingerprint
                record["simulation_samples"] = samples
                st.session_state.setdefault("signal_records", []).append(record)
                st.success("تم إنشاء المحاكاة المحلية.")
                st.caption("بصمة بيانات التحليل:")
                st.code(fingerprint)
                st.line_chart(samples, x="العينة", y="القيمة التجريبية")
                st.caption("الرسم تجريبي ولا يمثل بثًا لاسلكيًا حقيقيًا.")
        records = st.session_state.get("signal_records", [])
        if records:
            st.write(f"السجلات المحفوظة في الجلسة: {len(records)}")
            st.download_button("تنزيل سجلات التحليل JSON", json.dumps(records, ensure_ascii=False, indent=2).encode(), "number-one-signal-lab.json", "application/json", use_container_width=True)



elif page == "🎨 القوالب":
    st.subheader("🎨 مكتبة NUMBER ONE")
    st.caption("400 قالب في 20 مجالًا. المعاينات رسومات SVG أصلية تُولّد محليًا، وليست ملفات تصميم قابلة للتحرير بعد.")
    catalog_summary = get_catalog_summary()
    metric_cols = st.columns(4)
    metric_cols[0].metric("القوالب", catalog_summary["total_templates"])
    metric_cols[1].metric("المجالات", catalog_summary["category_count"] - 1)
    metric_cols[2].metric("قوالب الصور", catalog_summary["image_template_count"])
    metric_cols[3].metric("قوالب الفيديو", catalog_summary["video_template_count"])
    library_view = st.radio(
        "اختر المكتبة",
        ["القوالب", "مكتبة الصور", "مكتبة الفيديوهات"],
        horizontal=True,
        key="template_library_view",
    )

    if library_view == "مكتبة الصور":
        st.markdown("### 🖼️ مكتبة الصور المرجعية")
        st.caption("صور معاينة رسومية أصلية ينشئها التطبيق محليًا، مع اختلاف التصميم حسب معرّف القالب.")
        seen_urls = set()
        image_items = []
        for item in TEMPLATES:
            if item["format"] != "فيديو" and item["id"] not in seen_urls:
                seen_urls.add(item["id"])
                image_items.append(item)
        st.write(f"عدد معاينات الصور الفريدة: {len(image_items)}")
        image_page_size = 12
        image_page_count = max(1, (len(image_items) + image_page_size - 1) // image_page_size)
        image_page = st.number_input(
            "صفحة معاينات الصور",
            min_value=1,
            max_value=image_page_count,
            value=1,
            step=1,
            key="image_library_page",
        )
        image_start = (image_page - 1) * image_page_size
        image_end = min(image_start + image_page_size, len(image_items))
        st.caption(f"عرض المعاينات {image_start + 1}–{image_end} من {len(image_items)}")
        for start in range(image_start, image_end, 2):
            cols = st.columns(2)
            for col, item in zip(cols, image_items[start:start + 2]):
                with col:
                    st.markdown(render_template_preview(item), unsafe_allow_html=True)
                    st.markdown(f"**{item['category']}**")
                    st.caption("معاينة رسومية أصلية مولّدة محليًا داخل NUMBER ONE؛ لا تعتمد على صورة مخزنة من طرف ثالث.")
        st.info("هذه مكتبة معاينات وليست مخزنًا لملفات صور أصلية مرفوعة إلى NUMBER ONE.")

    elif library_view == "مكتبة الفيديوهات":
        st.markdown("### 🎬 مكتبة الفيديوهات")
        video_items = [item for item in TEMPLATES if item["format"] == "فيديو"]
        st.write(f"سجلات قوالب الفيديو: {len(video_items)}")
        st.warning("لا توجد حاليًا ملفات فيديو فعلية في المستودع؛ الصور الظاهرة لهذه السجلات مجرد معاينات ثابتة.")
        st.caption("لن نعرض صورة ثابتة على أنها فيديو قابل للتشغيل. ستُضاف ملفات فيديو مرخصة بعد التحقق من المصدر والترخيص والحجم.")
        for item in video_items[:12]:
            st.markdown(render_template_preview(item), unsafe_allow_html=True)
            st.markdown(f"**{item['id']} · {item['title']}**")
            st.caption("معاينة ثابتة — ملف الفيديو غير متوفر")

    else:
        query = st.text_input("ابحث عن قالب", placeholder="مثال: عطور، مطعم، إعلان...")
        category = st.selectbox("التصنيف", get_categories(), key="template_category")
        results = search_templates(query, category)
        st.write(f"عدد النتائج: {len(results)}")
        page_size = 12
        page_count = max(1, (len(results) + page_size - 1) // page_size)
        filter_signature = (query.strip(), category)
        if st.session_state.get("template_filter_signature") != filter_signature:
            st.session_state["template_filter_signature"] = filter_signature
            st.session_state["template_results_page"] = 1
        page_number = st.number_input(
            "صفحة النتائج",
            min_value=1,
            max_value=page_count,
            value=1,
            step=1,
            key="template_results_page",
        )
        for start in range((page_number - 1) * page_size, min(len(results), page_number * page_size), 2):
            cols = st.columns(2)
            for col, item in zip(cols, results[start:start + 2]):
                with col:
                    st.markdown(render_template_preview(item), unsafe_allow_html=True)
                    st.markdown(f"**{item['id']} · {item['title']}**")
                    st.caption(f"{item['category']} · {item['format']}")
                    st.caption(item["status"])
                    if st.button("استخدام القالب", key=f"use_{item['id']}", use_container_width=True):
                        st.session_state["selected_template"] = item["id"]
                        st.session_state["template_project_name"] = item["title"]
                        st.session_state["template_editor_headline"] = item["title"]
                        st.session_state["template_editor_subtitle"] = f"{item['category']} · صمّم إعلانك بطريقتك"
                        st.session_state["template_editor_background"] = "#14213d"
                        st.session_state["template_editor_accent"] = "#fca311"
                        st.success("تم فتح القالب في محرر التصميم أدناه.")
        st.markdown("### فتح مشروع محفوظ")
        uploaded_project = st.file_uploader(
            "اختر ملف مشروع NUMBER ONE بصيغة JSON",
            type=["json"],
            key="template_project_import",
            help="يمكنك فتح ملف JSON سبق تنزيله من محرر NUMBER ONE.",
        )
        if uploaded_project is not None:
            import_signature = hashlib.sha256(uploaded_project.getvalue()).hexdigest()
            if st.session_state.get("loaded_template_project_signature") != import_signature:
                try:
                    imported_project = load_project(uploaded_project.getvalue(), TEMPLATES)
                    st.session_state["selected_template"] = imported_project["template_id"]
                    st.session_state["template_project_name"] = imported_project["project_name"]
                    st.session_state["template_editor_headline"] = imported_project["design"]["headline"]
                    st.session_state["template_editor_subtitle"] = imported_project["design"]["subtitle"]
                    st.session_state["template_editor_background"] = imported_project["design"]["background"]
                    st.session_state["template_editor_accent"] = imported_project["design"]["accent"]
                    st.session_state["loaded_template_project_signature"] = import_signature
                    st.success("تم فتح المشروع واستعادة عناصره القابلة للتعديل.")
                except ValueError as exc:
                    st.error(str(exc))
        selected_id = st.session_state.get("selected_template")
        if selected_id:
            selected = next((item for item in TEMPLATES if item["id"] == selected_id), None)
            if selected:
                st.divider()
                st.markdown(f"**القالب المحدد: {selected['title']}**")
                st.session_state.setdefault("template_project_name", selected["title"])
                project_name = st.text_input("اسم المشروع", key="template_project_name")
                st.session_state.setdefault("template_editor_headline", selected["title"])
                headline = st.text_input("النص الرئيسي", key="template_editor_headline")
                st.session_state.setdefault("template_editor_subtitle", f"{selected['category']} · صمّم إعلانك بطريقتك")
                subtitle = st.text_input("النص الثانوي", key="template_editor_subtitle")
                color_cols = st.columns(2)
                st.session_state.setdefault("template_editor_background", "#14213d")
                background = color_cols[0].color_picker("لون الخلفية", key="template_editor_background")
                st.session_state.setdefault("template_editor_accent", "#fca311")
                accent = color_cols[1].color_picker("اللون المميز", key="template_editor_accent")
                editable_svg = render_editable_svg(selected["id"], headline, subtitle, background, accent)
                st.markdown("### معاينة التصميم القابل للتعديل")
                st.markdown(preview_html(editable_svg), unsafe_allow_html=True)
                current_project = build_project(selected, project_name, headline, subtitle, background, accent)
                st.download_button(
                    "تنزيل التصميم SVG",
                    editable_svg.encode("utf-8"),
                    f"{selected['id']}-design.svg",
                    "image/svg+xml",
                    use_container_width=True,
                )
                if st.button("حفظ المشروع الحالي", type="primary"):
                    st.session_state["template_projects"] = upsert_project(st.session_state.get("template_projects", []), current_project)
                    st.success("أُضيف المشروع إلى قائمة هذه الجلسة. استخدم تنزيل JSON للاحتفاظ بنسخة دائمة.")
                projects = st.session_state.get("template_projects", [])
                if projects:
                    st.download_button("تنزيل مشاريعي JSON", json.dumps(projects, ensure_ascii=False, indent=2).encode("utf-8"), "number-one-template-projects.json", "application/json", use_container_width=True)



elif page == "🔑 كلمات المرور":
    st.subheader("🔑 أدوات كلمات مرور Wi-Fi")
    st.info("تُنفّذ العمليات في جلسة التطبيق فقط. لا تدخل كلمة مرور لا تملكها أو لا تملك إذنًا بفحصها.")
    allowed = has_permission("password_lab_permission", "هل تملك الصلاحية القانونية لاختبار كلمات المرور أو إعدادات موقع تملكه أو تديره؟")
    if not allowed:
        st.info("لن تُفتح الأدوات قبل تأكيد الصلاحية. لا تُجرّب كلمات مرور على حسابات أو مواقع لا تملكها.")
    else:
        tool = st.radio("اختر الأداة", ["إنشاء كلمة مرور قوية", "فحص قوة كلمة المرور"], horizontal=True)
        if tool == "إنشاء كلمة مرور قوية":
            import secrets
            import string
            length = st.slider("طول كلمة المرور", min_value=12, max_value=40, value=20)
            use_upper = st.checkbox("أحرف إنجليزية كبيرة", value=True)
            use_lower = st.checkbox("أحرف إنجليزية صغيرة", value=True)
            use_digits = st.checkbox("أرقام", value=True)
            use_symbols = st.checkbox("رموز خاصة", value=True)
            if st.button("إنشاء كلمة مرور", type="primary", use_container_width=True):
                alphabet = ""
                if use_upper:
                    alphabet += string.ascii_uppercase
                if use_lower:
                    alphabet += string.ascii_lowercase
                if use_digits:
                    alphabet += string.digits
                if use_symbols:
                    alphabet += "!@#$%^&*()-_=+[]{}?"
                if not alphabet:
                    st.error("اختر نوعًا واحدًا على الأقل.")
                else:
                    generated = "".join(secrets.choice(alphabet) for _ in range(length))
                    st.success("تم إنشاء كلمة مرور عشوائية.")
                    st.code(generated)
                    st.caption("احفظها في مكان آمن ولا تشاركها علنًا.")
        else:
            candidate = st.text_input("أدخل كلمة المرور التي تريد فحصها", type="password")
            reveal = st.checkbox("إظهار كلمة المرور أثناء الفحص")
            if candidate:
                score = 0
                length_ok = len(candidate) >= 12
                has_lower = any(ch.islower() for ch in candidate)
                has_upper = any(ch.isupper() for ch in candidate)
                has_digit = any(ch.isdigit() for ch in candidate)
                has_symbol = any(not ch.isalnum() for ch in candidate)
                score = sum([length_ok, has_lower, has_upper, has_digit, has_symbol])
                st.progress(score / 5)
                st.write(f"معايير القوة المتحققة: {score} من 5")
                st.write("• 12 حرفًا أو أكثر:", "نعم" if length_ok else "لا")
                st.write("• أحرف صغيرة:", "نعم" if has_lower else "لا")
                st.write("• أحرف كبيرة:", "نعم" if has_upper else "لا")
                st.write("• أرقام:", "نعم" if has_digit else "لا")
                st.write("• رموز خاصة:", "نعم" if has_symbol else "لا")
                if score <= 2:
                    st.warning("كلمة المرور تحتاج إلى تقوية.")
                elif score <= 4:
                    st.info("مقبولة، لكن يمكن تحسينها.")
                else:
                    st.success("تستوفي معايير القوة الأساسية.")
                if reveal:
                    st.code(candidate)
                st.caption("هذا تقييم إرشادي للتركيب والطول، وليس اختبارًا لقواعد بيانات كلمات المرور المسربة. لا يتم حفظ الكلمة.")


elif page == "📡 إعداد الراوتر":
    st.subheader("📡 دليل إعداد الراوتر")
    st.write("اختر ما تريد إعداده لعرض خطوات واضحة. تختلف أسماء القوائم حسب الشركة والطراز.")
    setup = st.selectbox("الإعداد المطلوب", [
        "تغيير اسم شبكة Wi-Fi",
        "تغيير كلمة مرور Wi-Fi",
        "تفعيل تشفير آمن",
        "إنشاء شبكة ضيوف",
        "تحديث الراوتر",
        "إعادة ضبط الراوتر بأمان",
    ])
    instructions = {
        "تغيير اسم شبكة Wi-Fi": [
            "اتصل بالراوتر من جهازك.",
            "افتح عنوان الإدارة المكتوب على ملصق الراوتر أو في دليله.",
            "سجّل الدخول بحساب الإدارة.",
            "ابحث عن WLAN أو Wi-Fi ثم SSID، واكتب الاسم الجديد.",
            "احفظ التغيير وأعد توصيل أجهزتك بالاسم الجديد.",
        ],
        "تغيير كلمة مرور Wi-Fi": [
            "افتح صفحة إدارة الراوتر.",
            "انتقل إلى WLAN أو Wi-Fi ثم إعدادات الأمان.",
            "اكتب كلمة مرور جديدة قوية وطويلة.",
            "اختر WPA2-AES أو WPA3 إذا كان مدعومًا.",
            "احفظ التغيير وأعد توصيل أجهزتك.",
        ],
        "تفعيل تشفير آمن": [
            "افتح إعدادات WLAN أو Wireless Security.",
            "اختر WPA3-Personal إن كان متاحًا ومدعومًا من أجهزتك.",
            "وإلا اختر WPA2-AES (وليس TKIP أو WEP).",
            "احفظ الإعدادات واختبر اتصال أجهزتك.",
        ],
        "إنشاء شبكة ضيوف": [
            "ابحث عن Guest Network أو شبكة الضيوف.",
            "فعّلها واختر اسمًا وكلمة مرور مختلفين.",
            "فعّل عزل الضيوف عن الشبكة الداخلية إن توفر.",
            "حدد مدة أو حدود استخدام عند الحاجة.",
        ],
        "تحديث الراوتر": [
            "تحقق من طراز الراوتر وإصدار العتاد بدقة.",
            "استخدم التحديث الرسمي من الشركة أو التحديث التلقائي داخل صفحة الإدارة.",
            "لا تفصل الكهرباء أثناء التحديث.",
            "لا تثبّت ملفات تحديث لطراز مختلف.",
        ],
        "إعادة ضبط الراوتر بأمان": [
            "لا تستخدم زر Reset إلا إذا كنت المالك أو مخولًا.",
            "تأكد من توفر بيانات مزود الإنترنت وإعدادات APN إن لزم.",
            "اعلم أن إعادة ضبط المصنع تمسح إعدادات الشبكة المخصصة.",
            "فضّل إعادة التشغيل العادية أولًا إذا كان الهدف حل انقطاع مؤقت.",
        ],
    }
    for i, step in enumerate(instructions[setup], 1):
        st.markdown(f"{i}. {step}")
    st.warning("لا تشارك كلمة مرور الإدارة أو بيانات الدخول مع أي شخص. لا يغيّر هذا الدليل إعدادات الراوتر تلقائيًا.")

elif page == "🛡️ أمان الشبكة":
    st.subheader("🛡️ قائمة فحص أمان Wi-Fi")
    st.write("علّم الإعدادات التي تحققت منها في جهاز التوجيه. هذه قائمة إرشادية ولا تفحص الراوتر تلقائيًا.")
    checks = [
        ("تشفير WPA2-AES أو WPA3 مفعّل", "sec_encryption"),
        ("كلمة مرور الشبكة قوية وغير مستخدمة في مواقع أخرى", "sec_password"),
        ("كلمة مرور إدارة الراوتر مختلفة عن كلمة مرور Wi-Fi", "sec_admin"),
        ("ميزة WPS معطّلة إذا لم تكن بحاجة إليها", "sec_wps"),
        ("تحديث نظام الراوتر إلى إصدار موثوق حديث", "sec_update"),
        ("شبكة الضيوف منفصلة عن أجهزتي الأساسية", "sec_guest"),
    ]
    done = 0
    for label, key in checks:
        if st.checkbox(label, key=key):
            done += 1
    st.progress(done / len(checks))
    st.metric("نقاط الفحص المكتملة", f"{done} من {len(checks)}")
    if done == len(checks):
        st.success("أكملت جميع نقاط القائمة. استمر في مراجعتها دوريًا.")
    else:
        st.info("راجع النقاط غير المحددة من صفحة إعدادات الراوتر أو دليل الشركة.")

elif page == "🧰 حل المشاكل":
    st.subheader("🧰 مساعد حل مشاكل Wi-Fi")
    issue = st.selectbox("ما المشكلة التي تواجهك؟", [
        "الهاتف لا يتصل بالشبكة",
        "متصل بالشبكة ولا يوجد إنترنت",
        "الشبكة لا تظهر في قائمة Wi-Fi",
        "الاتصال بطيء أو متقطع",
        "نسيت كلمة مرور الشبكة",
    ])
    guides = {
        "الهاتف لا يتصل بالشبكة": [
            "تأكد من كتابة كلمة المرور بشكل صحيح مع مراعاة الأحرف.",
            "أوقف Wi-Fi ثم شغّله، وبعدها أعد تشغيل الهاتف.",
            "إذا استمرت المشكلة، اختر نسيان الشبكة ثم أعد الاتصال.",
            "أعد تشغيل الراوتر، وتحقق من عدم وجود حظر للجهاز.",
        ],
        "متصل بالشبكة ولا يوجد إنترنت": [
            "اختبر الإنترنت على جهاز آخر متصل بالشبكة.",
            "تحقق من لمبات الإنترنت أو WAN في الراوتر.",
            "أعد تشغيل الراوتر وانتظر اكتمال اتصاله بالشبكة.",
            "إذا كانت كل الأجهزة متأثرة، تواصل مع مزود الخدمة.",
        ],
        "الشبكة لا تظهر في قائمة Wi-Fi": [
            "اقترب من الراوتر وتأكد أن بث Wi-Fi مفعّل.",
            "تأكد أن الشبكة ليست مخفية، أو أضفها يدويًا باسمها ونوع الحماية.",
            "جرّب نطاق 2.4 GHz إذا كان جهازك لا يدعم 5 GHz.",
            "أعد تشغيل الراوتر والهاتف.",
        ],
        "الاتصال بطيء أو متقطع": [
            "اقترب من الراوتر وابتعد عن العوائق ومصادر التشويش.",
            "أوقف التنزيلات والتحديثات الكبيرة مؤقتًا.",
            "جرّب الاتصال بنطاق 2.4 GHz أو 5 GHz حسب المسافة.",
            "اختبر أكثر من جهاز؛ إذا استمرت المشكلة تواصل مع مزود الخدمة.",
        ],
        "نسيت كلمة مرور الشبكة": [
            "تحقق من ملصق الراوتر إذا لم تغيّر كلمة المرور الافتراضية.",
            "اعرض كلمة المرور المحفوظة من إعدادات جهاز تملكه.",
            "يمكن لصاحب الراوتر تغيير كلمة المرور من صفحة إدارته.",
            "لا تُعد ضبط المصنع إلا إذا كنت المالك وتعرف بيانات إعداد الخدمة.",
        ],
    }
    for i, step in enumerate(guides[issue], 1):
        st.markdown(f"{i}. {step}")
    st.caption("هذه إرشادات عامة؛ التطبيق لا يغيّر إعدادات الراوتر تلقائيًا.")

elif page == "🗂️ سجلاتي":
    st.subheader("🗂️ سجلات الاستخدام والملاحظات")
    st.caption("تُحفظ البيانات في جلسة التطبيق الحالية فقط، ولا تُرفع إلى قاعدة بيانات.")
    with st.form("network_note_form", clear_on_submit=True):
        note_name = st.text_input("اسم الشبكة أو الجهاز")
        note_text = st.text_area("ملاحظاتك (لا تكتب كلمة المرور)")
        submitted = st.form_submit_button("حفظ الملاحظة", use_container_width=True)
    if submitted:
        if not note_name.strip() or not note_text.strip():
            st.error("أدخل الاسم والملاحظة.")
        else:
            st.session_state.setdefault("network_notes", []).append({
                "name": note_name.strip(),
                "note": note_text.strip()
            })
            st.success("تم حفظ الملاحظة في هذه الجلسة.")
    notes = st.session_state.get("network_notes", [])
    if notes:
        for i, item in enumerate(notes, 1):
            with st.expander(f"{i}. {item['name']}"):
                st.write(item["note"])
        st.download_button(
            "تنزيل ملاحظاتي JSON",
            json.dumps(notes, ensure_ascii=False, indent=2).encode("utf-8"),
            "number-one-wifi-notes.json",
            "application/json",
            use_container_width=True,
        )
        if st.button("مسح الملاحظات من الجلسة"):
            st.session_state["network_notes"] = []
            st.rerun()
    else:
        st.info("لا توجد ملاحظات محفوظة في هذه الجلسة بعد.")

st.divider()
st.caption("NUMBER ONE WiFi · واجهة عربية مبسطة · لا يتم تخزين كلمات المرور")
