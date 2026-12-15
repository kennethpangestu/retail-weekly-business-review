"""Build the Excel WBR workbook (outputs/WBR_report.xlsx).

The report sheet is driven by formulas: pick a week in the dropdown (WBR!C4) and
every number, comparison and the 13-week chart update. The VBA module in
excel/WBR_Macros.bas adds the weekly refresh, status flags, a country pivot and
a PDF export on top of this workbook.

Usage:
    python -m wbr.excel_report
"""

from __future__ import annotations

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from wbr import OUTPUTS
from wbr.definitions import METRICS, THRESHOLDS

DATA_ROWS = 400          # formulas cover this many data rows so refreshes can add weeks
LAST_COL = "BZ"
NAVY = "1F2937"
GREY = "F3F4F6"
GREEN_FILL = PatternFill("solid", fgColor="DCFCE7")
RED_FILL = PatternFill("solid", fgColor="FEE2E2")
HEADER_FILL = PatternFill("solid", fgColor=NAVY)
HEADER_FONT = Font(bold=True, color="FFFFFF")
THIN = Border(bottom=Side(style="thin", color="D1D5DB"))

FORMATS = {"money": '"£"#,##0', "count": "#,##0", "ratio": "#,##0.00", "rate": "0.0%"}
KPI_FIRST_ROW = 8


def _write_table(ws, df: pd.DataFrame, date_cols=()) -> None:
    ws.append(list(df.columns))
    for cell in ws[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    for row in df.itertuples(index=False):
        ws.append([None if pd.isna(v) else v for v in row])
    for col in date_cols:
        idx = df.columns.get_loc(col) + 1
        for r in range(2, len(df) + 2):
            ws.cell(r, idx).number_format = "yyyy-mm-dd"
    ws.freeze_panes = "A2"
    for i, col in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(11, min(28, len(col) + 2))


def _col_range(sheet: str, df: pd.DataFrame, col: str) -> str:
    letter = get_column_letter(df.columns.get_loc(col) + 1)
    return f"{sheet}!${letter}$2:${letter}${DATA_ROWS}"


def build(weekly: pd.DataFrame, country_week: pd.DataFrame, path) -> None:
    weekly = weekly.copy()
    for c in ("week_start", "week_end"):
        weekly[c] = pd.to_datetime(weekly[c])
    country_week = country_week.copy()
    country_week["week_start"] = pd.to_datetime(country_week["week_start"])

    wb = Workbook()
    wb.properties.creator = "Kenneth Pangestu"
    wb.properties.title = "Weekly Business Review"
    rep = wb.active
    rep.title = "WBR"
    data = wb.create_sheet("Data")
    cw = wb.create_sheet("CountryWeek")
    settings = wb.create_sheet("Settings")
    defs = wb.create_sheet("Definitions")
    alerts = wb.create_sheet("Alerts")

    _write_table(data, weekly, date_cols=("week_start", "week_end"))
    _write_table(cw, country_week, date_cols=("week_start",))

    label_rng = _col_range("Data", weekly, "week_label")
    start_rng = _col_range("Data", weekly, "week_start")
    table_rng = f"Data!$A$2:${LAST_COL}${DATA_ROWS}"
    header_rng = f"Data!$A$1:${LAST_COL}$1"
    lookback_col = f'MATCH("lookback_complete",{header_rng},0)'

    # ---------------- Settings ----------------
    settings.append(["field", "better", "watch_threshold", "off_track_threshold", "note"])
    for cell in settings[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    for m in METRICS:
        t = THRESHOLDS.get(m["field"])
        if t is None:
            continue
        note = ("YoY change in percentage points; flag when it rises above the threshold"
                if m["kind"] == "rate" else "YoY % change; flag when it falls below the threshold")
        settings.append([m["field"], m["better"], t["watch"], t["off"], note])
    for col, width in zip("ABCDE", (28, 10, 16, 20, 70)):
        settings.column_dimensions[col].width = width
    for r in range(2, settings.max_row + 1):
        is_rate = next(m for m in METRICS if m["field"] == settings.cell(r, 1).value)["kind"] == "rate"
        for c in (3, 4):
            settings.cell(r, c).number_format = '+0.0" pts";-0.0" pts"' if is_rate else "+0%;-0%"

    # ---------------- Definitions ----------------
    defs.append(["Metric", "Field", "Role", "Better", "Definition", "Formula"])
    for cell in defs[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    for m in METRICS:
        defs.append([m["label"], m["field"], m["role"], m["better"], m["definition"], m["formula"]])
    for col, width in zip("ABCDEF", (30, 26, 8, 9, 80, 60)):
        defs.column_dimensions[col].width = width
    for row in defs.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    alerts.append(["run_at", "week", "metric", "status", "yoy_change"])
    for cell in alerts[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    for col, width in zip("ABCDE", (20, 12, 32, 12, 14)):
        alerts.column_dimensions[col].width = width

    # ---------------- WBR report ----------------
    rep.sheet_view.showGridLines = False
    rep.column_dimensions["A"].width = 2
    for col, width in zip("BCDEFGH", (34, 15, 15, 11, 15, 11, 12)):
        rep.column_dimensions[col].width = width
    rep.column_dimensions["J"].hidden = True
    rep.column_dimensions["K"].hidden = True

    rep["B2"] = "Weekly Business Review"
    rep["B2"].font = Font(size=16, bold=True, color=NAVY)
    rep["B4"] = "Report week (pick from the list):"
    rep["B4"].font = Font(bold=True)
    complete_labels = weekly["week_label"].tolist()
    rep["C4"] = complete_labels[-1]
    rep["C4"].fill = PatternFill("solid", fgColor="FEF9C3")
    rep["C4"].font = Font(bold=True)
    dv = DataValidation(type="list", formula1=label_rng, allow_blank=False)
    dv.error, dv.errorTitle = "Pick a week from the list.", "Unknown week"
    rep.add_data_validation(dv)
    dv.add("C4")
    # Helper cells: the selected, prior and same-week-last-year Monday.
    rep["E4"] = "Week of"
    rep["F4"] = f"=INDEX({start_rng},MATCH($C$4,{label_rng},0))"
    rep["F4"].number_format = "d mmm yyyy"
    rep["E5"] = "LY week of"
    rep["F5"] = "=F4-364"
    rep["F5"].number_format = "d mmm yyyy"
    rep["E4"].font = rep["E5"].font = Font(color="6B7280")

    headers = ["Metric", "This week", "Prior week", "WoW", "Same week LY", "YoY", "Status"]
    for i, h in enumerate(headers):
        c = rep.cell(KPI_FIRST_ROW - 1, 2 + i, h)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(horizontal="center" if i else "left")
    rep.cell(KPI_FIRST_ROW - 1, 10, "field")
    rep.cell(KPI_FIRST_ROW - 1, 11, "kind")

    def lookup(date_expr: str, field_cell: str) -> str:
        return (f"INDEX({table_rng},MATCH({date_expr},{start_rng},0),"
                f"MATCH({field_cell},{header_rng},0))")

    for i, m in enumerate(METRICS):
        r = KPI_FIRST_ROW + i
        rep.cell(r, 2, m["label"])
        rep.cell(r, 10, m["field"])
        rep.cell(r, 11, m["kind"])
        f = f"$J{r}"
        rep.cell(r, 3, f"=IFERROR({lookup('$F$4', f)},\"n/a\")")
        rep.cell(r, 4, f"=IFERROR({lookup('$F$4-7', f)},\"n/a\")")
        if m["field"] == "new_reactivated_customers":
            # Only comparable when last year's week had the full 39-week lookback.
            ly = (f"=IFERROR(IF(INDEX({table_rng},MATCH($F$5,{start_rng},0),{lookback_col})=1,"
                  f"{lookup('$F$5', f)},\"n/a\"),\"n/a\")")
        else:
            ly = f"=IFERROR({lookup('$F$5', f)},\"n/a\")"
        rep.cell(r, 6, ly)
        if m["kind"] == "rate":
            rep.cell(r, 5, f'=IFERROR((C{r}-D{r})*100,"n/a")')
            rep.cell(r, 7, f'=IFERROR((C{r}-F{r})*100,"n/a")')
            chg_fmt = '+0.0" pts";-0.0" pts";0.0" pts"'
        else:
            rep.cell(r, 5, f'=IFERROR(C{r}/D{r}-1,"n/a")')
            rep.cell(r, 7, f'=IFERROR(C{r}/F{r}-1,"n/a")')
            chg_fmt = "+0.0%;-0.0%;0.0%"
        for c in (3, 4, 6):
            rep.cell(r, c).number_format = FORMATS[m["kind"]]
        for c in (5, 7):
            rep.cell(r, c).number_format = chg_fmt
            rep.cell(r, c).alignment = Alignment(horizontal="center")
        for c in range(2, 9):
            rep.cell(r, c).border = THIN
        if i % 2:
            for c in range(2, 9):
                rep.cell(r, c).fill = PatternFill("solid", fgColor=GREY)
        # Colour the YoY cell green or red depending on which direction is good.
        cell = f"G{r}"
        if m["better"] == "higher":
            rep.conditional_formatting.add(cell, FormulaRule(formula=[f"AND(ISNUMBER(G{r}),G{r}>0)"], fill=GREEN_FILL))
            rep.conditional_formatting.add(cell, FormulaRule(formula=[f"AND(ISNUMBER(G{r}),G{r}<0)"], fill=RED_FILL))
        elif m["better"] == "lower":
            rep.conditional_formatting.add(cell, FormulaRule(formula=[f"AND(ISNUMBER(G{r}),G{r}<0)"], fill=GREEN_FILL))
            rep.conditional_formatting.add(cell, FormulaRule(formula=[f"AND(ISNUMBER(G{r}),G{r}>0)"], fill=RED_FILL))

    last_kpi = KPI_FIRST_ROW + len(METRICS) - 1
    note_row = last_kpi + 2
    rep.cell(note_row, 2, "Status is filled in by the RunWeeklyBusinessReview macro "
                          "(thresholds on the Settings sheet). Rates show changes in percentage points.")
    rep.cell(note_row, 2).font = Font(italic=True, color="6B7280", size=9)

    rep.cell(note_row + 1, 2, "Commentary: run the WriteCommentary macro to fill this in.")
    rep.cell(note_row + 1, 2).alignment = Alignment(wrap_text=True, vertical="top")
    rep.merge_cells(start_row=note_row + 1, start_column=2, end_row=note_row + 1, end_column=8)
    rep.row_dimensions[note_row + 1].height = 48

    # 13-week trend helper table and chart.
    trend_hdr = note_row + 3
    for i, h in enumerate(["Week", "Net sales TY", "Net sales LY"]):
        c = rep.cell(trend_hdr, 2 + i, h)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
    net_col = f'MATCH("net_sales",{header_rng},0)'
    for k in range(13):
        r = trend_hdr + 1 + k
        offset = 7 * (12 - k)
        rep.cell(r, 2, f'=IFERROR(INDEX({label_rng},MATCH($F$4-{offset},{start_rng},0)),"")')
        rep.cell(r, 3, f"=IFERROR(INDEX({table_rng},MATCH($F$4-{offset},{start_rng},0),{net_col}),NA())")
        rep.cell(r, 4, f"=IFERROR(INDEX({table_rng},MATCH($F$5-{offset},{start_rng},0),{net_col}),NA())")
        rep.cell(r, 3).number_format = rep.cell(r, 4).number_format = '"£"#,##0'
    chart = LineChart()
    chart.title = "Net sales, 13 weeks to the report week"
    chart.height, chart.width = 7, 17
    chart.y_axis.title = "GBP"
    chart.y_axis.numFmt = '"£"#,##0'
    vals = Reference(rep, min_col=3, max_col=4, min_row=trend_hdr, max_row=trend_hdr + 13)
    cats = Reference(rep, min_col=2, min_row=trend_hdr + 1, max_row=trend_hdr + 13)
    chart.add_data(vals, titles_from_data=True)
    chart.set_categories(cats)
    rep.add_chart(chart, f"B{trend_hdr + 15}")

    rep.print_area = f"B2:H{trend_hdr + 30}"
    rep.page_setup.orientation = "portrait"
    rep.page_setup.fitToWidth = 1
    rep.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(path)


def main() -> None:
    weekly = pd.read_csv(OUTPUTS / "weekly_metrics.csv")
    country_week = pd.read_csv(OUTPUTS / "country_week.csv")
    out = OUTPUTS / "WBR_report.xlsx"
    build(weekly, country_week, out)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
