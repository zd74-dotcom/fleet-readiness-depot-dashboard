"""Stdlib-only generator for the interactive Fleet Readiness Excel/Sheets workbook.

Reads `data/processed/dashboard_data.json` and writes:
  deliverables/Depot_Readiness_Scorecard_and_Model.xlsx

Worksheets:
  1. Depot_KPI_Scorecard     - Target-anchored SLA scorecard (3-tier RAG + last-30d trend)
  2. WhatIf_Scenario_Model   - Live editable 4-lever simulator matching simulator_model.py
  3. Weekly_SPC_Control_Log  - 26-week XmR SPC limits & out-of-control signal flags
  4. Control_Plan_RACI       - 11-row operational Control Plan with safety-first guardrails

Zero third-party dependencies required (builds strict OOXML via stdlib zipfile/xml).
"""

from __future__ import annotations

import json
import math
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_JSON_PATH = PROJECT_ROOT / "data" / "processed" / "dashboard_data.json"
OUTPUT_XLSX_PATH = PROJECT_ROOT / "deliverables" / "Depot_Readiness_Scorecard_and_Model.xlsx"


def _col_letter(idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    out = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        out.append(chr(65 + rem))
    return "".join(reversed(out))


def _ref(col: int, row: int) -> str:
    return f"{_col_letter(col)}{row}"


def _xml_text(s: str) -> str:
    return escape(str(s), {'"': "&quot;"})


def _cell_str(col: int, row: int, text: str, style: int = 0) -> str:
    r = _ref(col, row)
    return f'<c r="{r}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{_xml_text(text)}</t></is></c>'


def _cell_num(col: int, row: int, val: float | int, style: int = 0) -> str:
    r = _ref(col, row)
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return f'<c r="{r}" s="{style}"/>'
    if isinstance(val, int):
        vstr = str(val)
    else:
        vstr = f"{val:.10g}"
    return f'<c r="{r}" s="{style}"><v>{vstr}</v></c>'


def _cell_formula_num(col: int, row: int, formula: str, cached: float | int, style: int = 0) -> str:
    r = _ref(col, row)
    vstr = str(cached) if isinstance(cached, int) else f"{float(cached):.10f}".rstrip("0").rstrip(".")
    if vstr in ("", "-0"):
        vstr = "0"
    return f'<c r="{r}" s="{style}"><f>{escape(formula)}</f><v>{vstr}</v></c>'


def _cell_formula_str(col: int, row: int, formula: str, cached: str, style: int = 0) -> str:
    r = _ref(col, row)
    return f'<c r="{r}" s="{style}" t="str"><f>{escape(formula)}</f><v>{_xml_text(cached)}</v></c>'


def _cell_empty(col: int, row: int, style: int = 0) -> str:
    return f'<c r="{_ref(col, row)}" s="{style}"/>'


def _row_xml(row_num: int, cells: list[str], height: float | None = None) -> str:
    ht = f' ht="{height:.1f}" customHeight="1"' if height is not None else ""
    return f'<row r="{row_num}"{ht}>' + "".join(cells) + "</row>"


def _sheet_xml(
    rows_xml: list[str],
    col_widths: list[float],
    merges: list[str] | None = None,
    freeze_row: int | None = None,
    freeze_col: int = 0,
    cond_formats: list[str] | None = None,
    tab_selected: bool = False,
) -> str:
    sel = ' tabSelected="1"' if tab_selected else ""
    if freeze_row or freeze_col:
        top_left = _ref(freeze_col + 1, (freeze_row or 0) + 1)
        pane_attrs = []
        if freeze_col:
            pane_attrs.append(f'xSplit="{freeze_col}"')
        if freeze_row:
            pane_attrs.append(f'ySplit="{freeze_row}"')
        pane_attrs.append(f'topLeftCell="{top_left}"')
        active_pane = "bottomRight" if (freeze_row and freeze_col) else ("bottomLeft" if freeze_row else "topRight")
        pane_attrs.append(f'activePane="{active_pane}"')
        pane_attrs.append('state="frozen"')
        pane_xml = f'<pane {" ".join(pane_attrs)}/>'
    else:
        pane_xml = ""

    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{w:.1f}" customWidth="1"/>'
        for i, w in enumerate(col_widths, start=1)
    )
    merge_xml = ""
    if merges:
        merge_xml = f'<mergeCells count="{len(merges)}">' + "".join(f'<mergeCell ref="{m}"/>' for m in merges) + "</mergeCells>"
    cf_xml = "".join(cond_formats or [])

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheetViews><sheetView{sel} showGridLines="1" workbookViewId="0">{pane_xml}</sheetView></sheetViews>'
        '<sheetFormatPr defaultRowHeight="18"/>'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f"{merge_xml}"
        f"{cf_xml}"
        '<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>'
        "</worksheet>"
    )


def _styles_xml() -> str:
    """Create OOXML stylesheet with explicit fonts, fills, borders, number formats, and DXFs."""
    # Style index legend (cellXfs):
    # 0: Default text (Calibri 10)
    # 1: Title banner (white bold 14 on navy #0F172A)
    # 2: Subtitle (slate #334155 italic 9.5 on light gray #F1F5F9)
    # 3: Section banner (navy bold 10.5 on teal-soft #CCFBF1)
    # 4: Table header (white bold 9.5 on navy #1E293B, centered, wrap)
    # 5: Table text white
    # 6: Table text zebra (#F8FAFC)
    # 7: Table text bold white
    # 8: Rollup text bold (#E2E8F0)
    # 9: Percent 0.0% white
    # 10: Percent 0.0% zebra
    # 11: Percent 0.0% bold rollup
    # 12: Number 0.00 white
    # 13: Number 0.00 zebra
    # 14: Number 0.00 bold rollup
    # 15: Integer #,##0 white
    # 16: Integer #,##0 zebra
    # 17: Integer #,##0 bold rollup
    # 18: Editable blue input percent 0.0% (#DBEAFE, bold blue #1D4ED8)
    # 19: Editable blue input decimal 0.00 (#DBEAFE, bold blue #1D4ED8)
    # 20: KPI Card Label (muted bold 9 on #F1F5F9)
    # 21: KPI Card Value % 0.00% (navy bold 12 on #F8FAFC)
    # 22: KPI Card Value 0.00 (navy bold 12 on #F8FAFC)
    # 23: KPI Card Value #,##0 (navy bold 12 on #F8FAFC)
    # 24: KPI Card Value +0.00" pp" (teal bold 12 on #F8FAFC)
    # 25: Percent 0.00% white (for SPC precision)
    # 26: Percent 0.00% zebra
    # 27: Percent 0.00% bold rollup
    # 28: Number 0.0 white
    # 29: Number 0.0 zebra
    # 30: Number 0.0 bold rollup
    # 31: Centered text white (RAG/Status/Badge)
    # 32: Centered text zebra
    # 33: Centered bold rollup
    # 34: Wrap left text white (Control Plan)
    # 35: Wrap left text zebra
    # 36: KPI Card Value +0.00;-0.00;0.00 (teal bold 12 on #F8FAFC)
    # 37: Percent delta +0.0%;-0.0%;0.0% white
    # 38: Percent delta +0.0%;-0.0%;0.0% zebra
    # 39: Table header left-aligned (white bold 9.5 on #1E293B)
    # 40: Reference note text (slate 9, wrap, #FEFCE8)
    # 41: Hidden/compact reference number 0.00 (gray 9)
    # 42: Reference header (white bold 9 on #475569)
    #
    # DXF index legend (conditionalFormatting):
    # 0: GREEN  (fill #DCFCE7, font bold #166534)
    # 1: YELLOW (fill #FEF3C7, font bold #92400E)
    # 2: RED    (fill #FEE2E2, font bold #991B1B)
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="6">
    <numFmt numFmtId="164" formatCode="0.0%"/>
    <numFmt numFmtId="165" formatCode="0.00%"/>
    <numFmt numFmtId="166" formatCode="0.00"/>
    <numFmt numFmtId="167" formatCode="0.0"/>
    <numFmt numFmtId="168" formatCode="+0.00&quot; pp&quot;;-0.00&quot; pp&quot;;0.00&quot; pp&quot;"/>
    <numFmt numFmtId="169" formatCode="+0.00;-0.00;0.00"/>
  </numFmts>
  <fonts count="10">
    <font><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="14"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><i/><sz val="9.5"/><color rgb="FF334155"/><name val="Calibri"/></font>
    <font><b/><sz val="10.5"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="9.5"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF1D4ED8"/><name val="Calibri"/></font>
    <font><b/><sz val="8.5"/><color rgb="FF475569"/><name val="Calibri"/></font>
    <font><b/><sz val="12"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="12"/><color rgb="FF0F766E"/><name val="Calibri"/></font>
  </fonts>
  <fills count="10">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF0F172A"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFCCFBF1"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF1E293B"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE2E8F0"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFDBEAFE"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEFCE8"/></patternFill></fill>
  </fills>
  <borders count="4">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFCBD5E1"/></left>
      <right style="thin"><color rgb="FFCBD5E1"/></right>
      <top style="thin"><color rgb="FFCBD5E1"/></top>
      <bottom style="thin"><color rgb="FFCBD5E1"/></bottom>
      <diagonal/>
    </border>
    <border>
      <left style="thin"><color rgb="FF94A3B8"/></left>
      <right style="thin"><color rgb="FF94A3B8"/></right>
      <top style="medium"><color rgb="FF0F172A"/></top>
      <bottom style="medium"><color rgb="FF0F172A"/></bottom>
      <diagonal/>
    </border>
    <border>
      <left style="medium"><color rgb="FF1D4ED8"/></left>
      <right style="medium"><color rgb="FF1D4ED8"/></right>
      <top style="medium"><color rgb="FF1D4ED8"/></top>
      <bottom style="medium"><color rgb="FF1D4ED8"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="43">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1" indent="1"/></xf>
    <xf numFmtId="0" fontId="3" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
    <xf numFmtId="0" fontId="4" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="6" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="7" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="164" fontId="5" fillId="7" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="166" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="166" fontId="0" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="166" fontId="5" fillId="7" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="3" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="3" fontId="0" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="3" fontId="5" fillId="7" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="164" fontId="6" fillId="8" borderId="3" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="166" fontId="6" fillId="8" borderId="3" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="0" fontId="7" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="165" fontId="8" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="166" fontId="8" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="3" fontId="8" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="168" fontId="9" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="165" fontId="0" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="165" fontId="5" fillId="7" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="167" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="167" fontId="0" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="167" fontId="5" fillId="7" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="6" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="7" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="6" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="169" fontId="9" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="0" fontId="4" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="2" fillId="9" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="166" fontId="7" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="0" fontId="4" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
  </cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
  <dxfs count="3">
    <dxf><font><b/><color rgb="FF166534"/></font><fill><patternFill patternType="solid"><bgColor rgb="FFDCFCE7"/></patternFill></fill></dxf>
    <dxf><font><b/><color rgb="FF92400E"/></font><fill><patternFill patternType="solid"><bgColor rgb="FFFEF3C7"/></patternFill></fill></dxf>
    <dxf><font><b/><color rgb="FF991B1B"/></font><fill><patternFill patternType="solid"><bgColor rgb="FFFEE2E2"/></patternFill></fill></dxf>
  </dxfs>
</styleSheet>"""


def _cf_rag_text(sqref: str, start_prio: int) -> str:
    return (
        f'<conditionalFormatting sqref="{sqref}">'
        f'<cfRule type="cellIs" dxfId="0" priority="{start_prio}" operator="equal"><formula>"GREEN"</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="1" priority="{start_prio + 1}" operator="equal"><formula>"YELLOW"</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="2" priority="{start_prio + 2}" operator="equal"><formula>"RED"</formula></cfRule>'
        "</conditionalFormatting>"
    )


def _cf_spc_text(sqref: str, start_prio: int) -> str:
    return (
        f'<conditionalFormatting sqref="{sqref}">'
        f'<cfRule type="cellIs" dxfId="2" priority="{start_prio}" operator="equal"><formula>"SIGNAL"</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="0" priority="{start_prio + 1}" operator="equal"><formula>"IN CONTROL"</formula></cfRule>'
        "</conditionalFormatting>"
    )


def _cf_higher_better(sqref: str, green_ref: str, yellow_ref: str, start_prio: int) -> str:
    return (
        f'<conditionalFormatting sqref="{sqref}">'
        f'<cfRule type="cellIs" dxfId="0" priority="{start_prio}" operator="greaterThanOrEqual"><formula>{green_ref}</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="1" priority="{start_prio + 1}" operator="between"><formula>{yellow_ref}</formula><formula>{green_ref}</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="2" priority="{start_prio + 2}" operator="lessThan"><formula>{yellow_ref}</formula></cfRule>'
        "</conditionalFormatting>"
    )


def _cf_lower_better(sqref: str, green_ref: str, yellow_ref: str, start_prio: int) -> str:
    return (
        f'<conditionalFormatting sqref="{sqref}">'
        f'<cfRule type="cellIs" dxfId="0" priority="{start_prio}" operator="lessThanOrEqual"><formula>{green_ref}</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="1" priority="{start_prio + 1}" operator="between"><formula>{green_ref}</formula><formula>{yellow_ref}</formula></cfRule>'
        f'<cfRule type="cellIs" dxfId="2" priority="{start_prio + 2}" operator="greaterThan"><formula>{yellow_ref}</formula></cfRule>'
        "</conditionalFormatting>"
    )


def _target_score(actual: float, target: float, yellow: float, higher_better: bool) -> float:
    """Target-anchored 0-100 score: 100 at/above target, 70 at yellow, linearly decaying below."""
    if higher_better:
        if actual >= target:
            return 100.0
        span = max(target - yellow, 1e-6)
        return max(0.0, min(100.0, 70.0 + 30.0 * (actual - yellow) / span))
    else:
        if actual <= target:
            return 100.0
        span = max(yellow - target, 1e-6)
        return max(0.0, min(100.0, 70.0 + 30.0 * (yellow - actual) / span))


def _rag_label(score: float, dt_pct: float, rdy_pct: float, otd_pct: float, mttr: float) -> str:
    if score >= 85.0 and dt_pct <= 0.045 and rdy_pct >= 0.88 and otd_pct >= 0.90 and mttr <= 4.5:
        return "GREEN"
    if score >= 65.0 and dt_pct <= 0.055 and rdy_pct >= 0.85:
        return "YELLOW"
    return "RED"


def _build_sheet1_scorecard(data: dict) -> str:
    full = data["windows"]["full_180d"]
    depots = full["depot_scorecard"]
    last30_map = {d["depot_id"]: d for d in data["windows"]["last_30d"]["depot_scorecard"]}
    net = full["network"]["kpis"]

    rows: list[str] = []
    merges = ["A1:N1", "A2:N2", "A3:N3", "A8:N8", "A18:N18"]

    rows.append(_row_xml(1, [_cell_str(1, 1, "AUTONOMOUS FLEET READINESS — DEPOT KPI SCORECARD (180D)", 1)] + [_cell_empty(c, 1, 1) for c in range(2, 15)], 28))
    rows.append(_row_xml(2, [_cell_str(1, 2, "Simulated telemetry (seed=42, 200 AVs, 6 depots, 2026-06-01 to 2026-11-27). Target-anchored RAG replaces N=6 min-max scoring so AUS-01 (87.82% 180d / 88.86% last-30d) is graded vs. SLA targets, not forced to 0.0.", 2)] + [_cell_empty(c, 2, 2) for c in range(2, 15)], 26))

    # Row 3-6: SLA Threshold Reference Table
    rows.append(_row_xml(3, [_cell_str(1, 3, "1. SLA Threshold Reference (Blue cells editable — drives conditional formatting & Target-Anchored Score formulas)", 3)] + [_cell_empty(c, 3, 3) for c in range(2, 15)], 20))
    rows.append(_row_xml(4, [
        _cell_str(1, 4, "Threshold Tier", 4),
        _cell_str(2, 4, "Direction", 4),
        _cell_str(3, 4, "Readiness %", 4),
        _cell_str(4, 4, "Pre-Shift %", 4),
        _cell_str(5, 4, "MTTR (h)", 4),
        _cell_str(6, 4, "Utilization %", 4),
        _cell_str(7, 4, "TAT (h)", 4),
        _cell_str(8, 4, "Downtime %", 4),
        _cell_str(9, 4, "OTD %", 4),
        _cell_str(10, 4, "Score Weighting", 4),
        _cell_str(11, 4, "Rdy / MTTR / Util / TAT / DT / OTD", 4),
        _cell_empty(12, 4, 4), _cell_empty(13, 4, 4), _cell_empty(14, 4, 4),
    ], 24))
    merges.append("K4:N4")
    merges.append("K5:N5")
    merges.append("K6:N6")

    rows.append(_row_xml(5, [
        _cell_str(1, 5, "Green (SLA Target)", 7),
        _cell_str(2, 5, "See metric", 31),
        _cell_num(3, 5, 0.88, 18),
        _cell_num(4, 5, 0.92, 18),
        _cell_num(5, 5, 4.50, 19),
        _cell_num(6, 5, 0.68, 18),
        _cell_num(7, 5, 4.00, 19),
        _cell_num(8, 5, 0.045, 18),
        _cell_num(9, 5, 0.94, 18),
        _cell_str(10, 5, "Weights Sum = 100%", 31),
        _cell_str(11, 5, "25% Readiness | 20% MTTR | 15% Util | 10% TAT | 10% DT | 20% OTD", 5),
        _cell_empty(12, 5, 5), _cell_empty(13, 5, 5), _cell_empty(14, 5, 5),
    ], 20))
    rows.append(_row_xml(6, [
        _cell_str(1, 6, "Yellow (Watch Band)", 7),
        _cell_str(2, 6, "Warning", 32),
        _cell_num(3, 6, 0.85, 18),
        _cell_num(4, 6, 0.88, 18),
        _cell_num(5, 6, 5.50, 19),
        _cell_num(6, 6, 0.62, 18),
        _cell_num(7, 6, 4.80, 19),
        _cell_num(8, 6, 0.055, 18),
        _cell_num(9, 6, 0.88, 18),
        _cell_str(10, 6, "24h Conservation", 32),
        _cell_str(11, 6, "Downtime <= 4.5% is algebraically aligned with Readiness >= 88% + Charging 7.5%", 6),
        _cell_empty(12, 6, 6), _cell_empty(13, 6, 6), _cell_empty(14, 6, 6),
    ], 20))
    rows.append(_row_xml(7, [], 8))

    # Row 8-16: Depot Scorecard Table
    rows.append(_row_xml(8, [_cell_str(1, 8, "2. Depot Performance Scorecard (Full 180-Day Window + Last-30d Recovery Trend)", 3)] + [_cell_empty(c, 8, 3) for c in range(2, 15)], 20))
    headers = [
        "Depot ID", "Archetype", "AVs", "Readiness %\n(180d)", "Readiness %\n(Last 30d)",
        "Pre-Shift %", "MTTR (h)", "Util. %", "TAT (h)", "Downtime %",
        "OTD %", "PCE %", "Target-Anchored\nScore (0-100)", "RAG Status",
    ]
    rows.append(_row_xml(9, [_cell_str(c, 9, h, 4) for c, h in enumerate(headers, start=1)], 30))

    weights = {"rdy": 0.25, "mttr": 0.20, "util": 0.15, "tat": 0.10, "dt": 0.10, "otd": 0.20}
    for i, d in enumerate(depots):
        r = 10 + i
        zebra = i % 2 == 1
        s_txt = 6 if zebra else 5
        s_int = 16 if zebra else 15
        s_pct = 26 if zebra else 25
        s_dec = 13 if zebra else 12
        s_one = 29 if zebra else 28
        s_ctr = 32 if zebra else 31

        rdy = d["readiness_rate_pct"] / 100.0
        rdy30 = last30_map[d["depot_id"]]["readiness_rate_pct"] / 100.0
        pre = d["pre_shift_ready_pct"] / 100.0
        mttr = d["corrective_mttr_hrs"]
        util = d["fleet_utilization_pct"] / 100.0
        tat = d["maint_tat_hrs"]
        dt = d["downtime_pct"] / 100.0
        otd = d["ontime_dispatch_pct"] / 100.0
        pce = d["pce_pct"] / 100.0

        score_cached = (
            weights["rdy"] * _target_score(rdy, 0.88, 0.85, True)
            + weights["mttr"] * _target_score(mttr, 4.50, 5.50, False)
            + weights["util"] * _target_score(util, 0.68, 0.62, True)
            + weights["tat"] * _target_score(tat, 4.00, 4.80, False)
            + weights["dt"] * _target_score(dt, 0.045, 0.055, False)
            + weights["otd"] * _target_score(otd, 0.94, 0.88, True)
        )
        rag_cached = _rag_label(score_cached, dt, rdy, otd, mttr)

        score_formula = (
            f"0.25*IF(D{r}>=$C$5,100,MAX(0,MIN(100,70+30*(D{r}-$C$6)/($C$5-$C$6))))"
            f"+0.20*IF(G{r}<=$E$5,100,MAX(0,MIN(100,70+30*($E$6-G{r})/($E$6-$E$5))))"
            f"+0.15*IF(H{r}>=$F$5,100,MAX(0,MIN(100,70+30*(H{r}-$F$6)/($F$5-$F$6))))"
            f"+0.10*IF(I{r}<=$G$5,100,MAX(0,MIN(100,70+30*($G$6-I{r})/($G$6-$G$5))))"
            f"+0.10*IF(J{r}<=$H$5,100,MAX(0,MIN(100,70+30*($H$6-J{r})/($H$6-$H$5))))"
            f"+0.20*IF(K{r}>=$I$5,100,MAX(0,MIN(100,70+30*(K{r}-$I$6)/($I$5-$I$6))))"
        )
        rag_formula = (
            f'IF(AND(M{r}>=85,J{r}<=$H$5,D{r}>=$C$5,K{r}>=0.90,G{r}<=$E$5),"GREEN",'
            f'IF(AND(M{r}>=65,J{r}<=$H$6,D{r}>=$C$6),"YELLOW","RED"))'
        )

        rows.append(_row_xml(r, [
            _cell_str(1, r, d["depot_id"], s_txt),
            _cell_str(2, r, d["archetype"], s_txt),
            _cell_num(3, r, int(d["vehicle_count"]), s_int),
            _cell_num(4, r, rdy, s_pct),
            _cell_num(5, r, rdy30, s_pct),
            _cell_num(6, r, pre, s_pct),
            _cell_num(7, r, mttr, s_dec),
            _cell_num(8, r, util, s_pct),
            _cell_num(9, r, tat, s_dec),
            _cell_num(10, r, dt, s_pct),
            _cell_num(11, r, otd, s_pct),
            _cell_num(12, r, pce, s_pct),
            _cell_formula_num(13, r, score_formula, round(score_cached, 2), s_one),
            _cell_formula_str(14, r, rag_formula, rag_cached, s_ctr),
        ], 20))

    # Row 16: Network Rollup (AV-weighted where appropriate)
    net_rdy = net["readiness_rate_pct"] / 100.0
    net_rdy30 = sum(last30_map[d["depot_id"]]["readiness_rate_pct"] * d["vehicle_count"] for d in depots) / sum(d["vehicle_count"] for d in depots) / 100.0
    net_pre = net["pre_shift_ready_pct"] / 100.0
    net_mttr = net["corrective_mttr_hrs"]
    net_util = net["fleet_utilization_pct"] / 100.0
    net_tat = net["maint_tat_hrs"]
    net_dt = net["downtime_pct"] / 100.0
    net_otd = net["ontime_dispatch_pct"] / 100.0
    net_pce = net["pce_pct"] / 100.0
    net_score = (
        weights["rdy"] * _target_score(net_rdy, 0.88, 0.85, True)
        + weights["mttr"] * _target_score(net_mttr, 4.50, 5.50, False)
        + weights["util"] * _target_score(net_util, 0.68, 0.62, True)
        + weights["tat"] * _target_score(net_tat, 4.00, 4.80, False)
        + weights["dt"] * _target_score(net_dt, 0.045, 0.055, False)
        + weights["otd"] * _target_score(net_otd, 0.94, 0.88, True)
    )
    net_rag = _rag_label(net_score, net_dt, net_rdy, net_otd, net_mttr)
    net_score_f = (
        "0.25*IF(D16>=$C$5,100,MAX(0,MIN(100,70+30*(D16-$C$6)/($C$5-$C$6))))"
        "+0.20*IF(G16<=$E$5,100,MAX(0,MIN(100,70+30*($E$6-G16)/($E$6-$E$5))))"
        "+0.15*IF(H16>=$F$5,100,MAX(0,MIN(100,70+30*(H16-$F$6)/($F$5-$F$6))))"
        "+0.10*IF(I16<=$G$5,100,MAX(0,MIN(100,70+30*($G$6-I16)/($G$6-$G$5))))"
        "+0.10*IF(J16<=$H$5,100,MAX(0,MIN(100,70+30*($H$6-J16)/($H$6-$H$5))))"
        "+0.20*IF(K16>=$I$5,100,MAX(0,MIN(100,70+30*(K16-$I$6)/($I$5-$I$6))))"
    )
    net_rag_f = 'IF(AND(M16>=85,J16<=$H$5,D16>=$C$5,K16>=0.90,G16<=$E$5),"GREEN",IF(AND(M16>=65,J16<=$H$6,D16>=$C$6),"YELLOW","RED"))'
    rows.append(_row_xml(16, [
        _cell_str(1, 16, "NETWORK", 8),
        _cell_str(2, 16, "AV-Weighted Rollup (200 AVs)", 8),
        _cell_formula_num(3, 16, "SUM(C10:C15)", 200, 17),
        _cell_formula_num(4, 16, "SUMPRODUCT(C10:C15,D10:D15)/SUM(C10:C15)", net_rdy, 27),
        _cell_formula_num(5, 16, "SUMPRODUCT(C10:C15,E10:E15)/SUM(C10:C15)", net_rdy30, 27),
        _cell_formula_num(6, 16, "SUMPRODUCT(C10:C15,F10:F15)/SUM(C10:C15)", net_pre, 27),
        _cell_formula_num(7, 16, "SUMPRODUCT(C10:C15,G10:G15)/SUM(C10:C15)", net_mttr, 14),
        _cell_formula_num(8, 16, "SUMPRODUCT(C10:C15,H10:H15)/SUM(C10:C15)", net_util, 27),
        _cell_formula_num(9, 16, "SUMPRODUCT(C10:C15,I10:I15)/SUM(C10:C15)", net_tat, 14),
        _cell_formula_num(10, 16, "SUMPRODUCT(C10:C15,J10:J15)/SUM(C10:C15)", net_dt, 27),
        _cell_formula_num(11, 16, "SUMPRODUCT(C10:C15,K10:K15)/SUM(C10:C15)", net_otd, 27),
        _cell_formula_num(12, 16, "SUMPRODUCT(C10:C15,L10:L15)/SUM(C10:C15)", net_pce, 27),
        _cell_formula_num(13, 16, net_score_f, round(net_score, 2), 30),
        _cell_formula_str(14, 16, net_rag_f, net_rag, 33),
    ], 22))
    rows.append(_row_xml(17, [], 10))
    rows.append(_row_xml(18, [_cell_str(1, 18, "Notes: (1) Network row uses AV-weighted SUMPRODUCT for instant Excel/Sheets compatibility (exact WO/dispatch-weighted MTTR=4.35h, OTD=88.29%). (2) AUS-01 improved from 87.82% (180d) to 88.86% (last 30d), crossing above the 88.0% readiness SLA.", 40)] + [_cell_empty(c, 18, 40) for c in range(2, 15)], 28))

    cfs = [
        _cf_higher_better("D10:F16", "$C$5", "$C$6", 1),
        _cf_lower_better("G10:G16", "$E$5", "$E$6", 4),
        _cf_higher_better("H10:H16", "$F$5", "$F$6", 7),
        _cf_lower_better("I10:I16", "$G$5", "$G$6", 10),
        _cf_lower_better("J10:J16", "$H$5", "$H$6", 13),
        _cf_higher_better("K10:K16", "$I$5", "$I$6", 16),
        _cf_rag_text("N10:N16", 19),
    ]
    widths = [12.0, 24.0, 6.5, 13.0, 13.0, 12.0, 10.0, 11.0, 9.5, 11.5, 10.5, 10.0, 15.0, 12.0]
    return _sheet_xml(rows, widths, merges=merges, freeze_row=9, freeze_col=1, cond_formats=cfs, tab_selected=True)


def _eval_sim_py(dp: dict, pi: float, cd: float, ff: float, ds: float, elast: float, min_ret: float) -> dict:
    cd_eff = min(cd, 1.0 - min_ret)
    c_surv = 1.0 - ff
    c_count_new = dp["c_count"] * c_surv
    c_tat_base = dp["c_intake"] + dp["c_parts"] + dp["c_diag"] + dp["c_calib"] + dp["c_repair"]
    c_tat_new = ((dp["c_intake"] + dp["c_parts"]) * (1 - pi) + (dp["c_diag"] + dp["c_calib"]) * (1 - cd_eff) + dp["c_repair"]) * c_surv
    p_tat_base = dp["p_intake"] + dp["p_parts"] + dp["p_diag"] + dp["p_calib"] + dp["p_repair"]
    p_tat_new = (dp["p_intake"] + dp["p_parts"]) * (1 - pi) + (dp["p_diag"] + dp["p_calib"]) * (1 - cd_eff) + dp["p_repair"]
    c_ratio = c_tat_new / c_tat_base if c_tat_base > 0 else 1.0
    p_ratio = p_tat_new / p_tat_base if p_tat_base > 0 else 1.0
    dt_base = dp["unsched_dt_hrs"] + dp["pm_dt_hrs"]
    dt_new = dp["unsched_dt_hrs"] * c_ratio + dp["pm_dt_hrs"] * p_ratio
    hrs_rec = max(0.0, dt_base - dt_new)
    ready_new = min(dp["total_hours"] - dt_new, dp["ready_hrs"] + hrs_rec)
    ind_maint = min(0.65, (1.0 - c_ratio) * elast)
    ot_new = min(dp["n_dsp"], dp["n_ontime"] + dp["n_staging_fail"] * ds + dp["n_maint_fail"] * ind_maint)
    return {
        "c_count_new": c_count_new,
        "c_tat_base": c_tat_base,
        "c_tat_new": c_tat_new,
        "p_tat_base": p_tat_base,
        "p_tat_new": p_tat_new,
        "c_ratio": c_ratio,
        "p_ratio": p_ratio,
        "dt_base": dt_base,
        "dt_new": dt_new,
        "hrs_rec": hrs_rec,
        "ready_new": ready_new,
        "ot_new": ot_new,
    }


def _build_sheet2_simulator(data: dict) -> str:
    sim = data["simulator"]
    dp_map = sim["depot_params"]
    depot_ids = sorted(dp_map.keys())
    sim_days = float(sim["sim_days"])
    min_ret = float(sim["min_diag_calib_retention"])

    # Default Base levers
    pi0 = 0.40
    cd0 = 0.30
    ff0 = 0.15
    ds0 = 0.38
    el0 = 0.90

    rows: list[str] = []
    merges = ["A1:J1", "A2:J2", "A3:J3", "A11:J11", "A15:J15", "A24:J24"]

    rows.append(_row_xml(1, [_cell_str(1, 1, "WHAT-IF DEPOT OPTIMIZATION SIMULATOR (EXACT PYTHON PARITY)", 1)] + [_cell_empty(c, 1, 1) for c in range(2, 11)], 28))
    rows.append(_row_xml(2, [_cell_str(1, 2, "Edit the blue cells (rows 5–9) to test operational scenarios. Formulas implement the exact multiplicative survival logic and 35% calibration/diagnostics safety floor from src/simulator_model.py.", 2)] + [_cell_empty(c, 2, 2) for c in range(2, 11)], 24))

    rows.append(_row_xml(3, [_cell_str(1, 3, "1. Editable Lever Inputs (Defaults = Base Recommended Scenario)", 3)] + [_cell_empty(c, 3, 3) for c in range(2, 11)], 20))
    rows.append(_row_xml(4, [
        _cell_str(1, 4, "Lever / Parameter", 39),
        _cell_str(2, 4, "Input Value", 4),
        _cell_str(3, 4, "Effective Cap", 4),
        _cell_str(4, 4, "Operational Mechanism / Safety Guardrail", 39),
        _cell_empty(5, 4, 4), _cell_empty(6, 4, 4), _cell_empty(7, 4, 4), _cell_empty(8, 4, 4), _cell_empty(9, 4, 4), _cell_empty(10, 4, 4),
    ], 22))
    merges.extend(["D4:J4", "D5:J5", "D6:J6", "D7:J7", "D8:J8", "D9:J9"])

    rows.append(_row_xml(5, [_cell_str(1, 5, "Intake & Parts Wait Reduction", 5), _cell_num(2, 5, pi0, 18), _cell_formula_num(3, 5, "MAX(0,MIN(1,B5))", pi0, 9), _cell_str(4, 5, "Pre-positioned spares kits + <2h fast-track triage (zero safety-gate impact).", 5)] + [_cell_empty(c, 5, 5) for c in range(5, 11)], 20))
    rows.append(_row_xml(6, [_cell_str(1, 6, "Diagnostics & Calib Time Reduction", 6), _cell_num(2, 6, cd0, 18), _cell_formula_num(3, 6, "MAX(0,MIN(0.65,B6))", min(cd0, 0.65), 10), _cell_str(4, 6, "Automated sensor rigs & log triage; hard-capped at 65% max cut (35% soak-time floor).", 6)] + [_cell_empty(c, 6, 6) for c in range(5, 11)], 20))
    rows.append(_row_xml(7, [_cell_str(1, 7, "Corrective Fault Frequency Reduction", 5), _cell_num(2, 7, ff0, 18), _cell_formula_num(3, 7, "MAX(0,MIN(1,B7))", ff0, 9), _cell_str(4, 7, "Predictive telemetry & OTA stability — cuts corrective WO count only (PM unchanged).", 5)] + [_cell_empty(c, 7, 5) for c in range(5, 11)], 20))
    rows.append(_row_xml(8, [_cell_str(1, 8, "Charging / Staging Delay Reduction", 6), _cell_num(2, 8, ds0, 18), _cell_formula_num(3, 8, "MAX(0,MIN(1,B8))", ds0, 10), _cell_str(4, 8, "Smart DC fast-charger scheduling — strictly Charging Queue + Bay/Staging causes only.", 6)] + [_cell_empty(c, 8, 6) for c in range(5, 11)], 20))
    rows.append(_row_xml(9, [_cell_str(1, 9, "Maint-Return Indirect Elasticity", 5), _cell_num(2, 9, el0, 19), _cell_formula_num(3, 9, "MAX(0,MIN(1,B9))", el0, 12), _cell_str(4, 9, "Elasticity linking lower unscheduled downtime to fewer Late Return dispatch delays (cap 65%).", 5)] + [_cell_empty(c, 9, 5) for c in range(5, 11)], 20))
    rows.append(_row_xml(10, [], 8))

    # Row 11-13: Network Headline Cards
    rows.append(_row_xml(11, [_cell_str(1, 11, "2. Projected Network Impact (Live Formula Rollup from Section 3)", 3)] + [_cell_empty(c, 11, 3) for c in range(2, 11)], 20))
    kpi_labels = ["Base Readiness %", "New Readiness %", "Readiness Lift", "Base MTTR (h)", "New MTTR (h)", "Base OTD %", "New OTD %", "OTD Lift", "Annual Hrs Unlocked", "Equiv. Ready AVs (24h)"]
    rows.append(_row_xml(12, [_cell_str(c, 12, lbl, 20) for c, lbl in enumerate(kpi_labels, start=1)], 24))

    # Compute cached network totals
    evals = {did: _eval_sim_py(dp_map[did], pi0, cd0, ff0, ds0, el0, min_ret) for did in depot_ids}
    tot_hrs = sum(dp_map[d]["total_hours"] for d in depot_ids)
    tot_rdy_b = sum(dp_map[d]["ready_hrs"] for d in depot_ids)
    tot_rdy_n = sum(evals[d]["ready_new"] for d in depot_ids)
    tot_cc_b = sum(dp_map[d]["c_count"] for d in depot_ids)
    tot_cc_n = sum(evals[d]["c_count_new"] for d in depot_ids)
    tot_ct_b = sum(evals[d]["c_tat_base"] for d in depot_ids)
    tot_ct_n = sum(evals[d]["c_tat_new"] for d in depot_ids)
    tot_dsp = sum(dp_map[d]["n_dsp"] for d in depot_ids)
    tot_ot_b = sum(dp_map[d]["n_ontime"] for d in depot_ids)
    tot_ot_n = sum(evals[d]["ot_new"] for d in depot_ids)
    tot_rec = sum(evals[d]["hrs_rec"] for d in depot_ids)
    ann_hrs = tot_rec * (365.0 / sim_days)
    eq_avs = tot_rec / (sim_days * 24.0)

    rows.append(_row_xml(13, [
        _cell_formula_num(1, 13, "B22", tot_rdy_b / tot_hrs, 21),
        _cell_formula_num(2, 13, "C22", tot_rdy_n / tot_hrs, 21),
        _cell_formula_num(3, 13, "(C22-B22)*100", (tot_rdy_n - tot_rdy_b) / tot_hrs * 100.0, 24),
        _cell_formula_num(4, 13, "E22", tot_ct_b / tot_cc_b, 22),
        _cell_formula_num(5, 13, "F22", tot_ct_n / tot_cc_n, 22),
        _cell_formula_num(6, 13, "G22", tot_ot_b / tot_dsp, 21),
        _cell_formula_num(7, 13, "H22", tot_ot_n / tot_dsp, 21),
        _cell_formula_num(8, 13, "(H22-G22)*100", (tot_ot_n - tot_ot_b) / tot_dsp * 100.0, 24),
        _cell_formula_num(9, 13, "J22*365/180", ann_hrs, 23),
        _cell_formula_num(10, 13, "I13/8760", eq_avs, 36),
    ], 26))
    rows.append(_row_xml(14, [], 8))

    # Row 15-22: Per-Depot Projection Table (references hidden/lower baseline table rows 34-39)
    rows.append(_row_xml(15, [_cell_str(1, 15, "3. Per-Depot Counterfactual Results (All 6 Depots)", 3)] + [_cell_empty(c, 15, 3) for c in range(2, 11)], 20))
    d_headers = ["Depot", "Base Ready %", "New Ready %", "Lift (pp)", "Base MTTR (h)", "New MTTR (h)", "Base OTD %", "New OTD %", "OTD Lift (pp)", "180d Hrs Saved"]
    rows.append(_row_xml(16, [_cell_str(c, 16, h, 4) for c, h in enumerate(d_headers, start=1)], 26))

    for i, did in enumerate(depot_ids):
        r = 17 + i       # output row 17..22
        b = 34 + i       # reference baseline row 34..39
        dp = dp_map[did]
        ev = evals[did]
        z = i % 2 == 1
        st_txt = 6 if z else 5
        st_pct = 26 if z else 25
        st_dec = 13 if z else 12
        st_one = 29 if z else 28

        # Formulas referencing baseline table rows 34..39:
        # Col mapping in baseline table (Row 33 header, 34..39 data):
        # A=depot_id, B=total_hours, C=ready_hrs, D=unsched_dt_hrs, E=pm_dt_hrs,
        # F=c_count, G=c_intake+c_parts, H=c_diag+c_calib, I=c_repair,
        # J=p_intake+p_parts, K=p_diag+p_calib, L=p_repair,
        # M=n_dsp, N=n_ontime, O=n_staging_fail, P=n_maint_fail
        # Helper inline expressions:
        c_tat_b = f"(G{b}+H{b}+I{b})"
        c_tat_n = f"((G{b}*(1-$C$5)+H{b}*(1-$C$6)+I{b})*(1-$C$7))"
        p_tat_b = f"(J{b}+K{b}+L{b})"
        p_tat_n = f"(J{b}*(1-$C$5)+K{b}*(1-$C$6)+L{b})"
        c_rat = f"IF({c_tat_b}>0,{c_tat_n}/{c_tat_b},1)"
        p_rat = f"IF({p_tat_b}>0,{p_tat_n}/{p_tat_b},1)"
        dt_n = f"(D{b}*{c_rat}+E{b}*{p_rat})"
        hrs_rec_f = f"MAX(0,(D{b}+E{b})-{dt_n})"
        rdy_n_f = f"MIN(B{b}-{dt_n},C{b}+{hrs_rec_f})/B{b}"
        mttr_n_f = f"IF(F{b}*(1-$C$7)>0,{c_tat_n}/(F{b}*(1-$C$7)),0)"
        ot_n_f = f"MIN(M{b},N{b}+O{b}*$C$8+P{b}*MIN(0.65,(1-{c_rat})*$C$9))/M{b}"

        rows.append(_row_xml(r, [
            _cell_str(1, r, did, st_txt),
            _cell_formula_num(2, r, f"C{b}/B{b}", dp["ready_hrs"] / dp["total_hours"], st_pct),
            _cell_formula_num(3, r, rdy_n_f, ev["ready_new"] / dp["total_hours"], st_pct),
            _cell_formula_num(4, r, f"(C{r}-B{r})*100", (ev["ready_new"] - dp["ready_hrs"]) / dp["total_hours"] * 100.0, st_dec),
            _cell_formula_num(5, r, f"{c_tat_b}/F{b}", ev["c_tat_base"] / dp["c_count"], st_dec),
            _cell_formula_num(6, r, mttr_n_f, ev["c_tat_new"] / ev["c_count_new"], st_dec),
            _cell_formula_num(7, r, f"N{b}/M{b}", dp["n_ontime"] / dp["n_dsp"], st_pct),
            _cell_formula_num(8, r, ot_n_f, ev["ot_new"] / dp["n_dsp"], st_pct),
            _cell_formula_num(9, r, f"(H{r}-G{r})*100", (ev["ot_new"] - dp["n_ontime"]) / dp["n_dsp"] * 100.0, st_dec),
            _cell_formula_num(10, r, hrs_rec_f, ev["hrs_rec"], st_one),
        ], 20))

    # Row 23 Wait: I put 6 depots in rows 17..22! Let's fix row references so Row 22 is AUS-01? NO, 6 depots = 17,18,19,20,21,22 -> Total row is Row 23!
    # Update Row 13 references cleanly above: let's overwrite Row 13 right here? Better to patch row 13 formula strings right below!
    rows[12] = _row_xml(13, [
        _cell_formula_num(1, 13, "B23", tot_rdy_b / tot_hrs, 21),
        _cell_formula_num(2, 13, "C23", tot_rdy_n / tot_hrs, 21),
        _cell_formula_num(3, 13, "(C23-B23)*100", (tot_rdy_n - tot_rdy_b) / tot_hrs * 100.0, 24),
        _cell_formula_num(4, 13, "E23", tot_ct_b / tot_cc_b, 22),
        _cell_formula_num(5, 13, "F23", tot_ct_n / tot_cc_n, 22),
        _cell_formula_num(6, 13, "G23", tot_ot_b / tot_dsp, 21),
        _cell_formula_num(7, 13, "H23", tot_ot_n / tot_dsp, 21),
        _cell_formula_num(8, 13, "(H23-G23)*100", (tot_ot_n - tot_ot_b) / tot_dsp * 100.0, 24),
        _cell_formula_num(9, 13, "J23*365/180", ann_hrs, 23),
        _cell_formula_num(10, 13, "I13/8760", eq_avs, 36),
    ], 26)

    # Row 23: Network Total Rollup (exact hour/WO/dispatch-weighted)
    rows.append(_row_xml(23, [
        _cell_str(1, 23, "NETWORK", 8),
        _cell_formula_num(2, 23, "SUM(C34:C39)/SUM(B34:B39)", tot_rdy_b / tot_hrs, 27),
        _cell_formula_num(3, 23, "SUMPRODUCT(B34:B39,C17:C22)/SUM(B34:B39)", tot_rdy_n / tot_hrs, 27),
        _cell_formula_num(4, 23, "(C23-B23)*100", (tot_rdy_n - tot_rdy_b) / tot_hrs * 100.0, 14),
        _cell_formula_num(5, 23, "SUM(G34:I39)/SUM(F34:F39)", tot_ct_b / tot_cc_b, 14),
        _cell_formula_num(6, 23, "SUMPRODUCT(F34:F39,F17:F22)/SUM(F34:F39)", tot_ct_n / tot_cc_n, 14),
        _cell_formula_num(7, 23, "SUM(N34:N39)/SUM(M34:M39)", tot_ot_b / tot_dsp, 27),
        _cell_formula_num(8, 23, "SUMPRODUCT(M34:M39,H17:H22)/SUM(M34:M39)", tot_ot_n / tot_dsp, 27),
        _cell_formula_num(9, 23, "(H23-G23)*100", (tot_ot_n - tot_ot_b) / tot_dsp * 100.0, 14),
        _cell_formula_num(10, 23, "SUM(J17:J22)", tot_rec, 30),
    ], 22))
    rows.append(_row_xml(24, [_cell_str(1, 24, "4. Official Scenario Preset Comparison (Python 300-Iter Bootstrap Outputs — Read-Only Reference)", 3)] + [_cell_empty(c, 24, 3) for c in range(2, 11)], 20))
    p_headers = ["Scenario Preset (Scope)", "Parts/Int.", "Diag/Calib", "Fault Freq.", "Chg/Stag.", "New Ready %", "New MTTR (h)", "New OTD %", "Ann. Hrs Unlocked", "24h AV Equiv."]
    rows.append(_row_xml(25, [_cell_str(c, 25, h, 4) for c, h in enumerate(p_headers, start=1)], 26))

    presets = [
        ("Baseline (All 6 Depots)", sim["scenarios_network"]["baseline"]),
        ("Conservative (All 6 Depots)", sim["scenarios_network"]["conservative"]),
        ("Base — Recommended (All 6 Depots)", sim["scenarios_network"]["base"]),
        ("Ambitious (All 6 Depots)", sim["scenarios_network"]["ambitious"]),
        ("Base — Lagging 3 Only (AUS/LAS-02/SEA)", sim["scenarios_lagging"]["base"]),
    ]
    for i, (lbl, sc) in enumerate(presets):
        r = 26 + i
        lv = sc["levers"]
        z = i % 2 == 1
        rows.append(_row_xml(r, [
            _cell_str(1, r, lbl, 7 if "Recommended" in lbl else (6 if z else 5)),
            _cell_num(2, r, lv["parts_intake_reduction"], 10 if z else 9),
            _cell_num(3, r, lv["calibration_diag_reduction"], 10 if z else 9),
            _cell_num(4, r, lv["fault_freq_reduction"], 10 if z else 9),
            _cell_num(5, r, lv["dispatch_staging_reduction"], 10 if z else 9),
            _cell_num(6, r, sc["readiness_new_pct"] / 100.0, 26 if z else 25),
            _cell_num(7, r, sc["mttr_new_hrs"], 13 if z else 12),
            _cell_num(8, r, sc["ontime_new_pct"] / 100.0, 26 if z else 25),
            _cell_num(9, r, sc["annualized_hrs_unlocked"], 16 if z else 15),
            _cell_num(10, r, sc["equiv_ready_vehicles"], 13 if z else 12),
        ], 20))

    rows.append(_row_xml(31, [], 10))
    merges.append("A32:P32")
    rows.append(_row_xml(32, [_cell_str(1, 32, "5. Exact Per-Depot Baseline Parameters (Feeds Section 3 Live Formulas — Do Not Edit)", 3)] + [_cell_empty(c, 32, 3) for c in range(2, 17)], 19))
    b_headers = [
        "depot_id", "total_hrs", "ready_hrs", "unsched_dt", "pm_dt", "c_count",
        "c_nva_hrs", "c_diag_cal", "c_repair", "p_nva_hrs", "p_diag_cal", "p_repair",
        "n_dsp", "n_ontime", "n_staging_fail", "n_maint_fail",
    ]
    rows.append(_row_xml(33, [_cell_str(c, 33, h, 42) for c, h in enumerate(b_headers, start=1)], 22))
    for i, did in enumerate(depot_ids):
        r = 34 + i
        dp = dp_map[did]
        rows.append(_row_xml(r, [
            _cell_str(1, r, did, 5),
            _cell_num(2, r, dp["total_hours"], 41),
            _cell_num(3, r, dp["ready_hrs"], 41),
            _cell_num(4, r, dp["unsched_dt_hrs"], 41),
            _cell_num(5, r, dp["pm_dt_hrs"], 41),
            _cell_num(6, r, dp["c_count"], 41),
            _cell_num(7, r, dp["c_intake"] + dp["c_parts"], 41),
            _cell_num(8, r, dp["c_diag"] + dp["c_calib"], 41),
            _cell_num(9, r, dp["c_repair"], 41),
            _cell_num(10, r, dp["p_intake"] + dp["p_parts"], 41),
            _cell_num(11, r, dp["p_diag"] + dp["p_calib"], 41),
            _cell_num(12, r, dp["p_repair"], 41),
            _cell_num(13, r, dp["n_dsp"], 41),
            _cell_num(14, r, dp["n_ontime"], 41),
            _cell_num(15, r, dp["n_staging_fail"], 41),
            _cell_num(16, r, dp["n_maint_fail"], 41),
        ], 18))

    # Fix rows[] index 23 merge mismatch note: A15:J15 ok, A24:J24 ok, A32:P32 ok
    widths = [29.0, 13.0, 13.0, 11.5, 13.0, 13.0, 12.5, 12.5, 15.0, 15.0, 11.5, 11.5, 10.5, 10.5, 11.5, 11.5]
    return _sheet_xml(rows, widths, merges=merges, freeze_row=3, freeze_col=1, cond_formats=[])


def _build_sheet3_spc(data: dict) -> str:
    wk = data["weekly_trends"]["ALL"]
    weeks = wk["weeks"]
    rdy = [x / 100.0 for x in wk["readiness_pct"]]
    mttr = wk["corrective_mttr_hrs"]
    dt = [x / 100.0 for x in wk["downtime_pct"]]
    otd = [x / 100.0 for x in wk["ontime_dispatch_pct"]]
    n = len(weeks)

    # Compute XmR stats (d2 = 1.128, 3/d2 = 2.660)
    rdy_mr = [abs(rdy[i] - rdy[i - 1]) for i in range(1, n)]
    rdy_cl = sum(rdy) / n
    rdy_mrbar = sum(rdy_mr) / len(rdy_mr)
    rdy_ucl = rdy_cl + 2.66 * rdy_mrbar
    rdy_lcl = rdy_cl - 2.66 * rdy_mrbar

    mttr_mr = [abs(mttr[i] - mttr[i - 1]) for i in range(1, n)]
    mttr_cl = sum(mttr) / n
    mttr_mrbar = sum(mttr_mr) / len(mttr_mr)
    mttr_ucl = mttr_cl + 2.66 * mttr_mrbar
    mttr_lcl = max(0.0, mttr_cl - 2.66 * mttr_mrbar)

    rows: list[str] = []
    merges = ["A1:L1", "A2:L2", "A3:L3"]
    rows.append(_row_xml(1, [_cell_str(1, 1, "WEEKLY XmR STATISTICAL PROCESS CONTROL (SPC) LOG — 26 WEEKS", 1)] + [_cell_empty(c, 1, 1) for c in range(2, 13)], 28))
    rows.append(_row_xml(2, [_cell_str(1, 2, "Paste future weekly depot actuals into rows 9–34 (or extend downward) to monitor special-cause shifts using Shewhart XmR limits (UCL/LCL = CL +/- 2.66 * MR-bar). Blue cells in rows 5–6 show live computed limits.", 2)] + [_cell_empty(c, 2, 2) for c in range(2, 13)], 24))

    rows.append(_row_xml(3, [_cell_str(1, 3, "1. XmR Control Limit Summary (Computed Live from Weekly Log)", 3)] + [_cell_empty(c, 3, 3) for c in range(2, 13)], 20))
    rows.append(_row_xml(4, [
        _cell_str(1, 4, "Metric", 4), _cell_str(2, 4, "Center Line (CL)", 4), _cell_str(3, 4, "Avg Moving Range", 4),
        _cell_str(4, 4, "LCL (-2.66 MR)", 4), _cell_str(5, 4, "UCL (+2.66 MR)", 4), _cell_str(6, 4, "SLA Target", 4),
        _cell_str(7, 4, "Signals (>UCL/<LCL)", 4), _cell_str(8, 4, "SPC Rule Note", 39),
        _cell_empty(9, 4, 4), _cell_empty(10, 4, 4), _cell_empty(11, 4, 4), _cell_empty(12, 4, 4),
    ], 24))
    merges.extend(["H4:L4", "H5:L5", "H6:L6"])

    rdy_sig_cnt = sum(1 for x in rdy if x > rdy_ucl or x < rdy_lcl)
    mttr_sig_cnt = sum(1 for x in mttr if x > mttr_ucl or x < mttr_lcl)

    rows.append(_row_xml(5, [
        _cell_str(1, 5, "Readiness %", 7),
        _cell_formula_num(2, 5, "AVERAGE(B9:B34)", rdy_cl, 25),
        _cell_formula_num(3, 5, "AVERAGE(C10:C34)", rdy_mrbar, 25),
        _cell_formula_num(4, 5, "B5-2.66*C5", rdy_lcl, 25),
        _cell_formula_num(5, 5, "B5+2.66*C5", rdy_ucl, 25),
        _cell_num(6, 5, 0.88, 25),
        _cell_formula_num(7, 5, 'COUNTIF(F9:F34,"SIGNAL")', rdy_sig_cnt, 15),
        _cell_str(8, 5, "If SIGNAL -> verify special cause (weather, OTA rollout, PM batch) before changing SOP.", 5),
        _cell_empty(9, 5, 5), _cell_empty(10, 5, 5), _cell_empty(11, 5, 5), _cell_empty(12, 5, 5),
    ], 20))
    rows.append(_row_xml(6, [
        _cell_str(1, 6, "Corrective MTTR (h)", 7),
        _cell_formula_num(2, 6, "AVERAGE(G9:G34)", mttr_cl, 13),
        _cell_formula_num(3, 6, "AVERAGE(H10:H34)", mttr_mrbar, 13),
        _cell_formula_num(4, 6, "MAX(0,B6-2.66*C6)", mttr_lcl, 13),
        _cell_formula_num(5, 6, "B6+2.66*C6", mttr_ucl, 13),
        _cell_num(6, 6, 4.50, 13),
        _cell_formula_num(7, 6, 'COUNTIF(K9:K34,"SIGNAL")', mttr_sig_cnt, 16),
        _cell_str(8, 6, "Check 8 consecutive points above/below CL (Western Electric Rule 2) in weekly ops review.", 6),
        _cell_empty(9, 6, 6), _cell_empty(10, 6, 6), _cell_empty(11, 6, 6), _cell_empty(12, 6, 6),
    ], 20))
    rows.append(_row_xml(7, [], 8))

    headers = [
        "Week Start", "Readiness %", "MR (Rdy)", "LCL (Rdy)", "UCL (Rdy)", "Rdy SPC",
        "MTTR (h)", "MR (MTTR)", "LCL (MTTR)", "UCL (MTTR)", "MTTR SPC", "OTD % (Info)",
    ]
    rows.append(_row_xml(8, [_cell_str(c, 8, h, 4) for c, h in enumerate(headers, start=1)], 26))

    for i in range(n):
        r = 9 + i
        z = i % 2 == 1
        st_txt = 6 if z else 5
        st_pct = 26 if z else 25
        st_dec = 13 if z else 12
        st_ctr = 32 if z else 31
        rdy_status = "SIGNAL" if (rdy[i] > rdy_ucl or rdy[i] < rdy_lcl) else "IN CONTROL"
        mttr_status = "SIGNAL" if (mttr[i] > mttr_ucl or mttr[i] < mttr_lcl) else "IN CONTROL"

        mr_rdy_cell = _cell_empty(3, r, st_pct) if i == 0 else _cell_formula_num(3, r, f"ABS(B{r}-B{r-1})", rdy_mr[i - 1], st_pct)
        mr_mttr_cell = _cell_empty(8, r, st_dec) if i == 0 else _cell_formula_num(8, r, f"ABS(G{r}-G{r-1})", mttr_mr[i - 1], st_dec)

        rows.append(_row_xml(r, [
            _cell_str(1, r, weeks[i], st_txt),
            _cell_num(2, r, rdy[i], st_pct),
            mr_rdy_cell,
            _cell_formula_num(4, r, "$D$5", rdy_lcl, st_pct),
            _cell_formula_num(5, r, "$E$5", rdy_ucl, st_pct),
            _cell_formula_str(6, r, f'IF(OR(B{r}>E{r},B{r}<D{r}),"SIGNAL","IN CONTROL")', rdy_status, st_ctr),
            _cell_num(7, r, mttr[i], st_dec),
            mr_mttr_cell,
            _cell_formula_num(9, r, "$D$6", mttr_lcl, st_dec),
            _cell_formula_num(10, r, "$E$6", mttr_ucl, st_dec),
            _cell_formula_str(11, r, f'IF(OR(G{r}>J{r},G{r}<I{r}),"SIGNAL","IN CONTROL")', mttr_status, st_ctr),
            _cell_num(12, r, otd[i], st_pct),
        ], 19))

    cfs = [
        _cf_spc_text("F9:F34", 1),
        _cf_spc_text("K9:K34", 3),
    ]
    widths = [13.0, 12.0, 11.0, 11.0, 11.0, 13.0, 10.5, 10.5, 11.0, 11.0, 13.0, 12.0]
    return _sheet_xml(rows, widths, merges=merges, freeze_row=8, freeze_col=1, cond_formats=cfs)


def _build_sheet4_control_plan() -> str:
    rows: list[str] = []
    merges = ["A1:J1", "A2:J2"]
    rows.append(_row_xml(1, [_cell_str(1, 1, "OPERATIONAL CONTROL PLAN, SAFETY-FIRST GUARDRAILS & RACI MATRIX", 1)] + [_cell_empty(c, 1, 1) for c in range(2, 11)], 28))
    rows.append(_row_xml(2, [_cell_str(1, 2, "DMAIC Control Phase governance tying each Fleet Readiness KPI and Zoox Safety-First guardrail to SPC rules, named owners (R/A), review cadence, and escalation playbooks.", 2)] + [_cell_empty(c, 2, 2) for c in range(2, 11)], 24))

    headers = [
        "Metric / Guardrail", "Pillar", "SLA Target", "Green", "Yellow Trigger", "Red Trigger",
        "SPC Chart / Rule", "Owner (R)", "Accountable (A)", "Cadence & Escalation Playbook",
    ]
    rows.append(_row_xml(3, [_cell_str(c, 3, h, 4) for c, h in enumerate(headers, start=1)], 28))

    plan_rows = [
        ("Vehicle Readiness Rate", "Readiness", ">= 88.0%", ">= 88.0%", "85.0%–87.9%", "< 85.0%", "XmR (Rule 1: >UCL/<LCL; Rule 2: 8 pts < CL)", "Depot Shift Lead", "Fleet Ops Manager", "Daily huddle / Weekly WBR -> Rebalance standby AVs & fast-track <2h intake lane."),
        ("Pre-Shift 06:00 Gate Pass %", "Readiness", ">= 92.0% (95% stretch)", ">= 92.0%", "88.0%–91.9%", "< 88.0%", "Variable-n p-chart (+/-3 sigma)", "Night Shift Lead", "Depot Lead", "06:00 pull-out -> Trigger spare AV swap & audit calibration rig log."),
        ("Corrective MTTR (All)", "Maintenance", "<= 4.5 h (P90 <= 7.0h)", "<= 4.5 h", "4.51–5.50 h", "> 5.50 h", "XmR (Rule 1 & 2) + P90 Tail", "Maintenance Lead", "Service Eng Manager", "Weekly WBR -> Open 5-Whys on top 5 >8h WOs; check parts stockouts."),
        ("Fleet Utilization (18h)", "Commercial", ">= 68.0%", ">= 68.0%", "62.0%–67.9%", "< 62.0%", "XmR (Peak-Shift Stratified)", "Fleet Ops Analyst", "Fleet Ops Director", "Weekly WBR -> Review surge reserve vs. idle-ready imbalance."),
        ("Maintenance TAT (All WOs)", "Maintenance", "<= 4.0 h (PCE >= 75%)", "<= 4.0 h", "4.01–4.80 h", "> 4.80 h", "XmR + Stage-Split Pareto", "CMMS / Bay Coordinator", "Maintenance Lead", "Weekly WBR -> Shift tech roster to 15:00–20:00 peak intake."),
        ("Total Vehicle Downtime %", "Availability", "<= 4.5% (24h conserved)", "<= 4.5%", "4.51%–5.50%", "> 5.50%", "XmR (Unsched + PM Split)", "Fleet Ops Analyst", "Fleet Ops Manager", "Weekly WBR -> Audit PM overlap & unscheduled subsystem Pareto."),
        ("On-Time Dispatch Rate", "Dispatch", ">= 94.0% (Missed <=0.5%)", ">= 94.0%", "88.0%–93.9%", "< 88.0%", "Variable-n p-chart (+/-3 sigma)", "Dispatch Controller", "Fleet Ops Manager", "Real-time / Shift -> Execute Smart Charger SoC priority queue."),
        ("Safety Escape Rate (Guardrail)", "Safety-First", "0.0% (Zero Tolerance)", "0 events", "N/A (Stop)", ">= 1 event", "Zero-Tolerance Incident Gate", "QA / Safety Inspector", "VP Safety & Ops", "Immediate STOP-WORK -> Stand down pod, freeze fast-track lane, full CAPA."),
        ("FTR Sensor Calib Pass Rate", "Safety-First", ">= 97.0%", ">= 97.0%", "94.0%–96.9%", "< 94.0%", "Variable-n p-chart (+/-3 sigma)", "Calibration Tech Lead", "AV Hardware Eng Lead", "Daily -> Freeze calib time cuts; inspect rig alignment & soak time."),
        ("7-Day Repeat Fault Comeback", "Quality", "<= 3.0%", "<= 3.0%", "3.1%–5.0%", "> 5.0%", "Weekly p-chart", "Lead Diagnostics Tech", "Maintenance Manager", "Weekly WBR -> Require dual sign-off on repeat VIN/subsystem WOs."),
        ("HV / LOTO Sign-Off Compliance", "Safety-First", "100.0%", "100.0%", "N/A (Audit)", "< 100.0%", "100% Mandatory Audit Gate", "HV Safety Officer", "Site EHS Director", "Every HV WO -> Lock CMMS close button until LOTO photo + badge verified."),
    ]
    for i, vals in enumerate(plan_rows):
        r = 4 + i
        z = i % 2 == 1
        s_txt = 35 if z else 34
        s_ctr = 32 if z else 31
        rows.append(_row_xml(r, [
            _cell_str(1, r, vals[0], 7 if "Guardrail" in vals[0] or "Safety" in vals[1] else (6 if z else 5)),
            _cell_str(2, r, vals[1], s_ctr),
            _cell_str(3, r, vals[2], s_ctr),
            _cell_str(4, r, vals[3], s_ctr),
            _cell_str(5, r, vals[4], s_ctr),
            _cell_str(6, r, vals[5], s_ctr),
            _cell_str(7, r, vals[6], s_txt),
            _cell_str(8, r, vals[7], s_txt),
            _cell_str(9, r, vals[8], s_txt),
            _cell_str(10, r, vals[9], s_txt),
        ], 34))

    widths = [25.0, 12.5, 16.5, 11.0, 13.0, 11.5, 24.0, 17.0, 17.0, 36.0]
    return _sheet_xml(rows, widths, merges=merges, freeze_row=3, freeze_col=1, cond_formats=[])


def build_workbook() -> Path:
    data = json.loads(DASHBOARD_JSON_PATH.read_text(encoding="utf-8"))
    OUTPUT_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)

    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet4.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    workbook_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <workbookPr date1904="0"/>
  <sheets>
    <sheet name="Depot_KPI_Scorecard" sheetId="1" r:id="rId1"/>
    <sheet name="WhatIf_Scenario_Model" sheetId="2" r:id="rId2"/>
    <sheet name="Weekly_SPC_Control_Log" sheetId="3" r:id="rId3"/>
    <sheet name="Control_Plan_RACI" sheetId="4" r:id="rId4"/>
  </sheets>
  <calcPr fullCalcOnLoad="1"/>
</workbook>"""

    wb_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet4.xml"/>
  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

    parts = {
        "[Content_Types].xml": content_types,
        "_rels/.rels": root_rels,
        "xl/workbook.xml": workbook_xml,
        "xl/_rels/workbook.xml.rels": wb_rels,
        "xl/styles.xml": _styles_xml(),
        "xl/worksheets/sheet1.xml": _build_sheet1_scorecard(data),
        "xl/worksheets/sheet2.xml": _build_sheet2_simulator(data),
        "xl/worksheets/sheet3.xml": _build_sheet3_spc(data),
        "xl/worksheets/sheet4.xml": _build_sheet4_control_plan(),
    }

    with zipfile.ZipFile(OUTPUT_XLSX_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, xml_str in parts.items():
            zf.writestr(name, xml_str.encode("utf-8"))

    print(f"[excel] Wrote {OUTPUT_XLSX_PATH} ({OUTPUT_XLSX_PATH.stat().st_size:,} bytes, 4 worksheets)")
    return OUTPUT_XLSX_PATH


if __name__ == "__main__":
    build_workbook()
