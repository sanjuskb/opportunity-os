import type { IndianLanguage } from '@opportunity-os/shared-types';

export interface PassportLocalizedLabels {
  pageTitle: string;
  pageSubtitle: string;
  singleSourceBadge: string;
  completeLabel: string;
  viewingInLabel: string;
  viewCanonicalOriginal: string;
  translatingLabel: string;
  canonicalNote: string;
  cumulativeCgpa: string;
  degreeAndBranch: string;
  projectsAndExperience: string;
  credentialsAndCoursework: string;
  technicalSkills: string;
  careerGoalsRolesLocations: string;
  projects: string;
  workExperience: string;
  certifications: string;
  coursework: string;
  verifiedAchievements: string;
  educationHistory: string;
  rolesPrefix: string;
  locationsPrefix: string;
  noItems: string;
  voiceBuilderTitle: string;
  voiceBuilderSubtitle: string;
  startVoiceOnboarding: string;
}

const DEFAULT_EN: PassportLocalizedLabels = {
  pageTitle: 'Canonical Career Passport',
  pageSubtitle:
    'Authoritative student record powering Semantic Matching, ATS Resume Synthesis, Applications, Agents & Interviews.',
  singleSourceBadge: 'Single Source of Truth',
  completeLabel: 'Complete',
  viewingInLabel: 'Display Language',
  viewCanonicalOriginal: 'View Canonical Original (EN)',
  translatingLabel: 'Rendering canonical passport in selected language...',
  canonicalNote: 'One canonical database record • Rendered cleanly across all 9 languages',
  cumulativeCgpa: 'Cumulative CGPA',
  degreeAndBranch: 'Degree & Branch',
  projectsAndExperience: 'Projects & Experience',
  credentialsAndCoursework: 'Credentials & Coursework',
  technicalSkills: 'Technical Skills',
  careerGoalsRolesLocations: 'Career Goals, Roles & Locations',
  projects: 'Projects',
  workExperience: 'Work & Research Experience',
  certifications: 'Certifications',
  coursework: 'Coursework',
  verifiedAchievements: 'Verified Achievements',
  educationHistory: 'Academic Education History',
  rolesPrefix: 'Roles',
  locationsPrefix: 'Locations',
  noItems: 'No items added yet.',
  voiceBuilderTitle: 'Voice-First Career Passport Builder',
  voiceBuilderSubtitle:
    'Build, confirm, and update your canonical Career Passport hands-free in any of the 9 supported Indian languages.',
  startVoiceOnboarding: 'Start Voice Onboarding',
};

export const PASSPORT_LOCALIZED_LABELS: Record<IndianLanguage, PassportLocalizedLabels> = {
  en: DEFAULT_EN,
  hi: {
    pageTitle: 'कैननिकल करियर पासपोर्ट',
    pageSubtitle:
      'सेमेंटिक मैचिंग, एटीएस रेज़्यूमे, आवेदन, एजेंट्स और साक्षात्कार के लिए आधिकारिक छात्र प्रोफ़ाइल।',
    singleSourceBadge: 'एकल सत्यापित रिकॉर्ड',
    completeLabel: 'पूर्ण',
    viewingInLabel: 'प्रदर्शन भाषा',
    viewCanonicalOriginal: 'मूल अंग्रेज़ी रिकॉर्ड देखें',
    translatingLabel: 'चयनित भाषा में पासपोर्ट तैयार हो रहा है...',
    canonicalNote: 'डेटाबेस में एक ही कैननिकल रिकॉर्ड • सभी 9 भाषाओं में सटीक प्रदर्शन',
    cumulativeCgpa: 'संचयी CGPA',
    degreeAndBranch: 'डिग्री और शाखा',
    projectsAndExperience: 'प्रोजेक्ट और अनुभव',
    credentialsAndCoursework: 'प्रमाणपत्र और कोर्सवर्क',
    technicalSkills: 'तकनीकी कौशल',
    careerGoalsRolesLocations: 'करियर लक्ष्य, भूमिकाएं और स्थान',
    projects: 'प्रोजेक्ट्स',
    workExperience: 'कार्य और शोध अनुभव',
    certifications: 'प्रमाणपत्र',
    coursework: 'कोर्सवर्क',
    verifiedAchievements: 'सत्यापित उपलब्धियां',
    educationHistory: 'शैक्षणिक इतिहास',
    rolesPrefix: 'भूमिकाएं',
    locationsPrefix: 'स्थान',
    noItems: 'अभी तक कोई विवरण नहीं जोड़ा गया है।',
    voiceBuilderTitle: 'वॉइस-फर्स्ट करियर पासपोर्ट बिल्डर',
    voiceBuilderSubtitle:
      '9 समर्थित भारतीय भाषाओं में बोलकर अपना कैननिकल करियर पासपोर्ट बनाएं और अपडेट करें।',
    startVoiceOnboarding: 'वॉइस ऑनबोर्डिंग शुरू करें',
  },
  te: {
    pageTitle: 'కెనానికల్ కెరీర్ పాస్‌పోర్ట్',
    pageSubtitle:
      'సెమాంటిక్ మ్యాచింగ్, ATS రెజ్యూమే, దరఖాస్తులు మరియు ఇంటర్వ్యూలకు అధికారిక విద్యార్థి రికార్డు.',
    singleSourceBadge: 'ఏకైక ప్రామాణిక రికార్డు',
    completeLabel: 'పూర్తయింది',
    viewingInLabel: 'భాష ప్రదర్శన',
    viewCanonicalOriginal: 'మూల రికార్డు చూడండి (EN)',
    translatingLabel: 'ఎంచుకున్న భాషలో పాస్‌పోర్ట్ అనువదించబడుతోంది...',
    canonicalNote: 'డేటాబేస్‌లో ఒకే కెనానికల్ రికార్డు • 9 భాషల్లో ఖచ్చితమైన ప్రదర్శన',
    cumulativeCgpa: 'మొత్తం CGPA',
    degreeAndBranch: 'డిగ్రీ & విభాగం',
    projectsAndExperience: 'ప్రాజెక్టులు & అనుభవం',
    credentialsAndCoursework: 'సర్టిఫికెట్లు & కోర్సువర్క్',
    technicalSkills: 'సాంకేతిక నైపుణ్యాలు',
    careerGoalsRolesLocations: 'కెరీర్ లక్ష్యాలు, పాత్రలు & నగరాలు',
    projects: 'ప్రాజెక్టులు',
    workExperience: 'పని మరియు పరిశోధన అనుభవం',
    certifications: 'సర్టిఫికేషన్లు',
    coursework: 'కోర్సువర్క్',
    verifiedAchievements: 'ధృవీకరించబడిన విజయాలు',
    educationHistory: 'విద్యా చరిత్ర',
    rolesPrefix: 'పాత్రలు',
    locationsPrefix: 'ప్రాంతాలు',
    noItems: 'ఇంకా వివరాలు జోడించబడలేదు.',
    voiceBuilderTitle: 'వాయిస్-ఫస్ట్ కెరీర్ పాస్‌పోర్ట్ బిల్డర్',
    voiceBuilderSubtitle:
      '9 భారతీయ భాషల్లో మాట్లాడి మీ కెరీర్ పాస్‌పోర్ట్‌ను సులభంగా నిర్మించండి మరియు నిర్ధారించండి.',
    startVoiceOnboarding: 'వాయిస్ ఆన్‌బోర్డింగ్ ప్రారంభించండి',
  },
  ta: {
    pageTitle: 'அதிகாரப்பூர்வ தொழில் பாஸ்போர்ட்',
    pageSubtitle:
      'பொருத்தப்பாடு, ATS ரெஸ்யூமே, விண்ணப்பங்கள் மற்றும் நேர்காணல்களுக்கான மாணவர் சுயவிவரம்.',
    singleSourceBadge: 'ஒற்றை ஆதாரப் பதிவு',
    completeLabel: 'நிறைவு',
    viewingInLabel: 'காட்சி மொழி',
    viewCanonicalOriginal: 'அசல் ஆங்கிலப் பதிவைக் காண்க',
    translatingLabel: 'தேர்ந்தெடுத்த மொழியில் பாஸ்போர்ட் மாற்றப்படுகிறது...',
    canonicalNote: 'ஒரே தரவுத்தளப் பதிவு • 9 மொழிகளிலும் துல்லியமான காட்சி',
    cumulativeCgpa: 'மொத்த CGPA',
    degreeAndBranch: 'பட்டம் & பிரிவு',
    projectsAndExperience: 'திட்டங்கள் & அனுபவம்',
    credentialsAndCoursework: 'சான்றிதழ்கள் & பாடநெறிகள்',
    technicalSkills: 'தொழில்நுட்பத் திறன்கள்',
    careerGoalsRolesLocations: 'தொழில் இலக்குகள், பதவிகள் & இடங்கள்',
    projects: 'திட்டங்கள்',
    workExperience: 'பணி மற்றும் ஆராய்ச்சி அனுபவம்',
    certifications: 'சான்றிதழ்கள்',
    coursework: 'பாடநெறிகள்',
    verifiedAchievements: 'சரிபார்க்கப்பட்ட சாதனைகள்',
    educationHistory: 'கல்வி வரலாறு',
    rolesPrefix: 'பதவிகள்',
    locationsPrefix: 'இடங்கள்',
    noItems: 'இதுவரை விவரங்கள் சேர்க்கப்படவில்லை.',
    voiceBuilderTitle: 'குரல் வழி தொழில் பாஸ்போர்ட் உருவாக்கி',
    voiceBuilderSubtitle:
      '9 இந்திய மொழிகளில் பேசி உங்கள் தொழில் பாஸ்போர்ட்டை உருவாக்கி புதுப்பிக்கவும்.',
    startVoiceOnboarding: 'குரல் வழிகாட்டலைத் தொடங்கு',
  },
  kn: {
    pageTitle: 'ಕೆನಾನಿಕಲ್ ವೃತ್ತಿ ಪಾಸ್‌ಪೋರ್ಟ್',
    pageSubtitle:
      'ಸೆಮ್ಯಾಂಟಿಕ್ ಮ್ಯಾಚಿಂಗ್, ATS ರೆಸ್ಯೂಮ್, ಅರ್ಜಿಗಳು ಮತ್ತು ಸಂದರ್ಶನಗಳಿಗೆ ಅಧಿಕೃತ ವಿದ್ಯಾರ್ಥಿ ದಾಖಲೆ.',
    singleSourceBadge: 'ಏಕೈಕ ಅಧಿಕೃತ ದಾಖಲೆ',
    completeLabel: 'ಪೂರ್ಣಗೊಂಡಿದೆ',
    viewingInLabel: 'ಭಾಷಾ ಆಯ್ಕೆ',
    viewCanonicalOriginal: 'ಮೂಲ ಇಂಗ್ಲಿಷ್ ದಾಖಲೆ ನೋಡಿ',
    translatingLabel: 'ಆಯ್ಕೆಮಾಡಿದ ಭಾಷೆಯಲ್ಲಿ ಪಾಸ್‌ಪೋರ್ಟ್ ಸಿದ್ಧವಾಗುತ್ತಿದೆ...',
    canonicalNote: 'ಡೇಟಾಬೇಸ್‌ನಲ್ಲಿ ಒಂದೇ ದಾಖಲೆ • 9 ಭಾಷೆಗಳಲ್ಲಿ ನಿಖರ ಪ್ರದರ್ಶನ',
    cumulativeCgpa: 'ಒಟ್ಟು CGPA',
    degreeAndBranch: 'ಪದವಿ ಮತ್ತು ವಿಭಾಗ',
    projectsAndExperience: 'ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು ಮತ್ತು ಅನುಭವ',
    credentialsAndCoursework: 'ಪ್ರಮಾಣಪತ್ರಗಳು ಮತ್ತು ಕೋರ್ಸ್‌ವರ್ಕ್',
    technicalSkills: 'ತಾಂತ್ರಿಕ ಕೌಶಲ್ಯಗಳು',
    careerGoalsRolesLocations: 'ವೃತ್ತಿ ಗುರಿಗಳು, ಹುದ್ದೆಗಳು ಮತ್ತು ಸ್ಥಳಗಳು',
    projects: 'ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು',
    workExperience: 'ಕೆಲಸ ಮತ್ತು ಸಂಶೋಧನಾ ಅನುಭವ',
    certifications: 'ಪ್ರಮಾಣಪತ್ರಗಳು',
    coursework: 'ಕೋರ್ಸ್‌ವರ್ಕ್',
    verifiedAchievements: 'ಪರಿಶೀಲಿಸಿದ ಸಾಧನೆಗಳು',
    educationHistory: 'ಶೈಕ್ಷಣಿಕ ಇತಿಹಾಸ',
    rolesPrefix: 'ಹುದ್ದೆಗಳು',
    locationsPrefix: 'ಸ್ಥಳಗಳು',
    noItems: 'ಇನ್ನೂ ಯಾವುದೇ ವಿವರಗಳನ್ನು ಸೇರಿಸಲಾಗಿಲ್ಲ.',
    voiceBuilderTitle: 'ಧ್ವನಿ-ಆಧಾರಿತ ವೃತ್ತಿ ಪಾಸ್‌ಪೋರ್ಟ್ ನಿರ್ಮಾಣ',
    voiceBuilderSubtitle:
      '9 ಭಾರತೀಯ ಭಾಷೆಗಳಲ್ಲಿ ಮಾತನಾಡುವ ಮೂಲಕ ನಿಮ್ಮ ವೃತ್ತಿ ಪಾಸ್‌ಪೋರ್ಟ್ ರಚಿಸಿ ಮತ್ತು ದೃಢೀಕರಿಸಿ.',
    startVoiceOnboarding: 'ಧ್ವನಿ ಆನ್‌ಬೋರ್ಡಿಂಗ್ ಪ್ರಾರಂಭಿಸಿ',
  },
  ml: {
    pageTitle: 'കാനോനിക്കൽ കരിയർ പാസ്‌പോർട്ട്',
    pageSubtitle:
      'സെമാന്റിക് മാച്ചിംഗ്, ATS റെസ്യൂമെ, അപേക്ഷകൾ, അഭിമുഖങ്ങൾ എന്നിവയ്ക്കുള്ള ഔദ്യോഗിക വിദ്യാർത്ഥി രേഖ.',
    singleSourceBadge: 'ഏകീകൃത ഔദ്യോഗിക രേഖ',
    completeLabel: 'പൂർത്തിയായി',
    viewingInLabel: 'ഭാഷ തിരഞ്ഞെടുക്കുക',
    viewCanonicalOriginal: 'മൂല ഇംഗ്ലീഷ് രേഖ കാണുക',
    translatingLabel: 'തിരഞ്ഞെടുത്ത ഭാഷയിലേക്ക് മാറ്റുന്നു...',
    canonicalNote: 'ഡാറ്റാബേസിൽ ഒറ്റ രേഖ • 9 ഭാഷകളിലും കൃത്യമായ പ്രദർശനം',
    cumulativeCgpa: 'മൊത്തം CGPA',
    degreeAndBranch: 'ബിരുദവും ശാഖയും',
    projectsAndExperience: 'പ്രോജക്ടുകളും അനുഭവവും',
    credentialsAndCoursework: 'സർട്ടിഫിക്കറ്റുകളും കോഴ്സുകളും',
    technicalSkills: 'സാങ്കേതിക വൈദഗ്ധ്യം',
    careerGoalsRolesLocations: 'കരിയർ ലക്ഷ്യങ്ങൾ, റോളുകൾ, സ്ഥലങ്ങൾ',
    projects: 'പ്രോജക്ടുകൾ',
    workExperience: 'തൊഴിൽ, ഗവേഷണ പരിചയം',
    certifications: 'സർട്ടിഫിക്കേഷനുകൾ',
    coursework: 'കോഴ്സ് വർക്ക്',
    verifiedAchievements: 'സാക്ഷ്യപ്പെടുത്തിയ നേട്ടങ്ങൾ',
    educationHistory: 'വിദ്യാഭ്യാസ ചരിത്രം',
    rolesPrefix: 'റോളുകൾ',
    locationsPrefix: 'സ്ഥലങ്ങൾ',
    noItems: 'വിവരങ്ങൾ ഇതുവരെ ചേർത്തിട്ടില്ല.',
    voiceBuilderTitle: 'വോയിസ് കരിയർ പാസ്‌പോർട്ട് ബിൽഡർ',
    voiceBuilderSubtitle:
      '9 ഇന്ത്യൻ ഭാഷകളിൽ സംസാരിച്ച് നിങ്ങളുടെ കരിയർ പാസ്‌പോർട്ട് നിർമ്മിക്കുകയും സ്ഥിരീകരിക്കുകയും ചെയ്യുക.',
    startVoiceOnboarding: 'വോയിസ് ഓൺബോർഡിംഗ് തുടങ്ങുക',
  },
  bn: {
    pageTitle: 'ক্যানোনিকাল ক্যারিয়ার পাসপোর্ট',
    pageSubtitle:
      'সেমান্টিক ম্যাচিং, ATS রেজ্যুমে, আবেদন ও ইন্টারভিউয়ের জন্য প্রামাণিক ছাত্র প্রোফাইল।',
    singleSourceBadge: 'একক প্রামাণিক রেকর্ড',
    completeLabel: 'সম্পূর্ণ',
    viewingInLabel: 'প্রদর্শনের ভাষা',
    viewCanonicalOriginal: 'মূল ইংরেজি রেকর্ড দেখুন',
    translatingLabel: 'নির্বাচিত ভাষায় পাসপোর্ট অনুবাদ হচ্ছে...',
    canonicalNote: 'একটি মূল ডেটাবেস রেকর্ড • ৯টি ভাষায় নির্ভুল প্রদর্শন',
    cumulativeCgpa: 'সর্বমোট CGPA',
    degreeAndBranch: 'ডিগ্রি ও শাখা',
    projectsAndExperience: 'প্রজেক্ট ও অভিজ্ঞতা',
    credentialsAndCoursework: 'সার্টিফিকেট ও কোর্সওয়ার্ক',
    technicalSkills: 'প্রযুক্তিগত দক্ষতা',
    careerGoalsRolesLocations: 'ক্যারিয়ার লক্ষ্য, পদ ও স্থান',
    projects: 'প্রজেক্টসমূহ',
    workExperience: 'কাজ ও গবেষণার অভিজ্ঞতা',
    certifications: 'সার্টিফিকেশন',
    coursework: 'কোর্সওয়ার্ক',
    verifiedAchievements: 'যাচাইকৃত অর্জন',
    educationHistory: 'শিক্ষাগত ইতিহাস',
    rolesPrefix: 'ভূমিকা',
    locationsPrefix: 'স্থান',
    noItems: 'এখনও কোনো তথ্য যোগ করা হয়নি।',
    voiceBuilderTitle: 'ভয়েস-ফার্স্ট ক্যারিয়ার পাসপোর্ট বিল্ডার',
    voiceBuilderSubtitle:
      '৯টি ভারতীয় ভাষায় কথা বলে আপনার ক্যারিয়ার পাসপোর্ট তৈরি ও নিশ্চিত করুন।',
    startVoiceOnboarding: 'ভয়েস অনবোর্ডিং শুরু করুন',
  },
  mr: {
    pageTitle: 'कॅनॉनिकल करिअर पासपोर्ट',
    pageSubtitle:
      'सिमेंटिक मॅचिंग, ATS रेझ्युमे, अर्ज आणि मुलाखतींसाठी अधिकृत विद्यार्थी नोंद.',
    singleSourceBadge: 'एकमेव प्रमाणित नोंद',
    completeLabel: 'पूर्ण',
    viewingInLabel: 'प्रदर्शन भाषा',
    viewCanonicalOriginal: 'मूळ इंग्रजी नोंद पहा',
    translatingLabel: 'निवडलेल्या भाषेत पासपोर्ट तयार होत आहे...',
    canonicalNote: 'डेटाबेसमध्ये एकच नोंद • ९ भाषांमध्ये अचूक प्रदर्शन',
    cumulativeCgpa: 'एकूण CGPA',
    degreeAndBranch: 'पदवी आणि शाखा',
    projectsAndExperience: 'प्रकल्प आणि अनुभव',
    credentialsAndCoursework: 'प्रमाणपत्रे आणि अभ्यासक्रम',
    technicalSkills: 'तांत्रिक कौशल्ये',
    careerGoalsRolesLocations: 'करिअर उद्दिष्टे, पदे आणि ठिकाणे',
    projects: 'प्रकल्प',
    workExperience: 'काम आणि संशोधन अनुभव',
    certifications: 'प्रमाणपत्रे',
    coursework: 'अभ्यासक्रम',
    verifiedAchievements: 'प्रमाणित यश',
    educationHistory: 'शैक्षणिक इतिहास',
    rolesPrefix: 'पदे',
    locationsPrefix: 'ठिकाणे',
    noItems: 'अजून कोणतीही माहिती जोडलेली नाही.',
    voiceBuilderTitle: 'व्हॉइस-फर्स्ट करिअर पासपोर्ट बिल्डर',
    voiceBuilderSubtitle:
      '९ भारतीय भाषांमध्ये बोलून तुमचा करिअर पासपोर्ट तयार करा आणि अद्ययावत करा.',
    startVoiceOnboarding: 'व्हॉइस ऑनबोर्डिंग सुरू करा',
  },
  gu: {
    pageTitle: 'કેનોનિકલ કરિયર પાસપોર્ટ',
    pageSubtitle:
      'સિમેન્ટિક મેચિંગ, ATS રેઝ્યુમે, અરજીઓ અને ઇન્ટરવ્યુ માટે અધિકૃત વિદ્યાર્થી પ્રોફાઇલ.',
    singleSourceBadge: 'એકમાત્ર પ્રમાણિત રેકોર્ડ',
    completeLabel: 'પૂર્ણ',
    viewingInLabel: 'પ્રદર્શન ભાષા',
    viewCanonicalOriginal: 'મૂળ અંગ્રેજી રેકોર્ડ જુઓ',
    translatingLabel: 'પસંદ કરેલી ભાષામાં પાસપોર્ટ અનુવાદિત થઈ રહ્યો છે...',
    canonicalNote: 'એક જ કેનોનિકલ ડેટાબેઝ રેકોર્ડ • ૯ ભાષાઓમાં સચોટ પ્રદર્શન',
    cumulativeCgpa: 'સંચિત CGPA',
    degreeAndBranch: 'ડિગ્રી અને શાખા',
    projectsAndExperience: 'પ્રોજેક્ટ્સ અને અનુભવ',
    credentialsAndCoursework: 'પ્રમાણપત્રો અને કોર્સવર્ક',
    technicalSkills: 'ટેકનિકલ કૌશલ્યો',
    careerGoalsRolesLocations: 'કરિયર લક્ષ્યો, ભૂમિકાઓ અને સ્થળો',
    projects: 'પ્રોજેક્ટ્સ',
    workExperience: 'કામ અને સંશોધન અનુભવ',
    certifications: 'પ્રમાણપત્રો',
    coursework: 'કોર્સવર્ક',
    verifiedAchievements: 'ચકાસાયેલ સિદ્ધિઓ',
    educationHistory: 'શૈક્ષણિક ઇતિહાસ',
    rolesPrefix: 'ભૂમિકાઓ',
    locationsPrefix: 'સ્થળો',
    noItems: 'હજુ સુધી કોઈ વિગતો ઉમેરાઈ નથી.',
    voiceBuilderTitle: 'વૉઇસ-ફર્સ્ટ કરિયર પાસપોર્ટ બિલ્ડર',
    voiceBuilderSubtitle:
      '૯ ભારતીય ભાષાઓમાં બોલીને તમારો કરિયર પાસપોર્ટ બનાવો અને પુષ્ટિ કરો.',
    startVoiceOnboarding: 'વૉઇસ ઓનબોર્ડિંગ શરૂ કરો',
  },
};

export function getPassportLabels(language: string): PassportLocalizedLabels {
  return (
    PASSPORT_LOCALIZED_LABELS[language as IndianLanguage] || PASSPORT_LOCALIZED_LABELS.en
  );
}
