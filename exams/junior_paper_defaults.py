"""
Default single-page editable examination worksheet templates & built-in printable clipart
for KG and Nursery classes (Mathematics, English, Urdu).
"""

JUNIOR_CLASSES = [
    {"code": "KG", "display": "K-G", "urdu_display": "کے۔جی", "label": "Class K-G"},
    {"code": "NUR", "display": "Nursery", "urdu_display": "نرسری", "label": "Class Nursery"},
]

# High-contrast, B&W-printer-friendly SVG clipart icons for visual counting & addition
CLIPART_LIBRARY = [
    {
        "key": "umbrella",
        "label": "Umbrella",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M32 8 C15 8 6 20 6 31 Q14 26 20 31 Q26 26 32 31 Q38 26 44 31 Q50 26 58 31 C58 20 49 8 32 8 Z" fill="#cbd5e1" stroke="#1e293b" stroke-width="2.2"/><path d="M32 8 C24 14 20 22 20 31 M32 8 C40 14 44 22 44 31 M32 8 L32 31" fill="none" stroke="#1e293b" stroke-width="1.6"/><path d="M32 5 L32 8 M32 31 L32 52 C32 57 25 57 25 52" fill="none" stroke="#1e293b" stroke-width="2.6" stroke-linecap="round"/></svg>',
    },
    {
        "key": "fan",
        "label": "Table Fan",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="26" r="20" fill="#f8fafc" stroke="#1e293b" stroke-width="2.2"/><circle cx="32" cy="26" r="16" fill="none" stroke="#64748b" stroke-width="1" stroke-dasharray="2 2"/><path d="M32 26 C26 14 38 10 38 18 C38 22 35 25 32 26 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.5"/><path d="M32 26 C44 24 46 36 38 35 C34 34 32 30 32 26 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.5"/><path d="M32 26 C20 28 18 16 26 17 C30 18 32 22 32 26 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.5"/><circle cx="32" cy="26" r="4" fill="#334155"/><path d="M29 46 L27 56 L37 56 L35 46 Z" fill="#cbd5e1" stroke="#1e293b" stroke-width="2"/><rect x="19" y="55" width="26" height="5" rx="2.5" fill="#94a3b8" stroke="#1e293b" stroke-width="2"/></svg>',
    },
    {
        "key": "rose",
        "label": "Rose / Flower",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M16 56 L40 28" stroke="#1e293b" stroke-width="2.6" stroke-linecap="round"/><path d="M26 44 C19 42 18 35 25 36 C28 37 28 41 26 44 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.6"/><path d="M31 39 C38 39 40 46 33 46 C30 46 30 42 31 39 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.6"/><circle cx="44" cy="22" r="13" fill="#64748b" stroke="#1e293b" stroke-width="2"/><path d="M44 12 C50 12 53 18 49 23 C45 27 38 25 38 20 C38 15 43 14 46 17 C48 20 45 23 42 21" fill="none" stroke="#f8fafc" stroke-width="1.8" stroke-linecap="round"/></svg>',
    },
    {
        "key": "star",
        "label": "Star",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><polygon points="32,6 39,23 58,24 43,36 48,55 32,44 16,55 21,36 6,24 25,23" fill="#ffffff" stroke="#1e293b" stroke-width="3" stroke-linejoin="round"/></svg>',
    },
    {
        "key": "apple",
        "label": "Apple",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M32 18 C22 14 11 22 13 37 C15 50 24 57 32 54 C40 57 49 50 51 37 C53 22 42 14 32 18 Z" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.4"/><path d="M32 18 C32 12 35 8 38 7" fill="none" stroke="#1e293b" stroke-width="2.5" stroke-linecap="round"/><path d="M33 13 C39 9 46 11 45 16 C41 18 36 16 33 13 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.6"/></svg>',
    },
    {
        "key": "ball",
        "label": "Ball",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="23" fill="#f8fafc" stroke="#1e293b" stroke-width="2.5"/><path d="M12 22 C24 27 40 27 52 22 M12 42 C24 37 40 37 52 42 M32 9 C24 22 24 42 32 55 M32 9 C40 22 40 42 32 55" fill="none" stroke="#1e293b" stroke-width="1.8"/></svg>',
    },
    {
        "key": "pencil",
        "label": "Pencil",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M12 52 L17 38 L45 10 L54 19 L26 47 Z" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.2" stroke-linejoin="round"/><path d="M40 15 L49 24 M17 38 L26 47" stroke="#1e293b" stroke-width="2"/><polygon points="12,52 15,44 20,49" fill="#1e293b"/></svg>',
    },
    {
        "key": "book",
        "label": "Book",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M8 14 C18 11 26 13 32 18 C38 13 46 11 56 14 L56 50 C46 47 38 49 32 54 C26 49 18 47 8 50 Z" fill="#f8fafc" stroke="#1e293b" stroke-width="2.4" stroke-linejoin="round"/><line x1="32" y1="18" x2="32" y2="54" stroke="#1e293b" stroke-width="2"/><line x1="14" y1="24" x2="26" y2="25" stroke="#64748b" stroke-width="1.8"/><line x1="14" y1="32" x2="26" y2="33" stroke="#64748b" stroke-width="1.8"/><line x1="38" y1="25" x2="50" y2="24" stroke="#64748b" stroke-width="1.8"/><line x1="38" y1="33" x2="50" y2="32" stroke="#64748b" stroke-width="1.8"/></svg>',
    },
    {
        "key": "cup",
        "label": "Cup",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M12 20 L44 20 L41 44 C40 50 35 53 28 53 C21 53 16 50 15 44 Z" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.4"/><path d="M43 25 L50 25 C55 25 56 38 49 39 L42 39" fill="none" stroke="#1e293b" stroke-width="2.6"/><line x1="10" y1="56" x2="46" y2="56" stroke="#1e293b" stroke-width="2.5" stroke-linecap="round"/></svg>',
    },
    {
        "key": "butterfly",
        "label": "Butterfly",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><ellipse cx="20" cy="24" rx="12" ry="10" fill="#cbd5e1" stroke="#1e293b" stroke-width="2"/><ellipse cx="44" cy="24" rx="12" ry="10" fill="#cbd5e1" stroke="#1e293b" stroke-width="2"/><ellipse cx="22" cy="40" rx="9" ry="8" fill="#e2e8f0" stroke="#1e293b" stroke-width="2"/><ellipse cx="42" cy="40" rx="9" ry="8" fill="#e2e8f0" stroke="#1e293b" stroke-width="2"/><rect x="29" y="18" width="6" height="30" rx="3" fill="#1e293b"/><path d="M30 18 C27 11 23 10 21 12 M34 18 C37 11 41 10 43 12" fill="none" stroke="#1e293b" stroke-width="1.8" stroke-linecap="round"/></svg>',
    },
    {
        "key": "fish",
        "label": "Fish",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M12 32 C20 16 42 16 48 32 C42 48 20 48 12 32 Z" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.4"/><polygon points="46,32 58,20 58,44" fill="#cbd5e1" stroke="#1e293b" stroke-width="2.2" stroke-linejoin="round"/><circle cx="22" cy="28" r="2.6" fill="#1e293b"/><path d="M30 23 C33 28 33 36 30 41" fill="none" stroke="#1e293b" stroke-width="1.8"/></svg>',
    },
    {
        "key": "tree",
        "label": "Tree",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><rect x="27" y="38" width="10" height="20" fill="#94a3b8" stroke="#1e293b" stroke-width="2.2"/><circle cx="32" cy="23" r="14" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.2"/><circle cx="21" cy="30" r="10" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.2"/><circle cx="43" cy="30" r="10" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.2"/></svg>',
    },
    {
        "key": "car",
        "label": "Car",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M10 38 L15 24 L45 24 L52 38 L56 38 L56 46 L8 46 L8 38 Z" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.3" stroke-linejoin="round"/><polygon points="18,36 21,27 31,27 31,36" fill="#fff" stroke="#1e293b" stroke-width="1.6"/><polygon points="34,36 34,27 43,27 47,36" fill="#fff" stroke="#1e293b" stroke-width="1.6"/><circle cx="20" cy="47" r="6" fill="#334155" stroke="#1e293b" stroke-width="2"/><circle cx="45" cy="47" r="6" fill="#334155" stroke="#1e293b" stroke-width="2"/></svg>',
    },
    {
        "key": "sun",
        "label": "Sun",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="13" fill="#f8fafc" stroke="#1e293b" stroke-width="2.5"/><g stroke="#1e293b" stroke-width="2.4" stroke-linecap="round"><line x1="32" y1="6" x2="32" y2="14"/><line x1="32" y1="50" x2="32" y2="58"/><line x1="6" y1="32" x2="14" y2="32"/><line x1="50" y1="32" x2="58" y2="32"/><line x1="13" y1="13" x2="19" y2="19"/><line x1="45" y1="45" x2="51" y2="51"/><line x1="51" y1="13" x2="45" y2="19"/><line x1="19" y1="45" x2="13" y2="51"/></g></svg>',
    },
    {
        "key": "balloon",
        "label": "Balloon",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><ellipse cx="32" cy="24" rx="15" ry="18" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.4"/><polygon points="32,42 28,46 36,46" fill="#1e293b"/><path d="M32 46 C28 51 36 55 31 60" fill="none" stroke="#1e293b" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "key": "mango",
        "label": "Mango",
        "svg": '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path d="M34 14 C48 15 53 30 46 44 C40 54 24 58 17 50 C12 44 17 34 21 26 C24 19 27 14 34 14 Z" fill="#e2e8f0" stroke="#1e293b" stroke-width="2.4"/><path d="M34 14 C35 9 38 7 41 6" fill="none" stroke="#1e293b" stroke-width="2.3" stroke-linecap="round"/><path d="M35 12 C42 9 47 12 44 16 C40 17 37 15 35 12 Z" fill="#94a3b8" stroke="#1e293b" stroke-width="1.5"/></svg>',
    },
]

CLIPART_SVG_MAP = {item["key"]: item["svg"] for item in CLIPART_LIBRARY}


def get_default_papers_for_class(exam_name, school_name_en, class_code="KG"):
    """
    Returns the 3 default editable exam papers (Mathematics, English, Urdu)
    for either KG (matching the school principal's exact 3 papers) or Nursery.
    """
    school_en = (school_name_en or "KOHISAR MODEL SCHOOL & COLLEGE QALAGAY SWAT").upper()
    school_ur = "کوہسار ماڈل سکول اینڈ کالج قلاگے سوات"
    is_nursery = (class_code == "NUR")
    cls_en = "Nursery" if is_nursery else "K-G"
    cls_ur = "نرسری" if is_nursery else "کے۔جی"
    exam_clean = (exam_name or "Final Examinations 2026").strip()

    # 1. MATHEMATICS PAPER
    if is_nursery:
        math_questions = [
            {
                "id": "q1",
                "type": "text",
                "label": "Q:1",
                "prompt": "Write the correct missing numbers in the blanks ?",
                "marks": 30,
                "columns": 1,
                "font_size": "normal",
                "body": "1______  3______  5______  7______  9______\n\n11______  13______  15______  17______  19______",
            },
            {
                "id": "q2",
                "type": "text",
                "label": "Q:2",
                "prompt": "Write in words?",
                "marks": 20,
                "columns": 1,
                "font_size": "normal",
                "body": "a)  2  =  ______________________________\nb)  5  =  ______________________________\nc)  7  =  ______________________________\nd)  9  =  ______________________________\ne) 10  =  ______________________________",
            },
            {
                "id": "q3",
                "type": "grid",
                "label": "Q:3",
                "prompt": "Write Counting from 1 to 20 ?",
                "marks": 30,
                "cols": 10,
                "total_cells": 20,
                "row_height": 34,
                "prefill": {"0": "1", "19": "20"},
            },
            {
                "id": "q4",
                "type": "picture_math",
                "label": "Q:4",
                "prompt": "Count and Add The Followings?",
                "marks": 20,
                "img_size": 44,
                "items": [
                    {"image_type": "clipart", "clipart": "apple", "image_url": "", "count": 3, "operator": "+", "show_equals": True},
                    {"image_type": "clipart", "clipart": "ball", "image_url": "", "count": 4, "operator": "+", "show_equals": True},
                    {"image_type": "clipart", "clipart": "star", "image_url": "", "count": 5, "operator": "+", "show_equals": True},
                    {"image_type": "clipart", "clipart": "balloon", "image_url": "", "count": 2, "operator": "+", "show_equals": True},
                ],
            },
        ]
    else:
        math_questions = [
            {
                "id": "q1",
                "type": "text",
                "label": "Q:1",
                "prompt": "Write the correct missing numbers in the blanks ?",
                "marks": 30,
                "columns": 1,
                "font_size": "normal",
                "body": "1______  3______  5______  7______  9______  11______  13______  15______  17______\n\n19______  21______  23______  25______  27______  29______\n\n31______  33______  35______  37______  39______",
            },
            {
                "id": "q2",
                "type": "text",
                "label": "Q:2",
                "prompt": "Write in words?",
                "marks": 20,
                "columns": 1,
                "font_size": "normal",
                "body": "a)  10 = ______________________________\nb)  18 = ______________________________\nc)  25 = ______________________________\nd)  35 = ______________________________\ne)  40 = ______________________________",
            },
            {
                "id": "q3",
                "type": "grid",
                "label": "Q:3",
                "prompt": "Write Numbers from One to Twenty ?",
                "marks": 30,
                "cols": 10,
                "total_cells": 20,
                "row_height": 34,
                "prefill": {"0": "One"},
            },
            {
                "id": "q4",
                "type": "picture_math",
                "label": "Q:4",
                "prompt": "Add The Followings?",
                "marks": 20,
                "img_size": 46,
                "items": [
                    {"image_type": "clipart", "clipart": "umbrella", "image_url": "", "count": 4, "operator": "+", "show_equals": True},
                    {"image_type": "clipart", "clipart": "fan", "image_url": "", "count": 5, "operator": "+", "show_equals": True},
                    {"image_type": "clipart", "clipart": "rose", "image_url": "", "count": 3, "operator": "+", "show_equals": True},
                    {"image_type": "clipart", "clipart": "star", "image_url": "", "count": 6, "operator": "+", "show_equals": True},
                ],
            },
        ]

    # 2. ENGLISH PAPER
    if is_nursery:
        english_questions = [
            {
                "id": "q1",
                "type": "text",
                "label": "Q:1",
                "prompt": "Write the missing English alphabets?",
                "marks": 30,
                "columns": 1,
                "font_size": "normal",
                "body": "1. APPL______ .      (E, A, O)\n2. CA______ .        (T, B, M)\n3. DO______ .        (G, P, S)\n4. BA______L .       (L, N, R)\n5. SU______ .        (N, K, T)",
            },
            {
                "id": "q2",
                "type": "grid",
                "label": "Q:2",
                "prompt": "Write English Capital Alphabets From A to Z?",
                "marks": 30,
                "cols": 10,
                "total_cells": 26,
                "row_height": 34,
                "prefill": {"0": "A", "25": "Z"},
            },
            {
                "id": "q3",
                "type": "grid",
                "label": "Q:3",
                "prompt": "Write English Small Alphabets From a to z?",
                "marks": 20,
                "cols": 10,
                "total_cells": 26,
                "row_height": 34,
                "prefill": {"0": "a", "25": "z"},
            },
            {
                "id": "q4",
                "type": "text",
                "label": "Q:4",
                "prompt": "Write these words meaning into Urdu.",
                "marks": 20,
                "columns": 1,
                "font_size": "normal",
                "body": "❖  Apple.    ________________________\n❖  Book.     ________________________\n❖  Cat.      ________________________\n❖  Sun.      ________________________",
            },
        ]
    else:
        english_questions = [
            {
                "id": "q1",
                "type": "text",
                "label": "Q:1",
                "prompt": "Write the missing English alphabets?",
                "marks": 30,
                "columns": 1,
                "font_size": "normal",
                "body": "1. GOA______ .        (K, A, T)\n2. BO______K .        (O, B, A)\n3. ZE______RA .       (M, B, N)\n4. UMBRE______A .     (LL, MM, NN)\n5. B______SS .        (U, H, K)",
            },
            {
                "id": "q2",
                "type": "grid",
                "label": "Q:2",
                "prompt": "Write English capital Alphabets From A to Z?",
                "marks": 25,
                "cols": 10,
                "total_cells": 26,
                "row_height": 34,
                "prefill": {"0": "A", "25": "Z"},
            },
            {
                "id": "q3",
                "type": "grid",
                "label": "Q:3",
                "prompt": "Write English small Alphabets From Aa to Zz?",
                "marks": 25,
                "cols": 10,
                "total_cells": 26,
                "row_height": 34,
                "prefill": {"0": "Aa", "25": "Zz"},
            },
            {
                "id": "q4",
                "type": "text",
                "label": "Q:4",
                "prompt": "Write these words meaning in to urdu.",
                "marks": 20,
                "columns": 1,
                "font_size": "normal",
                "body": "❖  Goat.       ________________________\n❖  Elephant.   ________________________\n❖  Hen.        ________________________\n❖  Zebra.      ________________________",
            },
        ]

    # 3. URDU PAPER (RTL)
    if is_nursery:
        urdu_questions = [
            {
                "id": "q1",
                "type": "text",
                "label": "سوال: (1)",
                "prompt": "خالی جگہوں میں درست حروف تہجی لکھیں؟",
                "marks": 30,
                "columns": 1,
                "font_size": "normal",
                "body": "ا   آ   ________   پ   ________   ٹ   ________   ج   ________   ح   ________\n\nد   ________   ر   ________   س   ________   ص   ________   ط   ________",
            },
            {
                "id": "q2",
                "type": "urdu_lines",
                "label": "سوال: (2)",
                "prompt": "(الف) سے (ے) تک حروف تہجی لکھیں؟",
                "marks": 40,
                "cols": 6,
                "rows": 6,
                "start_text": "ا     آ",
                "end_text": "ے۔",
            },
            {
                "id": "q3",
                "type": "text",
                "label": "سوال: (3)",
                "prompt": "مندرجہ ذیل الفاظ کے پہلے حرف پر دائرہ لگائیں یا الگ لکھیں؟",
                "marks": 30,
                "columns": 2,
                "font_size": "normal",
                "body": "1) انار : ________________\n2) بلی : ________________\n3) تتلی : ________________\n4) سیب : ________________",
            },
        ]
    else:
        urdu_questions = [
            {
                "id": "q1",
                "type": "text",
                "label": "سوال: (1)",
                "prompt": "خالی جگہوں میں درست حروف تہجی لکھیں؟",
                "marks": 25,
                "columns": 1,
                "font_size": "normal",
                "body": "ا   آ   ________   پ   ________   ٹ   ________   ج   ________   ح   ________   د\n\nڈ   ________   ز   ________   ڑ   ________   ش   ________   ض   ________   ظ   ________\n\nع   ________   ق   ________   گ   ________   م   ________   و   ________   ء   ________   ے۔",
            },
            {
                "id": "q2",
                "type": "text",
                "label": "سوال: (2)",
                "prompt": "درست کے سامنے (✓) اور غلط کے سامنے (×) کا نشان لگائیں؟",
                "marks": 20,
                "columns": 1,
                "font_size": "normal",
                "body": "1)  ا  ن  ا  ر          انار          آنار          نار\n2)  ص  ر  ا  ح  ی       ساری          صاری          صراحی\n3)  غ  ل  ی  ل          غلیل          غبارہ         غواغ\n4)  ف  و  ا  ر  ہ       فوارہ         فوانا         فالوتا\n5)  ش  ی  ر             شیر           شرشم          گیر",
            },
            {
                "id": "q3",
                "type": "urdu_lines",
                "label": "سوال: 3",
                "prompt": "(الف) سے (ے) تک حروف تہجی لکھیں؟",
                "marks": 35,
                "cols": 6,
                "rows": 6,
                "start_text": "ا     آ",
                "end_text": "ے۔",
            },
            {
                "id": "q4",
                "type": "text",
                "label": "سوال: 4",
                "prompt": "مندرجہ ذیل کو الگ الگ لکھیں؟",
                "marks": 20,
                "columns": 2,
                "font_size": "normal",
                "body": "1) بکری : ________________\n2) ثمر : ________________\n3) ہاتھی : ________________\n4) سیب : ________________\n5) تتلی : ________________",
            },
        ]

    return [
        {
            "paper_key": "math",
            "subject_name": "Mathematics",
            "direction": "ltr",
            "school_header": school_en,
            "paper_subtitle": f"Paper Mathematics For Class {cls_en} {exam_clean}",
            "time_allowed": "1 Hours",
            "total_marks": 100,
            "footer_text": "",
            "show_logo": True,
            "order": 1,
            "questions_json": math_questions,
        },
        {
            "paper_key": "english",
            "subject_name": "English",
            "direction": "ltr",
            "school_header": school_en,
            "paper_subtitle": f"Paper English For Class {cls_en} {exam_clean}",
            "time_allowed": "1 Hours",
            "total_marks": 100,
            "footer_text": "(GOOD LUCK)",
            "show_logo": True,
            "order": 2,
            "questions_json": english_questions,
        },
        {
            "paper_key": "urdu",
            "subject_name": "Urdu (اردو)",
            "direction": "rtl",
            "school_header": school_ur,
            "paper_subtitle": f"پرچہ اردو برائے جماعت {cls_ur} {exam_clean}",
            "time_allowed": "1 گھنٹہ",
            "total_marks": 100,
            "footer_text": "",
            "show_logo": True,
            "order": 3,
            "questions_json": urdu_questions,
        },
    ]
