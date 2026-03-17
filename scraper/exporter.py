"""
exporter.py — Export scraped business records to CSV and Excel.

Functions:
  export_csv   → saves to results/<filename>.csv
  export_excel → saves to results/<filename>.xlsx  (requires openpyxl)
  print_summary → prints a Rich table summary to stdout
"""

import csv
import json
import os
import logging
from datetime import datetime
from typing import List, Dict, Any

logger = logging.getLogger("gmaps_scraper")

# ------------------------------------------------------------------
# Output directory
# ------------------------------------------------------------------

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")


def _ensure_results_dir() -> str:
    """Create the results/ directory if it doesn't exist and return its path."""
    path = os.path.abspath(RESULTS_DIR)
    os.makedirs(path, exist_ok=True)
    return path


# ------------------------------------------------------------------
# CSV export
# ------------------------------------------------------------------

FIELDNAMES = [
    "Business_Name",
    "Category",
    "Address",
    "City",
    "Phone_Number",
    "Rating",
    "Number_of_Reviews",
    "Website",
    "Website_Status",
    "Google_Maps_Link",
]


def export_csv(
    records: List[Dict[str, Any]],
    filename: str = "tamilnadu_business_leads.csv",
) -> str:
    """
    Write records to a CSV file inside results/.

    Args:
        records:  List of business record dicts.
        filename: Output filename (just the basename).

    Returns:
        Absolute path to the saved CSV file.
    """
    out_dir = _ensure_results_dir()
    filepath = os.path.join(out_dir, filename)

    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        # utf-8-sig adds a BOM so Excel opens it correctly without garbled chars
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)

    logger.info(f"CSV saved → {filepath}")
    return filepath


# ------------------------------------------------------------------
# JSON export (for dashboard)
# ------------------------------------------------------------------

def export_json(
    records: List[Dict[str, Any]],
    filename: str = "tamilnadu_business_leads.json",
) -> str:
    """Write records to a JSON file for use by the web dashboard."""
    out_dir = _ensure_results_dir()
    filepath = os.path.join(out_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    logger.info(f"JSON saved → {filepath}")
    return filepath


# ------------------------------------------------------------------
# Excel export (optional — requires openpyxl)
# ------------------------------------------------------------------

def export_excel(
    records: List[Dict[str, Any]],
    filename: str = "tamilnadu_business_leads.xlsx",
) -> str:
    """
    Write records to an Excel (.xlsx) file.
    Requires: pip install openpyxl

    Includes:
      - Auto-column widths
      - Header row with bold + colour formatting
      - Hyperlinks on the Google_Maps_Link column
    Returns:
        Absolute path to the saved XLSX file.
    """
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        logger.error(
            "openpyxl is not installed. Run: pip install openpyxl\n"
            "Skipping Excel export."
        )
        return ""

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Business Leads"

    # --- Header row styling ---
    header_fill = PatternFill(
        start_color="1F2937", end_color="1F2937", fill_type="solid"
    )
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_align = Alignment(horizontal="center", vertical="center")

    ws.append(FIELDNAMES)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_align

    # --- Data rows ---
    gmaps_col_idx = FIELDNAMES.index("Google_Maps_Link") + 1  # 1-indexed

    for row_idx, record in enumerate(records, start=2):
        row_data = [record.get(f, "") for f in FIELDNAMES]
        ws.append(row_data)

        # Make the Google Maps link a clickable hyperlink
        gmaps_link = record.get("Google_Maps_Link", "")
        if gmaps_link:
            cell = ws.cell(row=row_idx, column=gmaps_col_idx)
            cell.hyperlink = gmaps_link
            cell.value = "Open Map"
            cell.font = Font(color="60A5FA", underline="single")

        # Highlight "No Website" rows with a subtle red tint
        if record.get("Website_Status") == "No Website":
            for col_idx in range(1, len(FIELDNAMES) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = PatternFill(
                    start_color="FEF2F2", end_color="FEF2F2", fill_type="solid"
                )

    # --- Auto-fit column widths ---
    for col_idx, col in enumerate(ws.columns, start=1):
        max_width = max(
            (len(str(cell.value)) for cell in col if cell.value), default=10
        )
        ws.column_dimensions[get_column_letter(col_idx)].width = min(
            max_width + 4, 60
        )

    # Freeze header row
    ws.freeze_panes = "A2"

    out_dir = _ensure_results_dir()
    filepath = os.path.join(out_dir, filename)
    wb.save(filepath)
    logger.info(f"Excel saved → {filepath}")
    return filepath


# ------------------------------------------------------------------
# Summary stats
# ------------------------------------------------------------------

def get_summary_stats(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Return a dict of summary statistics over the scraped records."""
    total = len(records)
    no_website = sum(1 for r in records if r.get("Website_Status") == "No Website")
    has_website = total - no_website

    by_city: Dict[str, int] = {}
    by_category: Dict[str, int] = {}

    for r in records:
        city = r.get("City", "Unknown")
        cat = r.get("Category", "Unknown")
        by_city[city] = by_city.get(city, 0) + 1
        by_category[cat] = by_category.get(cat, 0) + 1

    return {
        "total":        total,
        "no_website":   no_website,
        "has_website":  has_website,
        "by_city":      dict(sorted(by_city.items(), key=lambda x: -x[1])),
        "by_category":  dict(sorted(by_category.items(), key=lambda x: -x[1])),
    }
