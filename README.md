# Flutter Code Generator Studio — نسخة Python (PySide6)

برنامج Windows لإنشاء مشاريع Flutter وتوليد أكوادها، واجهته عربية/إنجليزية (RTL/LTR) وفاتح/داكن،
مع تحديث تلقائي من GitHub والتحقق من SHA-256.

## التشغيل أثناء التطوير
```
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```
اختبارات المنطق (بدون واجهة): `python tests\test_core.py`

## الهيكل
```
main.py                 نقطة التشغيل
core/                   المنطق (لا يعتمد على الواجهة)
  settings.py  generator.py  sdk_runner.py  project_manager.py  updater.py  i18n.py  paths.py  errors.py
ui/                     واجهة PySide6 (main_window, pages, common, context)
templates/              login_page.tpl, dashboard.tpl   (لإضافة قالب: ملف .tpl + سطر في generator.REGISTRY)
tools/make_release.py   يجهّز الـ zip وملف update.json
build.bat               بناء exe بـ PyInstaller
```
الإعدادات وقائمة المشاريع والسجلات والنسخ الاحتياطية تُحفظ في `%APPDATA%\FlutterCodeGeneratorStudio\`.

## بناء ملف exe
`build.bat` ← ينتج `dist\FlutterCodeGeneratorStudio\FlutterCodeGeneratorStudio.exe` (مجلد onedir، لا onefile).

## إصدار تحديث
1. غيّر `APP_VERSION` في `core/updater.py` ثم نفّذ `build.bat`.
2. `python tools\make_release.py 1.1.0 USERNAME/REPOSITORY "قوالب جديدة" "إصلاحات"`
   ينشئ `release\FCGS-1.1.0.zip` (الـ exe في جذر الـ zip) و`release\update.json` فيه البصمة.
3. أنشئ Release في GitHub بوسم `v1.1.0` وارفع الـ zip.
4. ضع `release\update.json` في جذر المستودع (فرع `main`). عند غيابه، يفحص البرنامج أحدث إصدار منشور
   في GitHub بدلاً من إظهار خطأ 404.
5. ارفع مع الإصدار ملف `FCGS-<version>.zip` ليتمكن البرنامج من تنزيل التحديث والتحقق من بصمة SHA-256.
6. رابط المستودع الافتراضي مضمّن في الإعدادات: `https://github.com/IbrIx-ibra7im/Flutter-Code-Generator-Studio`.

مسار التحديث: قراءة update.json ← مقارنة الإصدارات ← تنزيل مع النسبة والسرعة ← التحقق من SHA-256
(يُحذف الملف عند عدم التطابق) ← نسخة احتياطية ← تثبيت عند إعادة التشغيل (سكربت bat) ← استعادة
النسخة الاحتياطية تلقائياً عند الفشل.

## ما اختُبر وما لم يُختبر
- **اختُبر (13 اختباراً):** المولّد وقوالبه، التحقق من الأسماء، سير إنشاء المشروع بـ SDK وهمي، قائمة المشاريع،
  مقارنة الإصدارات، قراءة/تحقق update.json، التنزيل والنسبة والإلغاء وفحص SHA-256 عبر خادم محلي، النسخ الاحتياطي،
  وتوليد سكربت التثبيت، وسكربت make_release.
- **لم يُختبر:** الواجهة (PySide6 غير متاح في بيئة الكتابة)، وتشغيل `flutter` الحقيقي، وتنفيذ سكربت التثبيت على Windows،
  وبناء PyInstaller. شغّل `python main.py` وأرسل لي أي خطأ يظهر.
- **الأمان:** SHA-256 يكشف التلف وتبديل الملف لكنه لا يحمي إذا اختُرق حساب GitHub نفسه
  (البصمة من نفس المستودع)؛ للحماية الكاملة وقّع الملفات (Code Signing).
- **الصلاحيات:** ثبّت البرنامج في مجلد المستخدم؛ التثبيت داخل Program Files يحتاج صلاحيات مدير للتحديث.
- القوالب اثنان فقط (Login, Dashboard)؛ ولا توجد قوالب لـ Supabase/Firebase/REST كما في التصميم بعد.
