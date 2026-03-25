import streamlit as st
import json, base64, math, smtplib, datetime
import pandas as pd 
import plotly.express as px  
from email.mime.text import MIMEText
from geopy.geocoders import Nominatim
from streamlit_geolocation import streamlit_geolocation
from deep_translator import GoogleTranslator
from streamlit_mic_recorder import speech_to_text 
from twilio.rest import Client
import os
from dotenv import load_dotenv

load_dotenv()

# AI engine imports
from ai_engine.janani_ai import get_janani_voice_response, get_chatbot_response
from ai_engine.risk_classifier import classify_risk

st.set_page_config(page_title="Janani AI", layout="wide")

# -----------------------------
# 1. DATABASE HELPERS
# -----------------------------
def load_data():
    try:
        with open("database/users.json", "r") as f:
            data = json.load(f)
            if "alerts" not in data: data["alerts"] = []
            return data
    except Exception:
        return {"mothers": [], "asha_workers": [], "alerts": []}

def save_data(data):
    with open("database/users.json", "w") as f:
        json.dump(data, f, indent=4)

# -----------------------------
# 2. CONFIGURATION (SECURE)
# -----------------------------

# Email config
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

SENDER_EMAIL = os.getenv("SENDER_EMAIL")
SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")

# Twilio config
ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
VERIFY_SID = os.getenv("TWILIO_VERIFY_SID")

try:
    if ACCOUNT_SID and AUTH_TOKEN:
        twilio_client = Client(ACCOUNT_SID, AUTH_TOKEN)
    else:
        twilio_client = None
except:
    twilio_client = None

# -----------------------------
# 3. GLOBAL LANGUAGE SYSTEM
# -----------------------------
languages = ["English", "Hindi", "Kannada", "Telugu", "Tamil"]
lang_codes = {"English":"en", "Hindi":"hi", "Kannada":"kn", "Telugu":"te", "Tamil":"ta"}
stt_lang_map = {"English": "en-IN", "Hindi": "hi-IN", "Kannada": "kn-IN", "Telugu": "te-IN", "Tamil": "ta-IN"}

if "language" not in st.session_state:
    st.session_state.language = "English"

def L(text):
    if st.session_state.language == "English" or not text: return text
    try: return GoogleTranslator(source="en", target=lang_codes[st.session_state.language]).translate(text)
    except: return text

st.session_state.language = st.selectbox("🌐 Choose Language / भाषा चुनें", languages, index=languages.index(st.session_state.language))

# -----------------------------
# 4. TWILIO OTP FUNCTIONS
# -----------------------------
def send_otp(phone):
    if not twilio_client or not VERIFY_SID:
        st.error("Twilio not configured properly")
        return "error"
    try:
        verification = twilio_client.verify.v2.services(VERIFY_SID).verifications.create(
            to=phone,
            channel="sms"
        )
        return verification.status
    except Exception as e:
        st.error(f"OTP Error: {e}")
        return "error"

def verify_otp(phone, code):
    if not twilio_client or not VERIFY_SID:
        st.error("Twilio not configured properly")
        return False
    try:
        check = twilio_client.verify.v2.services(VERIFY_SID).verification_checks.create(
            to=phone,
            code=code
        )
        return check.status == "approved"
    except Exception as e:
        st.error(f"Verification Error: {e}")
        return False

# -----------------------------
# 5. VOICE GUIDE NARRATOR
# -----------------------------
def voice_guide(text):
    lang_tag = stt_lang_map.get(st.session_state.language, "en-IN")
    is_kannada = "true" if st.session_state.language == "Kannada" else "false"
    js_code = f"""
    <script>
    var msg = new SpeechSynthesisUtterance("{text}");
    msg.lang = "{lang_tag}";
    function setVoice() {{
        var voices = window.speechSynthesis.getVoices();
        var selectedVoice;
        if({is_kannada}) {{
            selectedVoice = voices.find(v => v.name.includes("Google") && v.lang.includes("kn-IN"));
        }} else {{
            selectedVoice = voices.find(v => v.lang.includes("-IN") && (v.name.includes("Female") || v.name.includes("India") || v.name.includes("Google")));
        }}
        if(selectedVoice) msg.voice = selectedVoice;
        msg.rate = 0.82; 
        msg.pitch = 1.1;
        window.speechSynthesis.speak(msg);
    }}
    if (window.speechSynthesis.onvoiceschanged !== undefined) {{
        window.speechSynthesis.onvoiceschanged = setVoice;
    }}
    setVoice();
    </script>
    """
    st.components.v1.html(js_code, height=0)

# -----------------------------
# 6. UI STYLING & IMAGE LOADING
# -----------------------------
def get_base64_of_bin_file(bin_file):
    try:
        with open(bin_file, 'rb') as f: data = f.read()
        return base64.b64encode(data).decode()
    except: return ""

baby_img_path = r"baby.jpg" 
img_base64 = get_base64_of_bin_file(baby_img_path)

sidebar_bg_path = r"lady outline.jpg"
sidebar_base64 = get_base64_of_bin_file(sidebar_bg_path)

st.markdown(f"""
<style>
.stApp {{ background:linear-gradient(180deg,#fff1f2,#ffffff); }}

[data-testid="stSidebar"] {{
    background-image: url("data:image/jpg;base64,{sidebar_base64}");
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    background-blend-mode: overlay;
    background-color: rgba(255, 255, 255, 0.75);
}}

.title-container {{ position: relative; text-align: center; width: 100%; }}
.title {{ font-size:100px; font-weight:900; background:linear-gradient(90deg,#ec4899,#f472b6); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}

.baby-overlay {{
    position: absolute;
    top: -28px;
    left: calc(50% - 45px);
    width: 110px;
    background:#f472b6;
    padding:6px;
    border-radius:50%;
    z-index:10;
}}

.card {{
    padding:40px;
    border-radius:25px;
    background:rgba(255,255,255,0.9);
    border:2px solid #fbcfe8;
    text-align:center;
    box-shadow:0px 10px 30px rgba(236,72,153,0.15);
    min-height:160px;
    display:flex;
    align-items:center;
    justify-content:center;
}}

.stButton>button {{
    background:linear-gradient(90deg,#ec4899,#f472b6);
    color:white;
    border-radius:12px;
    font-weight:bold;
    width:100%;
}}

.guide-btn>button {{
    background: #4b5563 !important;
    color: white !important;
    margin-bottom: 15px;
    border-radius: 50px;
    border: 2px solid #ec4899;
}}

.emergency-btn {{
    background-color:#ff4b4b !important;
    color:white !important;
    width:100%;
    border-radius:10px;
    padding:10px;
    font-weight:bold;
    border:none;
}}
</style>
""", unsafe_allow_html=True)

# -----------------------------
# 7. LOGIC HELPERS
# -----------------------------
def send_email_alert(asha_email, patient_name, patient_phone, patient_loc, symptoms, risk):
    instr_map = {"RED": "🚨 Visit patient immediately.", "YELLOW": "⚠️ Visit within 2h.", "GREEN": "✅ Monitor."}
    instruction = instr_map.get(risk.upper(), "Monitor patient.")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    body = f"JANANI AI ALERT\n\nPatient: {patient_name}\nPhone: {patient_phone}\nLocation: {patient_loc}\nSymptoms: {symptoms}\nRisk: {risk}\n\nInstruction: {instruction}"
    db = load_data(); db["alerts"].append({"asha_email": asha_email, "patient_name": patient_name, "risk": risk, "symptoms": symptoms, "time": timestamp}); save_data(db)
    try:
        msg = MIMEText(body); msg['Subject'] = f"Alert: {risk} - {patient_name}"; msg['From'] = SENDER_EMAIL; msg['To'] = asha_email
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT); server.starttls(); server.login(SENDER_EMAIL, SENDER_PASSWORD); server.send_message(msg); server.quit(); return True
    except: return False

def calculate_distance(lat1, lon1, lat2, lon2):
    if None in [lat1, lon1, lat2, lon2]: return float('inf')
    R = 6371; dlat, dlon = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * (2 * math.atan2(math.sqrt(a), math.sqrt(1-a)))

def show_google_map(lat, lon, view="m"):
    st.markdown(f'<iframe width="100%" height="400" style="border:0; border-radius:20px;" src="https://maps.google.com/maps?q={lat},{lon}&t={view}&z=18&output=embed"></iframe>', unsafe_allow_html=True)

def get_detailed_location():
    loc = streamlit_geolocation()
    if loc and loc.get("latitude"):
        try: return Nominatim(user_agent="janani_ai_v15").reverse(f"{loc['latitude']},{loc['longitude']}").address, loc['latitude'], loc['longitude']
        except: return f"Lat: {loc['latitude']}, Lon: {loc['longitude']}", loc['latitude'], loc['longitude']
    return None, None, None

# -----------------------------
# 8. NAVIGATION
# -----------------------------
if "page" not in st.session_state: st.session_state.page = "home"
if "chat_history" not in st.session_state: st.session_state.chat_history = []
if "transcribed_text" not in st.session_state: st.session_state.transcribed_text = ""
if "m_verified" not in st.session_state: st.session_state.m_verified = False
if "analysis_complete" not in st.session_state: st.session_state.analysis_complete = False

def back_btn(target):
    if st.button(L("⬅ Back"), key=f"bk_{target}"): 
        st.session_state.page = target; st.session_state.analysis_complete = False; st.rerun()

# --- HOME ---
if st.session_state.page == "home":
    if img_base64:
        st.markdown(f'<div class="title-container"><img src="data:image/jpeg;base64,{img_base64}" class="baby-overlay"><div class="title">{L("Janani AI")}</div></div>', unsafe_allow_html=True)
    else: st.markdown('<div class="title-container"><div class="title">Janani AI</div></div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"<div class='card'><h2>{L('🤰Expectant Mother')}</h2></div>", unsafe_allow_html=True)
        if st.button(L("Continue as Expectant Mother"), key="home_m"): st.session_state.page = "mother_login"; st.rerun()
    with col2:
        st.markdown(f"<div class='card'><h2>{L('👩‍⚕️ ASHA Worker')}</h2></div>", unsafe_allow_html=True)
        if st.button(L("Continue as ASHA Worker"), key="home_a"): st.session_state.page = "asha_login"; st.rerun()

# --- MOTHER LOGIN ---
elif st.session_state.page == "mother_login":
    back_btn("home")
    st.markdown('<div class="guide-btn">', unsafe_allow_html=True)
    if st.button(L("🔊 Guide Me")):
        voice_guide(L("Welcome to Janani AI. If you are here for the first time, please click on Register New Mother. If you have already registered, please enter your phone number and click Login."))
    st.markdown('</div>', unsafe_allow_html=True)
    st.header(L("Expectant Mother Login"))
    m_ph = st.text_input(L("Phone Number (+91...)"))
    if st.button(L("Send OTP")):
        if send_otp(m_ph) == "pending": st.success(L("OTP Sent!"))
    m_otp = st.text_input(L("6-digit Code"))
    if st.button(L("Login")):
        if verify_otp(m_ph, m_otp):
            db = load_data(); user = next((m for m in db["mothers"] if m["phone"] == m_ph), None)
            if user: st.session_state.current_user = user; st.session_state.page = "mother_dashboard"; st.rerun()
            else: st.error(L("Not registered."))
    if st.button(L("Register New Mother")): st.session_state.m_verified = False; st.session_state.page = "mother_register"; st.rerun()

# --- MOTHER REGISTER ---
elif st.session_state.page == "mother_register":
    back_btn("mother_login"); st.header(L("Mother Registration"))
    rn, rp = st.text_input(L("Full Name")), st.text_input(L("Phone Number"))
    if not st.session_state.m_verified:
        if st.button(L("Verify Phone")): send_otp(rp); st.info(L("OTP Sent"))
        in_otp = st.text_input(L("Enter Code"), key="reg_otp_in")
        if st.button(L("Confirm OTP")):
            if verify_otp(rp, in_otp): st.session_state.m_verified = True; st.rerun()
    addr, lat, lon = get_detailed_location()
    if addr:
        st.success(f"📍 {addr}")
        if st.button(L("Register"), disabled=not st.session_state.m_verified):
            db = load_data(); db["mothers"].append({"name":rn, "phone":rp, "location":addr, "lat":lat, "lon":lon})
            save_data(db); st.session_state.page = "mother_login"; st.rerun()

# --- MOTHER DASHBOARD ---
elif st.session_state.page == "mother_dashboard":
    back_btn("home"); st.subheader(f"{L('Welcome')}, {st.session_state.current_user['name']}")
    v_text = speech_to_text(language=stt_lang_map.get(st.session_state.language, "en-IN"), start_prompt=L("Click to Speak"), stop_prompt=L("Stop Recording"), just_once=True, key='stt_dash')
    if v_text: st.session_state.transcribed_text = v_text
    symptoms_input = st.text_area(L("Symptoms Summary"), value=st.session_state.transcribed_text)
    
    if st.button(L("Analyze & Notify ASHA")):
        if symptoms_input:
            with st.spinner(L("Analyzing...")):
                resp, _ = get_janani_voice_response(symptoms_input, st.session_state.language)
                st.markdown(f"### {L('Janani Advice:')}"); st.write(resp)
                risk = classify_risk(symptoms_input)
                db = load_data(); nearest = None; min_d = float('inf')
                for asha in db.get("asha_workers", []):
                    d = calculate_distance(st.session_state.current_user['lat'], st.session_state.current_user['lon'], asha.get("lat"), asha.get("lon"))
                    if d < min_d: min_d = d; nearest = asha
                if nearest:
                    send_email_alert(nearest['email'], st.session_state.current_user['name'], st.session_state.current_user['phone'], st.session_state.current_user['location'], symptoms_input, risk)
                    st.success(f"{L('Risk:')} {risk}. {L('Alert sent to')} {nearest['name']}")
                st.session_state.analysis_complete = True

    if st.session_state.analysis_complete:
        st.divider(); st.subheader(L("📍 Nearest ASHA Worker Support"))
        db = load_data(); nearest = None; min_d = float('inf')
        for asha in db.get("asha_workers", []):
            d = calculate_distance(st.session_state.current_user['lat'], st.session_state.current_user['lon'], asha.get("lat"), asha.get("lon"))
            if d < min_d: min_d = d; nearest = asha
        if nearest:
            st.write(f"👩‍⚕️ **{nearest['name']}** ({round(min_d, 2)} km)"); st.write(f"📞 {L('Phone')}: {nearest['phone']}")
            st.markdown(f'<a href="tel:{nearest["phone"]}"><button class="emergency-btn">{L("🚨 Call Now")}</button></a>', unsafe_allow_html=True)
            v = st.radio(L("Mode"), ["Map", "Satellite"], horizontal=True, key="m_map")
            show_google_map(nearest['lat'], nearest['lon'], view="m" if v=="Map" else "k")

# --- ASHA LOGIN ---
elif st.session_state.page == "asha_login":
    back_btn("home")
    st.markdown('<div class="guide-btn">', unsafe_allow_html=True)
    if st.button(L("🔊 Guide Me")):
        voice_guide(L("Welcome, Sister. Please login with your registered email and name. If you are a new ASHA worker, please click Register as New ASHA to join the system."))
    st.markdown('</div>', unsafe_allow_html=True)
    st.header(L("ASHA Worker Login"))
    ae, an, ap = st.text_input(L("Email")), st.text_input(L("Full Name")), st.text_input(L("Phone Number"))
    if st.button(L("Login")):
        db = load_data()
        found = next((a for a in db["asha_workers"] if a.get("email")==ae and a.get("name")==an and a.get("phone")==ap), None)
        if found: st.session_state.asha_user = found; st.session_state.page = "asha_dashboard"; st.rerun()
        else: st.error(L("Invalid Details."))
    if st.button(L("Register as New ASHA")): st.session_state.page = "asha_register"; st.rerun()

# --- ASHA REGISTER ---
elif st.session_state.page == "asha_register":
    back_btn("asha_login"); st.header(L("ASHA Registration"))
    rae, ran, rap = st.text_input(L("Email")), st.text_input(L("Name")), st.text_input(L("Phone"))
    addr, lat, lon = get_detailed_location()
    if addr:
        st.success(f"📍 {addr}")
        if st.button(L("Register")):
            db = load_data(); db["asha_workers"].append({"email":rae, "name":ran, "phone":rap, "location":addr, "lat":lat, "lon":lon})
            save_data(db); st.session_state.page = "asha_login"; st.rerun()

# --- ASHA DASHBOARD ---
elif st.session_state.page == "asha_dashboard":
    back_btn("home")
    st.header(f"{L('ASHA Portal')}: {st.session_state.asha_user['name']}")
    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.subheader(L("📍 Nearby Mothers (5km Radius)"))
        _, clat, clon = get_detailed_location()
        db = load_data(); nearby = [m for m in db["mothers"] if calculate_distance(clat, clon, m.get("lat"), m.get("lon")) <= 5.0]
        if nearby:
            sel = st.selectbox(L("Select Patient"), [m["name"] for m in nearby])
            v = st.radio(L("Mode"), ["Map", "Satellite"], horizontal=True, key="a_map")
            for m in nearby:
                if m["name"] == sel: st.write(f"📍 {m['location']}"); show_google_map(m['lat'], m['lon'], view="m" if v=="Map" else "k")
        else: st.warning(L("No mothers within 5km."))
        st.divider()
        st.subheader(f"📊 {L('Risk Distribution Analysis')}")
        db = load_data()
        my_alerts = [a for a in db.get("alerts", []) if a["asha_email"] == st.session_state.asha_user["email"]]
        if my_alerts:
            df = pd.DataFrame(my_alerts)
            risk_map = {"RED": "Emergency", "Red": "Emergency", "YELLOW": "Follow-up", "Yellow": "Follow-up", "GREEN": "Normal", "Green": "Normal"}
            df["risk_category"] = df["risk"].map(risk_map).fillna("Other")
            fig = px.bar(df, x="risk_category", color="risk_category", hover_data={"patient_name": True, "symptoms": True, "time": True, "risk_category": False}, labels={"risk_category": "Risk Level", "count": "Count"}, color_discrete_map={"Emergency": "#ff4b4b", "Follow-up": "#ffa500", "Normal": "#28a745"})
            fig.update_layout(showlegend=False, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
        else: st.info(L("No alert data available yet."))

    with col_b:
        st.subheader(L("🔔 Alert History"))
        db = load_data(); my_alerts = [a for a in db.get("alerts", []) if a["asha_email"] == st.session_state.asha_user["email"]]
        if my_alerts:
            for alert in reversed(my_alerts):
                color = "red" if alert["risk"].upper() == "RED" else "orange" if alert["risk"].upper() == "YELLOW" else "green"
                st.markdown(f'<div style="border-left: 5px solid {color}; padding: 10px; background: white; margin-bottom: 10px; border-radius: 5px; box-shadow: 2px 2px 5px rgba(0,0,0,0.05);"><strong>{alert["patient_name"]}</strong> ({alert["risk"]} Risk)<br><small>{alert["time"]}</small><br><em>{alert["symptoms"]}</em></div>', unsafe_allow_html=True)
        else: st.write(L("No alerts received yet."))
        
        # ASHA BOT ADDITION
        st.divider()
        st.subheader("🤖 ASHA Bot – Maternal Care Assistant")
        asha_query = st.text_input("Ask a question about maternal health")
        if st.button("Ask ASHA Bot"):
            if asha_query:
                response = get_chatbot_response(asha_query)
                st.success(response)

with st.sidebar:
    st.title(L("🤖 Janani Assistant"))
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]): st.markdown(msg["content"])
    if pmt := st.chat_input(L("Ask health tips...")):
        st.session_state.chat_history.append({"role":"user", "content":pmt})
        res = get_chatbot_response(pmt)
        st.session_state.chat_history.append({"role":"assistant", "content":res}); st.rerun()