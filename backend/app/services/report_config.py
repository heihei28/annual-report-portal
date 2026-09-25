INSTITUTE_NAME = "Sona college of technology"  # change this to your institute

ACADEMIC_YEARS = ["2026-27"]

SECTIONS = {
    "overview": "Department Overview",
    "academics": "Academic Performance",
    "support": "Student Support and Interventions",
    "research": "Research and Publications",
    "events": "Events and Activities",
    "achievements": "Student Achievements",
    "faculty": "Faculty",
}

TEMPLATES = {
    "standard": {
        "label": "Full annual report",
        "sections": ["overview", "academics", "support", "research", "events", "achievements", "faculty"],
    },
    "compact": {
        "label": "Compact summary",
        "sections": ["overview", "academics", "research", "achievements"],
    },
}