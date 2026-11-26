"""SkillForge subject and level catalog.

The catalog is intentionally data-driven: adding a new subject or level later
only requires a new entry here plus questions in the practice bank. Question
rows store the slug and label, so existing attempts keep working even when the
catalog changes.
"""

SCIENCE_LEVELS = [
    {"slug": "class-10", "name": "Class 10", "blurb": "School foundation"},
    {"slug": "class-11", "name": "Class 11", "blurb": "Intermediate concepts"},
    {"slug": "class-12", "name": "Class 12", "blurb": "Exam preparation"},
    {"slug": "level-up", "name": "Level Up", "blurb": "University level"},
]

MATHEMATICS_LEVELS = [
    {"slug": "class-10", "name": "Class 10", "blurb": "School foundation"},
    {"slug": "class-11", "name": "Class 11", "blurb": "Intermediate concepts"},
    {"slug": "class-12", "name": "Class 12", "blurb": "Exam preparation"},
    {"slug": "maths-2", "name": "Maths 2", "blurb": "Calculus and algebra"},
    {"slug": "discrete-mathematics", "name": "Discrete Mathematics", "blurb": "Logic and structures"},
    {"slug": "maths-3", "name": "Maths 3", "blurb": "Advanced mathematics"},
    {"slug": "basic-mathematics", "name": "Basic Mathematics", "blurb": "Build strong basics"},
]

PROGRAMMING_LEVELS = [
    {"slug": "basic", "name": "Basic", "blurb": "First steps"},
    {"slug": "average", "name": "Average", "blurb": "Everyday practice"},
    {"slug": "hard", "name": "Hard", "blurb": "Deeper problems"},
    {"slug": "level-up", "name": "Level Up", "blurb": "Advanced challenge"},
    {"slug": "problem-solving", "name": "Problem Solving", "blurb": "Apply your skills"},
]

SUBJECT_AREAS = [
    {
        "slug": "science",
        "name": "Science",
        "blurb": "Physics, Chemistry and Mathematics from school to university level.",
        "subjects": [
            {
                "slug": "physics",
                "name": "Physics",
                "description": "Motion, force, light, electricity and modern physics.",
                "levels": SCIENCE_LEVELS,
                "topics": ["Motion", "Force", "Light", "Electricity", "Modern Physics"],
            },
            {
                "slug": "chemistry",
                "name": "Chemistry",
                "description": "Atoms, reactions, acids, organic chemistry and more.",
                "levels": SCIENCE_LEVELS,
                "topics": ["Atoms", "Reactions", "Acids & Bases", "Organic Chemistry"],
            },
            {
                "slug": "mathematics",
                "name": "Mathematics",
                "description": "Algebra, geometry, calculus, discrete maths and logic.",
                "levels": MATHEMATICS_LEVELS,
                "topics": ["Algebra", "Geometry", "Calculus", "Probability", "Logic"],
            },
        ],
    },
    {
        "slug": "programming",
        "name": "Programming / Computer Science",
        "blurb": "Practise core programming languages and problem solving.",
        "subjects": [
            {
                "slug": "dsa",
                "name": "DSA",
                "description": "Arrays, searching, sorting, trees and algorithmic thinking.",
                "levels": PROGRAMMING_LEVELS,
                "topics": ["Arrays", "Searching", "Sorting", "Trees", "Algorithms"],
            },
            {
                "slug": "python",
                "name": "Python",
                "description": "Python syntax, collections, functions and practical tasks.",
                "levels": PROGRAMMING_LEVELS,
                "topics": ["Syntax", "Lists", "Dictionaries", "Functions", "Problem Solving"],
            },
            {
                "slug": "cpp",
                "name": "C++",
                "description": "C++ basics, pointers, classes and standard library practice.",
                "levels": PROGRAMMING_LEVELS,
                "topics": ["Syntax", "Pointers", "Classes", "STL", "Problem Solving"],
            },
            {
                "slug": "java",
                "name": "Java",
                "description": "Java syntax, objects, collections and exception handling.",
                "levels": PROGRAMMING_LEVELS,
                "topics": ["Syntax", "Objects", "Collections", "Exceptions", "Problem Solving"],
            },
        ],
    },
]


def subject_areas():
    """Return the catalog grouped by area."""
    return SUBJECT_AREAS


def all_subjects():
    """Return a flat list of subjects with their area attached."""
    subjects = []
    for area in SUBJECT_AREAS:
        for subject in area["subjects"]:
            item = dict(subject)
            item["area_slug"] = area["slug"]
            item["area_name"] = area["name"]
            subjects.append(item)
    return subjects


def get_subject(subject_slug):
    return next(
        (subject for subject in all_subjects() if subject["slug"] == subject_slug),
        None,
    )


def get_level(subject, level_slug):
    if not subject:
        return None
    return next(
        (level for level in subject["levels"] if level["slug"] == level_slug),
        None,
    )


def subject_level_pairs():
    """Every valid subject/level pair, used by the sample and AI seeders."""
    pairs = []
    for subject in all_subjects():
        for level in subject["levels"]:
            pairs.append((subject, level))
    return pairs


def get_area_for_subject(subject_slug):
    for area in SUBJECT_AREAS:
        if any(subject["slug"] == subject_slug for subject in area["subjects"]):
            return area
    return None
