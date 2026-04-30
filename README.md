# نظام تلخيص وتحليل فيديوهات المراقبة باستخدام الذكاء الاصطناعي

هذا المشروع أصبح الآن منظّمًا بهيكلية monorepo تمهيدًا لمشروع التخرج النهائي:

- `apps/api` للـ FastAPI backend
- `apps/web` للـ Next.js frontend
- `data/` لتخزين البيانات والـ embeddings والـ vector db مستقبلًا

الميزة العاملة حاليًا بشكل فعلي ما تزال:

- تلخيص فيديوهات المراقبة بالاعتماد على كشف الحركة

والهيكلية الجديدة مجهّزة لتوسيع المشروع لاحقًا إلى:

- عدّ الحشود
- البحث داخل الفيديو

## فكرة المشروع

يعتمد النظام حاليًا على:

- قراءة الفيديوهات من مجلد `Videos/`
- اكتشاف مقاطع الحركة المهمة
- استخراج هذه المقاطع ودمجها في فيديو ملخص
- إنشاء ملف زمني للأحداث
- تقييم جودة الملخص الناتج

## البنية الجديدة

```text
apps/
  api/   -> FastAPI backend
  web/   -> Next.js frontend
data/    -> AI runtime data
docker/  -> Dockerfiles
docs/    -> architecture and API docs
scripts/ -> helper scripts
Videos/  -> input videos
results/ -> generated outputs
```

## متطلبات التشغيل

ثبّت الحزم المطلوبة عبر الأمر التالي:

```bash
pip install -r requirements.txt
```

الحزم الأساسية حاليًا:

- `fastapi`
- `uvicorn`
- `numpy`
- `opencv-python`

## تجهيز الفيديوهات

ضع ملفات الفيديو داخل المجلد:

```text
Videos/
```

الصيغ المدعومة:

- `.mp4`
- `.avi`
- `.mov`
- `.mkv`

## تشغيل المشروع الحالي

لتنفيذ التلخيص على كل الفيديوهات الموجودة في `Videos/`:

```bash
python main.py
```

هذا الأمر يقوم بـ:

- اكتشاف الحركة داخل الفيديو
- إنشاء ملف الملخص `summary.mp4`
- إنشاء الملف الزمني `timeline.json`
- تشغيل التقييم تلقائيًا وإنشاء `evaluation.json`

## تشغيل الباك اند

من جذر المشروع:

1. ثبّت الاعتمادات:

```bash
pip install -r requirements.txt
```

2. شغّل خادم FastAPI:

```bash
uvicorn apps.api.app.main:app --reload
```

بعد التشغيل ستجد الباك على:

```text
http://127.0.0.1:8000
```

توثيق الـ API التفاعلي:

```text
http://127.0.0.1:8000/docs
```

## تشغيل التقييم فقط

إذا كان لديك ملخص جاهز مسبقًا وتريد فقط إعادة التقييم:

```bash
python evaluate.py
```

هذا الأمر لا ينشئ ملخصًا جديدًا، بل يقيّم الملخص الموجود داخل مجلد `results/`.

## تشغيل الـ API الجديد

يمكن الآن تشغيل نسخة FastAPI من المشروع عبر:

```bash
uvicorn apps.api.app.main:app --reload
```

أهم المسارات الحالية:

- `GET /health`
- `POST /ai/summarize`
- `POST /ai/evaluate`
- `GET /ai/results/{video_name}`

مثال طلب تلخيص:

```json
{
  "video_path": "Videos/test.mp4"
}
```

## تشغيل الفرونت اند

من جذر المشروع:

1. ادخل إلى مجلد الواجهة:

```bash
cd apps/web
```

2. ثبّت الحزم:

```bash
npm install
```

3. شغّل خادم Next.js:

```bash
npm run dev
```

بعد التشغيل ستجد الواجهة على:

```text
http://localhost:3000
```

إذا أردت ربط الفرونت مع الباك بشكل صريح، أنشئ ملف `apps/web/.env.local` وضع فيه:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

## بنية المخرجات

بعد التشغيل ستجد النتائج داخل:

```text
results/{video-name}/
├── summary.mp4
├── timeline.json
└── evaluation.json
```

شرح الملفات:

- `summary.mp4`: الفيديو الملخص الناتج
- `timeline.json`: أزمنة المقاطع المهمة التي تم الاحتفاظ بها
- `evaluation.json`: تقرير تقييم جودة التلخيص

## أهم الملفات

- `main.py`: wrapper متوافق مع التشغيل القديم
- `evaluate.py`: wrapper متوافق مع التقييم القديم
- `apps/api/app/main.py`: نقطة تشغيل FastAPI
- `apps/api/features/ai/router.py`: مسارات API
- `apps/api/features/ai/service.py`: orchestration للخدمة
- `apps/api/ai/processing/motion_detector.py`: كشف الحركة واستخراج المقاطع
- `apps/api/ai/processing/evaluator.py`: تقييم جودة الفيديو الملخص

## الإعدادات القابلة للتعديل

يمكن تعديل الإعدادات من داخل:

- `apps/api/app/config.py`
- أو تمريرها عبر endpoint التلخيص

- `min_duration_sec`: أقل مدة لمقطع الحركة
- `merge_gap_sec`: أقصى فجوة بين المقاطع قبل دمجها
- `pre_event_sec`: عدد الثواني المضافة قبل الحدث
- `post_event_sec`: عدد الثواني المضافة بعد الحدث
- `min_motion_percent`: أقل نسبة حركة يتم اعتبارها حدثًا مهمًا

## ملاحظات

- المشروع الحالي يعتمد على كشف الحركة فقط في التنفيذ الفعلي
- واجهة `Next.js` أُضيفت كبداية هيكلية وليست مكتملة الوظائف بعد
- ميزة عدّ الحشود والبحث بالفيديو ما تزالان placeholders داخل الهيكلية الجديدة
- توجد الآن اختبارات backend ابتدائية داخل `apps/api/tests/`
