import streamlit as st
import qrcode
from io import BytesIO
from wifi_core import parse_wifi_qr

st.set_page_config(page_title="NUMBER ONE WiFi", page_icon="📶", layout="centered")
st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp { background: radial-gradient(circle at 15% 0%, #243653 0, #101827 42%, #0b1220 100%); }
.block-container { max-width: 980px; padding-top: 2rem; padding-bottom: 3rem; }
.brand { padding: 22px; border: 1px solid #6c5a32; border-radius: 20px; background: linear-gradient(120deg,rgba(32,48,72,.96),rgba(14,22,36,.98)); }
.brand h1 { color: #e7c66a; letter-spacing: 1px; margin: 0; }
.brand p { color: #d7dfeb; margin-bottom: 0; }
div[data-testid="stTabs"] button { font-weight: 700; }
div.stButton > button, .stDownloadButton > button { border-radius: 12px; min-height: 44px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="brand"><h1>👑 NUMBER ONE WiFi</h1><p>استعادة وإدارة بيانات شبكات Wi-Fi التي تملكها أو لديك إذن بإدارتها</p></div>', unsafe_allow_html=True)
st.warning("لا يخترق التطبيق الشبكات ولا يخمّن كلمات المرور. استخدمه فقط للشبكات التي تملكها أو لديك إذن صريح بإدارتها.")

st.subheader("١) اختر الشبكة وأكّد الصلاحية")
target_ssid = st.text_input("اسم شبكة Wi-Fi التي تريد استعادة بياناتها", placeholder="اكتب اسم الشبكة (SSID)")
permission = st.radio(
    "هل لديك إذن صريح من مالك الشبكة لاستعادة كلمة مرورها أو إدارتها؟",
    ["لا", "نعم، لدي إذن"],
    index=0,
    horizontal=True,
    key="wifi_permission",
)
authorized = permission == "نعم، لدي إذن" and bool(target_ssid.strip())
if authorized:
    st.success(f"تم تأكيد الإذن للشبكة: {target_ssid.strip()}. استخدم طرق الاستعادة المصرّح بها أدناه.")
else:
    st.info("أدوات استعادة كلمات المرور مقفلة. اكتب اسم الشبكة وأكّد أن لديك إذنًا.")
st.caption("التطبيق المستضاف على الويب لا يستطيع مسح الشبكات القريبة أو كشف كلمات مرورها تلقائيًا. اختيار نعم هو إقرار منك وليس إثباتًا تقنيًا للإذن.")

tab1, tab2, tab3, tab4 = st.tabs(["استعادة عبر QR", "من أجهزتي", "إنشاء QR", "الأمان والمساعدة"])

with tab1:
    st.subheader("قراءة بيانات رمز Wi-Fi")
    if not authorized:
        st.warning("أكد الصلاحية وأدخل اسم الشبكة في الأعلى لفتح أداة الاستعادة.")
    else:
        st.write("الصق هنا نص QR الذي أنشأه مالك الشبكة أو الذي حصلت عليه من جهاز مصرح لك باستخدامه.")
        payload = st.text_area("نص رمز Wi-Fi", placeholder="WIFI:T:WPA;S:اسم الشبكة;P:كلمة المرور;;", height=110)
        if st.button("قراءة بيانات الشبكة", type="primary", use_container_width=True):
            try:
                data = parse_wifi_qr(payload)
                if data["ssid"] and data["ssid"] != target_ssid.strip():
                    st.error("اسم الشبكة داخل الرمز لا يطابق الشبكة التي اخترتها.")
                else:
                    st.success("تم تحليل بيانات الرمز.")
                    st.write("**اسم الشبكة (SSID):**", data["ssid"] or "غير محدد")
                    st.write("**نوع الحماية:**", data["security"] or "غير محدد")
                    if data["hidden"]:
                        st.info("الشبكة مخفية.")
                    if data["password"]:
                        st.code(data["password"], language=None)
                        st.caption("تعامل مع كلمة المرور كبيانات سرية.")
                    else:
                        st.info("هذا الرمز لا يحتوي على كلمة مرور؛ قد تكون الشبكة مفتوحة.")
            except ValueError as exc:
                st.error(str(exc))

with tab2:
    st.subheader("استعادة كلمة مرور محفوظة على أجهزتك")
    if not authorized:
        st.warning("أكد الصلاحية وأدخل اسم الشبكة في الأعلى لعرض الإرشادات.")
    else:
        device = st.selectbox("اختر نوع جهازك", ["Android", "iPhone / iPad", "Windows", "macOS", "Linux"])
        if device == "Android":
            st.markdown("""
1. افتح **الإعدادات ← الشبكة والإنترنت ← Wi-Fi**.
2. افتح الشبكة المتصل بها أو **الشبكات المحفوظة**.
3. اضغط **مشاركة** وأكّد هويتك بقفل الشاشة.
4. امسح رمز QR بكاميرا جهاز آخر أو تطبيق موثوق، ثم استخدم تبويب «استعادة عبر QR».
""")
            st.info("بعض إصدارات Android تعرض رمز المشاركة فقط ولا تسمح لتطبيق ويب بقراءة كلمات مرور Wi-Fi المخزنة مباشرة.")
        elif device == "iPhone / iPad":
            st.markdown("""
1. افتح **الإعدادات ← Wi-Fi**.
2. اضغط زر المعلومات بجانب الشبكة.
3. اضغط حقل **كلمة السر** وأكّد باستخدام Face ID أو رمز الجهاز.
4. انسخ كلمة المرور أو شاركها مع جهاز موثوق.
""")
        elif device == "Windows":
            st.code(f'netsh wlan show profile name="{target_ssid.strip()}" key=clear', language="powershell")
            st.caption("نفّذ الأمر محليًا على جهاز Windows تملكه أو تديره. قد يتطلب صلاحيات مناسبة.")
        elif device == "macOS":
            st.code(f'security find-generic-password -D "AirPort network password" -a "{target_ssid.strip()}" -w', language="bash")
            st.caption("نفّذ الأمر على جهاز Mac المصرّح لك باستخدامه. قد يطلب النظام إذن Keychain.")
        else:
            st.code(f'nmcli --show-secrets connection show "{target_ssid.strip()}"', language="bash")
            st.caption("نفّذ الأمر محليًا على جهاز Linux المصرّح لك بإدارته.")

with tab3:
    st.subheader("إنشاء رمز QR لمشاركة شبكتك")
    ssid = st.text_input("اسم الشبكة لإنشاء QR")
    security = st.selectbox("نوع الحماية", ["WPA", "WEP", "nopass"])
    password = st.text_input("كلمة مرور الشبكة", type="password", disabled=(security == "nopass"))
    hidden = st.checkbox("الشبكة مخفية")
    if st.button("إنشاء رمز QR", type="primary", use_container_width=True):
        if not ssid.strip():
            st.error("أدخل اسم الشبكة أولًا.")
        elif security != "nopass" and not password:
            st.error("أدخل كلمة مرور الشبكة.")
        else:
            def esc(value):
                return str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
            qr_text = f"WIFI:T:{security};S:{esc(ssid)};P:{esc(password)};H:{str(hidden).lower()};;"
            image = qrcode.make(qr_text)
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            st.image(buffer.getvalue(), caption="رمز مشاركة شبكة Wi-Fi")
            st.download_button("تنزيل رمز QR بصيغة PNG", buffer.getvalue(), "number-one-wifi-qr.png", "image/png", use_container_width=True)
            st.caption("شارك الرمز مع أشخاص تثق بهم فقط.")

with tab4:
    st.subheader("حدود الأداة وحماية بياناتك")
    st.markdown("""
- لا يمكن لتطبيق ويب تجاوز صلاحيات Android أو iOS لقراءة كلمات المرور المخزنة.
- الاستعادة تكون من QR أو من إعدادات جهازك أو ملف تعريف شبكة محفوظ لديك.
- لا يوجد فحص اختراقي للشبكات المجاورة أو تخمين أو كسر لكلمات المرور.
- لا يحفظ التطبيق كلمات المرور في قاعدة بيانات.
- لا تشارك كلمات المرور أو رموز QR علنًا.
""")
    st.info("إذا نسيت كلمة مرور الراوتر، راجع الملصق الموجود عليه أو صفحة الإدارة الرسمية بعد إثبات ملكيتك.")
st.caption("NUMBER ONE WiFi · أداة استعادة محلية إرشادية · لا يتم تخزين كلمات المرور")
