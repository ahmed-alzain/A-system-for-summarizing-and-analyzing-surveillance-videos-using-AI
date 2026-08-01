# نظام ذكي لتلخيص وتحليل فيديوهات المراقبة باستخدام الذكاء الاصطناعي 🎥🤖

هذا المشروع هو منصة ذكية حديثة ومتكاملة مصممة خصيصاً كـ **مشروع تخرج نهائي** لتلخيص وتسريع مراجعة تسجيلات كاميرات المراقبة، بالإضافة إلى تحليل كثافة الحشود وتتبع هويات الأشخاص لحظياً.

يعتمد المشروع على هيكلية **Monorepo** منظمة تفصل بين الباك اند (FastAPI Backend) والفرونت اند (Next.js Frontend)، مما يضمن مرونة التطوير والأداء الفائق.

> **الإصدار الحالي: v0.3.0** — يدعم PostgreSQL + نظام مصادقة كامل + إدارة كاميرات + تحليلات + إشعارات لحظية.

---

## 🏗️ الهيكلية البرمجية للمشروع (Monorepo Architecture)

تم تنظيم المشروع ليكون متوافقاً مع أفضل الممارسات البرمجية الحديثة:

```text
A-system-for-summarizing-and-analyzing-surveillance-videos-using-AI/
├── apps/
│   ├── api/                 # الباك اند (FastAPI Backend Python)
│   │   ├── ai/              # محركات الذكاء الاصطناعي (التلخيص، التتبع، التقييم)
│   │   ├── app/             # إعدادات ونقطة تشغيل FastAPI الرئيسي
│   │   │   ├── auth/        # نظام المصادقة (JWT + RBAC + إدارة المستخدمين)
│   │   │   ├── cameras/     # إدارة الكاميرات والصلاحيات
│   │   │   ├── analytics/   # إحصائيات ولوحة التحكم
│   │   │   └── notifications/ # إشعارات WebSocket اللحظية
│   │   ├── exps/            # ملفات إعدادات تجارب نموذج YOLOX
│   │   ├── features/        # منطق المسارات والخدمات والمخططات (Router, Service, Schema)
│   │   └── yolox/           # مكتبة وحزمة YOLOX + ByteTracker لتعقب الأشخاص
│   └── web/                 # الفرونت اند (Next.js Frontend TypeScript)
│       ├── app/             # صفحات التطبيق (الرئيسية، استوديو التلخيص، عد الحشود، المصادقة، لوحة التحكم)
│       ├── components/      # المكونات المشتركة لواجهة المستخدم
│       └── features/        # خدمات الربط (API Calls) وخطافات React (Hooks) المخصصة
├── sentrysearch/            # محرك البحث الدلالي الذكي بالفيديو (Semantic Video Search Engine)
│   ├── sentrysearch/        # النواة البرمجية (Embedders, Vector Store ChromaDB, Chunker, Trimmer, Reranker)
│   ├── docs/                # التوثيق والواجهة التعليمية للمحرك
│   ├── tests/               # اختبارات الوحدة واختبارات التكامل الخاصة بالبحث
│   └── pyproject.toml       # إعدادات الحزمة والاعتماديات الخاصة بمحرك البحث
├── data/                    # مجلد تخزين البيانات المؤقتة وملفات الرفع الحية
├── pretrained/              # مجلد أوزان نماذج الذكاء الاصطناعي (YOLOX weights)
├── results/                 # المخرجات النهائية (الفيديوهات المحللة والملخصات)
├── scripts/                 # أدوات مساعدة (إعداد PostgreSQL، بناء الـ Embeddings)
├── Videos/                  # الفيديوهات المدخلة للتجربة المحلية
├── datasets/                # بيانات تدريب YOLOX (CityPersons, ETH)
├── .env                     # ملف الإعدادات البيئية (لا يُرفع على Git)
├── requirements.txt         # ملف المكتبات الأساسية للباك اند ومحرك البحث
└── README.md                # دليل التشغيل والتوثيق الحالي
```

---

## 🔥 الميزات الأساسية النشطة بالمنصة (Active Core Features)

### 1️⃣ نظام المصادقة والتفويض (Authentication & Authorization)
* **تسجيل دخول/خروج بالبريد الإلكتروني**: نظام مصادقة متكامل باستخدام JWT (Access + Refresh Tokens).
* **أدوار المستخدمين (RBAC)**: دعم دورين — `admin` (مسؤول) و `user` (مستخدم عادي) مع صلاحيات مختلفة.
* **الملف الشخصي**: تعديل البيانات الشخصية وتغيير كلمة المرور وعرض سجل النشاطات.
* **إدارة المستخدمين (المشرف)**: عرض وتعديل وحذف المستخدمين مع سجل تدقيق (Audit Log) كامل.
* **حماية الصلاحيات**: كل مستخدم يرى فقط الكاميرات المصرح له بها.

### 2️⃣ إدارة الكاميرات (Camera Management)
* **كاميرا افتراضية لكل مستخدم**: يحصل كل مستخدم على كاميرا افتراضية واحدة (`is_default`) تلقائياً عند التسجيل، يمكنه تعديلها أو حذفها.
* **إضافة/تعديل/حذف الكاميرات**: دعم أنواع متعددة — RTSP، USB، IP، ملفات فيديو. تعديل البيانات مباشرة من واجهة البث المباشر.
* **اختبار الاتصال مع مهلة**: فحص اتصال الكاميرا باستخدام thread منفصل مع مهلة 8 ثوانٍ لمنع التعليق عند الكاميرات غير المتصلة.
* **صلاحيات متقدمة**: منح وإلغاء صلاحيات (`view`، `manage`، `admin`) لكل كاميرا على حدة.
* **حد الكاميرات الإضافية**: `max_cameras` يمثل العدد الإضافي فوق الكاميرا الافتراضية (مثال: `max_cameras=3` = 1 افتراضية + 3 إضافية = 4 إجمالي).
* **لوحة تحكم الكاميرات (Admin)**: عرض جميع المستخدمين بشكل أكورديون مع عدد كاميراتهم الافتراضية والإضافية.

### 3️⃣ استوديو تلخيص فيديوهات المراقبة (Summarization Studio)
* **كشف الحركة الذكي**: يعتمد على كاشف الحركة المطور (MOG2) مع عتبات متكيفة لاكتشاف اللحظات ذات الأهمية الفعلية فقط وإهمال الخمول.
* **استخلاص ودمج الفيديوهات**: تجميع الفتحات الزمنية المهمة تلقائياً وتوليد فيديو ملخص بصيغة H.264 الويب الآمنة.
* **التقييم الذاتي التلقائي**: تقييم جودة التلخيص وإرجاع تقرير إحصائي عن نسبة الضغط ونسبة تقليل الوقت والأحداث المكتشفة والمفقودة.

### 4️⃣ استوديو عدّ الحشود وتتبع الأشخاص (Crowd Counting Studio)
* **تتبع الكائنات الفائق (ByteTrack)**: تتبع هويات الأشخاص بمرونة عالية حتى في حالات التداخل والظهور المتكرر باستخدام خوارزمية BYTETracker ونموذج YOLOX.
* **عدّ حشود للفيديو المسجل (Recorded Video)**: تحليل الفيديو المرفوع بالكامل، وإحصاء العدد الأقصى والمتوسط للحشود، مع رسم **منحنى بياني تفاعلي (SVG)** يوضح تقلب كثافة الحشود زمنياً.
* **بث الكاميرا والويب المباشر (Live Camera Feed / RTSP)**: فتح البث الحي من كاميرا الويب المحلية أو **كاميرات مراقبة حية عبر RTSP** وبثها لحظياً للمتصفح مع طبقة تتبع الحشود والعد الفوري.

### 5️⃣ إدارة الكاميرات المدمجة في استوديو عد الحشود
* **إضافة كاميرا مباشرة**: إمكانية إضافة كاميرا جديدة من داخل واجهة عد الحشود.
* **تعديل كاميرا مباشرة**: تعديل اسم وموقع ورابط الكاميرا من داخل القائمة.
* **اختبار اتصال آمن**: فحص الاتصال مع مهلة 8 ثوانٍ — لا يعلق حتى مع الكاميرات غير المتصلة.
* **اختيار متعدد**: اختيار أكثر من كاميرا للبث المتزامن.

### 6️⃣ لوحة التحكم والإحصائيات (Analytics Dashboard)
* **إحصائيات عامة**: عدد المستخدمين النشطين، الكاميرات المتصلة، أحداث النشاط الأخيرة.
* **رسوم بيانية تفاعلية**: نشاط يومي، نمو المستخدمين، توزيع الأدوار.
* **سجل التدقيق (Audit Log)**: تتبع جميع العمليات (تسجيل دخول، إضافة كاميرا، تعديل بيانات).

### 7️⃣ الإشعارات اللحظية (Real-time Notifications)
* **WebSocket**: اتصال لحظي بين الخادم والعميل لإرسال الإشعارات فور حدوثها.
* **تنبيهات الحشود**: إشعار فوري عند تجاوز عدد الأشخاص الحد المسموح به للكاميرا.

### 8️⃣ استوديو البحث الدلالي في التسجيلات (SentrySearch - Semantic Video Search Studio)
* **البحث بالاستعلام النصي الطبيعي (Natural Language Search)**: البحث عن مقاطع محددة بوصف نصي باللغة الطبيعية (مثل: "سيارة حمراء تتجاوز إشارة التوقف" أو "شخص يرتدي قميصاً أسود").
* **البحث بواسطة الصورة (Search by Image)**: البحث في التسجيلات باستخدام صورة مرجعية للبحث عن مشاهد مطابقة أو كائنات مشابهة.
* **تقسيم الفيديوهات وتوليد المتجهات (Smart Chunking & Multimodal Embeddings)**: تقطيع الفيديو تلقائياً إلى مقاطع زمنية متداخلة وحساب متجهات التضمين المتعددة الوسائط.
* **قاعدة متجهات سريعة محلياً (ChromaDB Vector Store)**: تخزين المتجهات والبيانات الوصفية واسترجاع النتائج بناءً على التماثل الكوني (Cosine Similarity).
* **إعادة الترتيب التلقائي (Reranking)**: دعم نماذج إعادة الترتيب لزيادة الدقة وتقليل النتائج الخاطئة (Gemini Reranker / Qwen Reranker).
* **دعم محركات ذكاء اصطناعي متعددة (Multi-backend Support)**:
  * **Gemini Embedding API**: الاستعانة بنماذج Gemini لتوليد الـ Embeddings (الخيار السحابي الافتراضي).
  * **Qwen Cloud (Alibaba DashScope)**: دعم الاستعلام والتضمين عبر سحابة Qwen.
  * **Local Qwen-VL Model**: التشغيل المحلي الكامل بدون مفاتيح API خارجية باستخدام PyTorch و Transformers.
* **القص التلقائي للمقطع المطابق (Automated Trimming)**: اقتطاع وحفظ مقطع الفيديو المطابق للاستعلام فور العثور عليه باستخدام FFmpeg.

---

## 🗄️ قاعدة البيانات (Database)

يدعم المشروع **قاعدة بيانات واحدة من نوعين**:

| الميزة | SQLite (الافتراضي) | PostgreSQL (الإنتاج) |
|--------|--------------------|-----------------------|
| التثبيت | لا يحتاج | يتطلب تثبيت خادم PostgreSQL |
| الأداء | ممتاز للتطوير | ممتاز للإنتاج والحمل العالي |
| التوازي | محدود (WAL mode) | كامل |
| Connection Pool | لا يحتاج | `pool_size=10, max_overflow=20` |
| التبديل | افتراضي | عبر متغير بيئة `SURVEILLANCE_DATABASE_URL` |

**للتبديل إلى PostgreSQL:**

```bash
# 1. تثبيت PostgreSQL وتشغيل الخادم
# 2. إنشاء قاعدة البيانات
psql -U postgres -c "CREATE DATABASE surveillance;"

# 3. تحديث ملف .env
echo "SURVEILLANCE_DATABASE_URL=postgresql://postgres:your_password@localhost:5432/surveillance" > .env

# 4. تشغيل المشروع — سيكتشف PostgreSQL تلقائياً
uvicorn apps.api.app.main:app --reload
```

**أداة الترحيل الموحّدة:**

```bash
# إنشاء قاعدة البيانات + الجداول + المستخدم الافتراضي
python scripts/pg_setup.py setup

# ترحيل البيانات من SQLite إلى PostgreSQL
python scripts/pg_setup.py migrate

# التحقق من سلامة البيانات
python scripts/pg_setup.py verify
```

---

## 🔐 المصادقة والأمان (Authentication & Security)

### نظام JWT
- **Access Token**: صالح لمدة 60 دقيقة، يُرسل في `Authorization: Bearer <token>`
- **Refresh Token**: صالح لمدة 30 يوم، يُستخدم لتحديث Access Token
- **تشفير كلمات المرور**: bcrypt مع salt عشوائي
- **سجل تدقيق**: تسجيل جميع العمليات في جدول `audit_logs`

### Rate Limiting (محدد معدل الطلبات)
- خوارزمية **Token Bucket** — 30 طلب/دقيقة لكل عنوان IP
- استثناء مسارات البث المباشر (`/ai/crowd-count/live/*`) من الحد
- يمكن التحكم عبر متغيرات البيئة:

```bash
SURVEILLANCE_RATE_LIMIT_ENABLED=true    # تفعيل/تعطيل
SURVEILLANCE_RATE_LIMIT=30/minute       # المعدل الافتراضي
```

### إدارة API Key (اختياري)
```bash
# لتفعيل المصادقة عبر API Key:
SURVEILLANCE_API_KEY=your-secret-key
# ثم أرسل الـ Header: X-API-Key: your-secret-key
```

---

## 🛠️ متطلبات التجهيز والتشغيل (System Prerequisites)

> [!IMPORTANT]
> **ملاحظة هامة لمن يقوم بسحب المشروع لأول مرة (Git Clone):**
> 1. **ملفات الأوزان مسبقة التدريب (AI Weights):** مجلد `pretrained/` غير مرفوع على GitHub بسبب حجم الملفات الضخم. يجب عليك **إنشاء مجلد باسم `pretrained` في جذر المشروع يدوياً** ثم تحميل ملفات الأوزان ووضعها فيه.
> 2. **ملف الإعدادات البيئية (`.env`):** يجب نسخ ملف `.env.example` وتسميته بـ `.env` في جذر المشروع.
> 3. **برنامج FFmpeg:** يجب تثبيت أداة FFmpeg على نظام التشغيل لديك وإضافتها لمتغيرات البيئة (PATH).
> 4. **PostgreSQL (اختياري):** إذا كنت تريد استخدام PostgreSQL بدلاً من SQLite، يجب تثبيته وتشغيله أولاً.

قبل التشغيل، تأكد من تثبيت الأدوات التالية على نظامك:
* **بايثون** (Python 3.10 أو أحدث)
* **NVIDIA CUDA 13.0** — تم التطوير والاختبار على [CUDA 13.0.0](https://developer.nvidia.com/cuda-downloads)
* **بطاقة رسوميات NVIDIA** (مثل RTX 2050 وما يعادلها) لتسريع معالجة الذكاء الاصطناعي
* **نود جي إس** (Node.js 18 أو أحدث) — للواجهة الأمامية
* **برنامج FFmpeg** مضاف إلى مسار النظام (PATH) لتجميع وضغط مقاطع الفيديو للويب

### تحميل الأوزان مسبقة التدريب (AI Model Weights)
يتطلب محرك عد الحشود وتتبع الأشخاص تحميل أوزان نموذج YOLOX. يرجى التأكد من تحميل الملف:
* [bytetrack_m_mot17.pth.tar](https://github.com/ifzhang/ByteTrack) ووضعه داخل: `pretrained/bytetrack_m_mot17.pth.tar`

---

## 🚀 خطوات التشغيل الفعلي (How to Run)

### أولاً: إعداد ملف البيئة
1. انسخ ملف `.env.example` واسمّه `.env`:
   ```bash
   cp .env.example .env
   ```
2. حرّر ملف `.env` وعدّل الإعدادات حسب حاجتك كما هو موضح في قسم ملف البيئة أدناه.

### ثانياً: تشغيل الباك اند (FastAPI Backend)
1. افتح نافذة Terminal في جذر المشروع.
2. أنشئ البيئة الافتراضية إذا لم تكن موجودة:
   ```bash
   python -m venv venv311
   ```
3. فعّل البيئة الافتراضية:
   ```bash
   # Windows
   .\venv311\Scripts\activate
   # Linux / macOS
   source venv311/bin/activate
   ```
4. قم بتثبيت الاعتمادات والمكتبات:
   ```bash
   pip install -r requirements.txt
   ```
5. قم بتأكيد وجود أوزان النماذج داخل مجلد `pretrained/` (مثل أوزان `pretrained/vlm` ونموذج `pretrained/bytetrack_m_mot17.pth.tar`).
6. شغّل خادم FastAPI:
   ```bash
   uvicorn apps.api.app.main:app --reload
   ```
7. ستجد الخادم يعمل على:
   * العنوان: `http://127.0.0.1:8000`
   * توثيق Swagger UI: `http://127.0.0.1:8000/docs`


### ثالثاً: تشغيل الفرونت اند (Next.js Frontend)
1. افتح نافذة Terminal ثانية وادخل إلى مجلد الواجهة:
   ```bash
   cd apps/web
   ```
2. قم بتثبيت حزم الـ npm:
   ```bash
   npm install
   ```
3. شغّل خادم تطوير Next.js:
   ```bash
   npm run dev
   ```
4. افتح المتصفح على: `http://localhost:3000`

### رابعاً: تشغيل واستخدام محرك البحث SentrySearch (Semantic Video Search)
محرك البحث الدلالي يتيح لك فهرسة تسجيلات الفيديو والبحث فيها بالنص أو الصورة واقتطاع المقاطع المطابقة.

1. **تثبيت حزمة البحث محلياً**:
   ```bash
   # من جذر المشروع:
   pip install -e ./sentrysearch
   ```
2. **إعداد مفتاح Gemini API** (إذا كنت تستخدم نموذج Gemini الافتراضي):
   ```bash
   sentrysearch init
   ```
3. **فهرسة التسجيلات (Index Footage)**:
   ```bash
   sentrysearch index ./Videos
   ```
4. **البحث الدلالي بالنص (Text Search)**:
   ```bash
   sentrysearch search "شخص يرتدي قميصاً أحمر"
   ```
5. **البحث باستخدام صورة مرجعية (Image Search)**:
   ```bash
   sentrysearch search --image /path/to/person.jpg
   ```

---

## ⚙️ ملف البيئة (.env)

```bash
# ── قاعدة البيانات ──
# SQLite (الافتراضي — لا يحتاج إعداد)
# SURVEILLANCE_DATABASE_URL=sqlite:///data/surveillance.db

# PostgreSQL (للإنتاج)
SURVEILLANCE_DATABASE_URL=postgresql://postgres:your_password@localhost:5432/surveillance

# ── الأمان ──
SURVEILLANCE_API_KEY=                   # مفتاح API (اتركه فاضياً لتعطيل المصادقة)
SURVEILLANCE_RATE_LIMIT_ENABLED=true    # تفعيل Rate Limiting
SURVEILLANCE_RATE_LIMIT=30/minute       # حد الطلبات
SURVEILLANCE_MAX_UPLOAD_MB=500          # الحد الأقصى لحجم الرفع بالميجابايت
SURVEILLANCE_DB_ECHO=false              # عرض استعلامات SQL (للتتبع)
```

---

## 📡 مسارات الـ API المدعومة بالكامل (Supported API Endpoints)

### مسارات المصادقة:
* `POST /auth/register` — إنشاء حساب جديد
* `POST /auth/login` — تسجيل الدخول
* `POST /auth/refresh` — تحديث رمز الدخول
* `POST /auth/logout` — تسجيل الخروج
* `GET /auth/me` — عرض الملف الشخصي
* `PATCH /auth/me` — تحديث الملف الشخصي
* `POST /auth/me/change-password` — تغيير كلمة المرور
* `GET /auth/users` — [مشرف] عرض جميع المستخدمين
* `PATCH /auth/users/{id}` — [مشرف] تحديث مستخدم
* `DELETE /auth/users/{id}` — [مشرف] حذف مستخدم

### مسارات الكاميرات:
* `GET /cameras/` — عرض الكاميرات المتاحة
* `GET /cameras/by-user` — [مشرف] الكاميرات مجمّعة حسب المستخدم
* `POST /cameras/` — إضافة كاميرا جديدة
* `PATCH /cameras/{id}` — تحديث كاميرا
* `DELETE /cameras/{id}` — حذف كاميرا
* `POST /cameras/{id}/test` — اختبار اتصال الكاميرا (مهلة 8 ثوانٍ)
* `POST /cameras/permissions` — [مشرف] منح صلاحية
* `DELETE /cameras/permissions/{id}` — [مشرف] إلغاء صلاحية

### مسارات التلخيص والتقييم:
* `POST /ai/summarize` — تلخيص فيديو محلي مسجل
* `POST /ai/summarize-upload` — رفع فيديو وتلخيصه
* `POST /ai/evaluate` — تقييم جودة التلخيص
* `GET /ai/results/{video_name}` — جلب نتائج تلخيص سابقة

### مسارات عدّ الحشود والتتبع:
* `POST /ai/crowd-count` — تحليل عد حشود لفيديو محلي
* `POST /ai/crowd-count-upload` — رفع فيديو وتحليله
* `GET /ai/crowd-count/results/{video_name}` — استرجاع تقارير الحشود
* `GET /ai/crowd-count/live?source=0` — بث الكاميرا الحية وتحليل الحشود
* `GET /ai/crowd-count/live/count?source=0` — جلب العدد اللحظي
* `POST /ai/crowd-count/live/stop?source=0` — إيقاف البث المباشر

### مسارات التحليلات (مشرف فقط):
* `GET /analytics/stats` — إحصائيات عامة
* `GET /analytics/activity-timeline` — نشاط يومي
* `GET /analytics/user-growth` — نمو المستخدمين

### مسارات الإشعارات:
* `WS /ws/notifications?token=<jwt>` — WebSocket للإشعارات اللحظية

### مسارات صحة النظام:
* `GET /health` — فحص حالة الخادم (لا يحتاج مصادقة)

---

## 📁 بنية المخرجات (Output Directory Structure)

```text
results/{video-name}/
├── summary.mp4              # فيديو التلخيص المستخلص
├── timeline.json            # الخط الزمني لفترات الحركة
├── evaluation.json          # تقرير جودة التلخيص
├── crowd_counting.mp4       # فيديو تتبع الأشخاص والعد المتراكب
└── crowd_count.json         # تقرير إحصائيات الكثافة
```

---

## ⚙️ الإعدادات التفاعلية للمحرك (Algorithm Overrides)

يمكن التحكم في حساسية ومخرجات خوارزميات الذكاء الاصطناعي عبر ملف `apps/api/app/config.py`:

### إعدادات تلخيص الحركة:
* `min_duration_sec` — أقل مدة بالثواني للمشهد المهم (الافتراضي: 2.0)
* `merge_gap_sec` — أقصى فجوة زمنية قبل دمج مشهدين متتالين (الافتراضي: 5.0)
* `min_motion_percent` — الحد الأدنى لنسبة التغير في بكسلات الحركة (الافتراضي: 0.05)

### إعدادات تتبع الحشود (ByteTrack):
* `conf_threshold` — حد ثقة الكشف عن الأشخاص (الافتراضي: 0.3)
* `nms_threshold` — عتبة قمع غير الحد الأقصى (الافتراضي: 0.45)
* `track_threshold` — عتبة قبول مسارات التتبع (الافتراضي: 0.5)
* `track_buffer` — عدد الإطارات للاحتفاظ بالمسار المفقود (الافتراضي: 30)

---

## 📚 أدوات التحويل للبيانات (Data Conversion Tools)

سكريبتان لتحويل مجموعات بيانات **CrowdHuman** و **MOT17** إلى تنسيق COCO:

```bash
# تحويل CrowdHuman
python apps/api/ai/tools/convert_crowdhuman_to_coco.py

# تحويل MOT17
python apps/api/ai/tools/convert_mot17_to_coco.py
```

---

## 🧪 الاختبارات (Testing)

```bash
# تشغيل جميع اختبارات الوحدة
pytest apps/api/tests/ -v

# تشغيل اختبارات معينة
pytest apps/api/tests/unit/test_security.py -v
pytest apps/api/tests/unit/test_ai_service.py -v
```

---

## 🤝 المساهمة (Contributing)

1. أنشئ fork للمشروع
2. أنشئ فرع جديد لعملك: `git checkout -b feature/my-feature`
3. افعل Commit للتغييرات: `git commit -m "Add my feature"`
4. ادفع للـ remote: `git push origin feature/my-feature`
5. افتح Pull Request

---

## 📄 الترخيص (License)

هذا المشروع مخصص لأغراض التعليم والبحث الأكاديمي.
