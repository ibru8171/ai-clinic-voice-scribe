"""Patient-sheet wording in English, Hindi, Tamil, Spanish and Arabic (offline templates).

Other languages are written by Claude when it is enabled; without Claude they fall back
to English. Medicine names stay in Latin script so a pharmacist can read them.

The templates were written for this demo. Have a native-speaking clinician review them
before real use.
"""
from __future__ import annotations

from typing import Optional

from .extract import Medicine, fmt_num

# language -> (ISO code for speech, native name, right-to-left)
LANGUAGES: dict[str, tuple[str, str, bool]] = {
    "English": ("en", "English", False),
    "Hindi": ("hi", "हिन्दी", False),
    "Tamil": ("ta", "தமிழ்", False),
    "Spanish": ("es", "Español", False),
    "Arabic": ("ar", "العربية", True),
    # Claude only (English fallback offline)
    "Malayalam": ("ml", "മലയാളം", False),
    "Telugu": ("te", "తెలుగు", False),
    "Bengali": ("bn", "বাংলা", False),
    "Marathi": ("mr", "मराठी", False),
    "Urdu": ("ur", "اردو", True),
    "Swahili": ("sw", "Kiswahili", False),
    "French": ("fr", "Français", False),
    "Portuguese": ("pt", "Português", False),
    "Tagalog": ("tl", "Tagalog", False),
}

T: dict[str, dict] = {
    "English": dict(
        title="Your visit summary", date="Visit date", found="What the doctor found",
        found_line="The doctor thinks you have: {x}.", checking="Tests will check for: {x}.",
        generic="Please follow the plan below.", medicines="Your medicines", advice_h="What to do at home",
        warning="Come back or go to a hospital IMMEDIATELY if you have", tests="Tests to do",
        next_visit="Next visit", follow_on="Come back on {date}.",
        follow_none="Come back if you do not feel better, or sooner if any warning sign appears.",
        bring_reports="Bring your reports and readings with you.", also_said="Your doctor also said",
        disclaimer="This sheet helps you remember what your doctor said. It does not replace your doctor's advice. "
                   "If anything is unclear, ask your doctor or pharmacist.",
        slots=dict(morning="in the morning", afternoon="in the afternoon", evening="in the evening", night="at night"),
        sep=", ", and_=" and ", end=".", once="once a day", times="{n} times a day", every="every {n} hours",
        weekly="once a week", as_needed="only when needed", through_day="sip through the day",
        food=dict(before="before food", after="after food", with_="with food", empty="on an empty stomach"),
        for_="for {n} {unit}", units=dict(day=("day", "days"), week=("week", "weeks"), month=("month", "months"),
                                          year=("year", "years")),
        ongoing="every day, do not stop without asking your doctor", stop="Stop taking this medicine.",
        avoid="Do not take this medicine.", continue_="Keep taking it: ",
        ask="Ask your doctor or pharmacist how to take this.",
        forms=dict(tablet=("tablet", "tablets"), capsule=("capsule", "capsules"), ml=("ml", "ml"),
                   puff=("puff", "puffs"), drop=("drop", "drops"), sachet=("sachet", "sachets"),
                   spoon=("teaspoon", "teaspoons"), injection=("injection", "injections"), unit=("unit", "units")),
        purposes=dict(
            fever_pain="for fever and pain", pain="for pain", heart="to protect the heart",
            infection="antibiotic for the infection; finish the full course", bp="for blood pressure",
            sugar="for blood sugar (diabetes)", cholesterol="for cholesterol", acidity="for acidity",
            allergy="for allergy, sneezing or itching", cough="for cough", nausea="for nausea and vomiting",
            fluids="to replace lost water and salts", breathing="to help breathing", vitamin="supplement"),
        conditions=dict(
            viral_fever="viral fever", dengue="dengue", urti="a throat and nose infection (common cold)",
            hypertension="high blood pressure", t2dm="type 2 diabetes (high blood sugar)",
            gastroenteritis="a stomach infection", uti="a urine infection", bronchitis="a chest infection (bronchitis)",
            asthma="asthma", migraine="migraine", acidity="acidity / gastritis", cholesterol="high cholesterol",
            anaemia="low haemoglobin (anaemia)", allergic_rhinitis="a nose allergy"),
        red_flags=dict(
            breathless="difficulty breathing or very fast breathing",
            chest_pain="chest pain or pressure in the chest",
            bleeding="bleeding from the gums or nose, blood in vomit or stool, or red spots on the skin",
            severe_abdominal_pain="severe stomach pain",
            persistent_vomiting="vomiting again and again, or you cannot keep fluids down",
            drowsy_confused="very sleepy, confused, or fainting",
            high_fever_persist="fever above 102°F (39°C), or fever for more than 3 days",
            severe_headache="a sudden severe headache or blurred vision",
            stroke_signs="weakness or numbness on one side of the body, a drooping face, or difficulty speaking",
            low_sugar="sweating, shaking or confusion (low sugar): eat or drink something sweet first",
            dehydration="very little urine, a very dry mouth, or you cannot drink",
            blood_urine_back="blood in the urine, or fever with back pain",
            rash_swelling="a rash, itching, or swelling of the face or lips after a medicine"),
        advice=dict(
            fluids="Drink plenty of water and other fluids.", rest="Take rest.", low_salt="Eat less salt "
            "(fewer pickles, papad and packaged snacks).", exercise="Walk or exercise for about 30 minutes a day.",
            sugar_diet="Avoid sweets, sugary drinks and fruit juices.", oily="Avoid oily, fried and spicy food.",
            sponge="If the fever is high, wipe the body with a cloth soaked in normal (not cold) water.",
            home_bp="Check your blood pressure at home and write it down.",
            home_sugar="Check your blood sugar at home and write it down.", no_smoking="Stop smoking.",
            no_alcohol="Avoid alcohol.", light_food="Eat light food that is easy to digest.",
            steam="Take steam inhalation."),
    ),
    "Hindi": dict(
        title="आपकी डॉक्टर विज़िट का सारांश", date="विज़िट की तारीख़", found="डॉक्टर ने क्या पाया",
        found_line="डॉक्टर के अनुसार आपको {x} है।", checking="जाँच से यह देखा जाएगा: {x}।",
        generic="कृपया नीचे दी गई सलाह का पालन करें।", medicines="आपकी दवाइयाँ", advice_h="घर पर क्या करें",
        warning="इनमें से कुछ भी हो तो तुरंत वापस आएँ या अस्पताल जाएँ", tests="करवाने वाली जाँचें",
        next_visit="अगली विज़िट", follow_on="{date} को दोबारा दिखाएँ।",
        follow_none="आराम न मिले तो दोबारा आएँ, और कोई ख़तरे का लक्षण हो तो तुरंत आएँ।",
        bring_reports="अपनी रिपोर्ट और रीडिंग साथ लाएँ।", also_said="डॉक्टर ने यह भी कहा",
        disclaimer="यह पर्ची आपको डॉक्टर की बात याद रखने में मदद करती है। यह डॉक्टर की सलाह की जगह नहीं लेती। "
                   "कुछ समझ न आए तो डॉक्टर या फ़ार्मासिस्ट से पूछें।",
        slots=dict(morning="सुबह", afternoon="दोपहर", evening="शाम", night="रात"),
        sep=", ", and_=" और ", end="।", once="दिन में एक बार", times="दिन में {n} बार", every="हर {n} घंटे पर",
        weekly="हफ़्ते में एक बार", as_needed="सिर्फ़ ज़रूरत होने पर", through_day="दिन भर थोड़ा-थोड़ा पिएँ",
        food=dict(before="खाने से पहले", after="खाने के बाद", with_="खाने के साथ", empty="खाली पेट"),
        for_="{n} {unit} तक", units=dict(day=("दिन", "दिन"), week=("हफ़्ता", "हफ़्ते"), month=("महीना", "महीने"),
                                       year=("साल", "साल")),
        ongoing="रोज़; डॉक्टर से पूछे बिना बंद न करें", stop="यह दवा बंद कर दें।", avoid="यह दवा न लें।",
        continue_="जारी रखें: ", ask="इसे कैसे लेना है, डॉक्टर या फ़ार्मासिस्ट से पूछें।",
        forms=dict(tablet=("गोली", "गोलियाँ"), capsule=("कैप्सूल", "कैप्सूल"), ml=("ml", "ml"), puff=("पफ़", "पफ़"),
                   drop=("बूँद", "बूँदें"), sachet=("पैकेट", "पैकेट"), spoon=("चम्मच", "चम्मच"),
                   injection=("इंजेक्शन", "इंजेक्शन"), unit=("यूनिट", "यूनिट")),
        purposes=dict(
            fever_pain="बुखार और दर्द के लिए", pain="दर्द के लिए", heart="दिल की सुरक्षा के लिए",
            infection="संक्रमण के लिए एंटीबायोटिक; पूरा कोर्स पूरा करें", bp="ब्लड प्रेशर के लिए",
            sugar="शुगर (डायबिटीज़) के लिए", cholesterol="कोलेस्ट्रॉल के लिए", acidity="एसिडिटी के लिए",
            allergy="एलर्जी, छींक या खुजली के लिए", cough="खाँसी के लिए", nausea="जी मिचलाने और उल्टी के लिए",
            fluids="शरीर में पानी और नमक की कमी पूरी करने के लिए", breathing="साँस के लिए", vitamin="सप्लीमेंट"),
        conditions=dict(
            viral_fever="वायरल बुखार", dengue="डेंगू", urti="गले और नाक का संक्रमण (सर्दी-ज़ुकाम)",
            hypertension="हाई ब्लड प्रेशर", t2dm="टाइप 2 डायबिटीज़ (शुगर)", gastroenteritis="पेट का संक्रमण",
            uti="पेशाब का संक्रमण", bronchitis="छाती का संक्रमण (ब्रोंकाइटिस)", asthma="दमा (अस्थमा)",
            migraine="माइग्रेन", acidity="एसिडिटी / गैस्ट्राइटिस", cholesterol="हाई कोलेस्ट्रॉल",
            anaemia="खून की कमी (एनीमिया)", allergic_rhinitis="नाक की एलर्जी"),
        red_flags=dict(
            breathless="साँस लेने में तकलीफ़ या बहुत तेज़ साँस",
            chest_pain="छाती में दर्द या दबाव",
            bleeding="मसूड़ों या नाक से ख़ून, उल्टी या मल में ख़ून, या त्वचा पर लाल धब्बे",
            severe_abdominal_pain="पेट में तेज़ दर्द",
            persistent_vomiting="बार-बार उल्टी, या पानी भी न रुकना",
            drowsy_confused="बहुत ज़्यादा नींद, भ्रम (कंफ़्यूज़न) या बेहोशी",
            high_fever_persist="102°F (39°C) से ज़्यादा बुखार, या 3 दिन से ज़्यादा बुखार",
            severe_headache="अचानक बहुत तेज़ सिरदर्द या धुँधला दिखना",
            stroke_signs="शरीर के एक तरफ़ कमज़ोरी या सुन्नपन, चेहरा टेढ़ा होना, या बोलने में दिक़्क़त",
            low_sugar="पसीना, काँपना या भ्रम (शुगर कम होना): पहले कुछ मीठा खाएँ या पिएँ",
            dehydration="बहुत कम पेशाब, मुँह बहुत सूखना, या पानी न पी पाना",
            blood_urine_back="पेशाब में ख़ून, या बुखार के साथ कमर दर्द",
            rash_swelling="दवा के बाद दाने, खुजली, या चेहरे या होंठों पर सूजन"),
        advice=dict(
            fluids="ख़ूब पानी और तरल पदार्थ पिएँ।", rest="आराम करें।",
            low_salt="नमक कम खाएँ (अचार, पापड़ और पैकेट वाले स्नैक्स कम करें)।",
            exercise="रोज़ लगभग 30 मिनट टहलें या व्यायाम करें।",
            sugar_diet="मिठाई, मीठे पेय और फलों के जूस से बचें।", oily="तला-भुना और मसालेदार खाना न खाएँ।",
            sponge="तेज़ बुखार हो तो सामान्य (ठंडे नहीं) पानी में भीगे कपड़े से शरीर पोंछें।",
            home_bp="घर पर ब्लड प्रेशर नापें और लिख लें।", home_sugar="घर पर शुगर जाँचें और लिख लें।",
            no_smoking="धूम्रपान बंद करें।", no_alcohol="शराब से बचें।", light_food="हल्का, आसानी से पचने वाला खाना खाएँ।",
            steam="भाप लें।"),
    ),
    "Tamil": dict(
        title="உங்கள் மருத்துவ சந்திப்பின் சுருக்கம்", date="சந்திப்பு தேதி", found="மருத்துவர் கண்டது",
        found_line="மருத்துவரின் கருத்து: உங்களுக்கு {x}.", checking="பரிசோதனைகள் இதைச் சரிபார்க்கும்: {x}.",
        generic="கீழே உள்ள திட்டத்தைப் பின்பற்றவும்.", medicines="உங்கள் மருந்துகள்", advice_h="வீட்டில் செய்ய வேண்டியவை",
        warning="இவற்றில் ஏதேனும் இருந்தால் உடனே திரும்பி வாருங்கள் அல்லது மருத்துவமனைக்குச் செல்லுங்கள்",
        tests="செய்ய வேண்டிய பரிசோதனைகள்", next_visit="அடுத்த சந்திப்பு", follow_on="{date} அன்று மீண்டும் வாருங்கள்.",
        follow_none="குணமாகவில்லை என்றால் மீண்டும் வாருங்கள்; எச்சரிக்கை அறிகுறி இருந்தால் உடனே வாருங்கள்.",
        bring_reports="உங்கள் அறிக்கைகளையும் அளவீடுகளையும் கொண்டு வாருங்கள்.", also_said="மருத்துவர் மேலும் சொன்னது",
        disclaimer="மருத்துவர் சொன்னதை நினைவில் வைக்க இந்தத் தாள் உதவுகிறது. இது மருத்துவரின் ஆலோசனைக்கு மாற்று அல்ல. "
                   "சந்தேகம் இருந்தால் மருத்துவர் அல்லது மருந்தாளரிடம் கேளுங்கள்.",
        slots=dict(morning="காலை", afternoon="மதியம்", evening="மாலை", night="இரவு"),
        sep=", ", and_=" மற்றும் ", end=".", once="ஒரு நாளைக்கு ஒரு முறை", times="ஒரு நாளைக்கு {n} முறை",
        every="ஒவ்வொரு {n} மணி நேரத்திற்கும்", weekly="வாரத்திற்கு ஒரு முறை", as_needed="தேவைப்படும்போது மட்டும்",
        through_day="நாள் முழுவதும் சிறிது சிறிதாகக் குடிக்கவும்",
        food=dict(before="சாப்பாட்டுக்கு முன்", after="சாப்பாட்டுக்குப் பின்", with_="சாப்பாட்டுடன்",
                  empty="வெறும் வயிற்றில்"),
        for_="{n} {unit}", units=dict(day=("நாள்", "நாட்கள்"), week=("வாரம்", "வாரங்கள்"),
                                     month=("மாதம்", "மாதங்கள்"), year=("ஆண்டு", "ஆண்டுகள்")),
        ongoing="தினமும்; மருத்துவரைக் கேட்காமல் நிறுத்த வேண்டாம்", stop="இந்த மருந்தை நிறுத்தவும்.",
        avoid="இந்த மருந்தை எடுக்க வேண்டாம்.", continue_="தொடர்ந்து எடுக்கவும்: ",
        ask="இதை எப்படி எடுப்பது என்று மருத்துவர் அல்லது மருந்தாளரிடம் கேளுங்கள்.",
        forms=dict(tablet=("மாத்திரை", "மாத்திரைகள்"), capsule=("கேப்சூல்", "கேப்சூல்கள்"), ml=("ml", "ml"),
                   puff=("பஃப்", "பஃப்"), drop=("சொட்டு", "சொட்டுகள்"), sachet=("பாக்கெட்", "பாக்கெட்டுகள்"),
                   spoon=("தேக்கரண்டி", "தேக்கரண்டி"), injection=("ஊசி", "ஊசிகள்"), unit=("யூனிட்", "யூனிட்")),
        purposes=dict(
            fever_pain="காய்ச்சல் மற்றும் வலிக்கு", pain="வலிக்கு", heart="இதயத்தைப் பாதுகாக்க",
            infection="தொற்றுக்கான ஆன்டிபயாடிக்; முழு அளவையும் முடிக்கவும்", bp="இரத்த அழுத்தத்திற்கு",
            sugar="இரத்த சர்க்கரைக்கு (நீரிழிவு)", cholesterol="கொலஸ்ட்ராலுக்கு", acidity="அசிடிட்டிக்கு",
            allergy="ஒவ்வாமை, தும்மல் அல்லது அரிப்புக்கு", cough="இருமலுக்கு", nausea="குமட்டல் மற்றும் வாந்திக்கு",
            fluids="இழந்த நீர் மற்றும் உப்பை ஈடுசெய்ய", breathing="சுவாசத்திற்கு உதவ", vitamin="ஊட்டச்சத்து மாத்திரை"),
        conditions=dict(
            viral_fever="வைரஸ் காய்ச்சல்", dengue="டெங்கு", urti="தொண்டை மற்றும் மூக்கு தொற்று (சளி)",
            hypertension="உயர் இரத்த அழுத்தம்", t2dm="வகை 2 நீரிழிவு (சர்க்கரை நோய்)",
            gastroenteritis="வயிற்றுத் தொற்று", uti="சிறுநீர் தொற்று", bronchitis="நெஞ்சுத் தொற்று",
            asthma="ஆஸ்துமா", migraine="ஒற்றைத் தலைவலி", acidity="அசிடிட்டி / இரைப்பை அழற்சி",
            cholesterol="அதிக கொலஸ்ட்ரால்", anaemia="இரத்த சோகை", allergic_rhinitis="மூக்கு ஒவ்வாமை"),
        red_flags=dict(
            breathless="மூச்சு விடுவதில் சிரமம் அல்லது மிக வேகமான சுவாசம்",
            chest_pain="நெஞ்சு வலி அல்லது நெஞ்சில் அழுத்தம்",
            bleeding="ஈறு அல்லது மூக்கில் இரத்தம், வாந்தி அல்லது மலத்தில் இரத்தம், அல்லது தோலில் சிவப்புப் புள்ளிகள்",
            severe_abdominal_pain="கடுமையான வயிற்று வலி",
            persistent_vomiting="மீண்டும் மீண்டும் வாந்தி, அல்லது தண்ணீர் கூட நிற்காமை",
            drowsy_confused="அதிக தூக்கம், குழப்பம் அல்லது மயக்கம்",
            high_fever_persist="102°F (39°C) க்கு மேல் காய்ச்சல், அல்லது 3 நாட்களுக்கு மேல் காய்ச்சல்",
            severe_headache="திடீர் கடுமையான தலைவலி அல்லது மங்கலான பார்வை",
            stroke_signs="உடலின் ஒரு பக்கம் பலவீனம் அல்லது மரத்துப்போதல், முகம் கோணுதல், அல்லது பேசுவதில் சிரமம்",
            low_sugar="வியர்வை, நடுக்கம் அல்லது குழப்பம் (சர்க்கரை குறைவு): முதலில் இனிப்பான ஏதாவது சாப்பிடுங்கள்",
            dehydration="மிகக் குறைந்த சிறுநீர், வாய் மிகவும் வறட்சி, அல்லது குடிக்க முடியாமை",
            blood_urine_back="சிறுநீரில் இரத்தம், அல்லது காய்ச்சலுடன் முதுகு வலி",
            rash_swelling="மருந்துக்குப் பின் தடிப்பு, அரிப்பு, அல்லது முகம் அல்லது உதடுகளில் வீக்கம்"),
        advice=dict(
            fluids="நிறைய தண்ணீர் மற்றும் திரவங்கள் குடிக்கவும்.", rest="ஓய்வு எடுக்கவும்.",
            low_salt="உப்பைக் குறைக்கவும் (ஊறுகாய், அப்பளம், பாக்கெட் தின்பண்டங்களைக் குறைக்கவும்).",
            exercise="தினமும் சுமார் 30 நிமிடம் நடக்கவும் அல்லது உடற்பயிற்சி செய்யவும்.",
            sugar_diet="இனிப்புகள், இனிப்பு பானங்கள் மற்றும் பழச்சாறுகளைத் தவிர்க்கவும்.",
            oily="எண்ணெய், பொரித்த மற்றும் காரமான உணவைத் தவிர்க்கவும்.",
            sponge="காய்ச்சல் அதிகமாக இருந்தால், சாதாரண (குளிர்ந்த அல்ல) நீரில் நனைத்த துணியால் உடலைத் துடைக்கவும்.",
            home_bp="வீட்டில் இரத்த அழுத்தத்தை அளந்து எழுதி வைக்கவும்.",
            home_sugar="வீட்டில் இரத்த சர்க்கரையைச் சோதித்து எழுதி வைக்கவும்.", no_smoking="புகைபிடிப்பதை நிறுத்தவும்.",
            no_alcohol="மதுவைத் தவிர்க்கவும்.", light_food="எளிதில் செரிக்கும் லேசான உணவை உண்ணவும்.",
            steam="ஆவி பிடிக்கவும்."),
    ),
    "Spanish": dict(
        title="Resumen de su consulta", date="Fecha de la consulta", found="Lo que encontró el médico",
        found_line="El médico cree que usted tiene: {x}.", checking="Los análisis comprobarán si hay: {x}.",
        generic="Siga el plan que aparece abajo.", medicines="Sus medicamentos", advice_h="Qué hacer en casa",
        warning="Vuelva o vaya a un hospital DE INMEDIATO si tiene", tests="Análisis que debe hacerse",
        next_visit="Próxima consulta", follow_on="Vuelva el {date}.",
        follow_none="Vuelva si no se siente mejor, o antes si aparece alguna señal de alarma.",
        bring_reports="Traiga sus resultados y mediciones.", also_said="Su médico también dijo",
        disclaimer="Esta hoja le ayuda a recordar lo que dijo su médico. No reemplaza los consejos de su médico. "
                   "Si algo no está claro, pregunte a su médico o farmacéutico.",
        slots=dict(morning="por la mañana", afternoon="al mediodía", evening="por la tarde", night="por la noche"),
        sep=", ", and_=" y ", end=".", once="una vez al día", times="{n} veces al día", every="cada {n} horas",
        weekly="una vez por semana", as_needed="solo cuando lo necesite", through_day="tómelo a sorbos durante el día",
        food=dict(before="antes de comer", after="después de comer", with_="con la comida", empty="en ayunas"),
        for_="durante {n} {unit}", units=dict(day=("día", "días"), week=("semana", "semanas"),
                                             month=("mes", "meses"), year=("año", "años")),
        ongoing="todos los días; no lo deje sin consultar a su médico", stop="Deje de tomar este medicamento.",
        avoid="No tome este medicamento.", continue_="Siga tomándolo: ",
        ask="Pregunte a su médico o farmacéutico cómo tomarlo.",
        forms=dict(tablet=("tableta", "tabletas"), capsule=("cápsula", "cápsulas"), ml=("ml", "ml"),
                   puff=("inhalación", "inhalaciones"), drop=("gota", "gotas"), sachet=("sobre", "sobres"),
                   spoon=("cucharadita", "cucharaditas"), injection=("inyección", "inyecciones"),
                   unit=("unidad", "unidades")),
        purposes=dict(
            fever_pain="para la fiebre y el dolor", pain="para el dolor", heart="para proteger el corazón",
            infection="antibiótico para la infección; termine todo el tratamiento", bp="para la presión arterial",
            sugar="para el azúcar en la sangre (diabetes)", cholesterol="para el colesterol",
            acidity="para la acidez", allergy="para la alergia, los estornudos o la picazón", cough="para la tos",
            nausea="para las náuseas y el vómito", fluids="para reponer el agua y las sales perdidas",
            breathing="para respirar mejor", vitamin="suplemento"),
        conditions=dict(
            viral_fever="fiebre viral", dengue="dengue", urti="una infección de garganta y nariz (resfriado)",
            hypertension="presión arterial alta", t2dm="diabetes tipo 2 (azúcar alta en la sangre)",
            gastroenteritis="una infección del estómago", uti="una infección de orina",
            bronchitis="una infección del pecho (bronquitis)", asthma="asma", migraine="migraña",
            acidity="acidez / gastritis", cholesterol="colesterol alto", anaemia="anemia",
            allergic_rhinitis="alergia nasal"),
        red_flags=dict(
            breathless="dificultad para respirar o respiración muy rápida",
            chest_pain="dolor o presión en el pecho",
            bleeding="sangrado de encías o nariz, sangre en el vómito o las heces, o puntos rojos en la piel",
            severe_abdominal_pain="dolor fuerte de estómago",
            persistent_vomiting="vómitos repetidos, o no puede retener líquidos",
            drowsy_confused="mucho sueño, confusión o desmayo",
            high_fever_persist="fiebre de más de 39 °C (102 °F), o fiebre por más de 3 días",
            severe_headache="un dolor de cabeza fuerte y repentino o visión borrosa",
            stroke_signs="debilidad o adormecimiento de un lado del cuerpo, la cara caída o dificultad para hablar",
            low_sugar="sudor, temblores o confusión (azúcar baja): primero coma o beba algo dulce",
            dehydration="muy poca orina, la boca muy seca, o no puede beber",
            blood_urine_back="sangre en la orina, o fiebre con dolor de espalda",
            rash_swelling="ronchas, picazón o hinchazón de la cara o los labios después de un medicamento"),
        advice=dict(
            fluids="Beba mucha agua y otros líquidos.", rest="Descanse.",
            low_salt="Coma menos sal (menos encurtidos y snacks empaquetados).",
            exercise="Camine o haga ejercicio unos 30 minutos al día.",
            sugar_diet="Evite los dulces, las bebidas azucaradas y los jugos de fruta.",
            oily="Evite la comida grasosa, frita y picante.",
            sponge="Si la fiebre es alta, pase por el cuerpo un paño mojado en agua normal (no fría).",
            home_bp="Mida su presión arterial en casa y anótela.", home_sugar="Mida su azúcar en casa y anótela.",
            no_smoking="Deje de fumar.", no_alcohol="Evite el alcohol.",
            light_food="Coma comida ligera y fácil de digerir.", steam="Haga inhalaciones de vapor."),
    ),
    "Arabic": dict(
        title="ملخص زيارتك للطبيب", date="تاريخ الزيارة", found="ما وجده الطبيب",
        found_line="يرى الطبيب أن لديك: {x}.", checking="ستفحص التحاليل احتمال: {x}.",
        generic="يرجى اتباع الخطة أدناه.", medicines="أدويتك", advice_h="ما يجب فعله في المنزل",
        warning="عُد فورًا أو اذهب إلى المستشفى إذا ظهر لديك", tests="التحاليل المطلوبة",
        next_visit="الزيارة القادمة", follow_on="عُد في {date}.",
        follow_none="عُد إذا لم تتحسن، أو قبل ذلك إذا ظهرت أي علامة خطر.",
        bring_reports="أحضر معك نتائج التحاليل والقراءات.", also_said="قال طبيبك أيضًا",
        disclaimer="تساعدك هذه الورقة على تذكر ما قاله طبيبك. وهي لا تحل محل نصيحة الطبيب. "
                   "إذا لم يكن شيء واضحًا، اسأل طبيبك أو الصيدلي.",
        slots=dict(morning="صباحًا", afternoon="ظهرًا", evening="مساءً", night="ليلًا"),
        sep="، ", and_=" و", end=".", once="مرة واحدة يوميًا", times="{n} مرات يوميًا", every="كل {n} ساعات",
        weekly="مرة واحدة أسبوعيًا", as_needed="عند الحاجة فقط", through_day="اشربه على دفعات صغيرة طوال اليوم",
        food=dict(before="قبل الأكل", after="بعد الأكل", with_="مع الأكل", empty="على معدة فارغة"),
        for_="لمدة {n} {unit}", units=dict(day=("يوم", "أيام"), week=("أسبوع", "أسابيع"), month=("شهر", "أشهر"),
                                          year=("سنة", "سنوات")),
        ongoing="يوميًا؛ لا تتوقف عنه دون استشارة الطبيب", stop="توقف عن تناول هذا الدواء.",
        avoid="لا تتناول هذا الدواء.", continue_="استمر في تناوله: ",
        ask="اسأل طبيبك أو الصيدلي عن طريقة تناوله.",
        forms=dict(tablet=("قرص", "أقراص"), capsule=("كبسولة", "كبسولات"), ml=("مل", "مل"), puff=("بخة", "بخات"),
                   drop=("قطرة", "قطرات"), sachet=("كيس", "أكياس"), spoon=("ملعقة صغيرة", "ملاعق صغيرة"),
                   injection=("حقنة", "حقن"), unit=("وحدة", "وحدات")),
        purposes=dict(
            fever_pain="للحمى والألم", pain="للألم", heart="لحماية القلب",
            infection="مضاد حيوي للعدوى؛ أكمل العلاج كاملًا", bp="لضغط الدم", sugar="لسكر الدم (السكري)",
            cholesterol="للكوليسترول", acidity="لحموضة المعدة", allergy="للحساسية والعطس والحكة",
            cough="للسعال", nausea="للغثيان والقيء", fluids="لتعويض الماء والأملاح المفقودة",
            breathing="لتسهيل التنفس", vitamin="مكمل غذائي"),
        conditions=dict(
            viral_fever="حمى فيروسية", dengue="حمى الضنك", urti="التهاب الحلق والأنف (نزلة برد)",
            hypertension="ارتفاع ضغط الدم", t2dm="السكري من النوع الثاني", gastroenteritis="التهاب المعدة والأمعاء",
            uti="التهاب المسالك البولية", bronchitis="التهاب الشعب الهوائية", asthma="الربو",
            migraine="الصداع النصفي", acidity="الحموضة / التهاب المعدة", cholesterol="ارتفاع الكوليسترول",
            anaemia="فقر الدم", allergic_rhinitis="حساسية الأنف"),
        red_flags=dict(
            breathless="صعوبة في التنفس أو تنفس سريع جدًا",
            chest_pain="ألم أو ضغط في الصدر",
            bleeding="نزيف من اللثة أو الأنف، أو دم في القيء أو البراز، أو بقع حمراء على الجلد",
            severe_abdominal_pain="ألم شديد في البطن",
            persistent_vomiting="قيء متكرر، أو عدم القدرة على الاحتفاظ بالسوائل",
            drowsy_confused="نعاس شديد أو ارتباك أو إغماء",
            high_fever_persist="حمى أعلى من 39 درجة مئوية (102 فهرنهايت)، أو حمى لأكثر من 3 أيام",
            severe_headache="صداع شديد مفاجئ أو تشوش في الرؤية",
            stroke_signs="ضعف أو خدر في جانب واحد من الجسم، أو تدلي الوجه، أو صعوبة في الكلام",
            low_sugar="تعرق أو رجفة أو ارتباك (انخفاض السكر): تناول شيئًا حلوًا أولًا",
            dehydration="قلة شديدة في البول، أو جفاف شديد في الفم، أو عدم القدرة على الشرب",
            blood_urine_back="دم في البول، أو حمى مع ألم في الظهر",
            rash_swelling="طفح جلدي أو حكة أو تورم في الوجه أو الشفتين بعد تناول دواء"),
        advice=dict(
            fluids="اشرب الكثير من الماء والسوائل.", rest="خذ قسطًا من الراحة.",
            low_salt="قلل الملح (قلل المخللات والوجبات الخفيفة المعلبة).",
            exercise="امشِ أو مارس الرياضة نحو 30 دقيقة يوميًا.",
            sugar_diet="تجنب الحلويات والمشروبات المحلاة وعصائر الفاكهة.", oily="تجنب الأطعمة الدهنية والمقلية والحارة.",
            sponge="إذا كانت الحمى مرتفعة، امسح الجسم بقطعة قماش مبللة بماء عادي (غير بارد).",
            home_bp="قِس ضغط الدم في المنزل ودوّنه.", home_sugar="قِس سكر الدم في المنزل ودوّنه.",
            no_smoking="توقف عن التدخين.", no_alcohol="تجنب الكحول.", light_food="تناول طعامًا خفيفًا سهل الهضم.",
            steam="استنشق البخار."),
    ),
}


def has_template(language: str) -> bool:
    return language in T


def strings(language: str) -> dict:
    return T.get(language, T["English"])


def _plural(pair: tuple[str, str], n: Optional[float]) -> str:
    return pair[0] if n is not None and n <= 1 else pair[1]


def _join(items: list[str], t: dict) -> str:
    if len(items) <= 1:
        return "".join(items)
    return t["sep"].join(items[:-1]) + t["and_"] + items[-1]


def how_to_take(med: Medicine, language: str = "English") -> str:
    """Plain-language instructions for one medicine, in the given template language."""
    t = strings(language)
    if med.action == "stop":
        return t["stop"]
    if med.action == "avoid":
        return t["avoid"]
    f = med.freq
    form = t["forms"].get(med.form, t["forms"]["tablet"])
    parts: list[str] = []
    if f.slot_amounts and len({a for a in f.slot_amounts if a}) > 1:
        slot_names = ("morning", "afternoon", "night")
        parts.append(_join([f"{fmt_num(a)} {_plural(form, a)} {t['slots'][s]}"
                            for a, s in zip(f.slot_amounts, slot_names) if a], t))
    else:
        timing = ""
        if f.slots:
            timing = _join([t["slots"][s] for s in f.slots], t)
        elif f.every_hours:
            timing = t["every"].format(n=f.every_hours)
        elif f.weekly:
            timing = t["weekly"]
        elif f.per_day:
            timing = t["once"] if f.per_day == 1 else t["times"].format(n=fmt_num(f.per_day))
        amount = f"{fmt_num(med.amount)} {_plural(form, med.amount)}" if med.amount else ""
        if amount or timing:
            parts.append(" ".join(p for p in (amount, timing) if p))
        if f.slots and f.per_day and f.per_day > len(f.slots):
            parts.append(t["times"].format(n=fmt_num(f.per_day)))
    if f.through_day:
        parts.append(t["through_day"])
    if f.as_needed:
        parts.append(t["as_needed"])
    if med.food:
        parts.append(t["food"]["with_" if med.food == "with" else med.food])
    if med.ongoing:
        parts.append(t["ongoing"])
    elif med.duration_n:
        unit = t["units"].get(med.duration_unit, t["units"]["day"])
        parts.append(t["for_"].format(n=fmt_num(med.duration_n), unit=_plural(unit, med.duration_n)))
    if not f.known:
        parts.append(t["ask"].rstrip(".。।"))
    text = t["sep"].join(p for p in parts if p) + t["end"]
    if med.action == "continue":
        text = t["continue_"] + text
    return text[0].upper() + text[1:] if language in ("English", "Spanish") else text


def purpose(med: Medicine, language: str = "English") -> str:
    return strings(language)["purposes"].get(med.purpose or "", "")
