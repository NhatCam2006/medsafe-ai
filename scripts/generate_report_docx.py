"""Generate full ~25-page VKU DACS4 Word report (docs/BaoCao_DACS4_MedSafe_AI.docx) with 8 crisp 300-DPI figures."""

from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
ASSETS_DIR = DOCS_DIR / "report_assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
OUT_DOCX = DOCS_DIR / "BaoCao_DACS4_MedSafe_AI_v2.docx"

COLAB_CM_SRC = Path(
    r"C:\Users\LENOVO\.gemini\antigravity\brain\bcdcc132-6b76-4a36-9ae6-b0db68f5c6c5\.user_uploaded\media_1796036400200_2f3339f7.png"
)

plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

NAVY = "#1B365D"
TEAL = "#0F766E"


# ==============================================================================
# PART A: GENERATE 300-DPI FIGURES & UML DIAGRAMS
# ==============================================================================
def make_fig_usecase() -> Path:
    fig, ax = plt.subplots(figsize=(9.5, 4.6), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.8)
    ax.axis("off")

    # System boundary
    bnd = patches.Rectangle((2.5, 0.3), 7.1, 4.1, facecolor="#F8FAFC", edgecolor=NAVY, linewidth=1.5)
    ax.add_patch(bnd)
    ax.text(6.05, 4.18, "HỆ THỐNG MEDSAFE AI", ha="center", va="center",
            fontsize=10.5, fontweight="bold", color=NAVY)

    # Actor stick figure
    ax.add_patch(patches.Circle((1.1, 2.9), 0.24, facecolor="white", edgecolor=NAVY, lw=1.5))
    ax.plot([1.1, 1.1], [2.66, 1.95], color=NAVY, lw=1.5)
    ax.plot([0.75, 1.45], [2.42, 2.42], color=NAVY, lw=1.5)
    ax.plot([1.1, 0.82], [1.95, 1.45], color=NAVY, lw=1.5)
    ax.plot([1.1, 1.38], [1.95, 1.45], color=NAVY, lw=1.5)
    ax.text(1.1, 1.15, "Người dùng\n(Bệnh nhân / SV Dược)", ha="center", va="center",
            fontsize=8.5, fontweight="bold", color=NAVY)

    ucs = [
        (4.8, 3.55, "UC-01: Nhập danh sách / câu tự nhiên"),
        (4.8, 2.80, "UC-02: Xác nhận thuốc (\"Ý bạn là...?\")"),
        (4.8, 2.05, "UC-03: Kiểm tra trùng hoạt chất & DDI (+ ML)"),
        (4.8, 1.30, "UC-04: Xem dẫn chứng RAG & Diễn giải AI"),
        (4.8, 0.62, "UC-05: Quản lý lịch sử phiên cục bộ"),
    ]
    for cx, cy, label in ucs:
        el = patches.Ellipse((cx + 0.9, cy), 4.6, 0.52, facecolor="white", edgecolor=TEAL, lw=1.3)
        ax.add_patch(el)
        ax.text(cx + 0.9, cy, label, ha="center", va="center", fontsize=8.5, color="#0F172A")
        ax.plot([1.5, cx - 1.4], [2.4, cy], color="#475569", lw=1.0)

    out = ASSETS_DIR / "fig_usecase.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def make_fig_activity() -> Path:
    fig, ax = plt.subplots(figsize=(9.5, 4.3), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.3)
    ax.axis("off")

    def node(x, y, w, h, txt, fc="#FFFFFF", ec=NAVY):
        r = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.1",
                                   facecolor=fc, edgecolor=ec, lw=1.3)
        ax.add_patch(r)
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=8.0, color="#0F172A")

    def arr(x1, y1, x2, y2, lbl=""):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.2))
        if lbl:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.14, lbl, ha="center", va="center", fontsize=7.2, color=TEAL)

    ax.add_patch(patches.Circle((0.45, 3.25), 0.16, facecolor=NAVY))
    node(0.9, 2.95, 1.65, 0.6, "1. Nhập tên thuốc\nhoặc câu tiếng Việt", fc="#F0FDFA", ec=TEAL)
    node(2.9, 2.95, 1.75, 0.6, "2. Tách tên thuốc\n(Groq 20B / Fallback)")
    node(5.0, 2.95, 1.85, 0.6, "3. Tìm mờ RapidFuzz\ntrên 55,030 thuốc DAV")
    node(7.25, 2.95, 2.2, 0.6, "4. Hiện thẻ \"Ý bạn là...?\"\n& Người dùng xác nhận", fc="#FEF3C7", ec="#D97706")

    arr(0.61, 3.25, 0.88, 3.25)
    arr(2.58, 3.25, 2.88, 3.25)
    arr(4.68, 3.25, 4.98, 3.25)
    arr(6.88, 3.25, 7.22, 3.25)

    # Second row
    node(7.25, 1.35, 2.2, 0.65, "5. Kiểm tra SQLite:\nTrùng hoạt chất + DDInter")
    node(4.75, 1.35, 2.1, 0.65, "6. Nếu Unknown:\nTra dự đoán LightGBM")
    node(2.35, 1.35, 2.0, 0.65, "7. RAG SQLite FTS5\n& Groq 120B diễn giải")
    node(0.45, 1.35, 1.5, 0.65, "8. Hiển thị kết quả\n& Dẫn chứng", fc="#F0FDFA", ec=TEAL)

    arr(8.35, 2.92, 8.35, 2.02, "Bấm Xác nhận")
    arr(7.22, 1.68, 6.88, 1.68)
    arr(4.72, 1.68, 4.38, 1.68)
    arr(2.32, 1.68, 1.98, 1.68)

    ax.text(5.0, 4.0, "BIỂU ĐỒ HOẠT ĐỘNG QUY TRÌNH KIỂM TRA AN TOÀN THUỐC",
            ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)

    out = ASSETS_DIR / "fig_activity.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def make_fig_sequence() -> Path:
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.8)
    ax.axis("off")

    actors = [
        (0.9, "Người dùng"),
        (2.9, "React UI"),
        (5.0, "FastAPI API"),
        (7.1, "SQLite DB"),
        (9.0, "Groq LLM"),
    ]
    for x, name in actors:
        r = patches.Rectangle((x - 0.72, 4.05), 1.44, 0.42, facecolor=NAVY, edgecolor=NAVY)
        ax.add_patch(r)
        ax.text(x, 4.26, name, ha="center", va="center", fontsize=8.2, fontweight="bold", color="white")
        ax.plot([x, x], [4.05, 0.35], color="#94A3B8", lw=1.0, linestyle="--")

    msgs = [
        (0.9, 2.9, 3.70, "1. Nhập câu tự nhiên"),
        (2.9, 5.0, 3.40, "2. POST /api/resolve"),
        (5.0, 9.0, 3.10, "3. Tách tên thuốc (gpt-oss-20b)"),
        (5.0, 7.1, 2.80, "4. RapidFuzz tìm trên 55,030 DAV"),
        (5.0, 2.9, 2.50, "5. Trả danh sách ứng viên"),
        (0.9, 2.9, 2.20, "6. Chọn & bấm Xác nhận"),
        (2.9, 5.0, 1.90, "7. POST /api/analyze"),
        (5.0, 7.1, 1.60, "8. Kiểm tra trùng + DDInter + LightGBM + FTS5"),
        (5.0, 9.0, 1.25, "9. Diễn giải tiếng Việt (gpt-oss-120b)"),
        (5.0, 2.9, 0.90, "10. Trả kết quả + dẫn chứng"),
        (2.9, 0.9, 0.60, "11. Hiển thị giao diện kết quả"),
    ]
    for x1, x2, y, txt in msgs:
        ax.annotate("", xy=(x2, y), xytext=(x1, y),
                    arrowprops=dict(arrowstyle="-|>", color=TEAL if x1 > x2 else NAVY, lw=1.1))
        ax.text((x1 + x2) / 2, y + 0.08, txt, ha="center", va="bottom", fontsize=7.2, color="#1E293B")

    ax.text(5.0, 4.65, "BIỂU ĐỒ TUẦN TỰ XỬ LÝ 4 PHA CỦA MEDSAFE AI",
            ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)

    out = ASSETS_DIR / "fig_sequence.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def make_fig1_architecture() -> Path:
    fig, ax = plt.subplots(figsize=(10, 4.4), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.4)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fc="#FFFFFF", ec=NAVY, tc=NAVY):
        rect = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.08",
            facecolor=fc, edgecolor=ec, linewidth=1.4
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center",
                fontsize=9.5, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center",
                fontsize=7.6, color="#334155")

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.4, shrinkA=2, shrinkB=2))

    box(0.2, 2.55, 1.55, 1.25, "Người dùng\n(React + Vite)", "Nhập danh sách /\ncâu tự nhiên tiếng Việt", fc="#F0FDFA", ec=TEAL, tc=TEAL)
    box(2.15, 2.55, 1.75, 1.25, "Pha 1: Chuẩn hóa", "Groq 20B tách tên +\nRapidFuzz trên 55,030 DAV")
    box(4.3, 2.55, 1.85, 1.25, "Pha 2: Kiểm tra lỗi", "Trùng hoạt chất + DDInter\n+ LightGBM (29,813 Unknown)")
    box(6.55, 2.55, 1.55, 1.25, "Pha 3: RAG", "SQLite FTS5\nopenFDA (127 đoạn)")
    box(8.45, 2.55, 1.35, 1.25, "Pha 4: Diễn giải", "Groq 120B\n(Fallback offline)", fc="#F0FDFA", ec=TEAL, tc=TEAL)

    arrow(1.78, 3.18, 2.12, 3.18)
    arrow(3.93, 3.18, 4.27, 3.18)
    arrow(6.18, 3.18, 6.52, 3.18)
    arrow(8.13, 3.18, 8.42, 3.18)

    db_rect = patches.FancyBboxPatch(
        (2.15, 0.45), 5.95, 1.3, boxstyle="round,pad=0.06,rounding_size=0.08",
        facecolor="#F1F5F9", edgecolor=NAVY, linewidth=1.4, linestyle="--"
    )
    ax.add_patch(db_rect)
    ax.text(5.12, 1.42, "CƠ SỞ DỮ LIỆU OFFLINE-FIRST (data/medsafe.db — SQLite)",
            ha="center", va="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax.text(
        5.12, 0.88,
        "vn_drugs (55,030)  |  ddinter_drugs (1,939)  |  ddinter_pairs (160,235)\n"
        "ingredient_alias (1,110)  |  ddi_predictions (29,813)  |  rag_chunks + rag_fts (127)",
        ha="center", va="center", fontsize=7.8, color="#334155"
    )

    for cx in [3.02, 5.22, 7.32]:
        ax.annotate("", xy=(cx, 2.52), xytext=(cx, 1.78),
                    arrowprops=dict(arrowstyle="<->", color=TEAL, lw=1.2))

    ax.text(5.0, 4.15, "KIẾN TRÚC 4 PHA OFFLINE-FIRST CỦA MEDSAFE AI",
            ha="center", va="center", fontsize=11, fontweight="bold", color=NAVY)

    out = ASSETS_DIR / "fig1_architecture.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def make_fig2_erd() -> Path:
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.8)
    ax.axis("off")

    def table_box(x, y, w, h, title, cols):
        rect = patches.Rectangle((x, y), w, h, facecolor="white", edgecolor=NAVY, linewidth=1.2)
        ax.add_patch(rect)
        hdr = patches.Rectangle((x, y + h - 0.36), w, 0.36, facecolor=NAVY, edgecolor=NAVY)
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="center",
                fontsize=8.5, fontweight="bold", color="white")
        ax.text(x + 0.1, y + h - 0.48, "\n".join(cols), ha="left", va="top",
                fontsize=7.3, color="#1E293B", linespacing=1.35)

    table_box(0.25, 2.6, 2.8, 1.75, "vn_drugs (55,030)", [
        "PK  id (INTEGER)",
        "    so_dang_ky, ten_thuoc_short",
        "    ten_thuoc_ascii (INDEX)",
        "    is_het_han, is_herbal",
        "    ingredients_clean (JSON)"
    ])
    table_box(3.55, 2.6, 2.8, 1.75, "ingredient_alias (1,110)", [
        "PK  vn_name_norm (TEXT)",
        "    ddinter_drug_name",
        "FK  ddinter_id",
        "    match_method"
    ])
    table_box(6.95, 2.6, 2.8, 1.75, "ddinter_drugs (1,939)", [
        "PK  ddinter_id (TEXT)",
        "    drug_name",
        "    drug_name_norm (INDEX)"
    ])

    table_box(0.25, 0.3, 2.9, 1.65, "rag_chunks & rag_fts (127)", [
        "PK  id (INTEGER)",
        "    source (openFDA / qd5948)",
        "    ingredient_norm (INDEX)",
        "    section, content (FTS5)"
    ])
    table_box(3.55, 0.3, 2.85, 1.65, "ddinter_pairs (160,235)", [
        "PK  id_a, id_b (TEXT)",
        "    drug_a, drug_b",
        "    level (Major/Mod/Min/Unk)"
    ])
    table_box(6.9, 0.3, 2.85, 1.65, "ddi_predictions (29,813)", [
        "PK  id_a, id_b (TEXT)",
        "    pred_level, confidence",
        "    prob_minor/moderate/major",
        "    model_name (LightGBM)"
    ])

    for x1, y1, x2, y2 in [
        (3.05, 3.45, 3.55, 3.45),
        (6.35, 3.45, 6.95, 3.45),
        (8.35, 2.6, 4.95, 1.95),
        (6.4, 1.1, 6.9, 1.1),
    ]:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.2))

    ax.text(5.0, 4.6, "SƠ ĐỒ CƠ SỞ DỮ LIỆU SQLITE (data/medsafe.db)",
            ha="center", va="center", fontsize=11, fontweight="bold", color=NAVY)

    out = ASSETS_DIR / "fig2_erd.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def make_fig3_distribution() -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 3.8), dpi=300)

    cats1 = ["Moderate", "Unknown", "Major", "Minor"]
    vals1 = [96675, 29813, 26914, 6833]
    cols1 = ["#D97706", "#64748B", "#DC2626", TEAL]
    bars1 = ax1.bar(cats1, vals1, color=cols1, width=0.58)
    ax1.set_title("Phân bố 160,235 cặp DDInter 2.0", fontsize=10, fontweight="bold", color=NAVY)
    ax1.set_ylabel("Số cặp tương tác", fontsize=9)
    ax1.set_ylim(0, 112000)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    for b in bars1:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 2000,
                 f"{int(b.get_height()):,}", ha="center", va="bottom", fontsize=8)

    cats2 = ["Moderate", "Minor", "Major"]
    vals2 = [22675, 4686, 2452]
    cols2 = ["#D97706", TEAL, "#DC2626"]
    bars2 = ax2.bar(cats2, vals2, color=cols2, width=0.5)
    ax2.set_title("Dự đoán LightGBM cho 29,813 cặp Unknown", fontsize=10, fontweight="bold", color=NAVY)
    ax2.set_ylabel("Số cặp dự đoán", fontsize=9)
    ax2.set_ylim(0, 26500)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    for b in bars2:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 500,
                 f"{int(b.get_height()):,}", ha="center", va="bottom", fontsize=8)

    out = ASSETS_DIR / "fig3_data_distribution.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def make_fig4_benchmark() -> Path:
    metrics = ["Macro-F1", "Accuracy", "Major Recall", "ROC-AUC"]
    mlp = [0.2394, 0.2831, 0.9324, 0.5700]
    gnn = [0.6328, 0.7356, 0.7327, 0.8794]
    lgb = [0.8221, 0.8886, 0.8521, 0.9620]

    x = np.arange(len(metrics))
    w = 0.25
    fig, ax = plt.subplots(figsize=(9.2, 4.0), dpi=300)
    b1 = ax.bar(x - w, mlp, w, label="MLP (SMILES only)", color="#94A3B8")
    b2 = ax.bar(x, gnn, w, label="GNN (GraphSAGE)", color="#3B82F6")
    b3 = ax.bar(x + w, lgb, w, label="LightGBM (Graph + Chem)", color=TEAL)

    ax.set_title("So sánh hiệu năng 3 mô hình trên tập Test (19,564 cặp)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(metrics, fontsize=9.5, fontweight="bold")
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Điểm số (0 - 1)", fontsize=9)
    ax.legend(frameon=True, fontsize=8.5, loc="upper left")
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    for bars in (b1, b2, b3):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.015,
                    f"{b.get_height():.2f}", ha="center", va="bottom", fontsize=7.5)

    out = ASSETS_DIR / "fig4_ml_benchmark.png"
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


# ==============================================================================
# PART B: DOCX HELPERS
# ==============================================================================
def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=80, bottom=80, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color="CBD5E1"):
    tblPr = table._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    ))


def add_page_number_field(run):
    for xml in [
        r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"),
        r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"),
    ]:
        run._r.append(parse_xml(xml))


def add_toc_field(doc: Document):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run()
    r._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w")))
    r._r.append(parse_xml(r'<w:instrText %s xml:space="preserve"> TOC \o "1-3" \h \z \u </w:instrText>' % nsdecls("w")))
    r._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w")))
    r_hint = p.add_run("(Nhấp chuột phải → Update Field trong Microsoft Word để cập nhật số trang Mục lục tự động)")
    r_hint.italic = True
    r_hint.font.size = Pt(11)
    r_hint.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    p.add_run()._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w")))


def add_body(doc: Document, text: str, bold_prefix: str = "", indent: bool = True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(5)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.85)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
    p.add_run(text)
    return p


def add_bullet(doc: Document, bold_prefix: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
    p.add_run(text)
    return p


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], caption: str):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)

    hdr_row = table.rows[0]
    hdr_row._tr.get_or_add_trPr().append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        set_cell_shading(cell, "1B365D")
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(11)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for i, row_data in enumerate(rows):
        row = table.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            if i % 2 == 1:
                set_cell_shading(cell, "F4F6F9")
            set_cell_margins(cell, top=65, bottom=65, left=105, right=105)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(val)
            r.font.size = Pt(11)

    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_before = Pt(4)
    cp.paragraph_format.space_after = Pt(10)
    cr = cp.add_run(caption)
    cr.italic = True
    cr.font.size = Pt(11.5)
    cr.font.color.rgb = RGBColor(0x47, 0x55, 0x69)


def add_figure(doc: Document, img_path: Path, caption: str, width_in: float = 6.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.add_run().add_picture(str(img_path), width=Inches(width_in))

    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(10)
    cr = cp.add_run(caption)
    cr.italic = True
    cr.font.size = Pt(11.5)
    cr.font.color.rgb = RGBColor(0x47, 0x55, 0x69)


def add_screenshot_box(doc: Document, title: str, prompt_text: str, caption: str):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="94A3B8")
    cell = tbl.rows[0].cells[0]
    set_cell_shading(cell, "F8FAFC")
    set_cell_margins(cell, top=320, bottom=320, left=220, right=220)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run(f"[CHÈN ẢNH CHỤP MÀN HÌNH DEMO: {title}]\n")
    r1.bold = True
    r1.font.size = Pt(11.5)
    r1.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    r2 = p.add_run(f"Câu nhập test trên web: \"{prompt_text}\"")
    r2.italic = True
    r2.font.size = Pt(11)
    r2.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_before = Pt(4)
    cp.paragraph_format.space_after = Pt(10)
    cr = cp.add_run(caption)
    cr.italic = True
    cr.font.size = Pt(11.5)
    cr.font.color.rgb = RGBColor(0x47, 0x55, 0x69)


def build_cover_page(doc: Document, role_label: str):
    for text, size, bold, space in [
        ("TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN", 14, True, 2),
        ("VÀ TRUYỀN THÔNG VIỆT - HÀN", 14, True, 4),
        ("KHOA KHOA HỌC MÁY TÍNH", 14, True, 36),
        ("BÁO CÁO ĐỒ ÁN CƠ SỞ 4", 22, True, 24),
        ("TÊN ĐỀ TÀI:", 13, True, 8),
        (
            "XÂY DỰNG HỆ THỐNG TRỢ LÝ KIỂM TRA AN TOÀN SỬ DỤNG THUỐC TẠI VIỆT NAM "
            "KẾT HỢP HỌC MÁY DỰ ĐOÁN MỨC ĐỘ TƯƠNG TÁC VÀ RAG (MEDSAFE AI)",
            15,
            True,
            44,
        ),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(space)
        r = p.add_run(text)
        r.bold = bold
        r.font.size = Pt(size)
        if size >= 15:
            r.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)

    for lbl, val in [
        ("Sinh viên thực hiện: ", "Đinh Nhật Cảm — 24ITE019"),
        ("                    ", "Nguyễn Xuân Phát — 24IT199"),
        (f"{role_label}: ", "ThS. Lương Khánh Tý"),
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(2.8)
        p.paragraph_format.space_after = Pt(6)
        r1 = p.add_run(lbl)
        r1.bold = True
        r1.font.size = Pt(13)
        r2 = p.add_run(val)
        r2.font.size = Pt(13)

    p_loc = doc.add_paragraph()
    p_loc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_loc.paragraph_format.space_before = Pt(64)
    rl = p_loc.add_run("Đà Nẵng, tháng 11 năm 2026")
    rl.bold = True
    rl.font.size = Pt(13)
    doc.add_page_break()


# ==============================================================================
# PART C: MAIN REPORT ASSEMBLY (~25 PAGES)
# ==============================================================================
def main() -> None:
    fig_uc = make_fig_usecase()
    fig_act = make_fig_activity()
    fig_seq = make_fig_sequence()
    fig_arch = make_fig1_architecture()
    fig_erd = make_fig2_erd()
    fig_dist = make_fig3_distribution()
    fig_bench = make_fig4_benchmark()
    fig_cm = ASSETS_DIR / "fig5_confusion_matrices.png"
    if COLAB_CM_SRC.exists():
        shutil.copy(COLAB_CM_SRC, fig_cm)

    doc = Document()

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.different_first_page_header_footer = True

    hdr = sec.header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hdr.add_run("BÁO CÁO ĐỒ ÁN CƠ SỞ 4 — MEDSAFE AI")
    hr.font.size = Pt(10)
    hr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    ftr = sec.footer.paragraphs[0]
    ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = ftr.add_run("Trang ")
    fr.font.size = Pt(10)
    add_page_number_field(ftr.add_run())

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")

    for h_name, sz, sb, sa in [
        ("Heading 1", 15, 14, 8),
        ("Heading 2", 13.5, 10, 5),
        ("Heading 3", 13, 8, 4),
    ]:
        st = doc.styles[h_name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(sz)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.keep_with_next = True

    # 1. Covers
    build_cover_page(doc, "Giảng viên học phần")
    build_cover_page(doc, "Giảng viên hướng dẫn")

    # 2. Lời cảm ơn
    doc.add_heading("LỜI CẢM ƠN", level=1)
    add_body(
        doc,
        "Lời đầu tiên, nhóm chúng em xin gửi lời cảm ơn chân thành tới các Thầy Cô giáo cùng cán bộ Khoa Khoa học Máy tính – "
        "Trường Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn đã tạo điều kiện thuận lợi về môi trường học tập và nghiên cứu "
        "để chúng em hoàn thành Đồ án Cơ sở 4."
    )
    add_body(
        doc,
        "Đặc biệt, chúng em xin bày tỏ lòng biết ơn sâu sắc tới ThS. Lương Khánh Tý – giảng viên hướng dẫn đã tận tình định hướng, "
        "góp ý chuyên môn và hỗ trợ nhóm trong suốt quá trình thiết kế kiến trúc, kiểm toán dữ liệu và hoàn thiện hệ thống MedSafe AI."
    )
    add_body(
        doc,
        "Mặc dù đã nỗ lực hoàn thiện sản phẩm và kiểm chứng kỹ lưỡng, báo cáo vẫn khó tránh khỏi những hạn chế nhất định do giới hạn về thời gian và dữ liệu. "
        "Nhóm rất mong nhận được ý kiến đóng góp của Quý Thầy Cô để tiếp tục hoàn thiện hệ thống."
    )
    doc.add_page_break()

    # 3. Nhận xét GVHD
    doc.add_heading("NHẬN XÉT CỦA GIẢNG VIÊN HƯỚNG DẪN", level=1)
    for _ in range(12):
        p = doc.add_paragraph("." * 95)
        p.paragraph_format.space_after = Pt(10)
    doc.add_page_break()

    # 4. Mục lục + Danh mục
    doc.add_heading("MỤC LỤC", level=1)
    add_toc_field(doc)
    doc.add_page_break()

    doc.add_heading("DANH MỤC HÌNH ẢNH", level=1)
    for fig_line in [
        "Hình 1: Biểu đồ Use Case tổng quát hệ thống MedSafe AI",
        "Hình 2: Biểu đồ hoạt động quy trình kiểm tra an toàn thuốc",
        "Hình 3: Biểu đồ tuần tự xử lý 4 pha của MedSafe AI",
        "Hình 4: Kiến trúc 4 pha Offline-first của hệ thống MedSafe AI",
        "Hình 5: Sơ đồ cơ sở dữ liệu SQLite (data/medsafe.db)",
        "Hình 6: Phân bố nhãn DDInter 2.0 và kết quả dự đoán LightGBM cho 29,813 cặp Unknown",
        "Hình 7: Biểu đồ so sánh các chỉ số đánh giá giữa MLP, GraphSAGE và LightGBM",
        "Hình 8: Ma trận nhầm lẫn chuẩn hóa trên tập Test của 3 mô hình",
        "Hình 9 – 12: Ảnh chụp màn hình giao diện thực tế các ca kiểm thử trên MedSafe AI",
    ]:
        add_body(doc, fig_line, indent=False)
    doc.add_page_break()

    doc.add_heading("DANH MỤC TỪ VIẾT TẮT", level=1)
    add_styled_table(
        doc,
        ["STT", "Từ viết tắt", "Cụm từ đầy đủ"],
        [
            ["1", "DDI", "Drug-Drug Interaction (Tương tác thuốc - thuốc)"],
            ["2", "DAV", "Drug Administration of Vietnam (Cục Quản lý Dược Việt Nam)"],
            ["3", "RAG", "Retrieval-Augmented Generation (Sinh văn bản tăng cường truy xuất)"],
            ["4", "LLM", "Large Language Model (Mô hình ngôn ngữ lớn)"],
            ["5", "ML", "Machine Learning (Học máy)"],
            ["6", "GNN", "Graph Neural Network (Mạng nơ-ron đồ thị)"],
            ["7", "SMILES", "Simplified Molecular-Input Line-Entry System"],
            ["8", "FTS5", "Full-Text Search version 5 (SQLite)"],
            ["9", "API", "Application Programming Interface"],
            ["10", "UI / UX", "User Interface / User Experience"],
        ],
        "Bảng 1: Danh mục các từ viết tắt sử dụng trong báo cáo",
    )
    doc.add_page_break()

    # 5. PHẦN MỞ ĐẦU
    doc.add_heading("PHẦN MỞ ĐẦU", level=1)
    doc.add_heading("1. Giới thiệu đề tài", level=2)
    add_body(
        doc,
        "Tại Việt Nam, thói quen tự mua thuốc không kê đơn và dùng đồng thời nhiều loại biệt dược (như Panadol Extra, Decolgen, Tiffy, Hapacol), "
        "kết hợp với thuốc điều trị bệnh mạn tính (Warfarin, Simvastatin, Co-Amlessa) hoặc các sản phẩm Đông dược (Hoạt huyết dưỡng não, Hoạt huyết nhất nhất) diễn ra rất phổ biến. "
        "Khi người dùng không kiểm tra chéo thành phần hoạt chất, hai rủi ro lớn dễ xảy ra là trùng hoạt chất gây quá liều (điển hình là Paracetamol/Acetaminophen gây tổn thương gan) và tương tác thuốc bất lợi."
    )
    add_body(
        doc,
        "Các công cụ tra cứu quốc tế như Drugs.com hay DDInter 2.0 tuy có dữ liệu lâm sàng phong phú nhưng không hỗ trợ tra cứu theo tên biệt dược Việt Nam, "
        "không xử lý tiếng Việt gõ sai chính tả hoặc thiếu dấu, và cũng không kết nối với danh mục thuốc cấp phép trong nước. Ngược lại, việc hỏi trực tiếp các chatbot AI phổ thông tiềm ẩn rủi ro ảo giác y khoa (tự suy đoán tương tác hoặc bỏ sót thành phần ẩn)."
    )
    add_body(
        doc,
        "Xuất phát từ thực tế đó, nhóm thực hiện đề tài MedSafe AI — hệ thống trợ lý kiểm tra an toàn sử dụng thuốc cho thị trường Việt Nam theo kiến trúc Offline-first "
        "(kiểm tra xác định cục bộ trước, diễn giải AI có trích dẫn sau), đồng thời ứng dụng Học máy (LightGBM) ước lượng tham khảo mức độ cho 29,813 cặp tương tác chưa phân bậc (Unknown) trong DDInter 2.0."
    )

    doc.add_heading("2. Mục tiêu của đề tài", level=2)
    add_bullet(doc, "Bản địa hóa dữ liệu thuốc Việt Nam: ", "Chuẩn hóa 55,030 thuốc cấp phép từ Cục Quản lý Dược (DAV), hỗ trợ tìm kiếm mờ tiếng Việt không dấu/sai chính tả và bước xác nhận \"Ý bạn là...?\".")
    add_bullet(doc, "Kiểm tra an toàn xác định 100% cục bộ (SQLite): ", "Phát hiện trùng hoạt chất, đối chiếu 160,235 cặp tương tác DDInter 2.0, trích xuất dược liệu có mặt trong DDInter và cảnh báo minh bạch nhóm Đông dược/thiếu dữ liệu.")
    add_bullet(doc, "Thực nghiệm Học máy dự đoán cặp Unknown: ", "So sánh MLP, GraphSAGE (GNN) và LightGBM trên 130,422 cặp có nhãn (không rò rỉ dữ liệu) để ước lượng tham khảo mức độ cho 29,813 cặp Unknown.")
    add_bullet(doc, "RAG & Diễn giải tiếng Việt có kiểm soát: ", "Truy xuất dẫn chứng openFDA qua SQLite FTS5 và dùng Groq LLM trích xuất câu tự nhiên + diễn giải bám sát nguồn (không chẩn đoán, không kê đơn).")

    doc.add_heading("3. Nội dung và kế hoạch thực hiện", level=2)
    add_styled_table(
        doc,
        ["Giai đoạn", "Nội dung công việc chính", "Kết quả đầu ra"],
        [
            ["1. Khảo sát & Dữ liệu", "Thu thập, làm sạch 55,030 thuốc DAV, 160,235 cặp DDInter, 1,110 alias và chỉ mục openFDA.", "data/medsafe.db (SQLite)"],
            ["2. Thực nghiệm ML", "Kéo SMILES từ PubChem, so sánh MLP vs GraphSAGE vs LightGBM trên Google Colab.", "29,813 dự đoán Unknown"],
            ["3. Xây dựng Backend", "Phát triển FastAPI REST API 4 pha (Resolve, Check, RAG, Groq LLM + Fallback).", "backend/app/"],
            ["4. Xây dựng Frontend", "Thiết kế giao diện React + Vite chuẩn y khoa sáng, animation tách-ghép viên thuốc.", "frontend/src/"],
            ["5. Kiểm toán & Kiểm thử", "Kiểm toán chéo dữ liệu thực tế, vá lỗi phân loại Đông dược và chạy 10 test pytest.", "10/10 test đạt"],
        ],
        "Bảng 2: Kế hoạch và tiến độ thực hiện đồ án",
    )

    doc.add_heading("4. Đóng góp của đề tài", level=2)
    add_bullet(doc, "Bắc cầu biệt dược Việt Nam sang chuẩn quốc tế: ", "Xử lý được cả tương tác Đông–Tây y (như Hoạt huyết dưỡng não chứa Ginkgo biloba × Warfarin mức Moderate).")
    add_bullet(doc, "Kiến trúc chống ảo giác y khoa: ", "Toàn bộ logic kiểm tra chạy xác định tại SQLite; AI chỉ trích xuất tên thô (có bước user xác nhận) và diễn giải bám sát nguồn dẫn chứng.")
    add_bullet(doc, "Lấp khoảng trống 29,813 cặp Unknown có kiểm chứng: ", "Chứng minh thực nghiệm LightGBM (ROC-AUC 0.9620, Macro-F1 0.8221) vượt trội MLP và GraphSAGE.")

    doc.add_heading("5. Bố cục báo cáo", level=2)
    add_body(doc, "Báo cáo gồm 3 chương chính: Chương 1 trình bày cơ sở lý thuyết và công nghệ; Chương 2 trình bày phân tích, thiết kế hệ thống và bài toán Học máy; Chương 3 trình bày cài đặt, kết quả thực nghiệm, giao diện và kiểm thử; cuối cùng là Kết luận và Hướng phát triển.")

    # 6. CHƯƠNG 1
    doc.add_heading("CHƯƠNG 1. CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ ÁP DỤNG", level=1)
    doc.add_heading("1.1. Tổng quan bài toán tương tác thuốc (DDI) và bối cảnh Việt Nam", level=2)
    add_body(
        doc,
        "Tương tác thuốc (Drug-Drug Interaction — DDI) xảy ra khi hai hoặc nhiều thuốc dùng chung làm thay đổi hiệu quả điều trị hoặc làm tăng độc tính của nhau. "
        "Cơ sở dữ liệu DDInter 2.0 phân loại mức độ nghiêm trọng của tương tác thành 4 nhóm: Major (nghiêm trọng, cần tránh hoặc theo dõi chặt chẽ), "
        "Moderate (trung bình, cần thận trọng), Minor (nhẹ) và Unknown (đã ghi nhận có tương tác nhưng chưa có đủ bằng chứng lâm sàng để xếp bậc)."
    )
    add_body(
        doc,
        "Tại Việt Nam, người bệnh thường tiếp cận thuốc qua tên biệt dược (ví dụ Panadol Extra, Decolgen ND, Co-Amlessa) thay vì tên hoạt chất gốc. "
        "Do đó, một hệ thống hỗ trợ an toàn thuốc thực tế cần ánh xạ chính xác từ biệt dược Việt Nam sang hoạt chất chuẩn quốc tế trước khi đối chiếu tương tác."
    )

    doc.add_heading("1.2. Chuẩn hóa chuỗi tiếng Việt và Tìm kiếm mờ (RapidFuzz)", level=2)
    add_body(
        doc,
        "Người dùng thường nhập tên thuốc không dấu hoặc sai chính tả (ví dụ \"hoat huyet nhat\" thay vì \"Hoạt huyết nhất nhất\"). "
        "Hệ thống áp dụng chuẩn hóa Unicode NFD để tách và loại bỏ dấu thanh tiếng Việt, chuyển chữ \"đ/Đ\" thành \"d\", đưa về chữ thường ASCII. "
        "Sau đó, thuật toán RapidFuzz WRatio tính độ tương đồng chuỗi để gợi ý các ứng viên gần nhất cho người dùng xác nhận."
    )

    doc.add_heading("1.3. Cơ sở dữ liệu nhúng SQLite và Tìm kiếm toàn văn (FTS5)", level=2)
    add_body(
        doc,
        "SQLite là hệ quản trị cơ sở dữ liệu quan hệ nhúng dạng tệp đơn, không cần tiến trình máy chủ riêng, phù hợp cho kiến trúc Offline-first. "
        "Ngoài các bảng quan hệ thông thường với chỉ mục B-Tree, hệ thống sử dụng mở rộng FTS5 (Full-Text Search) trên bảng rag_fts để truy xuất nhanh các đoạn cảnh báo dược lý từ openFDA."
    )

    doc.add_heading("1.4. Học máy dự đoán mức độ tương tác thuốc", level=2)
    add_body(
        doc,
        "Mạng lưới tương tác thuốc có thể biểu diễn thành một đồ thị, trong đó mỗi đỉnh là một hoạt chất (1,939 đỉnh) và mỗi cạnh là một cặp tương tác (160,235 cạnh). "
        "Để mô hình hiểu được cấu trúc hóa học, chuỗi SMILES của từng hoạt chất được thư viện RDKit chuyển thành vector đặc trưng phân tử Morgan Fingerprint (512 bit)."
    )
    add_body(
        doc,
        "Nhóm đối chứng 3 hướng tiếp cận đại diện cho 3 mức thông tin tăng dần: "
        "(1) MLP chỉ nhìn cấu trúc hóa học của riêng hai chất; "
        "(2) GraphSAGE (GNN) cho phép mỗi hoạt chất tổng hợp thông tin từ các hoạt chất lân cận trên đồ thị; "
        "(3) LightGBM kết hợp cả đặc trưng hóa học (độ tương đồng Tanimoto, nén chiều SVD) lẫn đặc trưng thống kê đồ thị (bậc đỉnh, số bạn chung, chỉ số Jaccard, Adamic-Adar và phân bố mức độ tương tác trên từng đỉnh)."
    )

    doc.add_heading("1.5. Kiến trúc RAG và Mô hình ngôn ngữ lớn (Groq)", level=2)
    add_body(
        doc,
        "RAG (Retrieval-Augmented Generation) kết hợp truy xuất tài liệu y khoa thực tế trước khi đưa vào mô hình ngôn ngữ lớn để diễn giải, giúp giảm thiểu tối đa hiện tượng bịa đặt thông tin. "
        "Hệ thống sử dụng Groq API với hai mô hình: openai/gpt-oss-20b (nhẹ, nhanh, chế độ JSON) cho bước tách tên thuốc từ câu tự nhiên, và openai/gpt-oss-120b cho bước viết giải thích tiếng Việt."
    )

    doc.add_heading("1.6. Công nghệ và thư viện phát triển hệ thống", level=2)
    add_styled_table(
        doc,
        ["Thành phần", "Công nghệ / Thư viện", "Vai trò trong hệ thống"],
        [
            ["Backend API", "Python 3.11, FastAPI, Pydantic, httpx", "Xử lý REST API 4 pha, kiểm định dữ liệu, gọi Groq API có timeout."],
            ["Tìm kiếm & CSDL", "SQLite 3 (WAL, FTS5), RapidFuzz", "Lưu trữ offline 55k thuốc, 160k DDI, 29k ML, 127 RAG."],
            ["Học máy (Colab)", "LightGBM, PyTorch Geometric, RDKit, scikit-learn", "Trích xuất Morgan Fingerprint, huấn luyện & đánh giá MLP, GNN, LightGBM."],
            ["Frontend Web", "React 18, Vite 6, react-markdown, lucide-react", "Giao diện hội thoại y khoa sáng, animation thuốc, quản lý phiên."],
            ["Kiểm thử", "pytest, FastAPI TestClient", "Kiểm thử tự động 10 kịch bản API đầu cuối."],
        ],
        "Bảng 3: Tổng hợp công nghệ và thư viện sử dụng trong MedSafe AI",
    )

    # 7. CHƯƠNG 2
    doc.add_heading("CHƯƠNG 2. PHÂN TÍCH, THIẾT KẾ HỆ THỐNG VÀ MÔ HÌNH HỌC MÁY", level=1)
    doc.add_heading("2.1. Phân tích yêu cầu và ranh giới an toàn y khoa", level=2)
    add_bullet(doc, "Yêu cầu chức năng: ", "Hỗ trợ nhập danh sách thuốc hoặc câu tiếng Việt tự nhiên; gợi ý và xác nhận đúng biệt dược; phát hiện trùng hoạt chất; tra cứu DDI; hiển thị ước lượng LightGBM cho cặp Unknown; trích xuất dẫn chứng RAG và diễn giải tiếng Việt.")
    add_bullet(doc, "Yêu cầu phi chức năng: ", "Hoạt động ổn định kể cả khi mất mạng (trừ bước gọi LLM, có fallback cục bộ); thời gian phản hồi tra cứu cục bộ dưới 1 giây; có nút Dừng hủy yêu cầu đang chạy.")
    add_bullet(doc, "Ranh giới an toàn: ", "Tuyệt đối không chẩn đoán bệnh, không kê đơn và không khuyên người dùng tự ý ngưng hoặc thay đổi liều thuốc.")

    doc.add_heading("2.2. Biểu đồ và Đặc tả Use Case", level=2)
    add_figure(doc, fig_uc, "Hình 1: Biểu đồ Use Case tổng quát hệ thống MedSafe AI", width_in=5.8)
    add_styled_table(
        doc,
        ["Mã UC", "Tên Use Case", "Tác nhân", "Mô tả ngắn"],
        [
            ["UC-01", "Nhập & Trích xuất tên thuốc", "Người dùng", "Nhập câu tự nhiên hoặc danh sách; tách tên thuốc bằng Groq/fallback."],
            ["UC-02", "Xác nhận thuốc (\"Ý bạn là...?\")", "Người dùng", "Chọn đúng biệt dược/biến thể từ danh sách DAV gợi ý."],
            ["UC-03", "Kiểm tra trùng & DDI (+ ML)", "Hệ thống", "Chạy kiểm tra xác định trên SQLite và gắn nhãn LightGBM cho Unknown."],
            ["UC-04", "Xem dẫn chứng RAG & Diễn giải", "Hệ thống", "Truy xuất openFDA FTS5 và sinh giải thích tiếng Việt."],
            ["UC-05", "Quản lý lịch sử phiên", "Người dùng", "Tạo phiên mới, chuyển đổi hoặc xóa phiên lưu cục bộ."],
        ],
        "Bảng 4: Danh sách các Use Case của hệ thống",
    )

    # 4 Use Case specs
    for tbl_no, uc_id, uc_name, actor, desc, main_flow, alt_flow in [
        ("Bảng 5", "UC-01", "Nhập & Trích xuất tên thuốc", "Người dùng",
         "Người dùng nhập danh sách thuốc hoặc câu mô tả tự nhiên bằng tiếng Việt.",
         "1. Nhập nội dung và nhấn Gửi.\n2. Hệ thống gửi POST /api/resolve.\n3. Groq 20B tách tên thuốc giữ nguyên văn.\n4. RapidFuzz tìm ứng viên trên 55,030 thuốc DAV.",
         "Nếu Groq lỗi/timeout (10s), hệ thống tự tách theo dấu phẩy/xuống dòng. Nếu không thấy tên thuốc, báo nhắc người dùng nhập rõ hơn."),
        ("Bảng 6", "UC-02", "Xác nhận thuốc (\"Ý bạn là...?\")", "Người dùng",
         "Người dùng rà soát và chọn đúng biệt dược/hàm lượng trước khi phân tích.",
         "1. Hệ thống hiển thị thẻ chọn cho từng từ khóa.\n2. Mặc định chọn ứng viên điểm cao nhất (ưu tiên thuốc còn hạn và có hoạt chất).\n3. Người dùng bấm \"Xác nhận & Phân tích\".",
         "Người dùng có thể bấm \"Đổi lựa chọn\" sau khi đã xác nhận để chọn lại biến thể khác."),
        ("Bảng 7", "UC-03", "Kiểm tra an toàn & ML Unknown", "Hệ thống",
         "Phát hiện trùng hoạt chất, tra cứu DDInter 2.0 và ước lượng LightGBM.",
         "1. Ánh xạ hoạt chất qua 1,110 alias.\n2. Kiểm tra trùng hoạt chất giữa các thuốc.\n3. Tra cứu cặp trên 160,235 cặp DDInter.\n4. Với cặp Unknown, tra bảng ddi_predictions.",
         "Với thuốc Đông dược hoặc hoạt chất chưa ánh xạ, hệ thống giữ cờ cảnh báo thiếu dữ liệu minh bạch."),
        ("Bảng 8", "UC-04", "Xem dẫn chứng RAG & Diễn giải", "Hệ thống",
         "Truy xuất đoạn cảnh báo openFDA và diễn giải tiếng Việt dễ hiểu.",
         "1. Truy vấn rag_fts lấy tối đa 6 đoạn dẫn chứng.\n2. Gửi kết quả xác định + dẫn chứng sang Groq 120B.\n3. Hiển thị giải thích Markdown + ngăn kéo dẫn chứng.",
         "Nếu mất mạng hoặc tắt AI, hệ thống trả về tóm tắt xác định cục bộ (fallback)."),
    ]:
        add_styled_table(
            doc,
            ["Thuộc tính", "Nội dung đặc tả"],
            [
                ["Mã & Tên", f"{uc_id}: {uc_name}"],
                ["Tác nhân", actor],
                ["Mô tả", desc],
                ["Luồng chính", main_flow],
                ["Luồng rẽ nhánh", alt_flow],
            ],
            f"{tbl_no}: Đặc tả {uc_id} — {uc_name}",
        )

    doc.add_heading("2.3. Biểu đồ hoạt động, Biểu đồ tuần tự và Kiến trúc 4 pha", level=2)
    add_figure(doc, fig_act, "Hình 2: Biểu đồ hoạt động quy trình kiểm tra an toàn thuốc", width_in=6.0)
    add_figure(doc, fig_seq, "Hình 3: Biểu đồ tuần tự xử lý 4 pha của MedSafe AI", width_in=6.1)
    add_figure(doc, fig_arch, "Hình 4: Kiến trúc 4 pha Offline-first của hệ thống MedSafe AI", width_in=6.1)

    add_styled_table(
        doc,
        ["Endpoint", "Phương thức", "Đầu vào chính", "Đầu ra chính"],
        [
            ["/api/health", "GET", "Không có", "Số lượng bản ghi các bảng DB và trạng thái cấu hình Groq AI."],
            ["/api/resolve", "POST", "{text} hoặc {queries}", "Danh sách ứng viên DAV theo từng thuốc + extract_mode."],
            ["/api/analyze", "POST", "{drug_ids, include_ai}", "Trùng hoạt chất, tương tác DDInter (+ ML), cảnh báo, RAG, diễn giải."],
        ],
        "Bảng 9: Đặc tả các REST API Endpoint của Backend FastAPI",
    )

    doc.add_heading("2.4. Thiết kế Cơ sở dữ liệu SQLite và Kiểm toán dữ liệu", level=2)
    add_figure(doc, fig_erd, "Hình 5: Sơ đồ cơ sở dữ liệu SQLite (data/medsafe.db)", width_in=6.1)
    add_styled_table(
        doc,
        ["Tên bảng", "Số dòng", "Khóa chính", "Vai trò chính"],
        [
            ["vn_drugs", "55,030", "id", "Danh mục thuốc DAV đã chuẩn hóa tên ASCII, cờ hết hạn, cờ Đông dược và hoạt chất."],
            ["ddinter_drugs", "1,939", "ddinter_id", "Danh mục hoạt chất chuẩn quốc tế trong DDInter 2.0."],
            ["ddinter_pairs", "160,235", "(id_a, id_b)", "Cặp tương tác thuốc đã chuẩn hóa thứ tự ID cùng mức độ nghiêm trọng."],
            ["ingredient_alias", "1,110", "vn_name_norm", "Từ điển ánh xạ tên hoạt chất/dược liệu tiếng Việt sang DDInter."],
            ["ddi_predictions", "29,813", "(id_a, id_b)", "Kết quả dự đoán tham khảo từ LightGBM cho toàn bộ 29,813 cặp Unknown."],
            ["rag_chunks / rag_fts", "127", "id", "Kho đoạn văn bản cảnh báo openFDA đánh chỉ mục toàn văn FTS5."],
        ],
        "Bảng 10: Tổng hợp cấu trúc 6 bảng dữ liệu trong medsafe.db",
    )
    add_body(
        doc,
        "Trong quá trình kiểm toán dữ liệu thực tế từ DAV, nhóm phát hiện và khắc phục 3 lỗi quan trọng: "
        "(1) Loại bỏ cụm \"tương đương với\" khỏi từ khóa nhận diện Đông dược, nhờ đó trả lại đúng trạng thái thuốc Tây (is_herbal=0) và bóc đủ hoạt chất cho ~445 thuốc kê đơn (như Levofloxacin 500 mg, Co-Amlessa, Nebicard-5, Prasocare); "
        "(2) Trích xuất trực tiếp các dược liệu có mặt trong DDInter từ thành phần thô (giúp 1,800 thuốc Đông dược/phối hợp như Hoạt huyết dưỡng não ánh xạ được Ginkgo biloba); "
        "(3) Bổ sung alias tiếng Việt (hydroclorothiazid, acid folic, vitamin B6/B12/D3...) và dọn sạch 100% rác đơn vị (ml, viên)."
    )

    doc.add_heading("2.5. Thiết kế bài toán Học máy dự đoán cặp Unknown", level=2)
    add_body(
        doc,
        "Bộ dữ liệu DDInter 2.0 bị lệch lớp rõ rệt: trong 130,422 cặp có nhãn, lớp Moderate chiếm 96,675 cặp (74.1%), Major chiếm 26,914 cặp (20.6%) và Minor chỉ có 6,833 cặp (5.2%). "
        "Do đó, nếu chỉ đánh giá bằng Accuracy sẽ không phản ánh đúng năng lực mô hình trên các lớp ít. Nhóm sử dụng Macro-F1 làm chỉ số chính, kết hợp Major Recall (an toàn y khoa) và ROC-AUC."
    )
    add_body(
        doc,
        "Toàn bộ 130,422 cặp có nhãn được chia Stratified 70/15/15 (Train: 91,295 | Val: 19,563 | Test: 19,564). "
        "Để chống rò rỉ dữ liệu, các cạnh thuộc tập Val và Test được gỡ bỏ hoàn toàn khỏi đồ thị trước khi tính đặc trưng cấu trúc và trước khi truyền tin trên GNN; "
        "riêng tỷ lệ mức độ theo từng đỉnh trong tập Train được tính theo cơ chế Leave-one-out (trừ chính cạnh đang xét)."
    )
    add_figure(doc, fig_dist, "Hình 6: Phân bố nhãn DDInter 2.0 và kết quả dự đoán LightGBM cho 29,813 cặp Unknown", width_in=6.0)

    # 8. CHƯƠNG 3
    doc.add_heading("CHƯƠNG 3. CÀI ĐẶT, GIAO DIỆN, THỰC NGHIỆM VÀ KIỂM THỬ HỆ THỐNG", level=1)
    doc.add_heading("3.1. Môi trường cài đặt và cấu trúc mã nguồn", level=2)
    add_body(
        doc,
        "Hệ thống chạy trên Python 3.11 (FastAPI, SQLite 3, RapidFuzz, httpx, pytest), Node.js / React 18 + Vite 6, "
        "và huấn luyện đối chứng 3 mô hình trên Google Colab (RDKit, LightGBM, PyTorch Geometric). "
        "Mã nguồn được tổ chức rõ ràng theo các thư mục: backend/ (API & dịch vụ), frontend/ (giao diện React), scripts/ (xây dựng dữ liệu & báo cáo), notebooks/ (Colab benchmark), data/ (CSDL SQLite & CSV sạch)."
    )

    doc.add_heading("3.2. Kết quả thực nghiệm so sánh 3 mô hình Học máy", level=2)
    add_styled_table(
        doc,
        ["Mô hình", "Macro-F1", "Weighted-F1", "Accuracy", "Major Recall", "Minor F1", "ROC-AUC"],
        [
            ["LightGBM (Graph + Chem)", "0.8221", "0.8909", "0.8886", "0.8521", "0.7356", "0.9620"],
            ["GNN (GraphSAGE)", "0.6328", "0.7580", "0.7356", "0.7327", "0.4413", "0.8794"],
            ["MLP (SMILES only)", "0.2394", "0.2301", "0.2831", "0.9324", "0.1597", "0.5700"],
        ],
        "Bảng 11: Kết quả đánh giá 3 mô hình trên cùng tập Test (19,564 cặp)",
    )
    add_body(
        doc,
        "Từ Bảng 11, LightGBM đạt hiệu năng cao nhất với Macro-F1 = 0.8221, ROC-AUC = 0.9620 và tỷ lệ nhầm nguy hiểm (cặp Major bị đoán thành Minor) chỉ 1.16%. "
        "MLP chỉ dùng cấu trúc hóa học bị sập về dự đoán lớp Major (>80%), cho thấy thông tin cấu trúc đơn lẻ không đủ để phân bậc DDI. "
        "GraphSAGE cải thiện rõ rệt (ROC-AUC 0.8794) nhưng vẫn kém LightGBM do GraphSAGE chuẩn chỉ truyền tin theo cạnh vô hướng mà chưa phân biệt loại nhãn cạnh khi tổng hợp láng giềng."
    )
    add_body(
        doc,
        "Tuy nhiên, nhóm cũng nhìn nhận khách quan hai hạn chế của mô hình: vẫn còn khoảng 14.8% ca Major bị đoán sang Moderate/Minor, và mô hình không áp dụng cho hoạt chất hoàn toàn mới ngoài đồ thị DDInter (Cold-start). "
        "Vì vậy, kết quả LightGBM chỉ được dùng làm nhãn tham khảo phụ cho 29,813 cặp Unknown, tuyệt đối không ghi đè dữ liệu lâm sàng gốc."
    )
    add_figure(doc, fig_bench, "Hình 7: Biểu đồ so sánh các chỉ số đánh giá giữa MLP, GraphSAGE và LightGBM", width_in=5.8)
    if fig_cm.exists():
        add_figure(doc, fig_cm, "Hình 8: Ma trận nhầm lẫn chuẩn hóa trên tập Test của 3 mô hình", width_in=6.1)

    doc.add_heading("3.3. Giao diện hệ thống MedSafe AI và Hướng dẫn sử dụng", level=2)
    add_body(
        doc,
        "Giao diện sử dụng tông màu Y khoa sáng (nền #f8fafc, xanh ngọc #0f766e, đỏ cảnh báo #dc2626, vàng trung bình #b45309), "
        "gồm 5 bước sử dụng đơn giản: (1) Nhập tên thuốc hoặc câu tự nhiên; (2) Xem hiệu ứng tách–ghép viên thuốc khi hệ thống trích xuất; (3) Xác nhận đúng biệt dược ở mục 01; (4) Xem kết quả trùng hoạt chất/DDI/ML ở mục 02; (5) Đọc diễn giải tiếng Việt và mở ngăn kéo dẫn chứng RAG ở mục 03."
    )
    add_screenshot_box(
        doc,
        "Ca 1 — Xác nhận thuốc & Hiệu ứng tách-ghép viên thuốc",
        "Hoạt huyết nhất nhất, Panadol Extra",
        "Hình 9: Giao diện bước 01 // Xác nhận thuốc và hiệu ứng chờ kiểm tra",
    )
    add_screenshot_box(
        doc,
        "Ca 2 — Trùng hoạt chất & ML Unknown (Offline-verified)",
        "Hapacol, Tiffy, Ibuprofen, Hydroclorothiazid",
        "Hình 10: Phát hiện trùng Acetaminophen, Moderate và 4 cặp Unknown kèm nhãn LightGBM",
    )
    add_screenshot_box(
        doc,
        "Ca 3 — Tương tác Đông–Tây y",
        "Hoạt huyết dưỡng não và Warfarin",
        "Hình 11: Bắt trúng Ginkgo biloba × Warfarin (Moderate) và cảnh báo Đông dược minh bạch",
    )
    add_screenshot_box(
        doc,
        "Ca 4 — Câu tự nhiên & Đa tương tác Major",
        "sáng tôi uống thuốc mỡ máu Simvastatin với kháng sinh Clarithromycin và thuốc huyết áp Co-Amlessa",
        "Hình 12: Trích xuất câu tự nhiên bằng Groq và cảnh báo 2 cặp Major",
    )

    doc.add_heading("3.4. Kiểm thử hệ thống", level=2)
    add_styled_table(
        doc,
        ["STT", "Tên test case (pytest)", "Mục tiêu kiểm thử", "Kết quả"],
        [
            ["1", "test_health", "Kiểm tra kết nối DB và số lượng bản ghi các bảng.", "PASSED"],
            ["2", "test_resolve_typo_herbal", "Tìm mờ tiếng Việt không dấu (\"hoat huyet nhat\").", "PASSED"],
            ["3", "test_resolve_ambiguous_panadol", "Xử lý từ khóa nhiều biến thể (Panadol).", "PASSED"],
            ["4", "test_analyze_duplicate_paracetamol", "Phát hiện trùng hoạt chất Acetaminophen.", "PASSED"],
            ["5", "test_analyze_major_ddi_warfarin_aspirin", "Phát hiện tương tác Major và truy xuất RAG.", "PASSED"],
            ["6", "test_analyze_herbal_warning", "Cảnh báo minh bạch thuốc Đông dược thiếu dữ liệu.", "PASSED"],
            ["7", "test_resolve_from_text", "Trích xuất và chuẩn hóa thuốc từ chuỗi văn bản.", "PASSED"],
            ["8", "test_analyze_unknown_with_ml_prediction", "Gắn nhãn LightGBM tham khảo cho cặp Unknown.", "PASSED"],
            ["9", "test_analyze_herbal_ginkgo_warfarin_ddi", "Bắt tương tác Ginkgo biloba × Warfarin từ Đông dược.", "PASSED"],
            ["10", "test_western_drug_not_misclassified_herbal", "Xác nhận thuốc Tây (Levofloxacin) không bị gán nhầm Đông dược.", "PASSED"],
        ],
        "Bảng 12: Kết quả chạy bộ kiểm thử tự động pytest (10/10 PASSED trong 5.58 giây)",
    )

    # 9. KẾT LUẬN & HƯỚNG PHÁT TRIỂN
    doc.add_heading("KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", level=1)
    doc.add_heading("1. Đánh giá chung", level=2)
    add_body(
        doc,
        "Đồ án đã hoàn thành hệ thống MedSafe AI đáp ứng đúng mục tiêu đề ra: kết nối dữ liệu 55,030 thuốc Việt Nam với 160,235 cặp tương tác DDInter 2.0 trên nền tảng SQLite Offline-first, "
        "giảm thiểu ảo giác AI nhờ tách cứng lớp kiểm tra xác định và lớp diễn giải RAG/LLM, đồng thời thực nghiệm thành công mô hình LightGBM (ROC-AUC 0.9620) bổ sung ước lượng tham khảo cho 29,813 cặp Unknown."
    )
    doc.add_heading("2. Hạn chế còn tồn tại", level=2)
    add_bullet(doc, "Bài toán Cold-start: ", "Mô hình LightGBM hiện chỉ dự đoán cho các cặp thuộc 1,939 hoạt chất đã có trong đồ thị DDInter.")
    add_bullet(doc, "Dữ liệu Đông dược thuần Việt & Văn bản BYT: ", "Các vị thuốc truyền thống chưa có trong DDInter (Đương quy, Đinh lăng...) mới dừng ở cảnh báo thiếu dữ liệu; tệp PDF QĐ 5948/QĐ-BYT chưa được nạp vào thư mục dữ liệu thô.")
    add_bullet(doc, "Chưa tính tổng liều theo mg/24h: ", "Hệ thống mới cảnh báo trùng hoạt chất ở mức định tính, chưa cộng dồn hàm lượng mg theo cân nặng hoặc chức năng gan/thận.")

    doc.add_heading("3. Hướng phát triển", level=2)
    add_bullet(doc, "Nhận diện đơn thuốc bằng OCR: ", "Hỗ trợ chụp ảnh đơn thuốc hoặc vỉ thuốc để trích xuất tự động.")
    add_bullet(doc, "Bổ sung tri thức lâm sàng Việt Nam: ", "Nạp văn bản QĐ 5948/QĐ-BYT vào chỉ mục RAG và mở rộng cảnh báo cho đối tượng đặc biệt (trẻ em, phụ nữ mang thai, suy gan/thận).")
    add_bullet(doc, "Cải tiến mô hình đồ thị: ", "Thử nghiệm R-GCN (Relational GCN) có phân biệt loại cạnh tương tác để đối chứng sâu hơn với LightGBM.")

    # 10. TÀI LIỆU THAM KHẢO
    doc.add_heading("TÀI LIỆU THAM KHẢO", level=1)
    for ref in [
        "[1] Xiong, G., et al. (2022). DDInter: an online drug-drug interaction database towards improving clinical decision-making and patient safety. Nucleic Acids Research, 50(D1), D1200–D1207.",
        "[2] Cục Quản lý Dược — Bộ Y tế Việt Nam. Hệ thống Dịch vụ công trực tuyến tra cứu Số đăng ký thuốc (DAV).",
        "[3] U.S. Food and Drug Administration (FDA). openFDA Drug Labeling API.",
        "[4] Ke, G., et al. (2017). LightGBM: A Highly Efficient Gradient Boosting Decision Tree. NeurIPS.",
        "[5] Hamilton, W., Ying, Z., & Leskovec, J. (2017). Inductive Representation Learning on Large Graphs (GraphSAGE). NeurIPS.",
        "[6] Landrum, G. RDKit: Open-Source Cheminformatics Software.",
        "[7] Lewis, P., et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS.",
        "[8] Ramírez, S. FastAPI — Modern, fast web framework for building APIs with Python.",
    ]:
        p = doc.add_paragraph(ref)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.2

    doc.save(OUT_DOCX)
    print(f"OK: {OUT_DOCX} ({OUT_DOCX.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
