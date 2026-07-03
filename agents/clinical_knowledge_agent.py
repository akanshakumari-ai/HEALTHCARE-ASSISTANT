from .base import BaseAgent
from shared_state import SharedState

# ── Expanded clinical knowledge base for RAG ─────────────────────────
KNOWLEDGE_BASE = [
    {
        "topic": "Hypertension (High Blood Pressure)",
        "keywords": ["hypertension", "high blood pressure", "blood pressure", "bp", "headache", "dizziness", "sodium", "pressure"],
        "specialty": "Cardiology",
        "guideline": "Target BP <130/80 mmHg. Limit sodium (<1,500 mg/day), maintain healthy weight, exercise 150 mins/week, avoid smoking and alcohol. First-line medications: ACE inhibitors, ARBs, or thiazide diuretics. Monitor BP at home and schedule regular physician follow-ups.",
    },
    {
        "topic": "Type 2 Diabetes Mellitus",
        "keywords": ["diabetes", "blood sugar", "glucose", "hba1c", "insulin", "metformin", "thirst", "frequent urination", "diabetic"],
        "specialty": "Endocrinology",
        "guideline": "Target HbA1c <7%. Monitor blood glucose daily. Follow a low-glycemic, high-fiber diet. Stay physically active (150 mins/week). First-line: Metformin. Consider GLP-1 agonists for cardiovascular protection. Schedule regular foot, eye, and kidney exams.",
    },
    {
        "topic": "Asthma Management",
        "keywords": ["asthma", "wheeze", "wheezing", "inhaler", "bronchospasm", "pollen", "trigger", "shortness breath asthma"],
        "specialty": "Pulmonology",
        "guideline": "Keep rescue inhaler (Albuterol/Salbutamol) accessible at all times. Use daily ICS controller medication for persistent asthma. Identify and avoid triggers (pollen, dust, smoke). Monitor peak flow. Have an Asthma Action Plan. Seek ER if rescue inhaler provides no relief.",
    },
    {
        "topic": "Chest Pain & Angina",
        "keywords": ["chest pain", "chest tightness", "angina", "chest pressure", "chest discomfort", "radiating", "pressure in chest"],
        "specialty": "Cardiology",
        "guideline": "New chest pain requires immediate 12-lead ECG. Stable angina: nitroglycerin sublingual, rest. Chew aspirin 325 mg if ACS suspected. STEMI: activate cath lab, target door-to-balloon <90 min. Do NOT drive yourself to hospital for chest pain — call emergency services.",
    },
    {
        "topic": "Acute Myocardial Infarction (Heart Attack)",
        "keywords": ["heart attack", "myocardial infarction", "mi", "crushing chest", "sweating chest", "jaw pain", "left arm pain", "cardiac"],
        "specialty": "Emergency Medicine",
        "guideline": "CALL 911 IMMEDIATELY. Chew aspirin 325 mg (unless allergic). 12-lead ECG within 10 minutes. Primary PCI within 90 minutes (door-to-balloon). Anticoagulation, beta-blockers, and statins initiated post-MI. Do NOT delay transport for any reason.",
    },
    {
        "topic": "Stroke (Cerebrovascular Accident)",
        "keywords": ["stroke", "face drooping", "arm weakness", "speech difficulty", "sudden numbness", "sudden confusion", "vision loss", "worst headache", "facial droop", "slurred speech"],
        "specialty": "Neurology",
        "guideline": "Use FAST: Face drooping, Arm weakness, Speech difficulty, Time to call 911. IV tPA within 4.5 hours of ischemic stroke onset. Urgent CT head to rule out hemorrhage before giving any antiplatelet or thrombolytic. Do NOT give aspirin before imaging.",
    },
    {
        "topic": "Migraine & Severe Headache",
        "keywords": ["migraine", "headache", "head pain", "throbbing", "nausea headache", "light sensitivity", "photophobia", "aura", "pounding head"],
        "specialty": "Neurology",
        "guideline": "Acute migraine: triptans (sumatriptan) are first-line. NSAIDs + antiemetics for mild-moderate attacks. Prophylaxis for frequent migraines: propranolol, topiramate, or amitriptyline. Avoid known triggers. Red flag — sudden worst-ever headache: urgent CT to rule out subarachnoid hemorrhage.",
    },
    {
        "topic": "Pneumonia & Respiratory Infections",
        "keywords": ["pneumonia", "cough", "fever cough", "productive cough", "chest infection", "lung infection", "breathing difficulty", "sputum", "chills cough"],
        "specialty": "Pulmonology",
        "guideline": "Community-acquired pneumonia: amoxicillin or azithromycin for outpatients. Hospitalize if SpO2 <90%, confusion, high respiratory rate, or low BP. Chest X-ray confirms diagnosis. Adequate hydration and rest. Follow up in 6 weeks to confirm radiographic resolution.",
    },
    {
        "topic": "Acute Abdominal Pain",
        "keywords": ["stomach pain", "abdominal pain", "belly pain", "nausea", "vomiting", "abdomen", "cramping", "stomach ache", "gut pain"],
        "specialty": "Gastroenterology",
        "guideline": "Severe sudden abdominal pain: rule out appendicitis, perforation, AAA, or bowel obstruction. Avoid NSAIDs if ulcer suspected. Labs: CBC, BMP, lipase, LFTs. Imaging: ultrasound or CT abdomen. NPO for potential surgical cases. Appendicitis: surgery within 24 hours.",
    },
    {
        "topic": "GERD (Acid Reflux / Heartburn)",
        "keywords": ["gerd", "acid reflux", "heartburn", "burning chest", "regurgitation", "indigestion", "sour taste", "esophagus", "burning throat"],
        "specialty": "Gastroenterology",
        "guideline": "Lifestyle: avoid fatty/spicy food, alcohol, caffeine, and tobacco. Elevate head of bed 30°. PPIs (omeprazole 20–40 mg daily) for frequent GERD. H2 blockers for mild symptoms. Alarm symptoms (dysphagia, weight loss, hematemesis) → urgent endoscopy.",
    },
    {
        "topic": "Low Back Pain (Musculoskeletal)",
        "keywords": ["back pain", "lower back", "lumbar", "spine", "sciatica", "backache", "neck pain", "back muscle", "lumbago"],
        "specialty": "Orthopedics",
        "guideline": "Most acute low back pain resolves within 4–6 weeks with conservative management. First-line: NSAIDs + muscle relaxants, heat therapy, and gentle mobilization. Physical therapy for subacute/chronic cases. Red flags (bladder/bowel dysfunction, fever, trauma, progressive weakness) → urgent MRI.",
    },
    {
        "topic": "Urinary Tract Infection (UTI)",
        "keywords": ["uti", "urinary tract", "burning urination", "frequent urination", "cloudy urine", "pelvic pain", "dysuria", "bladder", "urine"],
        "specialty": "General Medicine",
        "guideline": "Uncomplicated UTI: nitrofurantoin 100 mg BID for 5 days or trimethoprim-sulfamethoxazole DS for 3 days. Increase fluid intake. Fever + flank pain = pyelonephritis: treat 7–14 days with ciprofloxacin. Obtain urine culture if recurrent or complicated.",
    },
    {
        "topic": "Hypothyroidism",
        "keywords": ["thyroid", "hypothyroid", "fatigue", "weight gain", "cold intolerance", "constipation", "tsh", "levothyroxine", "sluggish"],
        "specialty": "Endocrinology",
        "guideline": "TSH >4.5 mIU/L confirms primary hypothyroidism. Start levothyroxine; adjust dose to target TSH 0.5–2.5 mIU/L. Take on an empty stomach, 30–60 minutes before food. Avoid calcium, iron, or antacids within 4 hours. Recheck TSH every 6–12 months when stable.",
    },
    {
        "topic": "Anemia",
        "keywords": ["anemia", "low hemoglobin", "fatigue", "pallor", "pale", "shortness breath fatigue", "iron deficiency", "weakness", "tired"],
        "specialty": "General Medicine",
        "guideline": "Iron-deficiency anemia: oral ferrous sulfate 325 mg TID with vitamin C on empty stomach. Identify and treat the underlying cause of blood loss. B12 deficiency: IM cyanocobalamin monthly (or high-dose oral 1,000 mcg daily). Recheck CBC in 4–8 weeks. Severe anemia (Hb <7) may require transfusion.",
    },
    {
        "topic": "Anxiety & Panic Disorder",
        "keywords": ["anxiety", "panic attack", "heart racing anxiety", "palpitations", "fear", "worry", "panic", "stress", "nervousness", "restless"],
        "specialty": "General Medicine",
        "guideline": "First-line: Cognitive Behavioral Therapy (CBT). SSRIs/SNRIs (sertraline, escitalopram) for moderate-severe anxiety. Benzodiazepines only for short-term acute relief — avoid long-term use. Breathing exercises and grounding techniques for acute panic. Rule out cardiac, thyroid, and caffeine-related causes first.",
    },
    {
        "topic": "Fever Management",
        "keywords": ["fever", "high temperature", "chills", "sweating", "temperature", "pyrexia", "hot", "febrile"],
        "specialty": "General Medicine",
        "guideline": "Antipyretics: acetaminophen 500–1,000 mg every 4–6 hours OR ibuprofen 400 mg every 6 hours. Maintain adequate hydration (2–3 L/day). Fever >39°C lasting >3 days → investigate cause with blood tests. Blood cultures if sepsis suspected. Children under 12: avoid aspirin (Reye's syndrome risk).",
    },
    {
        "topic": "High Cholesterol (Hyperlipidemia)",
        "keywords": ["cholesterol", "high cholesterol", "ldl", "hdl", "triglycerides", "lipids", "statin", "lipid panel"],
        "specialty": "Cardiology",
        "guideline": "Target LDL <100 mg/dL (or <70 in high-risk patients). Lifestyle: reduce saturated fat, increase fiber, exercise 30 mins/day. First-line medication: statins (atorvastatin, rosuvastatin). Monitor LFTs at baseline and after 12 weeks. Recheck lipid panel every 6–12 months.",
    },
    {
        "topic": "Kidney Stones (Nephrolithiasis)",
        "keywords": ["kidney stone", "kidney pain", "flank pain", "blood in urine", "hematuria", "groin pain", "renal colic", "ureteral stone"],
        "specialty": "General Medicine",
        "guideline": "Acute renal colic: NSAIDs (ketorolac) or opioids for pain control. IV fluids and alpha-blockers (tamsulosin) to facilitate stone passage. Stones <5 mm often pass spontaneously. CT KUB is gold standard for diagnosis. Urology referral for stones >10 mm or obstruction with infection.",
    },
]


def _score_entry(entry: dict, query_tokens: set, symptom_category: str) -> int:
    keywords = entry.get("keywords", [])
    score = sum(
        1 for kw in keywords
        if any(kw in token or token in kw for token in query_tokens)
    )
    # Boost entries that match the detected specialty
    if entry.get("specialty") == symptom_category:
        score += 3
    return score


class ClinicalKnowledgeAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Clinical Knowledge (RAG)")
        try:
            query_text = " ".join(state.symptoms + [state.user_message]).lower()
            query_tokens = set(query_text.split())

            scored = [
                (entry, _score_entry(entry, query_tokens, state.symptom_category))
                for entry in KNOWLEDGE_BASE
            ]
            scored.sort(key=lambda x: x[1], reverse=True)

            top = [entry for entry, score in scored[:2] if score > 0]

            if top:
                state.matched_topics = [t["topic"] for t in top]
                state.clinical_guidelines = "\n\n".join(
                    f"**{t['topic']}**: {t['guideline']}" for t in top
                )
            else:
                state.matched_topics = []
                state.clinical_guidelines = ""
        except Exception as exc:
            state.errors["ClinicalKnowledgeAgent"] = str(exc)
        return state


# Export knowledge base so main.py can serve it via the GET /api/knowledge endpoint
def get_knowledge_base():
    return [{"id": i + 1, "topic": e["topic"], "guideline": e["guideline"]}
            for i, e in enumerate(KNOWLEDGE_BASE)]
