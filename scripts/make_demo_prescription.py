"""Generate the FICTIONAL demo prescription PDF used in the demo (no real patient data)."""
from pathlib import Path

from fpdf import FPDF

OUT = Path(__file__).resolve().parent.parent / "data" / "reports" / "demo_prescription.pdf"

LINES = [
    ("B", 15, "Sunrise Diabetes & Wellness Clinic (FICTIONAL - for coursework demo)"),
    ("", 10, "Dr. Meera Kulkarni, MD (Fictional)  |  Bengaluru"),
    ("", 10, " "),
    ("B", 11, "Patient: Ananya Rao    Age/Sex: 32 / F    Date: 05-Nov-2026"),
    ("", 11, "Diagnosis: Type 2 Diabetes Mellitus (newly diagnosed). HbA1c 7.4%. BMI 28.1."),
    ("", 11, "Medication: Metformin 500 mg twice daily after meals."),
    ("", 11, " "),
    ("B", 12, "Dietary advice"),
    ("", 11, "1. Avoid added sugar, sweets, jaggery and honey."),
    ("", 11, "2. Limit carbohydrates to 45 g per meal."),
    ("", 11, "3. Prefer whole grains, millets and high-fibre vegetables."),
    ("", 11, "4. Target 1400 kcal/day."),
    ("", 11, "5. Avoid fruit juices."),
    ("", 11, "6. Eat at regular times; do not skip breakfast."),
    ("", 11, " "),
    ("", 11, "Review after 3 months with fasting and post-prandial blood sugar reports."),
]

pdf = FPDF()
pdf.add_page()
for style, size, text in LINES:
    pdf.set_font("Helvetica", style, size)
    pdf.multi_cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")
OUT.parent.mkdir(parents=True, exist_ok=True)
pdf.output(str(OUT))
print(OUT)
