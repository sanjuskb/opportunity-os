"""Conversational multilingual Voice-to-Passport orchestrator & 9-language display renderer."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.gemini import SUPPORTED_LANGUAGE_NAMES, GeminiClient
from app.integrations.voice_providers import SarvamSpeechProvider, get_tts_provider
from app.schemas.common import (
    CanonicalCareerPassportPatchRequest,
    CanonicalCareerPassportResponse,
    CareerPassportItemCreateRequest,
    EducationCreateRequest,
)
from app.services.career_passports import CareerPassportService
from app.services.profiles import StudentProfileService

logger = logging.getLogger("opportunity_os.services.voice_passport")

SUPPORTED_LANG_CODES = ("en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu")

# Ordered logical onboarding flow across the canonical Career Passport schema.
PASSPORT_STAGE_ORDER: tuple[tuple[str, str], ...] = (
    ("identity", "full_name"),
    ("institution", "college_name"),
    ("academics", "degree, branch, current_academic_year, graduation_year, cgpa"),
    ("skills", "skills"),
    ("experience_projects", "projects, work_experience, certifications"),
    ("goals_preferences", "preferred_roles, preferred_locations, career_goals"),
)

_LOCALIZED_PROMPTS: dict[str, dict[str, str]] = {
    "en": {
        "greeting": "Let's build your Career Passport. What is your full name?",
        "ask_college": "Which college or university are you currently studying at?",
        "ask_degree_branch": "Which degree and branch are you pursuing, and which academic year and graduation batch are you in?",
        "ask_cgpa": "What is your current CGPA or academic percentage?",
        "ask_skills": "What technical skills, programming languages, or tools do you know?",
        "ask_projects": "Tell me about one project, certification, or internship experience you have completed (or say skip).",
        "ask_goals": "What job roles, preferred locations, and career goals are you targeting?",
        "completed": "Your Career Passport has been saved and is ready across all 9 languages!",
        "clarify_prefix": "I want to make sure I record this accurately: ",
        "saved_prefix": "Saved to your Career Passport. ",
        "confirm_suffix": "Would you like me to save these details, or would you like to change anything?",
    },
    "hi": {
        "greeting": "आइए आपका करियर पासपोर्ट बनाते हैं। आपका पूरा नाम क्या है?",
        "ask_college": "आप अभी किस कॉलेज या विश्वविद्यालय में पढ़ रहे हैं?",
        "ask_degree_branch": "आप कौन सी डिग्री और ब्रांच कर रहे हैं, और आपका वर्तमान वर्ष व ग्रेजुएशन वर्ष क्या है?",
        "ask_cgpa": "आपका वर्तमान CGPA या शैक्षणिक प्रतिशत क्या है?",
        "ask_skills": "आप कौन से तकनीकी कौशल और प्रोग्रामिंग भाषाएँ जानते हैं?",
        "ask_projects": "अपने किसी एक प्रोजेक्ट, सर्टिफिकेट या इंटर्नशिप अनुभव के बारे में बताएं (या skip कहें)।",
        "ask_goals": "आप किस तरह के जॉब रोल और किन शहरों या रिमोट लोकेशन को प्राथमिकता देते हैं?",
        "completed": "आपका करियर पासपोर्ट सफलतापूर्वक सेव हो गया है और सभी 9 भाषाओं में तैयार है!",
        "clarify_prefix": "सही जानकारी दर्ज करने के लिए कृपया स्पष्ट करें: ",
        "saved_prefix": "आपके करियर पासपोर्ट में सेव कर दिया गया है। ",
        "confirm_suffix": "क्या मैं यह जानकारी सेव कर दूँ, या आप कुछ बदलना चाहेंगे?",
    },
    "te": {
        "greeting": "మీ కెరీర్ పాస్‌పోర్ట్ తయారు చేద్దాం. మీ పూర్తి పేరు ఏమిటి?",
        "ask_college": "మీరు ప్రస్తుతం ఏ కళాశాల లేదా విశ్వవిద్యాలయంలో చదువుతున్నారు?",
        "ask_degree_branch": "మీరు ఏ డిగ్రీ మరియు బ్రాంచ్ చదువుతున్నారు? మీ ప్రస్తుత సంవత్సరం మరియు గ్రాడ్యుయేషన్ సంవత్సరం చెప్పండి.",
        "ask_cgpa": "మీ ప్రస్తుత CGPA లేదా మార్కుల శాతం ఎంత?",
        "ask_skills": "మీకు తెలిసిన టెక్నికల్ స్కిల్స్ మరియు ప్రోగ్రామింగ్ భాషలు ఏమిటి?",
        "ask_projects": "మీరు చేసిన ఒక ప్రాజెక్ట్, సర్టిఫికేషన్ లేదా ఇంటర్న్‌షిప్ గురించి చెప్పండి (లేదా skip అని చెప్పండి).",
        "ask_goals": "మీరు ఏ జాబ్ రోల్స్ మరియు లొకేషన్లను ఇష్టపడుతున్నారు?",
        "completed": "మీ కెరీర్ పాస్‌పోర్ట్ సేవ్ చేయబడింది మరియు అన్ని 9 భాషల్లో సిద్ధంగా ఉంది!",
        "clarify_prefix": "ఖచ్చితంగా నమోదు చేయడానికి దయచేసి స్పష్టం చేయండి: ",
        "saved_prefix": "మీ కెరీర్ పాస్‌పోర్ట్‌లో సేవ్ చేయబడింది. ",
        "confirm_suffix": "నేను ఈ వివరాలను సేవ్ చేయనా, లేదా ఏదైనా మార్చాలా?",
    },
    "ta": {
        "greeting": "உங்கள் கேரியர் பாஸ்போர்ட்டை உருவாக்குவோம். உங்கள் முழுப் பெயர் என்ன?",
        "ask_college": "நீங்கள் தற்போது எந்தக் கல்லூரி அல்லது பல்கலைக்கழகத்தில் படிக்கிறீர்கள்?",
        "ask_degree_branch": "நீங்கள் எந்தப் பட்டம் மற்றும் பிரிவில் படிக்கிறீர்கள், உங்கள் தற்போதைய ஆண்டு மற்றும் பட்டப்படிப்பு நிறைவு ஆண்டு என்ன?",
        "ask_cgpa": "உங்கள் தற்போதைய CGPA அல்லது மதிப்பெண் சதவீதம் என்ன?",
        "ask_skills": "உங்களுக்குத் தெரிந்த தொழில்நுட்பத் திறன்கள் மற்றும் நிரலாக்க மொழிகள் என்ன?",
        "ask_projects": "நீங்கள் செய்த ஒரு ப்ராஜெக்ட், சான்றிதழ் அல்லது இன்டர்ன்ஷிப் அனுபவத்தைச் சொல்லுங்கள் (அல்லது skip கூறவும்).",
        "ask_goals": "நீங்கள் எந்த வேலைப் பொறுப்புகள் மற்றும் இடங்களை விரும்புகிறீர்கள்?",
        "completed": "உங்கள் கேரியர் பாஸ்போர்ட் சேமிக்கப்பட்டு 9 மொழிகளிலும் தயாராக உள்ளது!",
        "clarify_prefix": "சரியாகப் பதிவு செய்ய தெளிவுபடுத்தவும்: ",
        "saved_prefix": "உங்கள் கேரியர் பாஸ்போர்ட்டில் சேமிக்கப்பட்டது. ",
        "confirm_suffix": "இந்த விவரங்களைச் சேமிக்கலாமா, அல்லது எதையும் மாற்ற வேண்டுமா?",
    },
    "kn": {
        "greeting": "ನಿಮ್ಮ ಕೆರಿಯರ್ ಪಾಸ್‌ಪೋರ್ಟ್ ರಚಿಸೋಣ. ನಿಮ್ಮ ಪೂರ್ಣ ಹೆಸರು ಏನು?",
        "ask_college": "ನೀವು ಪ್ರಸ್ತುತ ಯಾವ ಕಾಲೇಜು ಅಥವಾ ವಿಶ್ವವಿದ್ಯಾಲಯದಲ್ಲಿ ಓದುತ್ತಿದ್ದೀರಿ?",
        "ask_degree_branch": "ನೀವು ಯಾವ ಪದವಿ ಮತ್ತು ಶಾಖೆಯಲ್ಲಿ ಓದುತ್ತಿದ್ದೀರಿ, ಹಾಗೂ ನಿಮ್ಮ ಪ್ರಸ್ತುತ ಮತ್ತು ಪದವಿ ವರ್ಷ ಯಾವುದು?",
        "ask_cgpa": "ನಿಮ್ಮ ಪ್ರಸ್ತುತ CGPA ಅಥವಾ ಅಂಕಗಳ ಶೇಕಡಾವಾರು ಎಷ್ಟು?",
        "ask_skills": "ನಿಮಗೆ ತಿಳಿದಿರುವ ತಾಂತ್ರಿಕ ಕೌಶಲ್ಯಗಳು ಮತ್ತು ಪ್ರೋಗ್ರಾಮಿಂಗ್ ಭಾಷೆಗಳು ಯಾವುವು?",
        "ask_projects": "ನೀವು ಮಾಡಿದ ಒಂದು ಪ್ರಾಜೆಕ್ಟ್, ಪ್ರಮಾಣಪತ್ರ ಅಥವಾ ಇಂಟರ್ನ್‌ಶಿಪ್ ಬಗ್ಗೆ ತಿಳಿಸಿ (ಅಥವಾ skip ಎಂದು ಹೇಳಿ).",
        "ask_goals": "ನೀವು ಯಾವ ಉದ್ಯೋಗ ಪಾತ್ರಗಳು ಮತ್ತು ಸ್ಥಳಗಳನ್ನು ಬಯಸುತ್ತೀರಿ?",
        "completed": "ನಿಮ್ಮ ಕೆರಿಯರ್ ಪಾಸ್‌ಪೋರ್ಟ್ ಉಳಿಸಲಾಗಿದೆ ಮತ್ತು ಎಲ್ಲಾ 9 ಭಾಷೆಗಳಲ್ಲಿ ಸಿದ್ಧವಾಗಿದೆ!",
        "clarify_prefix": "ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟಪಡಿಸಿ: ",
        "saved_prefix": "ನಿಮ್ಮ ಕೆರಿಯರ್ ಪಾಸ್‌ಪೋರ್ಟ್‌ನಲ್ಲಿ ಉಳಿಸಲಾಗಿದೆ. ",
        "confirm_suffix": "ಈ ವಿವರಗಳನ್ನು ಉಳಿಸಬೇಕೇ, ಅಥವಾ ಏನಾದರೂ ಬದಲಾಯಿಸಬೇಕೇ?",
    },
    "ml": {
        "greeting": "നമുക്ക് നിങ്ങളുടെ കരിയർ പാസ്‌പോർട്ട് നിർമ്മിക്കാം. നിങ്ങളുടെ മുഴുവൻ പേര് എന്താണ്?",
        "ask_college": "നിങ്ങൾ ഇപ്പോൾ ഏത് കോളേജിലോ സർവകലാശാലയിലോ ആണ് പഠിക്കുന്നത്?",
        "ask_degree_branch": "നിങ്ങൾ ഏത് ഡിഗ്രിയും ബ്രാഞ്ചുമാണ് പഠിക്കുന്നത്, നിലവിലെ വർഷവും ഗ്രാജ്വേഷൻ വർഷവും ഏതാണ്?",
        "ask_cgpa": "നിങ്ങളുടെ നിലവിലെ CGPA അല്ലെങ്കിൽ മാർക്ക് ശതമാനം എത്രയാണ്?",
        "ask_skills": "നിങ്ങൾക്ക് അറിയാവുന്ന സാങ്കേതിക നൈപുണ്യങ്ങളും പ്രോഗ്രാമിംഗ് ഭാഷകളും ഏതൊക്കെയാണ്?",
        "ask_projects": "നിങ്ങൾ ചെയ്ത ഒരു പ്രോജക്റ്റ്, സർട്ടിഫിക്കേഷൻ അല്ലെങ്കിൽ ഇന്റേൺഷിപ്പ് അനുഭവം പങ്കുവെക്കുക (അല്ലെങ്കിൽ skip പറയുക).",
        "ask_goals": "നിങ്ങൾ ലക്ഷ്യമിടുന്ന ജോലി റോളുകളും സ്ഥലങ്ങളും ഏതൊക്കെയാണ്?",
        "completed": "നിങ്ങളുടെ കരിയർ പാസ്‌പോർട്ട് സേവ് ചെയ്‌തു, 9 ഭാഷകളിലും ലഭ്യമാണ്!",
        "clarify_prefix": "കൃത്യമായി രേഖപ്പെടുത്താൻ ദയവായി വ്യക്തമാക്കുക: ",
        "saved_prefix": "നിങ്ങളുടെ കരിയർ പാസ്‌പോർട്ടിൽ സേവ് ചെയ്തു. ",
        "confirm_suffix": "ഈ വിവരങ്ങൾ സേവ് ചെയ്യട്ടെ, അതോ എന്തെങ്കിലും മാറ്റണോ?",
    },
    "bn": {
        "greeting": "চলুন আপনার ক্যারিয়ার পাসপোর্ট তৈরি করি। আপনার পুরো নাম কী?",
        "ask_college": "আপনি বর্তমানে কোন কলেজ বা বিশ্ববিদ্যালয়ে পড়াশোনা করছেন?",
        "ask_degree_branch": "আপনি কোন ডিগ্রি এবং শাখায় পড়ছেন, এবং আপনার বর্তমান বর্ষ ও স্নাতক বর্ষ কত?",
        "ask_cgpa": "আপনার বর্তমান CGPA বা নম্বরের শতাংশ কত?",
        "ask_skills": "আপনি কোন কোন টেকনিক্যাল স্কিল এবং প্রোগ্রামিং ভাষা জানেন?",
        "ask_projects": "আপনার করা একটি প্রজেক্ট, সার্টিফিকেশন বা ইন্টার্নশিপ সম্পর্কে বলুন (অথবা skip বলুন)।",
        "ask_goals": "আপনি কোন জব রোল এবং কোন লোকেশন পছন্দ করেন?",
        "completed": "আপনার ক্যারিয়ার পাসপোর্ট সংরক্ষিত হয়েছে এবং সব ৯টি ভাষায় প্রস্তুত!",
        "clarify_prefix": "সঠিকভাবে সংরক্ষণের জন্য দয়া করে স্পষ্ট করুন: ",
        "saved_prefix": "আপনার ক্যারিয়ার পাসপোর্টে সংরক্ষণ করা হয়েছে। ",
        "confirm_suffix": "আমি কি এই তথ্যগুলো সংরক্ষণ করব, নাকি কিছু পরিবর্তন করবেন?",
    },
    "mr": {
        "greeting": "चला तुमचा करिअर पासपोर्ट तयार करूया. तुमचे पूर्ण नाव काय आहे?",
        "ask_college": "तुम्ही सध्या कोणत्या कॉलेज किंवा विद्यापीठात शिकत आहात?",
        "ask_degree_branch": "तुम्ही कोणती पदवी आणि शाखा शिकत आहात, तसेच तुमचे सध्याचे वर्ष आणि पदवीचे वर्ष कोणते?",
        "ask_cgpa": "तुमचा सध्याचा CGPA किंवा टक्केवारी किती आहे?",
        "ask_skills": "तुम्हाला कोणती तांत्रिक कौशल्ये आणि प्रोग्रामिंग भाषा येतात?",
        "ask_projects": "तुम्ही केलेला एक प्रोजेक्ट, सर्टिफिकेट किंवा इंटर्नशिप अनुभव सांगा (किंवा skip म्हणा).",
        "ask_goals": "तुम्हाला कोणत्या जॉब रोल्स आणि लोकेशन्स हव्या आहेत?",
        "completed": "तुमचा करिअर पासपोर्ट सेव्ह झाला आहे आणि सर्व ९ भाषांमध्ये तयार आहे!",
        "clarify_prefix": "अचूक नोंदवण्यासाठी कृपया स्पष्ट करा: ",
        "saved_prefix": "तुमच्या करिअर पासपोर्टमध्ये सेव्ह केले आहे. ",
        "confirm_suffix": "ही माहिती सेव्ह करू का, की काही बदल करायचा आहे?",
    },
    "gu": {
        "greeting": "ચાલો તમારો કરિયર પાસપોર્ટ બનાવીએ. તમારું પૂરું નામ શું છે?",
        "ask_college": "તમે હાલમાં કઈ કોલેજ અથવા યુનիվર્સિટીમાં અભ્યાસ કરો છો?",
        "ask_degree_branch": "તમે કઈ ડિગ્રી અને બ્રાન્ચમાં અભ્યાસ કરો છો, અને તમારું વર્તમાન વર્ષ અને ગ્રેજ્યુએશન વર્ષ શું છે?",
        "ask_cgpa": "તમારો હાલનો CGPA અથવા ટકાવારી કેટલી છે?",
        "ask_skills": "તમને કઈ ટેકનિકલ સ્કિલ્સ અને પ્રોગ્રામિંગ ભાષાઓ આવડે છે?",
        "ask_projects": "તમે કરેલા કોઈ એક પ્રોજેક્ટ, સર્ટિફિકેશન અથવા ઇન્ટર્નશિપ વિશે જણાવો (અથવા skip કહો).",
        "ask_goals": "તમે કયા જોબ રોલ્સ અને લોકેશન પસંદ કરો છો?",
        "completed": "તમારો કરિયર પાસપોર્ટ સેવ થઈ ગયો છે અને બધી ૯ ભાષાઓમાં તૈયાર છે!",
        "clarify_prefix": "ચોક્કસ નોંધવા માટે કૃપા કરીને સ્પષ્ટ કરો: ",
        "saved_prefix": "તમારા કરિયર પાસપોર્ટમાં સેવ કરવામાં આવ્યું છે. ",
        "confirm_suffix": "શું હું આ વિગતો સેવ કરું, કે તમારે કંઈ ફેરફાર કરવો છે?",
    },
}

_CONFIRM_WORDS = frozenset(
    {
        "yes",
        "yeah",
        "yep",
        "confirm",
        "confirmed",
        "save",
        "save it",
        "correct",
        "looks good",
        "ok",
        "okay",
        "sure",
        "go ahead",
        "haan",
        "ha",
        "ji",
        "sahi hai",
        "save karo",
        "avunu",
        "sare",
        "aama",
        "sari",
        "houdu",
        "athe",
        "sheri",
        "hyaan",
        "thik ache",
        "ho",
        "barobar",
        "haa",
        "barabar",
        "हाँ",
        "हां",
        "सही है",
        "सेव करें",
        "అవును",
        "సరే",
        "సేవ్ చేయండి",
        "ஆம்",
        "சரி",
        "ಹೌದು",
        "ಸರಿ",
        "അതെ",
        "ശരി",
        "হ্যাঁ",
        "ঠিক আছে",
        "हो",
        "बरोबर",
        "હા",
        "બરાબર",
    }
)

_SKIP_WORDS = frozenset({"skip", "none", "no", "not yet", "later", "छोड़ें", "स्किप", "వద్దు"})

_SKILL_PATTERN = re.compile(
    r"\b(Python|Java|C\+\+|C#|JavaScript|TypeScript|React|Next\.js|FastAPI|Django|Flask|Node\.js|"
    r"SQL|PostgreSQL|MySQL|MongoDB|Redis|Docker|Kubernetes|AWS|GCP|Azure|PyTorch|TensorFlow|"
    r"Machine Learning|Deep Learning|NLP|LLMs|LangGraph|Git|Linux|Go|Rust|HTML|CSS|Tailwind|"
    r"Figma|Cybersecurity|Data Analytics|Power BI|Tableau|C)\b",
    re.IGNORECASE,
)

_DEGREE_MAP = {
    "btech": "B.Tech",
    "b.tech": "B.Tech",
    "b.e": "B.E.",
    "be": "B.E.",
    "mtech": "M.Tech",
    "m.tech": "M.Tech",
    "mca": "MCA",
    "bca": "BCA",
    "bsc": "B.Sc",
    "b.sc": "B.Sc",
    "msc": "M.Sc",
    "m.sc": "M.Sc",
    "phd": "Ph.D",
    "ph.d": "Ph.D",
    "mba": "MBA",
}

_BRANCH_MAP = {
    "cse": "Computer Science",
    "computer science": "Computer Science",
    "cs": "Computer Science",
    "ai & ds": "AI & Data Science",
    "ai and ds": "AI & Data Science",
    "artificial intelligence": "Artificial Intelligence & Machine Learning",
    "aiml": "AI & Machine Learning",
    "ece": "Electronics & Communication",
    "eee": "Electrical & Electronics",
    "it": "Information Technology",
    "information technology": "Information Technology",
    "mechanical": "Mechanical Engineering",
    "civil": "Civil Engineering",
    "data science": "Data Science",
}


def _clean_text(val: Any, max_len: int = 250) -> str | None:
    if not isinstance(val, str):
        return None
    cleaned = " ".join(val.split()).strip()
    if not cleaned:
        return None
    return cleaned[:max_len]


def _normalize_skill_list(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    seen: dict[str, str] = {}
    for item in raw:
        s = _clean_text(str(item), 80)
        if s and s.lower() not in seen:
            seen[s.lower()] = s
    return list(seen.values())[:50]


def _is_confirmation_utterance(text: str) -> bool:
    norm = re.sub(r"[.!?,।]+", "", (text or "").strip().lower())
    if norm in _CONFIRM_WORDS:
        return True
    tokens = norm.split()
    return len(tokens) <= 4 and any(
        w in norm for w in ("yes", "confirm", "save", "haan", "avunu", "houdu", "aama", "हाँ", "అవును")
    )


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
        return None


def _deterministic_extract_updates(text: str) -> tuple[dict[str, Any], list[dict[str, Any]], str | None]:
    """Deterministic multi-field fallback parser when LLM is unavailable or rate-limited."""
    updates: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    clarification: str | None = None
    low = (text or "").lower()

    # Name
    name_match = re.search(
        r"(?:my name is|i am|i'm|this is|मेरा नाम|నా పేరు)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})",
        text,
    )
    if name_match:
        cand_name = name_match.group(1).strip()
        if cand_name.lower() not in {"studying", "from", "currently", "a", "an", "in"}:
            updates["fullName"] = cand_name

    # Academic year
    year_words = {
        "first": 1,
        "1st": 1,
        "second": 2,
        "2nd": 2,
        "third": 3,
        "3rd": 3,
        "fourth": 4,
        "4th": 4,
        "final": 4,
    }
    for word, yr in year_words.items():
        if re.search(rf"\b{re.escape(word)}[\s\-]*year\b", low):
            updates["currentAcademicYear"] = yr
            break

    # Graduation year
    grad_match = re.search(r"\b(202[4-9]|203[0-5])\b", low)
    if grad_match and any(k in low for k in ("graduat", "batch", "pass out", "passing", "class of")):
        updates["graduationYear"] = int(grad_match.group(1))

    # CGPA
    cgpa_match = re.search(r"(?:cgpa|gpa|grade)\s*(?:is|of|to|:|=)?\s*(\d+(?:\.\d{1,2})?)", low)
    if not cgpa_match:
        cgpa_match = re.search(r"(\d+(?:\.\d{1,2})?)\s*cgpa", low)
    if cgpa_match:
        val = float(cgpa_match.group(1))
        if 0.0 <= val <= 10.0:
            updates["cgpa"] = round(val, 2)
        else:
            clarification = f"CGPA {val} is outside 0.00–10.00. Please clarify your CGPA."
    elif "cgpa" in low and any(w in low for w in ("around", "something", "maybe", "approx")):
        clarification = "Please provide your exact numeric CGPA between 0 and 10."

    # Degree
    for token, canon_deg in _DEGREE_MAP.items():
        if re.search(rf"\b{re.escape(token)}\b", low):
            updates["degree"] = canon_deg
            break

    # Branch
    for token, canon_br in _BRANCH_MAP.items():
        if re.search(rf"\b{re.escape(token)}\b", low):
            updates["branch"] = canon_br
            break

    # College
    col_match = re.search(
        r"(?:at|from|studying in|college is|university is)\s+([A-Z][A-Za-z0-9.&'\-\s]{2,60}?)(?:\.|,|\band\b|\bi know\b|$)",
        text,
    )
    if col_match:
        col = col_match.group(1).strip(" ,.")
        if len(col) >= 2 and col.lower() not in {"computer science", "first year", "india"}:
            updates["collegeName"] = col

    # Skills
    skills = []
    seen_sk = set()
    for m in _SKILL_PATTERN.finditer(text):
        tok = m.group(1)
        canon = "C++" if tok.lower() == "c++" else ("C" if tok.upper() == "C" else tok)
        if canon.lower() not in seen_sk:
            seen_sk.add(canon.lower())
            skills.append(canon)
    if skills:
        updates["skills"] = skills

    # Preferred locations
    locs = []
    for city in ("Bengaluru", "Bangalore", "Hyderabad", "Pune", "Chennai", "Mumbai", "Delhi", "Remote"):
        if city.lower() in low:
            canon_city = "Bengaluru" if city.lower() == "bangalore" else city
            if canon_city not in locs:
                locs.append(canon_city)
    if locs:
        updates["preferredLocations"] = locs

    return updates, items, clarification


def compute_missing_passport_fields(canonical: CanonicalCareerPassportResponse) -> list[str]:
    sp = canonical.student_profile
    cp = canonical.career_passport
    missing: list[str] = []
    if not (canonical.full_name or "").strip():
        missing.append("fullName")
    if sp is None or not (sp.college_name or "").strip() or sp.college_name == "Pending College Details":
        missing.append("collegeName")
    if sp is None or not (sp.degree or "").strip():
        missing.append("degree")
    if sp is None or not (sp.branch or "").strip():
        missing.append("branch")
    if sp is None or sp.current_academic_year is None:
        missing.append("currentAcademicYear")
    if sp is None or sp.cgpa is None:
        missing.append("cgpa")
    if sp is None or len(sp.skills or []) < 2:
        missing.append("skills")
    if cp is None or (
        len(cp.projects or []) == 0
        and len(cp.work_experience or []) == 0
        and len(cp.certifications or []) == 0
    ):
        missing.append("projectsOrExperience")
    if sp is None or (not (sp.preferred_roles or []) and not (sp.career_goals or "").strip()):
        missing.append("careerGoalsAndRoles")
    return missing


def _next_question_for_missing(missing: list[str], language: str) -> str:
    prompts = _LOCALIZED_PROMPTS.get(language, _LOCALIZED_PROMPTS["en"])
    if not missing:
        return prompts["completed"]
    first = missing[0]
    if first == "fullName":
        return prompts["greeting"]
    if first == "collegeName":
        return prompts["ask_college"]
    if first in ("degree", "branch", "currentAcademicYear"):
        return prompts["ask_degree_branch"]
    if first == "cgpa":
        return prompts["ask_cgpa"]
    if first == "skills":
        return prompts["ask_skills"]
    if first == "projectsOrExperience":
        return prompts["ask_projects"]
    return prompts["ask_goals"]


@dataclass
class VoicePassportTurnOutcome:
    assistant_reply: str
    language: str
    extracted_updates: dict[str, Any] = field(default_factory=dict)
    pending_updates: dict[str, Any] = field(default_factory=dict)
    pending_items: list[dict[str, Any]] = field(default_factory=list)
    saved_to_database: bool = False
    needs_confirmation: bool = False
    clarification_needed: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    canonical_passport: CanonicalCareerPassportResponse | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    tts_provider: str | None = None


class VoicePassportService:
    """Extracts, validates, confirms, and persists Canonical Career Passports via natural speech."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        gemini_client: GeminiClient | None = None,
        tts_provider: SarvamSpeechProvider | None = None,
        embedding_adapter: Any | None = None,
    ) -> None:
        self._session = session
        self._gemini = gemini_client or GeminiClient()
        self._tts = tts_provider or get_tts_provider()
        self._passport_svc = CareerPassportService(session, embedding_adapter=embedding_adapter)

    async def process_turn(
        self,
        user_id: UUID,
        *,
        user_message: str,
        language: str = "en",
        email: str | None = None,
        history: list[dict[str, str]] | None = None,
        pending_updates: dict[str, Any] | None = None,
        pending_items: list[dict[str, Any]] | None = None,
        confirm_pending: bool = False,
        auto_save: bool = False,
        include_audio: bool = True,
    ) -> VoicePassportTurnOutcome:
        safe_lang = language if language in SUPPORTED_LANG_CODES else "en"
        prompts = _LOCALIZED_PROMPTS.get(safe_lang, _LOCALIZED_PROMPTS["en"])
        canonical = await self._passport_svc.get_canonical_passport(user_id, email=email)
        trimmed = (user_message or "").strip()

        # Explicit pure confirmation of previously captured pending updates
        if (
            (confirm_pending and (not trimmed or _is_confirmation_utterance(trimmed)))
            or (_is_confirmation_utterance(trimmed) and (pending_updates or pending_items))
        ):
            merged_updates = dict(pending_updates or {})
            merged_items = list(pending_items or [])
            if not merged_updates and not merged_items:
                missing = compute_missing_passport_fields(canonical)
                reply = _next_question_for_missing(missing, safe_lang)
                return await self._attach_audio(
                    VoicePassportTurnOutcome(
                        assistant_reply=reply,
                        language=safe_lang,
                        missing_fields=missing,
                        canonical_passport=canonical,
                    ),
                    include_audio=include_audio,
                )
            updated_canonical = await self._persist_updates(
                user_id,
                email=email,
                canonical=canonical,
                updates=merged_updates,
                items=merged_items,
                language=safe_lang,
            )
            missing = compute_missing_passport_fields(updated_canonical)
            next_q = _next_question_for_missing(missing, safe_lang)
            reply = f"{prompts['saved_prefix']}{next_q}"
            return await self._attach_audio(
                VoicePassportTurnOutcome(
                    assistant_reply=reply,
                    language=safe_lang,
                    extracted_updates=merged_updates,
                    saved_to_database=True,
                    needs_confirmation=False,
                    missing_fields=missing,
                    canonical_passport=updated_canonical,
                ),
                include_audio=include_audio,
            )

        # Skip optional project step cleanly when user says skip
        if trimmed.lower() in _SKIP_WORDS and not pending_updates:
            missing = compute_missing_passport_fields(canonical)
            if "projectsOrExperience" in missing:
                missing = [m for m in missing if m != "projectsOrExperience"]
            reply = _next_question_for_missing(missing, safe_lang)
            return await self._attach_audio(
                VoicePassportTurnOutcome(
                    assistant_reply=reply,
                    language=safe_lang,
                    missing_fields=missing,
                    canonical_passport=canonical,
                ),
                include_audio=include_audio,
            )

        # Extract structured Career Passport fields from natural multilingual speech
        extraction = await self._extract_structured_turn(
            user_message=trimmed,
            language=safe_lang,
            canonical=canonical,
            history=history or [],
            existing_pending=pending_updates or {},
            existing_items=pending_items or [],
        )

        clarification = extraction.get("clarification")
        extracted_updates = self._validate_updates(extraction.get("updates") or {})
        extracted_items = self._validate_items(extraction.get("items") or [])
        should_save_now = bool(confirm_pending or auto_save or extraction.get("userConfirmedSave"))

        if clarification and not extracted_updates and not extracted_items:
            missing = compute_missing_passport_fields(canonical)
            return await self._attach_audio(
                VoicePassportTurnOutcome(
                    assistant_reply=str(clarification),
                    language=safe_lang,
                    pending_updates=dict(pending_updates or {}),
                    pending_items=list(pending_items or []),
                    needs_confirmation=bool(pending_updates or pending_items),
                    clarification_needed=str(clarification),
                    missing_fields=missing,
                    canonical_passport=canonical,
                ),
                include_audio=include_audio,
            )

        merged_pending_updates = self._merge_pending_dicts(pending_updates or {}, extracted_updates)
        merged_pending_items = [*(pending_items or []), *extracted_items]

        if not merged_pending_updates and not merged_pending_items:
            missing = compute_missing_passport_fields(canonical)
            reply = extraction.get("assistantReply") or _next_question_for_missing(missing, safe_lang)
            return await self._attach_audio(
                VoicePassportTurnOutcome(
                    assistant_reply=str(reply),
                    language=safe_lang,
                    missing_fields=missing,
                    canonical_passport=canonical,
                ),
                include_audio=include_audio,
            )

        if should_save_now and not clarification:
            updated_canonical = await self._persist_updates(
                user_id,
                email=email,
                canonical=canonical,
                updates=merged_pending_updates,
                items=merged_pending_items,
                language=safe_lang,
            )
            missing = compute_missing_passport_fields(updated_canonical)
            next_q = _next_question_for_missing(missing, safe_lang)
            reply = str(extraction.get("assistantReply") or f"{prompts['saved_prefix']}{next_q}")
            return await self._attach_audio(
                VoicePassportTurnOutcome(
                    assistant_reply=reply,
                    language=safe_lang,
                    extracted_updates=merged_pending_updates,
                    saved_to_database=True,
                    needs_confirmation=False,
                    missing_fields=missing,
                    canonical_passport=updated_canonical,
                ),
                include_audio=include_audio,
            )

        # Read back captured fields clearly for user confirmation before saving
        summary_readback = self._format_readback(merged_pending_updates, merged_pending_items)
        readback_reply = str(
            extraction.get("assistantReply")
            or f"{summary_readback}. {prompts['confirm_suffix']}"
        )
        missing = compute_missing_passport_fields(canonical)
        return await self._attach_audio(
            VoicePassportTurnOutcome(
                assistant_reply=readback_reply,
                language=safe_lang,
                extracted_updates=extracted_updates,
                pending_updates=merged_pending_updates,
                pending_items=merged_pending_items,
                saved_to_database=False,
                needs_confirmation=True,
                clarification_needed=str(clarification) if clarification else None,
                missing_fields=missing,
                canonical_passport=canonical,
            ),
            include_audio=include_audio,
        )

    async def translate_passport_display(
        self,
        canonical: CanonicalCareerPassportResponse,
        target_language: str,
    ) -> dict[str, Any]:
        """Translate descriptive text of Canonical Career Passport without mutating canonical DB data."""
        safe_lang = target_language if target_language in SUPPORTED_LANG_CODES else "en"
        sp = canonical.student_profile
        cp = canonical.career_passport

        payload_to_translate = {
            "bio": sp.bio if sp else None,
            "careerGoals": sp.career_goals if sp else None,
            "degreeDisplay": sp.degree if sp else None,
            "branchDisplay": sp.branch if sp else None,
            "projects": [
                {
                    "id": str(item.get("id", idx)),
                    "title": str(item.get("title", "")),
                    "description": str(item.get("description", "")),
                }
                for idx, item in enumerate(cp.projects if cp else [])
                if isinstance(item, dict)
            ],
            "workExperience": [
                {
                    "id": str(item.get("id", idx)),
                    "title": str(item.get("title") or item.get("role") or ""),
                    "description": str(item.get("description") or ""),
                }
                for idx, item in enumerate(cp.work_experience if cp else [])
                if isinstance(item, dict)
            ],
            "certifications": [
                {
                    "id": str(item.get("id", idx)),
                    "title": str(item.get("title", "")),
                    "description": str(item.get("description", "")),
                }
                for idx, item in enumerate(cp.certifications if cp else [])
                if isinstance(item, dict)
            ],
            "verifiedAchievements": [
                {
                    "id": str(item.get("id", idx)),
                    "title": str(item.get("title", "")),
                    "description": str(item.get("description", "")),
                }
                for idx, item in enumerate(cp.verified_achievements if cp else [])
                if isinstance(item, dict)
            ],
        }

        if safe_lang == "en" or not self._gemini.configured:
            return {
                "language": safe_lang,
                "translated": False,
                "displayContent": payload_to_translate,
            }

        lang_label = SUPPORTED_LANGUAGE_NAMES.get(safe_lang, safe_lang)
        prompt = (
            f"Translate ONLY natural-language descriptive prose inside this Career Passport JSON into {lang_label}. "
            "STRICT RULES:\n"
            "1. Keep exact JSON structure and all 'id' fields unchanged.\n"
            "2. NEVER translate proper names, institutions (e.g. BVRIT, IIT, NIT), dates, CGPA numbers, URLs, or technical terms/skills "
            "(Python, Java, C, C++, FastAPI, React, Next.js, TypeScript, PyTorch, PostgreSQL, Docker, AWS, Kubernetes, SQL).\n"
            "3. Keep technical terms in English script inside the regional sentence.\n"
            "4. Respond with ONLY valid JSON.\n\n"
            f"JSON:\n{json.dumps(payload_to_translate, ensure_ascii=False)}"
        )
        try:
            try:
                raw = await self._gemini.generate_text(
                    prompt,
                    system_instruction="You are a precise multilingual Career Passport localization formatter. Return ONLY valid JSON.",
                    temperature=0.1,
                    response_mime_type="application/json",
                )
            except TypeError:
                raw = await self._gemini.generate_text(
                    prompt,
                    system_instruction="You are a precise multilingual Career Passport localization formatter. Return ONLY valid JSON.",
                    temperature=0.1,
                )
            parsed = _parse_json_object(raw)
            if isinstance(parsed, dict):
                return {
                    "language": safe_lang,
                    "translated": True,
                    "displayContent": parsed,
                }
        except Exception as exc:
            logger.info("Career Passport display translation fell back to canonical (%s).", type(exc).__name__)

        return {
            "language": safe_lang,
            "translated": False,
            "displayContent": payload_to_translate,
        }

    async def _extract_structured_turn(
        self,
        *,
        user_message: str,
        language: str,
        canonical: CanonicalCareerPassportResponse,
        history: list[dict[str, str]],
        existing_pending: dict[str, Any],
        existing_items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if not self._gemini.configured:
            updates, items, clarification = _deterministic_extract_updates(user_message)
            return {
                "updates": updates,
                "items": items,
                "clarification": clarification,
                "userConfirmedSave": False,
                "assistantReply": None,
            }

        lang_label = SUPPORTED_LANGUAGE_NAMES.get(language, "English")
        sp = canonical.student_profile
        snapshot = {
            "fullName": canonical.full_name,
            "collegeName": sp.college_name if sp else None,
            "degree": sp.degree if sp else None,
            "branch": sp.branch if sp else None,
            "currentAcademicYear": sp.current_academic_year if sp else None,
            "graduationYear": sp.graduation_year if sp else None,
            "cgpa": float(sp.cgpa) if sp and sp.cgpa is not None else None,
            "skills": list(sp.skills or []) if sp else [],
            "preferredRoles": list(sp.preferred_roles or []) if sp else [],
            "preferredLocations": list(sp.preferred_locations or []) if sp else [],
            "careerGoals": sp.career_goals if sp else None,
        }
        prompt = (
            f"User language: {lang_label} ({language}).\n"
            f"Current saved Career Passport: {json.dumps(snapshot, ensure_ascii=False)}\n"
            f"Pending unconfirmed updates: {json.dumps(existing_pending, ensure_ascii=False)}\n"
            f"Pending unconfirmed items: {json.dumps(existing_items, ensure_ascii=False)}\n"
            f"Recent turns: {json.dumps(history[-6:], ensure_ascii=False)}\n"
            f"Latest student utterance: {json.dumps(user_message, ensure_ascii=False)}\n\n"
            "Extract ALL structured Career Passport fields mentioned or corrected in the utterance. "
            "Valid keys in 'updates': fullName, collegeName, degree, branch, currentAcademicYear (int 1..6), "
            "graduationYear (int 2020..2035), cgpa (float 0..10), state, bio, activeBacklogs (int), "
            "experienceMonths (int), citizenship, skills (array of strings), interests (array), "
            "preferredRoles (array), preferredLocations (array), preferredIndustries (array), languages (array), "
            "careerGoals (string), phone, linkedinUrl, githubUrl, portfolioUrl.\n"
            "Valid items in 'items' array: {\"category\": \"projects\"|\"work_experience\"|\"certifications\"|\"coursework\"|\"verified_achievements\", \"title\": str, \"description\": str}.\n"
            "RULES:\n"
            "- Never guess or fabricate unclear/ambiguous values; if ambiguous, set 'clarification' in the user's language.\n"
            "- If student gave multiple fields (e.g. year + branch + college + skills), extract ALL of them.\n"
            "- Keep technical skills/terms (Python, C, Java, FastAPI, React, etc.) in standard English names.\n"
            "- Set 'userConfirmedSave': true ONLY if the user explicitly confirms saving in this utterance.\n"
            "- Write 'assistantReply' warmly in the user's language: either read back all captured/pending fields and ask confirmation to save, OR ask for the next missing logical field one at a time.\n"
            "Return ONLY valid JSON with keys: updates, items, clarification, userConfirmedSave, assistantReply."
        )
        try:
            try:
                raw = await self._gemini.generate_text(
                    prompt,
                    system_instruction="You are the NexteRaS Multilingual Voice Career Passport Architect. Output ONLY strict JSON.",
                    temperature=0.15,
                    response_mime_type="application/json",
                )
            except TypeError:
                raw = await self._gemini.generate_text(
                    prompt,
                    system_instruction="You are the NexteRaS Multilingual Voice Career Passport Architect. Output ONLY strict JSON.",
                    temperature=0.15,
                )
            parsed = _parse_json_object(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception as exc:
            logger.warning("Gemini voice passport extractor fell back to deterministic parser (%s).", type(exc).__name__)

        updates, items, clarification = _deterministic_extract_updates(user_message)
        return {
            "updates": updates,
            "items": items,
            "clarification": clarification,
            "userConfirmedSave": False,
            "assistantReply": None,
        }

    def _validate_updates(self, raw: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(raw, dict):
            return {}
        out: dict[str, Any] = {}
        if v := _clean_text(raw.get("fullName"), 200):
            out["fullName"] = v
        if (v := _clean_text(raw.get("collegeName"), 200)) and v.lower() not in {
            "pending college details",
            "none",
            "unknown",
        }:
            out["collegeName"] = v
        if v := _clean_text(raw.get("degree"), 100):
            out["degree"] = _DEGREE_MAP.get(v.lower(), v)
        if v := _clean_text(raw.get("branch"), 120):
            out["branch"] = _BRANCH_MAP.get(v.lower(), v)
        if raw.get("currentAcademicYear") is not None:
            try:
                yr = int(raw["currentAcademicYear"])
                if 1 <= yr <= 6:
                    out["currentAcademicYear"] = yr
            except (TypeError, ValueError):
                pass
        if raw.get("graduationYear") is not None:
            try:
                gy = int(raw["graduationYear"])
                if 2020 <= gy <= 2035:
                    out["graduationYear"] = gy
            except (TypeError, ValueError):
                pass
        if raw.get("cgpa") is not None:
            try:
                cg = round(float(raw["cgpa"]), 2)
                if 0.0 <= cg <= 10.0:
                    out["cgpa"] = cg
            except (TypeError, ValueError):
                pass
        for str_key, limit in (
            ("state", 100),
            ("bio", 1000),
            ("citizenship", 80),
            ("careerGoals", 1500),
            ("phone", 32),
            ("linkedinUrl", 300),
            ("githubUrl", 300),
            ("portfolioUrl", 300),
        ):
            if v := _clean_text(raw.get(str_key), limit):
                out[str_key] = v
        for int_key, lo, hi in (("activeBacklogs", 0, 50), ("experienceMonths", 0, 240)):
            if raw.get(int_key) is not None:
                try:
                    iv = int(raw[int_key])
                    if lo <= iv <= hi:
                        out[int_key] = iv
                except (TypeError, ValueError):
                    pass
        for list_key in (
            "skills",
            "interests",
            "preferredRoles",
            "preferredLocations",
            "preferredIndustries",
            "languages",
        ):
            vals = _normalize_skill_list(raw.get(list_key))
            if vals:
                out[list_key] = vals
        return out

    @staticmethod
    def _validate_items(raw: Any) -> list[dict[str, Any]]:
        if not isinstance(raw, list):
            return []
        valid_cats = {
            "projects",
            "work_experience",
            "certifications",
            "coursework",
            "verified_achievements",
        }
        items: list[dict[str, Any]] = []
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            cat = str(entry.get("category") or "projects")
            if cat not in valid_cats:
                cat = "projects"
            title = _clean_text(entry.get("title") or entry.get("role"), 180)
            desc = _clean_text(entry.get("description"), 600) or title
            if title:
                items.append({"category": cat, "title": title, "description": desc or title})
        return items[:10]

    @staticmethod
    def _merge_pending_dicts(base: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
        merged = dict(base)
        for key, val in incoming.items():
            if isinstance(val, list) and isinstance(merged.get(key), list):
                merged[key] = _normalize_skill_list([*merged[key], *val])
            else:
                merged[key] = val
        return merged

    @staticmethod
    def _format_readback(updates: dict[str, Any], items: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        labels = {
            "fullName": "Name",
            "collegeName": "Institution",
            "degree": "Degree",
            "branch": "Branch",
            "currentAcademicYear": "Academic Year",
            "graduationYear": "Graduation Year",
            "cgpa": "CGPA",
            "skills": "Skills",
            "preferredRoles": "Preferred Roles",
            "preferredLocations": "Preferred Locations",
            "careerGoals": "Career Goals",
            "bio": "Headline",
        }
        for k, v in updates.items():
            lbl = labels.get(k, k)
            formatted = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
            parts.append(f"{lbl}: {formatted}")
        for it in items:
            parts.append(f"{it['category'].replace('_', ' ').title()}: {it['title']}")
        return "Captured " + " | ".join(parts)

    async def _persist_updates(
        self,
        user_id: UUID,
        *,
        email: str | None,
        canonical: CanonicalCareerPassportResponse,
        updates: dict[str, Any],
        items: list[dict[str, Any]],
        language: str,
    ) -> CanonicalCareerPassportResponse:
        sp = canonical.student_profile
        patch_kwargs: dict[str, Any] = {"preferred_language": language}

        scalar_map = {
            "fullName": "full_name",
            "collegeName": "college_name",
            "degree": "degree",
            "branch": "branch",
            "currentAcademicYear": "current_academic_year",
            "graduationYear": "graduation_year",
            "cgpa": "cgpa",
            "state": "state",
            "bio": "bio",
            "activeBacklogs": "active_backlogs",
            "experienceMonths": "experience_months",
            "citizenship": "citizenship",
            "careerGoals": "career_goals",
            "phone": "phone",
            "linkedinUrl": "linkedin_url",
            "githubUrl": "github_url",
            "portfolioUrl": "portfolio_url",
        }
        for camel_k, snake_k in scalar_map.items():
            if camel_k in updates:
                patch_kwargs[snake_k] = updates[camel_k]

        list_map = {
            "skills": "skills",
            "interests": "interests",
            "preferredRoles": "preferred_roles",
            "preferredLocations": "preferred_locations",
            "preferredIndustries": "preferred_industries",
            "languages": "languages",
        }
        for camel_k, snake_k in list_map.items():
            if camel_k in updates:
                existing_vals = list(getattr(sp, snake_k, []) or []) if sp else []
                patch_kwargs[snake_k] = _normalize_skill_list([*existing_vals, *updates[camel_k]])

        resolved_college = patch_kwargs.get("college_name") or (sp.college_name if sp else None)
        resolved_degree = patch_kwargs.get("degree") or (sp.degree if sp else None)
        resolved_branch = patch_kwargs.get("branch") or (sp.branch if sp else None)
        if (
            not canonical.onboarding_completed
            and resolved_college
            and resolved_college != "Pending College Details"
            and resolved_degree
            and resolved_branch
        ):
            patch_kwargs["complete_onboarding"] = True

        patch_req = CanonicalCareerPassportPatchRequest(**patch_kwargs)
        updated = await self._passport_svc.patch_canonical_passport(
            user_id, patch_req, email=email
        )

        for item in items:
            await self._passport_svc.add_item(
                user_id,
                CareerPassportItemCreateRequest(
                    category=item["category"],
                    data={
                        "title": item["title"],
                        "description": item["description"],
                        "verifiedSource": "voice_onboarding",
                    },
                ),
            )

        if items:
            updated = await self._passport_svc.get_canonical_passport(user_id, email=email)

        if (
            updates.get("collegeName")
            and updates.get("degree")
            and updates.get("branch")
            and len(updated.education) == 0
        ):
            try:
                grad_y = int(updated.student_profile.graduation_year) if updated.student_profile else 2027
                await StudentProfileService(self._session).add_education(
                    user_id,
                    EducationCreateRequest(
                        institution=updates["collegeName"],
                        degree=updates["degree"],
                        field_of_study=updates["branch"],
                        start_year=max(2015, grad_y - 4),
                        end_year=grad_y,
                        score=f"{updates['cgpa']} CGPA" if updates.get("cgpa") is not None else None,
                    ),
                )
                updated = await self._passport_svc.get_canonical_passport(user_id, email=email)
            except Exception as exc:
                logger.debug("Voice passport education row creation skipped (%s).", type(exc).__name__)

        return updated

    async def _attach_audio(
        self, outcome: VoicePassportTurnOutcome, *, include_audio: bool
    ) -> VoicePassportTurnOutcome:
        if not include_audio or not self._tts.configured or not outcome.assistant_reply:
            return outcome
        try:
            synth = await self._tts.synthesize(
                outcome.assistant_reply, language=outcome.language
            )
            outcome.audio_base64 = synth.audio_base64
            outcome.audio_mime_type = synth.mime_type
            outcome.tts_provider = synth.provider
        except Exception as exc:
            logger.info("Sarvam TTS synthesis skipped (%s).", type(exc).__name__)
        return outcome
