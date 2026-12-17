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
.brand { padding: 22px; border: 1px solid #6c5a32; border-radius: 20px;
background: linear-gradient(120deg,rgba(32,48,72,.96),rgba(14,22,36,.98)); }
.brand h1 { color: #e7c66a; letter-spacing: 1px; margin: 0; }
.brand p { color: #d7dfeb; margin-bottom: 0; }
div[data-testid="stTabs"] button { font-weight: 700; }
div.stButton > button, .stDownloadButton > button { border-radius: 12px; min-height: 44px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="brand"><h1>👑 NUMBER ONE WiFi</h1><p>استعادة وإدارة بيانات شبكات Wi-Fi التي تملكها أو لديك إذن بإدارتها</p></div>', unsafe_allow_html=True)
st.warning("هذه الأداة لا تخترق الشبكات ولا تخمّن كلمات المرور. لا تستخدمها إلا مع شبكاتك أو الأجهزة التي لديك تصريح بإدارتها.")

st.subheader("١) اختر الشبكة وأكّد الصلاحية")
target_ssid = st.text_input("اسم شبكة Wi-Fi التي تريد استعادة بياناتها", placeholder="اكتب اسم الشبكة (SSID)")
permission = st.radio(
    "هل لديك إذن صريح من مالك الشبكة لاستعادة كلمة مرورها أو إدارتها؟",
    ["لا", "نعم، لدي إذن"],
    index=0,
    horizontal=True,
    key="wifi_permission",
)
if permission == "نعم، لدي إذن" and target_ssid.strip():
    st.session_state["wifi_authorized"] = True
    st.session_state["wifi_target_ssid"] = target_ssid.strip()
    st.success(f"تم تأكيد الإذن لهذه الشبكة: {target_ssid.strip()}. يمكنك استخدام طرق الاستعادة المصرّح بها أدناه.")
else:
    st.session_state["wifi_authorized"] = False
    st.session_state.pop("wifi_target_ssid", None)
    if permission == "نعم، لدي إذن":
        st.info("اكتب اسم الشبكة أولًا.")
    else:
        st.info("أدوات استعادة كلمات المرور مقفلة حتى تؤكد أن لديك إذنًا.")
st.caption("لا يمكن للتطبيق المستضاف على الويب مسح الشبكات القريبة أو كشف كلمات مرورها تلقائيًا. هذا التأكيد تنظيمي ولا يثبت الإذن تقنيًا.")

tab1, tab2, tab3, tab4 = st.tabs(["استعادة عبر QR", "من أجهزتي", "إنشاء QR", "الأمان والمساعدة"])

with tab1:
    st.subheader("قراءة بيانات رمز Wi-Fi")
    if not st.session_state.get("wifi_authorized", False):
        st.warning("أكد امتلاكك إذنًا وأدخل اسم الشبكة في الأعلى لفتح أدوات الاستعادة.")
    else:
    st.write("امسح رمز مشاركة الشبكة بكاميرا هاتفك أو تطبيق موثوق لقراءة QR، ثم الصق النص الناتج هنا. لا ترفع الرمز إلى مواقع غير موثوقة.")
        payload = st.text_area("نص رمز Wi-Fi", placeholder="WIFI:T:WPA;S:اسم الشبكة;P:كلمة المرور;;", height=110)
        if st.button("قراءة بيانات الشبكة", type="primary", use_container_width=True):
            try:
                data = parse_wifi_qr(payload)
                st.success("تم تحليل بيانات الرمز.")
                st.write("**اسم الشبكة (SSID):**", data["ssid"] or "غير محدد")
                st.write("**نوع الحماية:**", data["security"] or "غير محدد")
                if data["hidden"]:
                    st.info("الشبكة مخفية.")
                if data["password"]:
                    st.code(data["password"], language=None)
                    st.caption("تعامل مع كلمة المرور كبيانات سرية، ولا تشارك لقطة الشاشة.")
                else:
                    st.info("هذا الرمز لا يحتوي على كلمة مرور؛ قد تكون الشبكة مفتوحة.")
            except ValueError as exc:
                st.error(str(exc))

with tab2:
    st.subheader("استعادة كلمة مرور محفوظة على أجهزتك")
    if not st.session_state.get("wifi_authorized", False):
        st.warning("أكد امتلاكك إذنًا وأدخل اسم الشبكة في الأعلى لفتح أدوات الاستعادة.")
    else:
        device = st.selectbox("اختر نوع جهازك", ["Android", "iPhone / iPad", "Windows", "macOS", "Linux"])
    if device == "Android":
        st.markdown("""
1. افتح **الإعدادات ← الشبكة والإنترنت ← Wi-Fi**.
2. افتح الشبكة المتصل بها أو **الشبكات المحفوظة**.
3. اضغط **مشاركة** وأكّد هويتك بقفل الشاشة.
4. امسح رمز QR بكاميرا جهاز آخر أو اقرأه بتطبيق موثوق، ثم استخدم تبويب «استعادة عبر QR».
""")
        st.info("بعض إصدارات Android تعرض رمز المشاركة فقط ولا تسمح لتطبيق ويب بقراءة كلمات مرور Wi-Fi المخزنة مباشرة.")
    elif device == "iPhone / iPad":
        st.markdown("""
1. افتح **الإعدادات ← Wi-Fi**.
2. اضغط زر المعلومات بجانب شبكتك.
3. اضغط حقل **كلمة السر** وأكّد باستخدام Face ID أو رمز الجهاز.
4. انسخ كلمة المرور أو شاركها مع جهاز موثوق.
""")
    elif device == "Windows":
        ssid = st.text_input("اسم الشبكة المحفوظة على جهاز Windows")
        st.caption("نفّذ الأمر محليًا على جهازك فقط، في موجه الأوامر. قد يتطلب حسابًا لديه صلاحية قراءة ملف تعريف الشبكة.")
        if ssid:
            st.code(f'netsh wlan show profile name="{ssid.replace(chr(34), "")}" key=clear', language="powershell")
        st.warning("ستظهر قيمة Key Content إن كان ملف التعريف يحتوي على كلمة مرور وكان النظام يسمح بعرضها. لا ترسل ناتج الأمر لأحد.")
    elif device == "macOS":
        ssid = st.text_input("اسم الشبكة المحفوظة على جهاز Mac")
        if ssid:
            st.code(f'security find-generic-password -D "AirPort network password" -a "{ssid.replace(chr(34), "")}" -w', language="bash")
        st.caption("قد يطلب النظام إذن Keychain. استخدمه لحسابك وجهازك فقط.")
    else:
        ssid = st.text_input("اسم اتصال Wi-Fi المحفوظ في NetworkManager")
        if ssid:
            st.code(f'nmcli --show-secrets connection show "{ssid.replace(chr(34), "")}"', language="bash")
        st.caption("قد يتطلب الأمر صلاحيات المسؤول. نفّذه على جهازك المصرّح لك بإدارته فقط.")

with tab3:
    st.subheader("إنشاء رمز QR لمشاركة شبكتك")
    ssid = st.text_input("اسم الشبكة")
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
            text = f"WIFI:T:{security};S:{esc(ssid)};P:{esc(password)};H:{str(hidden).lower()};;"
            image = qrcode.make(text)
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            st.image(buffer.getvalue(), caption="رمز مشاركة شبكة Wi-Fi")
            st.download_button("تنزيل رمز QR بصيغة PNG", buffer.getvalue(), "number-one-wifi-qr.png", "image/png", use_container_width=True)
            st.caption("أي شخص يحصل على هذا الرمز قد يستطيع الاتصال بالشبكة. شاركه مع أشخاص تثق بهم فقط.")

with tab4:
    st.subheader("حدود الأداة وحماية بياناتك")
    st.markdown("""
- تطبيق الويب لا يستطيع تجاوز صلاحيات Android أو iOS لقراءة كلمات المرور المخزنة في الهاتف.
- الاستعادة تتم من إعدادات الجهاز نفسه أو من رمز مشاركة Wi-Fi أو من ملف تعريف محفوظ على جهاز تملكه.
- لا يوجد فحص للشبكات المجاورة أو تخمين أو كسر لكلمات المرور.
- لا يحفظ هذا التطبيق كلمات المرور في قاعدة بيانات ولا يرسلها إلى خادم تخزين.
- استخدم HTTPS عند نشر التطبيق، ولا تشارك كلمات المرور أو رموز QR علنًا.
""")
    st.info("إذا نسيت كلمة مرور الراوتر، يمكنك مراجعة الملصق الموجود عليه أو صفحة الإدارة الرسمية بعد إثبات ملكيتك، أو إعادة ضبطه وفق تعليمات الشركة المصنّعة.")
st.caption("NUMBER ONE WiFi · أداة محلية إرشادية · لا يتم تخزين كلمات المرور")
