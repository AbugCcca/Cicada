"""Rebuild the original, four-page Cicada demonstration course.

Requires reportlab. This course and illustrative dataset were authored for
Cicada; no third-party course content is included.
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "examples" / "market-research.pdf"
W, H = 612, 792
LEFT, RIGHT = 54, 558
GREEN = HexColor("#285e48")
INK = HexColor("#263831")
MUTED = HexColor("#64736c")
PALE = HexColor("#edf4ed")
RULE = HexColor("#dce6de")


def paragraph(c, text, y, size=11.2, leading=16, color=INK, width=504):
    c.setFillColor(color)
    c.setFont("Helvetica", size)
    for line in simpleSplit(text, "Helvetica", size, width):
        c.drawString(LEFT, y, line)
        y -= leading
    return y - 9


def heading(c, text, y):
    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(LEFT, y, text)
    return y - 23


def begin(c, page, eyebrow, title, subtitle):
    c.setFillColor(GREEN)
    c.rect(0, H - 12, W, 12, fill=1, stroke=0)
    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(LEFT, 748, "CICADA / MARKET RESEARCH FOUNDATIONS")
    c.setFont("Helvetica", 9)
    c.setFillColor(MUTED)
    c.drawRightString(RIGHT, 748, "MRKT 201 - Lesson 01")
    c.setStrokeColor(RULE)
    c.line(LEFT, 734, RIGHT, 734)
    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(LEFT, 705, eyebrow.upper())
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 24)
    c.drawString(LEFT, 670, title)
    paragraph(c, subtitle, 647, size=10.5, color=MUTED)
    c.setStrokeColor(RULE)
    c.line(LEFT, 58, RIGHT, 58)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawString(LEFT, 42, "Original Cicada teaching material. Illustrative data; not a real campus study.")
    c.drawRightString(RIGHT, 42, f"Page {page} / 4")
    return 592


def callout(c, title, lines, y, height=90):
    c.setFillColor(PALE)
    c.roundRect(LEFT, y - height, RIGHT - LEFT, height, 8, fill=1, stroke=0)
    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(LEFT + 15, y - 23, title)
    c.setFont("Helvetica", 10)
    c.setFillColor(INK)
    ty = y - 43
    for text in lines:
        for line in simpleSplit(text, "Helvetica", 10, 474):
            c.drawString(LEFT + 15, ty, line)
            ty -= 15
    return y - height - 24


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUTPUT), pagesize=(W, H), pageCompression=1)
    c.setTitle("Market Research Foundations: Campus Cafe Project")
    c.setAuthor("Cicada original demonstration course")
    c.setSubject("Research design, sampling, correlation and shared project facts")

    y = begin(c, 1, "01 / Research design", "From a question to evidence", "Define a focused research question before choosing a survey method.")
    y = heading(c, "1.1 Research question", y)
    y = paragraph(c, "Our research question is: What factors are associated with students' satisfaction with the campus cafe? The target population is all enrolled students. This descriptive, observational study will inform recommendations; it will not establish causal effects.", y)
    y = heading(c, "1.2 Operational definitions", y)
    y = paragraph(c, "An operational definition explains how a concept is measured. Satisfaction is a rating from 1 (very dissatisfied) to 5 (very satisfied). Waiting time is the respondent's estimate in minutes during their most recent visit. Weekly visits is a count of visits during the previous seven days.", y)
    y = heading(c, "1.3 Survey design", y)
    y = paragraph(c, "Use short, neutral questions, one idea at a time, and the same response scale for everyone. Avoid leading questions such as 'How excellent is our cafe?' Replace this with 'How satisfied were you with your most recent cafe visit?' Pilot the draft with five students before recruitment.", y)
    y = callout(c, "Example survey item", ["Thinking about your most recent campus cafe visit, how satisfied were you?", "1 = very dissatisfied; 2 = dissatisfied; 3 = neutral; 4 = satisfied; 5 = very satisfied."], y, 95)
    y = heading(c, "1.4 Practice questions", y)
    paragraph(c, "Define an operational definition using satisfaction as an example. Explain why a neutral question is more useful than a leading question. Suggest one question that could measure waiting time.", y)
    c.showPage()

    y = begin(c, 2, "02 / Sampling and bias", "Who is represented?", "A sample describes its participants. Generalising requires a defensible sampling plan.")
    y = heading(c, "2.1 Population and sample", y)
    y = paragraph(c, "The population is all enrolled students; the sample is the students who respond. A sampling frame is the accessible list from which participants can be selected. A larger sample alone does not remove selection bias.", y)
    y = heading(c, "2.2 Convenience sampling", y)
    y = paragraph(c, "Convenience sampling recruits people who are easy to reach. Our project recruits 60 respondents at the campus cafe entrance during two lunchtime periods. This is a convenience sample. Students who do not visit the cafe and students who attend at other times may be under-represented.", y)
    y = heading(c, "2.3 Simple random sampling", y)
    y = paragraph(c, "In a probability sample, each eligible person has a known selection chance. In a simple random sample, each student in the sampling frame has an equal chance. Random selection can improve representativeness when the frame covers the population and non-response is limited; it does not guarantee a perfect match. Random sampling concerns selection, whereas random allocation assigns participants to experimental treatments.", y)
    y = callout(c, "Interpretation limit", ["The results describe the 60 convenience respondents.", "They should not be presented as representative of every student on campus.", "Report recruitment location, time, sample size, and possible non-response bias."], y, 105)
    y = heading(c, "2.4 Practice questions", y)
    paragraph(c, "Compare convenience sampling and simple random sampling. Explain how lunchtime recruitment might bias a cafe satisfaction survey. Propose a feasible improvement to recruitment.", y)
    c.showPage()

    y = begin(c, 3, "03 / Correlation and causation", "Describe the association", "The following grouped data are invented for teaching. Total respondents: n = 60.")
    y = paragraph(c, "Correlation is an association between variables. Causation means that changing one variable produces a change in another. Observational survey data alone cannot establish causation: other factors, reverse direction, or selection may explain an association.", y)
    y = heading(c, "3.1 Illustrative cafe survey results", y)
    top = y
    widths = [170, 115, 219]
    rows = [
        ["Estimated waiting time", "Respondents", "Mean satisfaction (1-5)"],
        ["0-4 minutes", "20", "4.3"],
        ["5-9 minutes", "24", "3.6"],
        ["10+ minutes", "16", "2.8"],
    ]
    for index, row in enumerate(rows):
        c.setFillColor(PALE if index == 0 else white)
        c.rect(LEFT, top - (index + 1) * 29, 504, 29, fill=1, stroke=0)
        c.setFillColor(GREEN if index == 0 else INK)
        c.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 10)
        x = LEFT + 11
        for column, value in enumerate(row):
            c.drawString(x, top - index * 29 - 19, value)
            x += widths[column]
        c.setStrokeColor(RULE)
        c.line(LEFT, top - (index + 1) * 29, RIGHT, top - (index + 1) * 29)
    y = top - 137
    chart_top, chart_bottom = y, y - 118
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9)
    c.drawString(LEFT, chart_top + 3, "Mean satisfaction by waiting-time group (scale 1-5)")
    for i, (label, value) in enumerate([("0-4 min", 4.3), ("5-9 min", 3.6), ("10+ min", 2.8)]):
        by = chart_top - 34 - i * 35
        c.setFillColor(INK)
        c.drawString(LEFT, by + 7, label)
        c.setFillColor(PALE)
        c.roundRect(LEFT + 81, by, 365, 20, 3, fill=1, stroke=0)
        c.setFillColor(GREEN)
        c.roundRect(LEFT + 81, by, 365 * value / 5, 20, 3, fill=1, stroke=0)
        c.setFillColor(INK)
        c.drawRightString(RIGHT, by + 6, str(value))
    y = chart_bottom - 24
    y = heading(c, "3.2 A careful claim", y)
    y = paragraph(c, "In this convenience sample of 60 respondents, groups reporting longer waits had lower average satisfaction. This association does not prove that longer waits caused lower satisfaction. The grouped averages do not give an individual-level correlation coefficient.", y)
    y = callout(c, "Practice: improve the claim", ["Unsafe claim: 'Our survey proves that waiting time causes dissatisfaction.'", "Careful claim: 'Our results suggest an association; causal claims need stronger evidence.'"], y, 79)
    c.showPage()

    y = begin(c, 4, "04 / Shared project brief", "Campus Cafe Insights", "A small team project that connects research knowledge with clear meeting language.")
    y = heading(c, "4.1 Project goal and deliverables", y)
    y = paragraph(c, "Investigate factors associated with campus cafe satisfaction and recommend one feasible improvement. Deliver a concise five-slide presentation, a survey draft, a summary table, and a limitations statement. Use the illustrative dataset on page 3 for the demonstration; collect no real personal data in this demo.", y)
    y = heading(c, "4.2 Confirmed responsibilities", y)
    y = paragraph(c, "Student: survey design, operational definitions, and a five-person pilot plan. Maya: data cleaning, descriptive analysis, and a results table. Leo: slide structure, presentation, and synthesis of limitations. Responsibilities are shared facts, not personality or nationality assumptions.", y)
    y = callout(c, "Shared deadline and data facts", ["Presentation deadline: 16 October 2026 (2026-10-16).", "Demonstration dataset: 60 convenience respondents recruited at the cafe entrance.", "Survey evidence is observational. The team must not claim a causal effect."], y, 100)
    y = heading(c, "4.3 First project meeting", y)
    y = paragraph(c, "Each member gives a short progress update. The student explains the neutral survey questions and pilot plan. Discuss one sampling limitation, ask for clarification where needed, and agree on the next action, owner, and date. Do not invent decisions that were not agreed in the meeting.", y)
    y = heading(c, "4.4 Useful meeting language", y)
    y = paragraph(c, "'I have drafted the survey questions and defined the satisfaction scale.' 'The sample is convenient to recruit, but it may not represent all students.' 'Could you clarify which part of the pilot plan you mean?' 'Let us confirm the owner and deadline for that action.'", y)
    paragraph(c, "The deadline is an editable project fixture, not a universal course requirement. Practice questions in this document were generated from the course content; they do not predict a professor's actual questions.", y, size=10, color=MUTED)
    c.showPage()
    c.save()
    print(OUTPUT)


if __name__ == "__main__":
    build()
