ملفات تجربة رفع CSV
====================

طريقة الاستخدام:
كل ملف يترفع في الـ uploader اللي تحت جدوله بس:
  rooms*.csv      -> Rooms
  lecturers*.csv  -> Lecturers
  courses*.csv    -> Courses
ارفع الملفات التلاتة من نفس المجموعة مع بعض (أسماء المحاضرين في الكورسات لازم تكون موجودة في ملف المحاضرين).
زرار Reset input tables to defaults بيرجع الجداول الافتراضية.


1_default_data  (نفس بيانات الواجهة الافتراضية بالظبط)
------------------------------------------------------
rooms.csv
lecturers.csv
courses.csv
النتيجة المتوقعة: تتحمل 10 قاعات و12 محاضر و42 مادة. تشغيل Run MA بيطلع 84 جلسة و0 تعارضات صلبة.


2_small_custom  (بيانات مختلفة تمامًا، 8 مواد)
------------------------------------------------
rooms_small.csv
lecturers_small.csv
courses_small.csv
النتيجة المتوقعة: تتحمل 4 قاعات و4 محاضرين و8 مواد. تشغيل Run MA بيطلع 16 جلسة و0 تعارضات صلبة.


3_flexible_format  (نفس بيانات المجموعة الصغيرة بصيغ مختلفة)
-------------------------------------------------------------
rooms_semicolon.csv
lecturers_lowercase_headers_extra_column.csv
courses_excel_bom.csv
بيجربوا: الفاصلة المنقوطة، أسماء أعمدة بحروف صغيرة وبترتيب مختلف وعمود زيادة، قيم Type بحروف صغيرة، صف فاضي، وملف Excel بـ BOM.
النتيجة المتوقعة: كلهم يتقبلوا (4 و4 و8 صفوف) من غير أي خطأ، ويشتغلوا زي المجموعة الصغيرة. تقدر تخلطهم مع ملفات المجموعة الصغيرة.


4_invalid_files  (لازم تترفض، والجدول ما يتغيرش)
--------------------------------------------------
rooms_bad_values.csv     (ارفعه في Rooms)
  المتوقع: 4 أخطاء: صف 4 السعة صفر، صف 5 النوع Classroom، صف 6 السعة فاضية، صف 3 الاسم Hall A مكرر.

rooms_missing_column.csv     (ارفعه في Rooms)
  المتوقع: Missing column(s): Type

lecturers_bad_values.csv     (ارفعه في Lecturers)
  المتوقع: صف 2 الساعات 3، صف 3 النوع Professor، صف 4 الاسم مكرر.

courses_bad_values.csv     (ارفعه في Courses)
  المتوقع: صف 2 المستوى 5، صف 3 المستوى "1,2"، صف 4 القسم فاضي.

empty_file.csv     (ارفعه في أي جدول)
  المتوقع: The file is empty.

header_only_rooms.csv     (ارفعه في Rooms)
  المتوقع: The file has a header but no data rows.

rooms_not_utf8.csv     (ارفعه في Rooms)
  المتوقع: The file is not UTF-8 text.

courses_unknown_lecturer.csv     (ارفعه في Courses مع المحاضرين الافتراضيين)
  المتوقع: الرفع ينجح (صف واحد)، لكن لما تدوس Run بتظهر رسالة:
  Courses reference lecturer(s) missing from the Lecturers table: Dr. Nobody Here.
