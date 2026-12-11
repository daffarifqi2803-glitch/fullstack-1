from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "Northstar_Knowledge_Base_Presentation.pptx"

NAVY = RGBColor(15, 23, 42)
INDIGO = RGBColor(79, 70, 229)
SLATE = RGBColor(71, 85, 105)
LIGHT_BG = RGBColor(248, 250, 252)
WHITE = RGBColor(255, 255, 255)


def add_title_slide(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = NAVY

    title_box = slide.shapes.add_textbox(Inches(0.9), Inches(1.8), Inches(11.5), Inches(1.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "Northstar Knowledge Base Prototype"
    p.font.size = Pt(40)
    p.font.bold = True
    p.font.color.rgb = WHITE

    sub_box = slide.shapes.add_textbox(Inches(0.9), Inches(3.2), Inches(11.5), Inches(1.2))
    stf = sub_box.text_frame
    stf.word_wrap = True
    sp = stf.paragraphs[0]
    sp.text = "Assessment FS-014 | Fullstack Development\nCreate Tagged Articles & Search Published Content"
    sp.font.size = Pt(20)
    sp.font.color.rgb = RGBColor(199, 210, 254)

    foot_box = slide.shapes.add_textbox(Inches(0.9), Inches(6.2), Inches(11.5), Inches(0.6))
    ftf = foot_box.text_frame
    fp = ftf.paragraphs[0]
    fp.text = "Simulated Environment • FastAPI + Supabase + Responsive Web UI"
    fp.font.size = Pt(14)
    fp.font.color.rgb = RGBColor(148, 163, 184)


def add_bullet_slide(prs: Presentation, title: str, bullets: list[str]) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = LIGHT_BG

    header_bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(1.1))
    header_bar.fill.solid()
    header_bar.fill.fore_color.rgb = INDIGO
    header_bar.line.fill.background()

    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.22), Inches(11.7), Inches(0.7))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = WHITE

    body_box = slide.shapes.add_textbox(Inches(0.9), Inches(1.5), Inches(11.5), Inches(5.4))
    btf = body_box.text_frame
    btf.word_wrap = True
    for idx, item in enumerate(bullets):
        para = btf.paragraphs[0] if idx == 0 else btf.add_paragraph()
        para.text = f"•  {item}"
        para.font.size = Pt(18)
        para.font.color.rgb = NAVY
        para.space_after = Pt(14)


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    add_title_slide(prs)
    add_bullet_slide(
        prs,
        "1. Problem & Scope",
        [
            "Goal: Build a standalone knowledge base prototype for a simulated client (Northstar Labs).",
            "Core workflow: Create tagged articles and search published content end-to-end.",
            "Mandatory constraints: Dual-side input validation, role-based access restriction, persistent synthetic records, and working empty states.",
            "Zero real company integrations, real credentials, or personal data.",
        ],
    )
    add_bullet_slide(
        prs,
        "2. Architecture & Tech Stack",
        [
            "Backend: Python 3.13 + FastAPI + Pydantic v2 + Uvicorn.",
            "Database & Auth: Supabase (PostgreSQL + PostgREST + Supabase Auth + RLS) with SQLite fallback for offline tests.",
            "Frontend: Responsive HTML5 / CSS3 / Vanilla JS Help Center UI served by FastAPI.",
            "Testing: Pytest live-server integration suite (4/4 passing).",
        ],
    )
    add_bullet_slide(
        prs,
        "3. Key Features Implemented",
        [
            "Tagged Article Authoring: Create, edit, publish/unpublish (draft vs published), and delete articles with 1–8 normalized tags (PostgreSQL text[]).",
            "Published Search & Tag Filters: Full-text search across title, summary, content, author, and tags combined with clickable #tag filter chips.",
            "Role-Based Access & Supabase Auth: Reader views/searches published content only (403 on drafts/writes); Editor requires Supabase Auth login (401 without valid Bearer token).",
            "Dual-Side Validation & Empty States: Client inline errors + server 422 responses; conditional summary display; persistent empty states.",
        ],
    )
    add_bullet_slide(
        prs,
        "4. Verification & Acceptance Checks",
        [
            "Workflow Verified: Creating a tagged article as Editor immediately makes it searchable by keyword and tag in Reader mode.",
            "Persistence Verified: Records survive page refresh and database re-initialization; deleting all articles preserves empty state.",
            "Security & Validation Verified: Reader mutations and draft queries return 403 Forbidden; invalid payloads return 422 Unprocessable Entity.",
            "Automated Test Suite: 4/4 end-to-end pytest tests passing.",
        ],
    )

    prs.save(str(OUTPUT_PATH))
    print(f"Saved presentation to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
