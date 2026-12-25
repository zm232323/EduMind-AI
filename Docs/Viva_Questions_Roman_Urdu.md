# EduMind AI — 30 Viva Questions & Simple Answers (Roman Urdu)

1. **Q: EduMind AI project ka main maqsad kya hai?**
   **A:** Yeh ek smart education web platform hai jo students aur teachers ke liye EDA, Machine Learning, Deep Learning, Generative AI aur Agentic AI ko ek single Django app mein jorta hai taa ke har student ko apni performance ke mutabiq personalized study plan mil sake.

2. **Q: Aap ne Django hi kyun use kiya, Flask ya FastAPI kyun nahi?**
   **A:** Django mein built-in authentication, ORM, admin panel, CSRF security aur template engine sab saath milte hain. Hamare project mein custom roles, quizzes, ML/DL/GenAI aur agent logs sab ek structured database mein manage hote hain, is liye Django best choice tha.

3. **Q: Student aur Teacher ke roles kaise separate kiye gaye hain?**
   **A:** `apps/accounts/models.py` mein custom `User` model hai jisme `role` field (`student` ya `teacher`) aur `@student_required` / `@teacher_required` decorators hain. Agar ek role doosray role ka page kholne ki koshish kare to HTTP `403 Forbidden` milta hai.

4. **Q: Kya ek student doosre student ka dashboard ya quiz result dekh sakta hai?**
   **A:** Nahi. Har query `request.user` ya `request.user.student_profile` se filter hoti hai. Agar koi aur student URL mein ID badal kar kisi doosre ki attempt ya agent run khole to `404` milta hai.

5. **Q: Quiz ka timer sirf JavaScript par chalta hai ya server bhi check karta hai?**
   **A:** Dono par. Frontend par countdown dikhta hai, lekin asal check server par `QuizAttempt.expires_at` ke zariye hota hai. Agar time guzarne ke baad submit ho to server `timed_out=True` mark karke score `0` kar deta hai.

6. **Q: ML aur EDA ke liye aap ne kaunsa dataset use kiya? Kya yeh real data hai?**
   **A:** Yeh synthetic (banaya gaya) dataset hai (`data/raw/synthetic_student_records.csv`), jo fixed `RANDOM_STATE = 42` se generate hua hai. Isme realistic noise, missing values aur `40` duplicate rows rakhi gayin taa ke proper data cleaning dikhayi ja sake.

7. **Q: EDA notebook (`01_eda_ml.ipynb`) mein aap ne kya cleaning ki?**
   **A:** Raw dataset mein `2,040` rows thin. Hum ne `40` duplicates remove kiye (`2,000` clean rows bachin) aur missing values ko Scikit-learn `Pipeline` ke andar `SimpleImputer(strategy='median')` se handle kiya taa ke data leakage na ho.

8. **Q: Data leakage kya hota hai aur aap ne is se kaise bacha?**
   **A:** Data leakage tab hota hai jab test data ya target (`final_exam_score`) ki information training preprocessing mein shamil ho jaye. Hum ne pehle train/test split (`1,600` / `400`) kiya, target se koi derived feature nahi banaya, aur `Pipeline` sirf training set par fit kiya.

9. **Q: Regression ke liye aap ne kaunsa model select kiya aur kyun?**
   **A:** Hum ne 4 models compare kiye aur **Linear Regression** choose kiya kyun ke uska test **MAE = `3.664`**, **RMSE = `4.739`** aur **R² = `0.8734`** sab se behtar tha aur simple interpretable pipeline bhi hai.

10. **Q: Classification mein accuracy `74.5%` wale model ke bajaye `Logistic Regression (Balanced)` (`71%`) kyun select hua?**
    **A:** Education mein sab se zaroori hai ke koi **At-Risk** (kamzor) student miss na ho. `Logistic Regression (Balanced)` ki **At-Risk Recall (`83.78%`)** sab se zyada thi, is liye hum ne usay priority di.

11. **Q: At-Risk student flag karne ke rules kya hain?**
    **A:** Agar ML classifier `At-Risk` predict kare, ya `P(At-Risk) >= 40%` ho, ya predicted final score `< 62.0%` ho to student **High Risk** flag hota hai. Agar attendance `< 80%`, study hours `< 2.0`, ya score `< 74%` ho to **Watchlist** show hota hai.

12. **Q: Deep Learning mein aap ne kaunsa dataset aur model use kiya?**
    **A:** Hum ne NIST **EMNIST Letters** dataset se sirf `A, B, C, D` classes (`19,200` train + `3,200` test, uppercase aur lowercase merged) liye aur TensorFlow/Keras se ek **Convolutional Neural Network (CNN)** train kiya.

13. **Q: EMNIST images ke sath kaunsa orientation masla aata hai aur aap ne kaise theek kiya?**
    **A:** EMNIST images MATLAB column-major order mein hoti hain jis se letters 90° ghoome aur ulte dikhte hain. Hum ne `np.transpose(images, (0, 2, 1))` laga kar images ko seedha kiya aur notebook mein plot karke verify bhi kiya.

14. **Q: CNN ki test accuracy aur error rate kitna aaya?**
    **A:** `3,200` held-out EMNIST test images par CNN ne **`98.97%` accuracy** (`0.9897` F1/Precision/Recall) haasil ki—yani `3,200` mein se sirf **`33` images** ghalat predict huin.

15. **Q: Quiz page par canvas aur photo preprocessing kaise EMNIST se match karti hai?**
    **A:** `apps/deep_learning/services.py` mein image ko grayscale karte hain, agar photo ka background white ho to invert karte hain taa ke black background par white ink ban jaye, tight crop karke `24×24` box mein resize karte hain aur `28×28` canvas par `[0, 1]` normalize karte hain.

16. **Q: Agar student ghalat ya dhundhla letter draw/upload kare to kya hota hai?**
    **A:** Agar confidence **`65%` (`0.65`)** se kam ho to system `low_confidence: True` bhejta hai aur red warning dikha kar student ko dubara draw/upload karne ya manually `A/B/C/D` select karne ke liye kehta hai.

17. **Q: File upload par kaunsi security checks lagi hain?**
    **A:** Sirf `.png`, `.jpg`, `.jpeg`, `.webp` extensions allowed hain, max size **`5 MB`** hai, aur server par Pillow ki `probe.verify()` + `ImageOps.exif_transpose()` run hoti hai taa ke fake ya corrupted files reject hon.

18. **Q: CNN ki real-world limitations kya hain?**
    **A:** Yeh CNN sirf ek akela isolated letter (`A–D`) pehchanta hai, poora word ya sentence nahi. Real mobile photos mein tez shadow, lined paper, ya camera tilt aaye to accuracy gir sakti hai.

19. **Q: Generative AI ke liye kaunsa SDK use hua aur API key kahan rakhi hai?**
    **A:** Google ka latest official **`google-genai` Python SDK** (`from google import genai`) use hua hai. `GEMINI_API_KEY` aur `GEMINI_MODEL` `.env` file mein rakhe jate hain jo `.gitignore` mein hai—code mein kabhi key hardcode nahi ki gayi.

20. **Q: Saari Gemini API calls ek hi service file mein kyun rakhi gayin?**
    **A:** `apps/genai/services.py` mein rakhne se timeout (`45s`), error handling (missing key `503`, rate limit `429`, timeout `504`, bad JSON `502`), Pydantic validation aur `nh3` sanitization sab ek clean jagah control hote hain.

21. **Q: GenAI ke output ko XSS se kaise mehfooz rakha gaya hai?**
    **A:** Har AI output ko pehle Pydantic schema se validate aur `nh3.clean(..., tags=set())` se scrub kiya jata hai, aur rendered HTML bhi `nh3.clean` ke strict allowlist (`p, h3, h4, ul, ol, li, strong, code`) se guzarta hai, is liye `<script>` ya `onerror` run nahi ho sakta.

22. **Q: Teacher AI MCQ Generator kaise kaam karta hai?**
    **A:** Teacher `/genai/teacher/mcqs/` par topic aur difficulty deta hai. Gemini se `response_mime_type='application/json'` aur `McqBatchSchema` ke zariye structured MCQs aate hain. Teacher unhein review aur edit karta hai, aur server dubara validate karke `Quiz`, `Question` aur `Option` tables mein save karta hai.

23. **Q: Student ka AI generated data dobara kaise khulta hai?**
    **A:** Har study note, MCQ batch, explanation, summary aur Q&A `GeneratedStudyContent` model mein save hota hai, is liye student right sidebar mein **Saved Study Library** se koi bhi purana item click karke reopen kar sakta hai.

24. **Q: Agentic AI aur simple chatbot mein kya farq hai?**
    **A:** Chatbot sirf ek text prompt ka jawab deta hai. Hamara **Agent** Gemini function calling ke zariye khud faisla karta hai ke agla kaunsa Python tool chalana hai, har tool ka real DB/ML result dekhta hai, aur phir agla step choose karta hai.

25. **Q: Aap ke Agent ke paas kaunse 6 real tools hain?**
    **A:** `get_student_performance`, `predict_performance_and_risk`, `find_weak_topics`, `recommend_resources`, `create_study_plan`, aur `save_study_plan`.

26. **Q: Agent mein model `student_id` spoof kyun nahi kar sakta?**
    **A:** Kisi bhi tool ke Gemini parameter schema mein `student_id` diya hi nahi gaya. `apps/agent/views.py` hamesha logged-in session se `request.user.student_profile` leta hai (ya teacher ke liye DB verified student select karta hai).

27. **Q: Kya Agent ki resources links AI khud invent karta hai?**
    **A:** Bilkul nahi. `recommend_resources` tool sirf SQLite ke **`StudyResource` table** se verified links query karta hai, koi invented external link nahi banata.

28. **Q: Live UI par agent steps kaise dikhte hain bina fake animation ke?**
    **A:** `POST /agent/run/` Django ki `StreamingHttpResponse` (`application/x-ndjson`) use karta hai. Jaise hi server par ek tool finish hota hai, uska JSON event turant browser stream ko milta hai aur `agent_runner.js` usay real-time render karta hai.

29. **Q: Weak aur strong student ke study plans mein kya farq aata hai?**
    **A:** Seeded test mein weak student (`jordan.rivera`: `High Risk`, `62.4%`, 4 weak topics) ko **`Intensive Recovery Plan` (`245` weekly min)** mila, jabke strong student (`maya.lin`: `Low Risk`, `89.5%`) ko halka **`Mastery & Enrichment Plan` (`70` weekly min)** mila.

30. **Q: Agar exam demo ke waqt Gemini API key na ho ya net band ho to Agent kya karta hai?**
    **A:** Pehle clear error message dikhata hai ke key ya connection masla hai, aur saath ek clearly labeled **Rule-Based Fallback** button deta hai (`is_fallback=True`) jo wahi 6 real database aur ML tools chala kar recovery plan save kar deta hai.
