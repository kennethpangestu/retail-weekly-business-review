"""Smoke-test excel/WBR_Macros.bas in LibreOffice's Excel-compatible VBA mode.

It loads outputs/WBR_report.xlsx headless, adds the macro module, runs the
refresh, latest-week, status and commentary macros, and checks the results.
BuildCountryPivot and ExportReportToPdf need real Excel (LibreOffice's VBA mode
has no PivotCaches or ExportAsFixedFormat), so run those once in Excel.

Needs LibreOffice and its Python bridge (`apt install libreoffice-calc python3-uno`).
Run with the system Python after `make all` (or after building from the sample):
    python3 tools/check_vba.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import uno  # provided by LibreOffice
from com.sun.star.beans import PropertyValue

ROOT = Path(__file__).resolve().parents[1]
BAS = ROOT / "excel" / "WBR_Macros.bas"
OUTPUTS = ROOT / "outputs"

# Wrappers return the error text instead of popping up a dialog.
WRAPPERS = """
Public Function Check_Step(ByVal stepName As String) As String
    On Error GoTo Failed
    Select Case stepName
        Case "RefreshData": RefreshSheetFromCsv DATA_SHEET, "weekly_metrics.csv"
        Case "RefreshCountry": RefreshSheetFromCsv COUNTRY_SHEET, "country_week.csv"
        Case "SetLatestWeek": SetLatestWeek
        Case "FlagMetricStatus": FlagMetricStatus
        Case "WriteCommentary": WriteCommentary
    End Select
    Check_Step = "ok"
    Exit Function
Failed:
    Check_Step = "error " & Err.Number & ": " & Err.Description
End Function
"""


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def main() -> int:
    work = Path(tempfile.mkdtemp())
    for name in ("WBR_report.xlsx", "weekly_metrics.csv", "country_week.csv"):
        shutil.copy(OUTPUTS / name, work / name)

    pipe = "wbr_vba_check"
    office = subprocess.Popen(["soffice", "--headless", "--invisible", "--norestore", "--nologo",
                               f"--accept=pipe,name={pipe};urp;StarOffice.ComponentContext"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    for _ in range(120):
        try:
            ctx = resolver.resolve(f"uno:pipe,name={pipe};urp;StarOffice.ComponentContext")
            break
        except Exception:
            time.sleep(0.5)
    else:
        print("Could not connect to LibreOffice.")
        return 1

    desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    doc = desktop.loadComponentFromURL(uno.systemPathToFileUrl(str(work / "WBR_report.xlsx")), "_blank", 0,
                                       (prop("Hidden", True), prop("MacroExecutionMode", 4)))
    code = BAS.read_text(encoding="ascii").replace("\r\n", "\n")
    code = "\n".join(line for line in code.split("\n") if not line.startswith("Attribute VB_Name"))
    libs = doc.BasicLibraries
    libs.VBACompatibilityMode = True
    if not libs.hasByName("Standard"):
        libs.createLibrary("Standard")
    libs.getByName("Standard").insertByName("WBR_Macros", "Option VBASupport 1\n" + code + WRAPPERS)
    provider = doc.getScriptProvider()

    def call(name, *args):
        script = provider.getScript(
            f"vnd.sun.star.script:Standard.WBR_Macros.{name}?language=Basic&location=document")
        return script.invoke(tuple(args), (), ())[0]

    failures = []

    def check(label, ok, detail=""):
        print(f"{'PASS' if ok else 'FAIL'}  {label}  {detail}")
        if not ok:
            failures.append(label)

    check("StatusFor: -10% vs thresholds 0 / -5% is Off track", call("StatusFor", -0.10, "higher", 0.0, -0.05) == "Off track")
    check("StatusFor: -2% is Watch", call("StatusFor", -0.02, "higher", 0.0, -0.05) == "Watch")
    check("StatusFor: +1.2 pts on a lower-is-better rate is Off track", call("StatusFor", 1.2, "lower", 0.5, 1.0) == "Off track")
    for step in ("RefreshData", "RefreshCountry", "SetLatestWeek", "FlagMetricStatus", "WriteCommentary"):
        result = call("Check_Step", step)
        check(f"{step} runs", result == "ok", "" if result == "ok" else result)

    rep = doc.Sheets.getByName("WBR")
    import csv
    with open(work / "weekly_metrics.csv", newline="") as f:
        last_label = list(csv.DictReader(f))[-1]["week_label"]
    check("report week is the latest week in the CSV", rep.getCellRangeByName("C4").getString() == last_label,
          rep.getCellRangeByName("C4").getString())
    statuses = [rep.getCellByPosition(7, r).getString() for r in range(7, 19)]
    check("every metric with thresholds has a status",
          all(s in ("On track", "Watch", "Off track", "n/a") for s, fld in
              zip(statuses, [rep.getCellByPosition(9, r).getString() for r in range(7, 19)])
              if fld not in ("avg_unit_price", "international_share", "large_order_share")), str(statuses))
    commentary = rep.getCellRangeByName("B22").getString()
    check("commentary was written", commentary.startswith(f"Week {last_label}: net sales"), commentary[:80])

    doc.close(True)
    try:
        desktop.terminate()
    except Exception:
        pass
    office.wait(timeout=60)
    print(f"\n{'All checks passed' if not failures else f'{len(failures)} check(s) failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
