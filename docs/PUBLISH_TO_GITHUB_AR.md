# دليل الرفع على GitHub (خطوة بخطوة)

> اتكتب بالعربي عشان تفتكر الخطوات. استبدل `YOUR-USERNAME` باسم حسابك على GitHub في كل مكان.

## 0) اللي محتاجه مرة واحدة بس
1. حساب على https://github.com
2. تنزيل **Git for Windows** من https://git-scm.com/download/win (كمّل بالإعدادات الافتراضية). أو من PowerShell: `winget install --id Git.Git -e`
3. اقفل PowerShell وافتحه من جديد، وجرّب: `git --version`
4. عرّف نفسك لـ Git (مرة واحدة):
```powershell
git config --global user.name "Abdallah Elsokary"
git config --global user.email "your-email@example.com"   # نفس إيميل حساب GitHub
```

## 1) اعمل المستودع (Repository) على الموقع
1. ادخل GitHub واضغط **+** (فوق على اليمين) ثم **New repository**.
2. **Repository name:** `ABG-AI-Engine`
3. اختار **Public** أو **Private** (الأفضل تبدأ Private لحد ما دكتور يراجع القواعد الطبية، وتحوله Public بعدين من Settings).
4. **ما تعملش علامة** على: Add a README / Add .gitignore / Choose a license (المشروع فيه الثلاثة).
5. اضغط **Create repository**. هتظهر لك صفحة فاضية فيها الرابط: `https://github.com/YOUR-USERNAME/ABG-AI-Engine.git`

## 2) ارفع المشروع (من PowerShell)
```powershell
cd ABG-AI-Engine-v0.2            # المجلد اللي فيه README.md و pyproject.toml
git init -b main
git add .
git status                       # راجع القائمة: لازم ما يكونش فيها ملفات .csv (غير القالب) ولا .joblib ولا .venv
git commit -m "ABG AI Engine v0.2.0"
git remote add origin https://github.com/YOUR-USERNAME/ABG-AI-Engine.git
git push -u origin main
```
- أول مرة هيفتح لك **متصفح** تسجل دخول (Git Credential Manager) — وافق عليه.
- لو طلب Password وما اشتغلش: GitHub مبقاش يقبل الباسورد العادي. استخدم **Personal Access Token** (Settings ← Developer settings ← Personal access tokens) أو ثبّت GitHub CLI: `winget install GitHub.cli` ثم `gh auth login`.

## 3) تأكد إن كل حاجة اشتغلت
1. افتح `https://github.com/YOUR-USERNAME/ABG-AI-Engine` — لازم تشوف الـ README بالمخططات والصور.
2. افتح تبويب **Actions**: هتلاقي workflow اسمه **tests** شغال. علامة ✅ خضراء = الاختبارات نجحت على Windows وLinux وبايثون 3.10–3.12. علامة ❌ = اضغط عليها وشوف الخطأ (ابعتهولي وأصلحه).
3. في `README.md` غيّر `YOUR-USERNAME` في شارة الـ tests (أول سطر)، وبعدين ارفع التعديل (القسم 4).

## 4) الشغل اليومي (بعد أي تعديل)
```powershell
git status                       # شوف إيه اللي اتغير
git add .
git commit -m "وصف قصير للتعديل"
git push
```
- تنزيل تعديلات من GitHub: `git pull`
- لو عندك نسخة v0.1 في نفس المستودع: ارفع v0.2 على فرع منفصل بدل ما تمسح v0.1:
```powershell
git push -u origin main:v0.2
```
- تعمل إصدار رسمي (Release):
```powershell
git tag -a v0.2.0 -m "v0.2.0"
git push origin v0.2.0
```
ثم على الموقع: **Releases ← Draft a new release ← اختار الـ tag v0.2.0 ← Publish**.

## 5) إعدادات مفيدة على الموقع (Settings)
- **Code security**: فعّل Dependabot alerts و Private vulnerability reporting (الملف SECURITY.md بيشير له).
- **Branches**: ممكن تحمي فرع `main` وتطلب نجاح الـ tests قبل الدمج.
- **Visibility**: لتحويل Private إلى Public (في آخر الصفحة، Danger Zone) بعد المراجعة الطبية.

## 6) مشاكل شائعة
| الرسالة | الحل |
|---|---|
| `Author identity unknown` | نفّذ أمرين `git config --global` في القسم 0 |
| `remote origin already exists` | `git remote set-url origin https://github.com/YOUR-USERNAME/ABG-AI-Engine.git` |
| `src refspec main does not match any` | ما عملتش commit. نفّذ `git add .` ثم `git commit -m "..."` |
| `rejected ... fetch first` / non-fast-forward | المستودع على الموقع فيه ملفات مش عندك: `git pull --rebase origin main` ثم `git push` |
| `LF will be replaced by CRLF` | تحذير عادي على Windows، تجاهله |
| ملف أكبر من 100 MB | GitHub بيرفضه. استخدم Releases أو Git LFS |
| ضفت ملف بيانات بالغلط قبل الـ commit | `git rm --cached data/ملف.csv` |
| **رفعت بيانات مرضى أو مفتاح سري** | اعتبره مسرّب: ما يكفيش تمسحه، التاريخ محفوظ. احذف المستودع أو نضّف التاريخ بـ `git filter-repo`، وغيّر أي مفاتيح |

## 7) تشغيل المشروع على جهازك
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q                       # الاختبارات
streamlit run ui/streamlit_app.py         # الواجهة: http://localhost:8501
uvicorn api.main:app --reload             # الـ API: http://127.0.0.1:8000/docs
```

## 8) نشر نسخة أونلاين (اختياري)
GitHub نفسه بيخزن الكود بس، مش بيشغّل Python. للتشغيل أونلاين:
- **الواجهة:** https://share.streamlit.io ← New app ← اختار المستودع والملف `ui/streamlit_app.py` (المستودع لازم يكون Public على الخطة المجانية).
- **الـ API:** Render أو Railway أو Hugging Face Spaces (بيستخدموا الـ `Dockerfile` الموجود).
- ⚠️ لا تنشر الأداة لمرضى حقيقيين: هي نموذج بحثي مش جهاز طبي معتمد، وما تدخلش بيانات مرضى حقيقية في نسخة عامة.
