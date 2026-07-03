import json
import os
import random
import re
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file
from openai import OpenAI
from werkzeug.utils import secure_filename

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", str(BASE_DIR / "outputs"))
AI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
AI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
AI_MODEL = os.environ.get("AI_MODEL", "gpt-4o-mini")

Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_CONTENT_LENGTH", 16 * 1024 * 1024))


PPT_STYLES = {
    "Business Blue": {
        "name": "Business Blue",
        "bg": "F6F8FB",
        "surface": "FFFFFF",
        "text": "172033",
        "muted": "64748B",
        "accent": "2563EB",
        "accent_2": "DBEAFE",
    },
    "Executive Dark": {
        "name": "Executive Dark",
        "bg": "0F172A",
        "surface": "1E293B",
        "text": "F8FAFC",
        "muted": "CBD5E1",
        "accent": "38BDF8",
        "accent_2": "1E3A8A",
    },
    "Minimal White": {
        "name": "Minimal White",
        "bg": "FFFFFF",
        "surface": "F8FAFC",
        "text": "111827",
        "muted": "6B7280",
        "accent": "111827",
        "accent_2": "E5E7EB",
    },
    "Tech Cyan": {
        "name": "Tech Cyan",
        "bg": "07111F",
        "surface": "102033",
        "text": "F0FDFA",
        "muted": "99F6E4",
        "accent": "06B6D4",
        "accent_2": "164E63",
    },
    "Creative Coral": {
        "name": "Creative Coral",
        "bg": "FFF7ED",
        "surface": "FFFFFF",
        "text": "2F1B12",
        "muted": "9A5B3A",
        "accent": "F97316",
        "accent_2": "FED7AA",
    },
    "Finance Green": {
        "name": "Finance Green",
        "bg": "F0FDF4",
        "surface": "FFFFFF",
        "text": "14301F",
        "muted": "4B6355",
        "accent": "16A34A",
        "accent_2": "BBF7D0",
    },
    "Education Warm": {
        "name": "Education Warm",
        "bg": "FFFDF5",
        "surface": "FFFFFF",
        "text": "273044",
        "muted": "737373",
        "accent": "D97706",
        "accent_2": "FDE68A",
    },
    "Product Launch": {
        "name": "Product Launch",
        "bg": "F8FAFC",
        "surface": "FFFFFF",
        "text": "111827",
        "muted": "64748B",
        "accent": "7C3AED",
        "accent_2": "EDE9FE",
    },
}


def hex_to_rgb(value):
    from pptx.dml.color import RGBColor

    value = value.strip("#")
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def validate_count(value, default, minimum, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


def extract_json_block(raw, expected_type):
    text = (raw or "").strip()
    candidates = []
    if expected_type is list:
        candidates = re.findall(r"\[[\s\S]*\]", text)
    elif expected_type is dict:
        candidates = re.findall(r"\{[\s\S]*\}", text)
    candidates.append(text)
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, expected_type):
            return parsed
    raise ValueError("AI response did not contain expected JSON")


def ai_generate(system_prompt, user_prompt, temperature=0.6, max_tokens=4096):
    if not AI_API_KEY:
        raise RuntimeError("AI API key is not configured")

    client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL)
    response = client.chat.completions.create(
        model=AI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""


def safe_text(value, fallback=""):
    text = str(value or "").strip()
    return text if text else fallback


def save_output(prefix, extension, save_func):
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}_{uuid.uuid4().hex[:10]}.{extension}"
    filepath = Path(OUTPUT_DIR) / filename
    save_func(str(filepath))
    return filename


def build_json_response(filename, meta=None):
    return jsonify(
        {
            "success": True,
            "filename": filename,
            "download_url": f"/api/download/{filename}",
            "meta": meta or {},
        }
    )


def _fallback_ppt_outline(topic, slides):
    roles = [
        ("cover", topic, "面向决策的完整汇报"),
        ("agenda", "目录", "本次内容结构"),
        ("section", "核心结论", "先给出最重要的判断"),
        ("content", "现状分析", "事实、数据与关键观察"),
        ("comparison", "问题与机会", "差距、原因和突破口"),
        ("timeline", "行动计划", "阶段、责任人与里程碑"),
        ("data", "指标与预期", "用可衡量结果定义成功"),
        ("closing", "下一步", "需要确认的决策与资源"),
    ]
    pages = []
    for index in range(slides):
        role, title, subtitle = roles[index % len(roles)]
        pages.append(
            {
                "role": role if index else "cover",
                "title": title if index else topic,
                "subtitle": subtitle,
                "bullets": [
                    "聚焦目标和关键背景",
                    "提炼影响结果的核心因素",
                    "明确执行动作和负责人",
                    "用指标追踪后续进展",
                ],
                "notes": "由系统模板生成，可在 PowerPoint 中继续编辑。",
            }
        )
    return pages


def normalize_ppt_outline(outline, topic, slides):
    if not isinstance(outline, list) or not outline:
        return _fallback_ppt_outline(topic, slides)
    roles = ["cover", "agenda", "section", "content", "data", "comparison", "timeline", "closing"]
    pages = []
    for index in range(slides):
        source = outline[index] if index < len(outline) and isinstance(outline[index], dict) else {}
        bullets = source.get("bullets", [])
        if not isinstance(bullets, list):
            bullets = [str(bullets)]
        pages.append(
            {
                "role": safe_text(source.get("role"), roles[min(index, len(roles) - 1)]),
                "title": safe_text(source.get("title"), topic if index == 0 else f"第 {index + 1} 页"),
                "subtitle": safe_text(source.get("subtitle"), ""),
                "bullets": [safe_text(item) for item in bullets[:6] if safe_text(item)],
                "notes": safe_text(source.get("notes"), ""),
            }
        )
    return pages


def add_textbox(slide, left, top, width, height, text, size, color, bold=False, align=None):
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Inches, Pt

    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    if align:
        paragraph.alignment = getattr(PP_ALIGN, align)
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.name = "Microsoft YaHei"
    paragraph.font.color.rgb = hex_to_rgb(color)
    return box


def add_rect(slide, left, top, width, height, color, radius=False):
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches

    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = hex_to_rgb(color)
    shape.line.fill.background()
    return shape


def render_pptx(topic, style_name, slides, extra):
    from pptx import Presentation
    from pptx.util import Inches, Pt

    style = PPT_STYLES.get(style_name, PPT_STYLES["Business Blue"])
    system = (
        "你是资深中文商业演示策划师。根据用户要求生成 PPT 大纲 JSON。"
        "只返回 JSON 数组，每页包含 role、title、subtitle、bullets、notes。"
        "role 从 cover, agenda, section, content, data, comparison, timeline, closing 中选择。"
        "每个 bullets 最多 5 条，每条 8-22 个中文字符。"
    )
    user = f"主题：{topic}\n风格：{style_name}\n页数：{slides}\n补充要求：{extra}"
    try:
        outline = extract_json_block(ai_generate(system, user, 0.62, 5000), list)
    except Exception:
        outline = _fallback_ppt_outline(topic, slides)
    pages = normalize_ppt_outline(outline, topic, slides)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    for index, page in enumerate(pages):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = hex_to_rgb(style["bg"])
        role = page["role"]

        if index == 0 or role == "cover":
            add_rect(slide, 0, 0, 13.333, 7.5, style["bg"])
            add_rect(slide, 0.65, 0.7, 0.16, 5.9, style["accent"])
            add_textbox(slide, 1.15, 1.55, 10.5, 1.6, topic, 44, style["text"], True)
            add_textbox(slide, 1.18, 3.25, 8.8, 0.6, page["subtitle"] or "AI 生成办公演示文稿", 18, style["muted"])
            add_textbox(slide, 1.18, 6.35, 6.5, 0.4, f"{style['name']} · {datetime.now().strftime('%Y.%m.%d')}", 12, style["muted"])
            add_rect(slide, 10.25, 1.0, 2.2, 2.2, style["accent_2"], True)
            add_textbox(slide, 10.55, 1.78, 1.6, 0.5, "OF", 30, style["accent"], True, "CENTER")
            continue

        add_rect(slide, 0.0, 0.0, 13.333, 0.12, style["accent"])
        add_textbox(slide, 0.75, 0.48, 8.6, 0.6, page["title"], 30, style["text"], True)
        if page["subtitle"]:
            add_textbox(slide, 0.78, 1.18, 9.4, 0.42, page["subtitle"], 14, style["muted"])
        add_textbox(slide, 11.8, 0.48, 0.8, 0.32, f"{index + 1:02d}", 12, style["accent"], True, "RIGHT")

        if role == "section":
            add_rect(slide, 0.78, 2.25, 11.6, 2.2, style["surface"], True)
            add_textbox(slide, 1.25, 2.85, 10.4, 0.72, page["title"], 34, style["text"], True, "CENTER")
            add_textbox(slide, 1.25, 3.68, 10.4, 0.44, page["subtitle"], 15, style["muted"], False, "CENTER")
            continue

        if role in {"data", "comparison"}:
            for card_index, bullet in enumerate((page["bullets"] or [])[:4]):
                x = 0.82 + (card_index % 2) * 6.05
                y = 2.05 + (card_index // 2) * 1.78
                add_rect(slide, x, y, 5.48, 1.28, style["surface"], True)
                add_rect(slide, x, y, 0.12, 1.28, style["accent"])
                add_textbox(slide, x + 0.35, y + 0.22, 4.65, 0.7, bullet, 17, style["text"], True)
        elif role == "timeline":
            add_rect(slide, 1.0, 3.2, 11.1, 0.08, style["accent"])
            for card_index, bullet in enumerate((page["bullets"] or [])[:5]):
                x = 1.0 + card_index * 2.18
                add_rect(slide, x, 2.85, 0.24, 0.24, style["accent"], True)
                add_textbox(slide, x - 0.15, 3.55, 1.9, 0.88, bullet, 13, style["text"], True)
        else:
            for bullet_index, bullet in enumerate((page["bullets"] or [])[:6]):
                y = 2.05 + bullet_index * 0.66
                add_rect(slide, 0.9, y + 0.12, 0.18, 0.18, style["accent"], True)
                add_textbox(slide, 1.25, y, 10.8, 0.44, bullet, 17, style["text"])

        if page["notes"]:
            notes = slide.notes_slide.notes_text_frame
            notes.text = page["notes"]

    filename = save_output("ppt", "pptx", prs.save)
    return filename, {"slides": slides, "style": style["name"]}


def parse_markdown_to_doc(doc, content):
    from docx.shared import RGBColor

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue
        if line.startswith("# "):
            paragraph = doc.add_heading(line[2:].strip(), level=1)
            for run in paragraph.runs:
                run.font.color.rgb = RGBColor(23, 32, 51)
        elif line.startswith("## "):
            paragraph = doc.add_heading(line[3:].strip(), level=2)
            for run in paragraph.runs:
                run.font.color.rgb = RGBColor(37, 99, 235)
        elif line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith(("- ", "* ")):
            doc.add_paragraph(line[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(line)


def render_docx(topic, doc_type, word_count, requirements):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    system = (
        "你是专业中文办公文档写作顾问。请生成结构完整、可直接编辑的 Markdown 文档。"
        "只使用 #、##、###、- 列表和正文段落。内容具体，避免空话。"
    )
    user = f"主题：{topic}\n文档类型：{doc_type}\n目标字数：{word_count}\n具体要求：{requirements}"
    try:
        content = ai_generate(system, user, 0.58, 7000)
    except Exception:
        content = (
            f"# {topic}\n"
            "## 一、背景与目标\n"
            f"本文档围绕“{topic}”展开，目标是形成结构清晰、便于执行的{doc_type}。\n"
            "## 二、关键分析\n"
            "- 明确当前背景与核心约束\n"
            "- 拆解关键问题和优先级\n"
            "- 提出可执行的行动路径\n"
            "## 三、实施建议\n"
            "建议围绕目标、资源、节奏和风险建立闭环管理机制，并定期复盘结果。"
        )

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.3)
    section.right_margin = Cm(2.3)

    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.45
    normal.paragraph_format.space_after = Pt(6)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(topic)
    run.bold = True
    run.font.size = Pt(22)
    run.font.color.rgb = RGBColor(23, 32, 51)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta.add_run(f"{doc_type} · OfficeForge · {datetime.now().strftime('%Y-%m-%d')}")
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = RGBColor(100, 116, 139)

    parse_markdown_to_doc(doc, content)

    footer = section.footer.paragraphs[0]
    footer.text = "Generated by OfficeForge"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

    filename = save_output("word", "docx", doc.save)
    return filename, {"doc_type": doc_type, "word_count": word_count}


def _fallback_excel_data(description, headers, rows):
    header_list = [item.strip() for item in (headers or "").split(",") if item.strip()]
    if not header_list:
        header_list = ["序号", "项目名称", "数量", "单价", "金额"]

    data = []
    for index in range(1, rows + 1):
        quantity = random.randint(12, 480)
        price = round(random.uniform(18, 1680), 2)
        base = {
            "序号": index,
            "项目名称": f"{description[:8]}-{index:03d}",
            "月份": f"2026-{(index % 12) + 1:02d}",
            "产品": f"产品 {chr(65 + index % 5)}",
            "产品名称": f"产品 {chr(65 + index % 5)}",
            "销量": quantity,
            "数量": quantity,
            "单价": price,
            "销售额": round(quantity * price, 2),
            "金额": round(quantity * price, 2),
            "部门": random.choice(["市场部", "销售部", "产品部", "运营部"]),
            "负责人": random.choice(["张敏", "李然", "王磊", "陈晨"]),
        }
        data.append([base.get(header, f"{header}-{index:03d}") for header in header_list])
    return {"headers": header_list, "data": data, "formulas": "如包含数量和单价，可增加金额=数量*单价。"}


def normalize_excel_data(table, description, headers, rows):
    if not isinstance(table, dict):
        return _fallback_excel_data(description, headers, rows)
    header_list = table.get("headers")
    data = table.get("data")
    if not isinstance(header_list, list) or not header_list or not isinstance(data, list):
        return _fallback_excel_data(description, headers, rows)
    clean_headers = [safe_text(item, f"列{index + 1}") for index, item in enumerate(header_list)]
    clean_rows = []
    for row in data[:rows]:
        if not isinstance(row, list):
            continue
        padded = row[: len(clean_headers)] + [""] * max(0, len(clean_headers) - len(row))
        clean_rows.append(padded)
    if not clean_rows:
        return _fallback_excel_data(description, headers, rows)
    return {"headers": clean_headers, "data": clean_rows, "formulas": table.get("formulas") or table.get("notes") or ""}


def coerce_cell_value(value):
    if isinstance(value, str):
        stripped = value.replace(",", "").strip()
        try:
            return float(stripped) if "." in stripped else int(stripped)
        except ValueError:
            return value
    return value


def render_xlsx(description, headers, row_count, extra):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    system = (
        "你是 Excel 数据建模专家。只返回 JSON 对象，包含 headers 数组、data 二维数组、formulas 字符串。"
        "数据要符合真实业务语境，行数接近用户要求。"
    )
    user = f"表格描述：{description}\n列名要求：{headers}\n行数：{row_count}\n补充要求：{extra}"
    try:
        table = extract_json_block(ai_generate(system, user, 0.45, 6000), dict)
    except Exception:
        table = _fallback_excel_data(description, headers, row_count)
    table = normalize_excel_data(table, description, headers, row_count)

    wb = Workbook()
    ws = wb.active
    ws.title = "数据表"

    header_fill = PatternFill(start_color="172033", end_color="172033", fill_type="solid")
    header_font = Font(name="Microsoft YaHei", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10, color="172033")
    even_fill = PatternFill(start_color="F6F8FB", end_color="F6F8FB", fill_type="solid")
    total_fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")
    border = Border(
        left=Side(style="thin", color="D8DEE8"),
        right=Side(style="thin", color="D8DEE8"),
        top=Side(style="thin", color="D8DEE8"),
        bottom=Side(style="thin", color="D8DEE8"),
    )

    for col_index, header in enumerate(table["headers"], 1):
        cell = ws.cell(row=1, column=col_index, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for row_index, row in enumerate(table["data"], 2):
        for col_index, value in enumerate(row, 1):
            cell = ws.cell(row=row_index, column=col_index, value=coerce_cell_value(value))
            cell.font = body_font
            cell.alignment = Alignment(vertical="center")
            cell.border = border
            if row_index % 2 == 0:
                cell.fill = even_fill

    summary_row = len(table["data"]) + 2
    ws.cell(row=summary_row, column=1, value="汇总")
    ws.cell(row=summary_row, column=1).fill = total_fill
    ws.cell(row=summary_row, column=1).font = Font(name="Microsoft YaHei", bold=True, color="172033")
    for col_index in range(2, len(table["headers"]) + 1):
        values = [ws.cell(row=row_index, column=col_index).value for row_index in range(2, summary_row)]
        if values and all(isinstance(value, (int, float)) for value in values if value not in ("", None)):
            col = get_column_letter(col_index)
            ws.cell(row=summary_row, column=col_index, value=f"=SUM({col}2:{col}{summary_row - 1})")
            ws.cell(row=summary_row, column=col_index).fill = total_fill

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col_index in range(1, len(table["headers"]) + 1):
        max_len = 10
        for row_index in range(1, summary_row + 1):
            value = ws.cell(row=row_index, column=col_index).value
            max_len = max(max_len, len(str(value or "")))
        ws.column_dimensions[get_column_letter(col_index)].width = min(max_len + 4, 28)
    ws.row_dimensions[1].height = 24

    notes = wb.create_sheet("公式说明")
    notes["A1"] = "公式说明"
    notes["A1"].font = Font(name="Microsoft YaHei", size=14, bold=True, color="172033")
    notes["A2"] = str(table.get("formulas") or "当前工作簿包含筛选、冻结表头、隔行底色和可编辑数据。")
    notes["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    notes.column_dimensions["A"].width = 80

    filename = save_output("excel", "xlsx", wb.save)
    return filename, {"rows": len(table["data"]), "columns": len(table["headers"])}


@app.get("/")
def index():
    return send_file(BASE_DIR / "index.html")


@app.get("/api/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "model": AI_MODEL,
            "ai_configured": bool(AI_API_KEY),
            "time": datetime.now().isoformat(timespec="seconds"),
        }
    )


@app.post("/api/generate/ppt")
def generate_ppt():
    data = request.get_json(silent=True) or {}
    topic = safe_text(data.get("topic"), "")
    if not topic:
        return jsonify({"success": False, "error": "请输入 PPT 主题。"}), 400
    slides = validate_count(data.get("slides"), default=8, minimum=3, maximum=30)
    style = safe_text(data.get("style"), "Business Blue")
    extra = safe_text(data.get("extra"), "")
    try:
        filename, meta = render_pptx(topic, style, slides, extra)
    except Exception as exc:
        return jsonify({"success": False, "error": f"PPT 生成失败：{exc}"}), 500
    return build_json_response(filename, meta)


@app.post("/api/generate/word")
def generate_word():
    data = request.get_json(silent=True) or {}
    topic = safe_text(data.get("topic"), "")
    if not topic:
        return jsonify({"success": False, "error": "请输入文档主题。"}), 400
    doc_type = safe_text(data.get("doc_type"), "工作报告")
    word_count = validate_count(data.get("word_count"), default=1500, minimum=500, maximum=8000)
    requirements = safe_text(data.get("requirements"), "")
    try:
        filename, meta = render_docx(topic, doc_type, word_count, requirements)
    except Exception as exc:
        return jsonify({"success": False, "error": f"Word 生成失败：{exc}"}), 500
    return build_json_response(filename, meta)


@app.post("/api/generate/excel")
def generate_excel():
    data = request.get_json(silent=True) or {}
    description = safe_text(data.get("description"), "")
    if not description:
        return jsonify({"success": False, "error": "请输入表格描述。"}), 400
    headers = safe_text(data.get("headers"), "")
    row_count = validate_count(data.get("row_count"), default=30, minimum=10, maximum=500)
    extra = safe_text(data.get("extra"), "")
    try:
        filename, meta = render_xlsx(description, headers, row_count, extra)
    except Exception as exc:
        return jsonify({"success": False, "error": f"Excel 生成失败：{exc}"}), 500
    return build_json_response(filename, meta)


@app.get("/api/download/<path:filename>")
def download_file(filename):
    safe_name = secure_filename(filename)
    if safe_name != filename:
        return jsonify({"error": "文件不存在。"}), 404
    filepath = (Path(OUTPUT_DIR) / safe_name).resolve()
    output_root = Path(OUTPUT_DIR).resolve()
    if output_root not in filepath.parents or not filepath.exists():
        return jsonify({"error": "文件不存在。"}), 404
    return send_file(filepath, as_attachment=True, download_name=safe_name)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), debug=os.environ.get("FLASK_ENV") != "production")
