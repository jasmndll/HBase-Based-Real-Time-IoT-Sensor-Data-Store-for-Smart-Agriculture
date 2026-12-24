"""Generate LPU Capstone Project Report (.docx) following the exact 10-page template specification."""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor


REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DOCX = REPO_ROOT / "docs" / "CAPSTONE_PROJECT_REPORT.docx"

PROJECT_TITLE = "HBASE-BASED REAL-TIME IOT SENSOR DATA STORE FOR SMART AGRICULTURE"


def _set_run_font(run, size_pt: float = 12, bold: bool = False, italic: bool = False, name: str = "Times New Roman") -> None:
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def _configure_a4_margins(section) -> None:
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)


def _set_page_number_format(section, fmt: str = "decimal", start: int | None = None) -> None:
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNumType.set(qn("w:start"), str(start))


def _add_footer_page_number(section) -> None:
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    _set_run_font(run, size_pt=11)
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def _add_para(
    doc: Document,
    text: str = "",
    *,
    size: float = 12,
    bold: bool = False,
    italic: bool = False,
    align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    spacing_line: float = 1.5,
    space_before: float = 0,
    space_after: float = 6,
    font_name: str = "Times New Roman",
):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = spacing_line
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        r = p.add_run(text)
        _set_run_font(r, size_pt=size, bold=bold, italic=italic, name=font_name)
    return p


def _add_chapter(doc: Document, number: int, title: str, *, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    _add_para(
        doc,
        f"{number}. {title.upper()}",
        size=16,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        spacing_line=1.5,
        space_before=0,
        space_after=12,
    )


def _add_section(doc: Document, code: str, title: str) -> None:
    _add_para(
        doc,
        f"{code} {title.upper()}",
        size=12,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        spacing_line=1.5,
        space_before=10,
        space_after=6,
    )


def _add_bullet(doc: Document, lead: str, body: str = "") -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(4)
    if lead and body:
        r1 = p.add_run(lead)
        _set_run_font(r1, size_pt=12, bold=True)
        r2 = p.add_run(body)
        _set_run_font(r2, size_pt=12, bold=False)
    else:
        r = p.add_run(lead or body)
        _set_run_font(r, size_pt=12, bold=False)


def _add_table(doc: Document, caption: str, headers: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    _add_para(
        doc,
        caption,
        size=10,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        spacing_line=1.15,
        space_before=8,
        space_after=4,
    )
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.space_before = Pt(2)
        r = p.add_run(h)
        _set_run_font(r, size_pt=10, bold=True)
    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            cell = tbl.rows[i].cells[j]
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.space_before = Pt(2)
            r = p.add_run(str(val))
            _set_run_font(r, size_pt=10, bold=False)
    _add_para(doc, "", size=6, space_after=4)


def _add_diagram_box(doc: Document, lines: List[str], caption: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    cell = tbl.rows[0].cells[0]
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("\n".join(lines))
    _set_run_font(r, size_pt=9.5, bold=False, name="Consolas")
    _add_para(
        doc,
        caption,
        size=10,
        bold=False,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        spacing_line=1.15,
        space_before=4,
        space_after=10,
    )


def _add_code_block(doc: Document, lines: List[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    cell = tbl.rows[0].cells[0]
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.1
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("\n".join(lines))
    _set_run_font(r, size_pt=9.0, bold=False, name="Consolas")
    _add_para(doc, "", size=6, space_after=4)


def _render_cover_page(doc: Document) -> None:
    _add_para(doc, "CAPSTONE PROJECT REPORT", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=18, space_after=2)
    _add_para(doc, "(Project Term August – December 2026)", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=28)
    _add_para(doc, PROJECT_TITLE, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=28)
    _add_para(doc, "Submitted by", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)

    for idx in range(1, 5):
        _add_para(
            doc,
            f"(Name of Student {idx})            Registration Number : ..............................",
            size=12,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            space_after=4,
        )

    _add_para(doc, "Project Group Number : ......................", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=18, space_after=4)
    _add_para(doc, "Course Code : ..............................", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=24)

    _add_para(doc, "Under the Guidance of", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    _add_para(doc, "(Name of Faculty Mentor with Designation)", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
    _add_para(doc, "School of Computer Science and Engineering", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    _add_para(doc, "Lovely Professional University, Phagwara, Punjab (India)", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)


def build_report() -> None:
    doc = Document()

    # Section 0: Cover Page (no page number)
    sec_cover = doc.sections[0]
    _configure_a4_margins(sec_cover)
    _render_cover_page(doc)

    # Section 1: Preliminary Pages (Roman numerals i..vi)
    sec_prelim = doc.add_section(WD_SECTION.NEW_PAGE)
    _configure_a4_margins(sec_prelim)
    _set_page_number_format(sec_prelim, fmt="lowerRoman", start=1)
    _add_footer_page_number(sec_prelim)

    # Inner Page (i)
    _render_cover_page(doc)

    # PAC Form (ii)
    doc.add_page_break()
    _add_para(doc, "PAC FORM", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
    _add_para(
        doc,
        "[Attach signed Project Approval Committee (PAC) Form here prior to final hardbound submission.]",
        size=12,
        italic=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=120,
    )

    # Declaration (iii)
    doc.add_page_break()
    _add_para(doc, "DECLARATION", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)
    _add_para(
        doc,
        f'We hereby declare that the project work entitled "{PROJECT_TITLE}" is an authentic record of our own work '
        "carried out as requirements of Capstone Project for the award of B.Tech degree in Computer Science and "
        "Engineering from Lovely Professional University, Phagwara, under the guidance of (Name of Faculty Mentor), "
        "during August to December 2026. All the information furnished in this capstone project report is based on "
        "our own intensive work and is genuine.",
        size=12,
    )
    _add_para(doc, "Project Group Number: ....................", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=12)
    for idx in range(1, 5):
        _add_para(doc, f"Name of Student {idx}: ........................................", size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
        _add_para(doc, "Registration Number: ...................................", size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=8)
    for idx in range(1, 5):
        _add_para(doc, f"(Signature of Student {idx})\nDate:", size=12, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after=6)

    # Certificate (iv)
    doc.add_page_break()
    _add_para(doc, "CERTIFICATE", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)
    _add_para(
        doc,
        "This is to certify that the declaration statement made by this group of students is correct to the best "
        "of my knowledge and belief. They have completed this Capstone Project under my guidance and supervision. "
        "The present work is the result of their original investigation, effort and study. No part of the work has "
        "ever been submitted for any other degree at any University. The Capstone Project is fit for the submission "
        "and partial fulfillment of the conditions for the award of B.Tech degree in Computer Science and Engineering "
        "from Lovely Professional University, Phagwara.",
        size=12,
        space_after=48,
    )
    _add_para(doc, "Signature and Name of the Mentor", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_para(doc, "Designation", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=10)
    _add_para(doc, "School of Computer Science and Engineering,\nLovely Professional University,\nPhagwara, Punjab.", size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=18)
    _add_para(doc, "Date : ..............................", size=12, align=WD_ALIGN_PARAGRAPH.LEFT)

    # Acknowledgement (v)
    doc.add_page_break()
    _add_para(doc, "ACKNOWLEDGEMENT", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)
    _add_para(
        doc,
        "We express our sincere gratitude to our faculty mentor, (Name of Faculty Mentor), for their continuous "
        "guidance, constructive feedback, and technical insights throughout the design and implementation of this "
        "Hadoop-ecosystem Big Data project. Their emphasis on rigorous schema justification, reproducible "
        "benchmarking, and transparent reporting shaped the quality of this work.",
    )
    _add_para(
        doc,
        "We also thank the Head of School and faculty members of the School of Computer Science and Engineering, "
        "Lovely Professional University, for providing the academic environment and resources needed to complete "
        "this Capstone Project. Finally, we acknowledge the Apache Software Foundation open-source communities "
        "behind Apache Hadoop, Apache HBase, Apache Hive, Apache ZooKeeper, and Streamlit.",
    )

    # Table of Contents (vi)
    doc.add_page_break()
    _add_para(doc, "TABLE OF CONTENTS", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    toc_prelim = [
        ("Inner First Page", "i"),
        ("PAC Form", "ii"),
        ("Declaration", "iii"),
        ("Certificate", "iv"),
        ("Acknowledgement", "v"),
        ("Table of Contents", "vi"),
    ]
    for label, pg in toc_prelim:
        _add_para(doc, f"{label} ............................................................ ({pg})", size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=3)

    _add_para(doc, "", size=8, space_after=4)
    toc_chapters = [
        ("1. INTRODUCTION", ""),
        ("2. PROFILE OF THE PROBLEM & RATIONALE (PROBLEM STATEMENT)", ""),
        ("3. EXISTING SYSTEM", "3.1 Introduction  |  3.2 Existing Software  |  3.3 DFD  |  3.4 What's New"),
        ("4. PROBLEM ANALYSIS", "4.1 Product Definition  |  4.2 Feasibility Analysis  |  4.3 Project Plan"),
        ("5. SOFTWARE REQUIREMENT ANALYSIS", "5.1 Introduction  |  5.2 General Description  |  5.3 Specific Requirements"),
        ("6. DESIGN", "6.1 System Design  |  6.2 Notations  |  6.3 Detailed Design  |  6.4 Flowcharts  |  6.5 Pseudo Code"),
        ("7. TESTING", "7.1 Functional  |  7.2 Structural  |  7.3 Levels of Testing  |  7.4 Testing the Project"),
        ("8. IMPLEMENTATION", "8.1 Implementation  |  8.2 Conversion Plan  |  8.3 Post-Implementation & Maintenance"),
        ("9. PROJECT LEGACY", "9.1 Current Status  |  9.2 Remaining Areas of Concern  |  9.3 Lessons Learnt"),
        ("10. USER MANUAL", ""),
        ("11. SOURCE CODE & SYSTEM SNAPSHOTS", ""),
        ("12. BIBLIOGRAPHY", ""),
    ]
    for ch, subs in toc_chapters:
        _add_para(doc, ch, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
        if subs:
            _add_para(doc, f"    {subs}", size=11, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)

    # Section 2: Main Body Chapters (Arabic numerals starting at 1, suppressed on page 1)
    sec_body = doc.add_section(WD_SECTION.NEW_PAGE)
    _configure_a4_margins(sec_body)
    sec_body.different_first_page_header_footer = True
    _set_page_number_format(sec_body, fmt="decimal", start=1)
    _add_footer_page_number(sec_body)

    # CHAPTER 1
    _add_chapter(doc, 1, "INTRODUCTION", page_break=False)
    _add_para(
        doc,
        "Modern smart agriculture and controlled-environment livestock facilities rely on dense networks of IoT "
        "microcontrollers (such as ESP32-S3 nodes) continuously sampling ambient temperature, relative humidity, "
        "air-quality gas concentration (MQ2 ppm), soil moisture, and ventilation equipment status. At 5-minute or "
        "sub-minute intervals across hundreds of zones, sensor telemetry forms a high-velocity, append-heavy "
        "time-series workload. Traditional relational databases struggle to sustain concurrent write ingestion, "
        "retain multi-year raw immutable logs, and serve both millisecond point lookups and full-table analytical "
        "scans without expensive indexing overhead.",
    )
    _add_para(
        doc,
        "This project designs and implements a pure Apache Hadoop ecosystem data platform tailored for smart "
        "agriculture telemetry. Apache HDFS 3.3.6 acts as the durable, block-distributed data lake storing raw "
        "datasets (/iot/raw), validated TSV staging partitions (/iot/staging), bulk-loaded HFiles (/iot/hfiles), "
        "and batch analytics outputs (/iot/analytics). Apache HBase 2.6.0 runs on top of HDFS and Apache "
        "ZooKeeper 3.8.4 as the low-latency NoSQL serving store via a reverse-timestamp row-key schema "
        "(sensor_readings). Apache Hive 4.0.1 and Python Hadoop Streaming MapReduce jobs compute batch daily "
        "aggregates, anomaly counts, and ventilation-OFF durations, while a pure-Python Streamlit dashboard "
        "(AgriLake) provides live WebHDFS/Thrift monitoring alongside an offline Saved Snapshot mode.",
    )

    # CHAPTER 2
    _add_chapter(doc, 2, "PROFILE OF THE PROBLEM AND RATIONALE (PROBLEM STATEMENT)")
    _add_para(
        doc,
        "Smart agricultural facilities face two competing data-access requirements: (1) real-time operational "
        "monitoring—fetching the latest reading for a zone, scanning recent telemetry windows, and alerting on "
        "hazardous gas spikes (>250 ppm) or sensor failures within milliseconds; and (2) historical batch "
        "analytics—computing daily sensor averages, anomaly totals, and cumulative ventilation downtime across "
        "hundreds of thousands to millions of records while excluding faulty sensor dropouts.",
    )
    _add_para(
        doc,
        "Scope of the Study: The system ingests a 50,000-row poultry IoT sensor dataset (3 sensors, 5-minute "
        "intervals, 2,500 anomalies, 822 sensor dropouts) alongside 1,000,000-row and 5,000,000-row synthetic "
        "datasets for scale benchmarking. It evaluates direct ImportTsv vs. HFile bulk loading, HDFS multi-block "
        "MapReduce parallelism, Hive TEXTFILE vs. PARQUET storage formats, simulated 3-DataNode fault tolerance, "
        "and happybase Thrift client latencies on a reproducible Dockerized Hadoop stack.",
    )

    # CHAPTER 3
    _add_chapter(doc, 3, "EXISTING SYSTEM")
    _add_section(doc, "3.1", "INTRODUCTION")
    _add_para(
        doc,
        "Conventional agricultural monitoring deployments typically store sensor payloads in single-node "
        "relational databases (MySQL or PostgreSQL) or flat local CSV files. While simple for small deployments, "
        "both approaches encounter severe bottlenecks as sensor counts, retention windows, and analytical "
        "complexity grow.",
    )
    _add_section(doc, "3.2", "EXISTING SOFTWARE")
    _add_bullet(doc, "Single-Node RDBMS (MySQL/PostgreSQL): ", "Relies on B-tree indexes that degrade under continuous random/append writes, requires manual table partitioning for TTL retention, and blocks operational reads during heavy full-table analytical GROUP BY queries.")
    _add_bullet(doc, "Local CSV / Ad-hoc Scripts: ", "Lacks distributed fault tolerance, schema enforcement, fast key-based point lookups, and concurrent multi-client serving.")
    _add_section(doc, "3.3", "DFD FOR PRESENT SYSTEM")
    _add_diagram_box(
        doc,
        [
            "  [IoT Sensors] ---> [Local Serial/HTTP Collector] ---> [Single RDBMS / Flat CSV]",
            "                                                            |",
            "                                      +---------------------+---------------------+",
            "                                      v                                           v",
            "                           [Slow Full-Table Scan]                     [No Distributed Replication]",
        ],
        "Figure 1: Data Flow Diagram of Conventional Single-Node Sensor Storage",
    )
    _add_section(doc, "3.4", "WHAT'S NEW IN THE SYSTEM TO BE DEVELOPED")
    _add_bullet(doc, "Unified HDFS Data Lake + HBase Serving Store: ", "Separates immutable raw storage (/iot/raw) from low-latency HBase serving (/hbase) and batch analytics (/iot/analytics) on a shared Hadoop foundation.")
    _add_bullet(doc, "Reverse-Timestamp Row Key & Pre-Splitting: ", "Stores newest readings first per sensor (<sensorId>_<MAX_LONG - epoch_ms>) so latest-reading lookups require a single fast prefix scan without full-table sweeps.")
    _add_bullet(doc, "Dropout-Aware Analytics: ", "Explicitly separates sensor dropouts (temperature=0.0 and humidity=0.0) from anomaly flags so batch averages remain uncorrupted while alert views preserve every fault.")
    _add_bullet(doc, "Pure-Python Streamlit Dashboard with Snapshot Safety: ", "Queries WebHDFS (9870) and HBase Thrift (9090) directly with an offline Saved Snapshot fallback for cloud or air-gapped demos.")

    # CHAPTER 4
    _add_chapter(doc, 4, "PROBLEM ANALYSIS")
    _add_section(doc, "4.1", "PRODUCT DEFINITION")
    _add_para(
        doc,
        "The product is an end-to-end Big Data storage, analytics, and visualization platform for smart "
        "agriculture telemetry built entirely on open-source Apache Hadoop ecosystem components and Python "
        "tooling, eliminating heavy JVM application servers.",
    )
    _add_section(doc, "4.2", "FEASIBILITY ANALYSIS")
    _add_bullet(doc, "Technical Feasibility: ", "All components—Hadoop 3.3.6, HBase 2.6.0-hadoop3, ZooKeeper 3.8.4, Hive 4.0.1, Python 3, and Streamlit—run deterministically in Docker Compose on OpenJDK 17.")
    _add_bullet(doc, "Operational Feasibility: ", "Single-command container startup (docker compose up -d), automated shell workflows, and Saved Snapshot mode ensure reliable operation during classroom and capstone evaluations.")
    _add_bullet(doc, "Economic Feasibility: ", "100% open-source software stack with zero licensing cost, reproducible on commodity laptops or university lab workstations.")
    _add_section(doc, "4.3", "PROJECT PLAN")
    _add_table(
        doc,
        "Table 1: Phased Project Execution Plan",
        ["Phase", "Deliverable", "Key Verification"],
        [
            ["Phase 1", "HDFS & YARN Pseudo-Distributed Foundation", "jps, hdfs dfsadmin -report, NameNode UI (9870)"],
            ["Phase 2", "HDFS Data Lake (/iot/raw, /staging, /hfiles, /analytics)", "hdfs fsck -files -blocks -locations"],
            ["Phase 3", "Python Preprocessor & Validation Report", "50,000 rows, 822 dropouts, 2,500 anomalies"],
            ["Phase 4", "HBase 2.6.0 on HDFS + ImportTsv & Bulk Load", "HFiles/WALs in HDFS, HBase shell filters"],
            ["Phase 5", "Hive 4.0.1 & Hadoop Streaming Analytics", "Daily averages, anomalies, vent-OFF, gas > 250"],
            ["Phase 6", "Benchmarks (hbase pe, happybase, 5M, 3-DN fault test)", "CSV results & fault recovery verification"],
            ["Phase 7", "Streamlit Dashboard, Snapshot Mode & Documentation", "6 interactive pages, GitHub & Streamlit Cloud"],
        ],
    )

    # CHAPTER 5
    _add_chapter(doc, 5, "SOFTWARE REQUIREMENT ANALYSIS")
    _add_section(doc, "5.1", "INTRODUCTION")
    _add_para(
        doc,
        "This chapter specifies the hardware, software, functional, and non-functional requirements necessary to "
        "deploy and operate the Hadoop-based smart agriculture data store.",
    )
    _add_section(doc, "5.2", "GENERAL DESCRIPTION")
    _add_para(
        doc,
        "The system operates as a containerized pseudo-distributed Hadoop cluster (agri-hadoop) exposing "
        "WebHDFS (9870), HBase Master UI (16010), HBase Thrift (9090), and a Streamlit web frontend (8501).",
    )
    _add_section(doc, "5.3", "SPECIFIC REQUIREMENTS")
    _add_table(
        doc,
        "Table 2: Software & Ecosystem Components Used",
        ["Component", "Version", "Role in System"],
        [
            ["Apache HDFS", "3.3.6", "Distributed data lake (/iot/*) and HBase underlying storage (64 MB blocks)"],
            ["Apache HBase", "2.6.0-hadoop3", "Low-latency NoSQL store (sensor_readings, 16 pre-split regions, Thrift 9090)"],
            ["Apache ZooKeeper", "3.8.4", "Region metadata discovery (hbase:meta) and HMaster coordination"],
            ["Apache Hive", "4.0.1", "External SQL tables and batch analytics over /iot/staging"],
            ["Apache YARN / MapReduce", "3.3.6", "Resource scheduling, ImportTsv/HFile bulk loads, Python Streaming jobs"],
            ["OpenJDK / Python", "JDK 17 / Python 3", "Hadoop/HBase runtime; preprocessing, Streaming MR, happybase, Streamlit"],
        ],
    )
    _add_bullet(doc, "Hardware Requirements: ", "64-bit host OS (Windows WSL2 / Ubuntu Linux), minimum 8 GB RAM (16 GB recommended for 5M-row YARN/HBase tests), and 15 GB free disk space.")
    _add_bullet(doc, "Functional Requirements: ", "Ingest raw CSVs to HDFS, validate and flag dropouts/anomalies, support point-get/range-scan/filter queries in HBase, execute Hive/Streaming daily aggregates, and visualize metrics in Streamlit.")
    _add_bullet(doc, "Non-Functional Requirements: ", "Sub-20 ms median HBase Thrift point lookups, deterministic simulated soil_moisture generation, graceful error handling with request timeouts, and offline snapshot fallback.")

    # CHAPTER 6
    _add_chapter(doc, 6, "DESIGN")
    _add_section(doc, "6.1", "SYSTEM DESIGN")
    _add_diagram_box(
        doc,
        [
            "  +---------------------------+      Python       +--------------------------+",
            "  |  50k Poultry + 1M/5M CSV  | ----------------> |  HDFS Data Lake (/iot)   |",
            "  +---------------------------+   Preprocessor    +--------------------------+",
            "                                                       |               |",
            "                      ImportTsv / completebulkload     |               | Hive 4.0.1 &",
            "                                                       v               | Python Streaming",
            "  +---------------------------+    HFiles & WALs  +----------------+   v",
            "  | HBase 2.6.0 (Thrift 9090) | <===============> |  HDFS (/hbase) |  [/iot/analytics]",
            "  +---------------------------+   ZooKeeper 3.8.4 +----------------+   |",
            "               |                                                       |",
            "               +----------------------> [Streamlit Dashboard] <--------+",
        ],
        "Figure 2: End-to-End Hadoop Ecosystem & Streamlit Architecture",
    )
    _add_section(doc, "6.2", "DESIGN NOTATIONS")
    _add_para(
        doc,
        "Data zones in HDFS follow a medallion-style layout: /iot/raw (immutable source CSVs), /iot/staging "
        "(validated TSVs for ImportTsv and Hive external tables), /iot/hfiles (pre-generated HFiles for "
        "completebulkload), /iot/analytics (Hive & MapReduce output tables), and /iot/archive (historical cold data).",
    )
    _add_section(doc, "6.3", "DETAILED DESIGN")
    _add_para(
        doc,
        "The HBase table sensor_readings uses two column families—m (measurements) and meta (metadata & flags)—to "
        "minimize compaction and flush amplification. Row keys follow <sensorId>_<19-digit-reversedTimestamp>, "
        "where reversedTimestamp = 9223372036854775807 - epoch_ms, placing the newest reading first per sensor. "
        "The table is pre-split into 16 regions on sensor-ID boundaries with GZ compression, FAST_DIFF block "
        "encoding, ROW bloom filters, VERSIONS => 1, and TTL => FOREVER for historical replay retention.",
    )
    _add_table(
        doc,
        "Table 3: HBase Schema Specification (sensor_readings)",
        ["Column Family", "Qualifier", "Format / Values", "Purpose"],
        [
            ["m", "temperature", "%06.2f", "Ambient temperature in °C (000.00 on dropout)"],
            ["m", "humidity", "%06.2f", "Relative humidity % (000.00 on dropout)"],
            ["m", "gas_ppm", "%07.2f", "7-char zero-padded MQ2 gas ppm for binary filter accuracy"],
            ["m", "soil_moisture", "%06.2f", "Deterministic simulated soil moisture %"],
            ["meta", "ventilation_status", "ON / OFF", "Ventilation fan status"],
            ["meta", "anomaly_flag", "0 / 1", "Anomaly indicator"],
            ["meta", "sensor_dropout", "true / false", "true when temperature=0.0 and humidity=0.0"],
            ["meta", "zone", "ZoneA / ZoneB / ZoneC", "Parsed zone identifier"],
            ["meta", "source", "replay / synthetic", "Data provenance marker"],
        ],
    )
    _add_section(doc, "6.4", "FLOWCHARTS")
    _add_diagram_box(
        doc,
        [
            "  [Start] -> [Read CSV Row] -> [Parse Timestamp & Sensor_ID]",
            "      -> (Temp==0 & Hum==0?) --Yes--> [Set sensor_dropout=true]",
            "                             --No---> [Set sensor_dropout=false]",
            "      -> [Compute Deterministic soil_moisture] -> [rev_ts = MAX_LONG - epoch_ms]",
            "      -> [Write TSV Row: sensorId_revTs | m:* | meta:*] -> [End]",
        ],
        "Figure 3: Preprocessing & Row-Key Construction Flow",
    )
    _add_section(doc, "6.5", "PSEUDO CODE")
    _add_code_block(
        doc,
        [
            "# Python Hadoop Streaming Mapper (Daily Averages Excluding Dropouts)",
            "for line in sys.stdin:",
            "    row_key, temp, hum, gas, soil, vent, anom, zone, dropout, src = line.strip().split('\\t')",
            "    if dropout == 'true': continue",
            "    sensor_id, rev_ts = row_key.rsplit('_', 1)",
            "    event_date = utc_date(9223372036854775807 - int(rev_ts))",
            "    emit(f'{sensor_id}\\t{event_date}', f'{temp}\\t{hum}\\t{gas}\\t1')",
        ],
    )

    # CHAPTER 7
    _add_chapter(doc, 7, "TESTING")
    _add_section(doc, "7.1", "FUNCTIONAL TESTING")
    _add_para(
        doc,
        "Functional tests verified exact row counts and filter semantics across the 50,000-row poultry dataset: "
        "50,000 total rows ingested, 822 sensor dropouts flagged separately, 2,500 anomalies preserved, and "
        "10,611 ventilation-OFF readings verified identically across Hive SQL and HBase scans.",
    )
    _add_section(doc, "7.2", "STRUCTURAL TESTING")
    _add_para(
        doc,
        "Structural checks validated: (1) lexicographical range-scan correctness via %07.2f zero-padding on "
        "gas_ppm, (2) deterministic SHA-256 soil_moisture generation across repeated replays, and (3) WebHDFS "
        "HTTP 307 DataNode redirect host rewriting from internal container hostnames (namenode:9864) to localhost:9864.",
    )
    _add_section(doc, "7.3", "LEVELS OF TESTING")
    _add_bullet(doc, "Unit / Script Level: ", "py_compile syntax verification across all dashboard pages and preprocessing validation reports.")
    _add_bullet(doc, "Integration Level: ", "Live WebHDFS (9870) LISTSTATUS/OPEN, NameNode JMX polling, and HBase Thrift (9090) happybase reads/writes.")
    _add_bullet(doc, "System & Fault-Tolerance Level: ", "3-DataNode simulated Docker cluster (replication=3) tested under DataNode stop/recovery cycles.")
    _add_section(doc, "7.4", "TESTING THE PROJECT")
    _add_table(
        doc,
        "Table 4: Observed Verification & Test Summary",
        ["Test Case", "Expected Outcome", "Measured / Observed Result"],
        [
            ["Poultry CSV Validation", "50,000 rows, 822 dropouts, 2,500 anomalies", "Passed (ZoneA: 16,753; ZoneB: 16,636; ZoneC: 16,611)"],
            ["Hive 4.0.1 Batch Queries (50k)", "Dropouts excluded from avg; anomalies/gas counted", "Passed in 213,632 ms; Gas > 250: 276 / 303 / 265"],
            ["Hadoop Streaming (50k / 1M / 5M)", "Daily averages excluding dropouts", "20,508 ms (50k) / 23,147 ms (1M) / 51,564 ms (5M, 9 mappers)"],
            ["3-DataNode Fault Tolerance", "Detect under-replicated block & auto-recover", "Detected 1 under-replicated block at 45s; HEALTHY 15s after restart"],
            ["Dashboard Snapshot Capture", "All 10 JSON snapshots saved cleanly", "Passed (exit 0; live WebHDFS + Thrift 9090 verified)"],
        ],
    )

    # CHAPTER 8
    _add_chapter(doc, 8, "IMPLEMENTATION")
    _add_section(doc, "8.1", "IMPLEMENTATION OF THE PROJECT")
    _add_para(
        doc,
        "The system is implemented as modular Python scripts (scripts/preprocess_iot.py, generate_synthetic_csv.py, "
        "mr_mapper.py, mr_reducer.py, thrift_benchmark.py, save_dashboard_snapshots.py), Hive HQL scripts "
        "(hive/analytics.hql), Docker Compose definitions (docker-compose.yml, docker-compose.3dn.yml), and a "
        "multi-page Streamlit dashboard (dashboard/app.py and dashboard/pages/).",
    )
    _add_table(
        doc,
        "Table 5: Measured Ingestion, Query Latency, and Format Benchmarks",
        ["Benchmark / Workload", "Scale / Ops", "Measured Result", "Notes / Scope"],
        [
            ["ImportTsv Direct vs. Bulk Load", "50,000 rows", "31,234 ms vs. 79,324 ms", "No bulk-load advantage at 50k"],
            ["ImportTsv Direct vs. Bulk Load", "1,000,000 rows", "68,638 ms vs. 79,430 ms", "No bulk-load advantage at 1M"],
            ["ImportTsv Direct vs. Bulk Load", "5,000,000 rows", "204,791 ms vs. 199,883 ms", "Bulk load ~2.4% faster at 5M"],
            ["Hive TEXTFILE vs. PARQUET", "1,000,000 rows", "111.6 MB (149,906 ms) vs. 38.1 MB (144,130 ms)", "Parquet 2.93x smaller on HDFS"],
            ["happybase Thrift (single_put / point_get / scan10)", "1,000 ops each", "p50: 17.94 ms / 5.57 ms / 13.09 ms", "Client latency on sensor_readings"],
            ["hbase pe (seqWrite / randWrite / randRead / scan100)", "100,000 rows (4 threads)", "41,148 / 34,895 / 4,821 / 987 ops/s", "Uses HBase internal TestTable"],
        ],
    )
    _add_section(doc, "8.2", "CONVERSION PLAN")
    _add_para(
        doc,
        "Migration from legacy CSV/RDBMS storage follows four repeatable stages: (1) upload raw CSVs into "
        "HDFS /iot/raw, (2) run Python preprocessing to emit validated TSVs into /iot/staging, (3) load HBase "
        "sensor_readings via ImportTsv and register Hive external tables over /iot/staging, and (4) capture "
        "dashboard snapshots for offline presentation safety.",
    )
    _add_section(doc, "8.3", "POST-IMPLEMENTATION AND SOFTWARE MAINTENANCE")
    _add_para(
        doc,
        "Routine maintenance includes monitoring NameNode block health via the Overview page, refreshing "
        "dashboard snapshots with scripts/save_dashboard_snapshots.py after new batch runs, adjusting HBase "
        "TTL from FOREVER to a bounded window (e.g., 30 days) for continuous production streams, and rebuilding "
        "the Docker image (docker compose up -d --build) whenever entrypoint configurations change.",
    )

    # CHAPTER 9
    _add_chapter(doc, 9, "PROJECT LEGACY")
    _add_section(doc, "9.1", "CURRENT STATUS OF THE PROJECT")
    _add_para(
        doc,
        "All 7 pure-Hadoop phases and the 6-page Streamlit dashboard (Cluster Overview, HDFS Explorer, HBase "
        "Explorer, Batch Analytics, Benchmarks, and Live Ingest Demo) are complete, verified against live "
        "daemons, and deployed with Saved Snapshot support on GitHub and Streamlit Cloud.",
    )
    _add_section(doc, "9.2", "REMAINING AREAS OF CONCERN")
    _add_bullet(doc, "Single-Machine Docker & Simulated Replication: ", "All daemons run on one host; 3-DataNode replication=3 is simulated, so benchmarks do not measure multi-node network shuffle or multi-RegionServer hotspot relief.")
    _add_bullet(doc, "Hive 4.0.1 ORC Incompatibility: ", "ORC queries failed in Hadoop 3.3.6 MR YarnChild with NoSuchMethodError: com.google.protobuf.Internal.checkNotNull; PARQUET and TEXTFILE succeeded.")
    _add_bullet(doc, "Synthetic Data & Simulated Soil Moisture: ", "The 1M/5M scale datasets are synthetically generated, the poultry CSV exhibits uniform synthetic distributions across 3 sensors, and soil_moisture is deterministically simulated.")
    _add_section(doc, "9.3", "TECHNICAL AND MANAGERIAL LESSONS LEARNT")
    _add_para(
        doc,
        "Key engineering lessons include: (1) bulk loading via MapReduce HFileOutputFormat2 only pays off at "
        "multi-million-row scales where YARN container startup overhead is amortized, (2) Parquet reduces HDFS "
        "footprint by nearly 3x compared to text files, and (3) building an offline Saved Snapshot layer decouples "
        "cloud UI demos from local Docker networking constraints.",
    )

    # CHAPTER 10
    _add_chapter(doc, 10, "USER MANUAL")
    _add_para(doc, "Follow these steps to run the Hadoop cluster and Streamlit dashboard locally:")
    _add_code_block(
        doc,
        [
            "1. Start the Hadoop + HBase + Thrift container:",
            "   docker compose up -d --build",
            "   docker exec agri-hadoop jps   # Expect NameNode, DataNode, HMaster, HRegionServer, ThriftServer",
            "",
            "2. Install dashboard dependencies & capture snapshots:",
            "   pip install -r dashboard/requirements.txt",
            "   python scripts/save_dashboard_snapshots.py",
            "",
            "3. Launch the Streamlit dashboard:",
            "   streamlit run dashboard/app.py",
            "",
            "4. Walkthrough Order (5 minutes):",
            "   Cluster Overview -> HDFS Explorer -> HBase Explorer -> Analytics -> Benchmarks -> Live Ingest Demo",
        ],
    )
    _add_para(
        doc,
        "Required Ports: 9870 (NameNode Web UI / WebHDFS), 9864 (DataNode WebHDFS), 16010 (HBase Master UI), "
        "9090 (HBase Thrift), and 8501 (Streamlit). When hosted on Streamlit Cloud without a tunnel, the "
        "dashboard automatically activates Saved Snapshot mode.",
    )

    # CHAPTER 11
    _add_chapter(doc, 11, "SOURCE CODE AND SYSTEM SNAPSHOTS")
    _add_para(
        doc,
        "The complete source code is maintained in the GitHub repository (jasmndll/HBase-Based-Real-Time-IoT-"
        "Sensor-Data-Store-for-Smart-Agriculture). Key modules include:",
    )
    _add_bullet(doc, "scripts/preprocess_iot.py & generate_synthetic_csv.py: ", "CSV validation, dropout/anomaly flagging, deterministic soil_moisture, and TSV emission.")
    _add_bullet(doc, "hive/analytics.hql & scripts/mr_mapper.py / mr_reducer.py: ", "Batch daily averages, anomaly counts, ventilation-OFF duration, and gas threshold queries.")
    _add_bullet(doc, "dashboard/app.py & dashboard/pages/1..5: ", "6-page Streamlit monitor with WebHDFS (hdfs_client.py), happybase (hbase_client.py), and snapshot fallback (ui.py).")
    _add_para(
        doc,
        "[Insert screenshots of Cluster Overview, HDFS Explorer, HBase Explorer telemetry chart, Batch Analytics, "
        "Benchmarks, and Live Ingest Demo here with centered Figure captions below each image.]",
        italic=True,
    )

    # CHAPTER 12
    _add_chapter(doc, 12, "BIBLIOGRAPHY")
    refs = [
        "[1] Apache Software Foundation, 'Apache Hadoop 3.3.6 HDFS & YARN Documentation,' https://hadoop.apache.org/docs/r3.3.6/",
        "[2] Apache Software Foundation, 'Apache HBase 2.6 Reference Guide,' https://hbase.apache.org/book.html",
        "[3] Apache Software Foundation, 'Apache Hive 4.0 Language Manual,' https://hive.apache.org/",
        "[4] Apache Software Foundation, 'Apache ZooKeeper 3.8.4 Documentation,' https://zookeeper.apache.org/",
        "[5] L. George, 'HBase: The Definitive Guide,' O'Reilly Media.",
        "[6] T. White, 'Hadoop: The Definitive Guide,' 4th ed., O'Reilly Media.",
        "[7] Streamlit Inc., 'Streamlit & Plotly Visualization Documentation,' https://docs.streamlit.io/",
    ]
    for ref in refs:
        _add_para(doc, ref, size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6)

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))
    print(f"Generated {OUT_DOCX}")


if __name__ == "__main__":
    build_report()
