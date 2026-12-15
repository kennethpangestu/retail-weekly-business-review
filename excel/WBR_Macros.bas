Attribute VB_Name = "WBR_Macros"
Option Explicit

' Weekly Business Review macros for outputs/WBR_report.xlsx.
'
' Setup (once): open WBR_report.xlsx in Excel, press Alt+F11 (Option+F11 on a Mac),
' choose File > Import File, pick this .bas file, then save the workbook as
' WBR_report.xlsm in the same outputs folder as the CSV files.
'
' Weekly: run `make all` to refresh the CSVs, then run RunWeeklyBusinessReview.
' It reloads the data, moves the report to the latest week, flags metrics against
' the thresholds on the Settings sheet, logs alerts, writes a short commentary,
' rebuilds the country pivot and saves the report page as a PDF.

Private Const REPORT_SHEET As String = "WBR"
Private Const DATA_SHEET As String = "Data"
Private Const COUNTRY_SHEET As String = "CountryWeek"
Private Const SETTINGS_SHEET As String = "Settings"
Private Const ALERTS_SHEET As String = "Alerts"
Private Const PIVOT_SHEET As String = "CountryPivot"
Private Const WEEK_CELL As String = "C4"
Private Const KPI_FIRST_ROW As Long = 8
Private Const LABEL_COL As Long = 2     ' B: metric name
Private Const THIS_WEEK_COL As Long = 3 ' C
Private Const WOW_COL As Long = 5       ' E
Private Const YOY_COL As Long = 7       ' G
Private Const STATUS_COL As Long = 8    ' H
Private Const FIELD_COL As Long = 10    ' J (hidden): metric field name
Private Const KIND_COL As Long = 11     ' K (hidden): money / count / ratio / rate


Public Sub RunWeeklyBusinessReview()
    On Error GoTo Fail
    Application.ScreenUpdating = False
    RefreshSheetFromCsv DATA_SHEET, "weekly_metrics.csv"
    RefreshSheetFromCsv COUNTRY_SHEET, "country_week.csv"
    SetLatestWeek
    Application.Calculate
    FlagMetricStatus
    WriteCommentary
    BuildCountryPivot
    ThisWorkbook.Worksheets(REPORT_SHEET).Activate
    ExportReportToPdf
    Application.ScreenUpdating = True
    MsgBox "WBR refreshed for " & ThisWorkbook.Worksheets(REPORT_SHEET).Range(WEEK_CELL).Value & ".", vbInformation
    Exit Sub
Fail:
    Application.ScreenUpdating = True
    MsgBox "The WBR refresh stopped: " & Err.Description, vbExclamation
End Sub


' Replace a sheet's contents with a CSV that sits next to this workbook.
Public Sub RefreshSheetFromCsv(ByVal sheetName As String, ByVal fileName As String)
    Dim csvPath As String
    Dim src As Workbook
    Dim target As Worksheet
    Dim used As Range

    csvPath = ThisWorkbook.Path & Application.PathSeparator & fileName
    If Len(Dir(csvPath)) = 0 Then
        Err.Raise vbObjectError + 513, "RefreshSheetFromCsv", "Cannot find " & csvPath & ". Run make all first."
    End If

    Set target = ThisWorkbook.Worksheets(sheetName)
    Set src = Workbooks.Open(Filename:=csvPath, ReadOnly:=True)
    Set used = src.Worksheets(1).UsedRange
    target.Cells.ClearContents
    target.Range("A1").Resize(used.Rows.Count, used.Columns.Count).Value = used.Value
    src.Close SaveChanges:=False

    FormatColumnIfPresent target, "week_start", "yyyy-mm-dd"
    FormatColumnIfPresent target, "week_end", "yyyy-mm-dd"
End Sub


' Point the report at the most recent week in the Data sheet.
Public Sub SetLatestWeek()
    Dim ws As Worksheet
    Dim labelCol As Long
    Dim lastRow As Long

    Set ws = ThisWorkbook.Worksheets(DATA_SHEET)
    labelCol = HeaderColumn(ws, "week_label")
    lastRow = LastUsedRow(ws)
    Do While lastRow > 1 And Len(CStr(ws.Cells(lastRow, labelCol).Value)) = 0
        lastRow = lastRow - 1
    Loop
    If lastRow < 2 Then Err.Raise vbObjectError + 514, "SetLatestWeek", "The Data sheet is empty."
    ThisWorkbook.Worksheets(REPORT_SHEET).Range(WEEK_CELL).Value = ws.Cells(lastRow, labelCol).Value
End Sub


' Mark every KPI row On track / Watch / Off track using the Settings thresholds,
' and append each Watch or Off track metric to the Alerts log.
Public Sub FlagMetricStatus()
    Dim rep As Worksheet, settings As Worksheet, alerts As Worksheet
    Dim r As Long, nextAlert As Long
    Dim field As String, status As String, weekLabel As String
    Dim yoy As Variant
    Dim setRow As Range

    Set rep = ThisWorkbook.Worksheets(REPORT_SHEET)
    Set settings = ThisWorkbook.Worksheets(SETTINGS_SHEET)
    Set alerts = ThisWorkbook.Worksheets(ALERTS_SHEET)
    weekLabel = CStr(rep.Range(WEEK_CELL).Value)
    nextAlert = LastUsedRow(alerts) + 1

    r = KPI_FIRST_ROW
    Do While Len(CStr(rep.Cells(r, FIELD_COL).Value)) > 0
        field = CStr(rep.Cells(r, FIELD_COL).Value)
        yoy = rep.Cells(r, YOY_COL).Value
        status = ""
        Set setRow = settings.Columns(1).Find(What:=field, LookIn:=xlValues, _
                                              LookAt:=xlWhole, MatchCase:=True)
        If Not setRow Is Nothing Then
            If IsNumberValue(yoy) Then
                status = StatusFor(CDbl(yoy), CStr(setRow.Offset(0, 1).Value), _
                                   CDbl(setRow.Offset(0, 2).Value), CDbl(setRow.Offset(0, 3).Value))
            Else
                status = "n/a"
            End If
        End If

        rep.Cells(r, STATUS_COL).Value = status
        ColourStatus rep.Cells(r, STATUS_COL), status

        If status = "Watch" Or status = "Off track" Then
            alerts.Cells(nextAlert, 1).Value = Now
            alerts.Cells(nextAlert, 1).NumberFormat = "yyyy-mm-dd hh:mm"
            alerts.Cells(nextAlert, 2).Value = weekLabel
            alerts.Cells(nextAlert, 3).Value = rep.Cells(r, LABEL_COL).Value
            alerts.Cells(nextAlert, 4).Value = status
            alerts.Cells(nextAlert, 5).Value = yoy
            alerts.Cells(nextAlert, 5).NumberFormat = rep.Cells(r, YOY_COL).NumberFormat
            nextAlert = nextAlert + 1
        End If
        r = r + 1
    Loop
End Sub


' Thresholds are YoY % changes for "higher is better" metrics and YoY changes in
' percentage points for "lower is better" rates.
Public Function StatusFor(ByVal yoy As Double, ByVal better As String, _
                          ByVal watchThreshold As Double, ByVal offThreshold As Double) As String
    Select Case LCase$(better)
        Case "higher"
            If yoy < offThreshold Then
                StatusFor = "Off track"
            ElseIf yoy < watchThreshold Then
                StatusFor = "Watch"
            Else
                StatusFor = "On track"
            End If
        Case "lower"
            If yoy > offThreshold Then
                StatusFor = "Off track"
            ElseIf yoy > watchThreshold Then
                StatusFor = "Watch"
            Else
                StatusFor = "On track"
            End If
        Case Else
            StatusFor = ""
    End Select
End Function


' Write a plain-English summary of the week under the KPI table.
Public Sub WriteCommentary()
    Dim rep As Worksheet
    Dim text As String
    Dim target As Range

    Set rep = ThisWorkbook.Worksheets(REPORT_SHEET)
    text = "Week " & rep.Range(WEEK_CELL).Value & ": net sales " & _
           ChrW(163) & Format$(KpiValue("net_sales", THIS_WEEK_COL), "#,##0") & " (" & _
           PctText(KpiValue("net_sales", YOY_COL)) & " YoY, " & _
           PctText(KpiValue("net_sales", WOW_COL)) & " WoW). " & _
           "Core sales excluding orders of 5,000 GBP or more " & PctText(KpiValue("core_sales", YOY_COL)) & " YoY. " & _
           "Orders " & PctText(KpiValue("orders", YOY_COL)) & ", average order value " & _
           PctText(KpiValue("aov", YOY_COL)) & ", active customers " & _
           PctText(KpiValue("active_customers", YOY_COL)) & " YoY. " & _
           "Cancellation rate " & PtsText(KpiValue("cancel_rate", YOY_COL)) & " vs last year."

    Set target = rep.Cells(KpiLastRow() + 3, LABEL_COL)
    target.Value = text
    target.WrapText = True
End Sub


' Rebuild a pivot of net sales by country (rows) and ISO year (columns).
Public Sub BuildCountryPivot()
    Dim src As Worksheet, pvtSheet As Worksheet
    Dim lastRow As Long, lastCol As Long
    Dim sourceAddress As String
    Dim cache As PivotCache
    Dim pt As PivotTable

    Set src = ThisWorkbook.Worksheets(COUNTRY_SHEET)
    lastRow = LastUsedRow(src)
    lastCol = src.UsedRange.Column + src.UsedRange.Columns.Count - 1
    sourceAddress = "'" & src.Name & "'!" & _
                    src.Range(src.Cells(1, 1), src.Cells(lastRow, lastCol)).Address(ReferenceStyle:=xlR1C1)

    DeleteSheetIfPresent PIVOT_SHEET
    Set pvtSheet = ThisWorkbook.Worksheets.Add(After:=src)
    pvtSheet.Name = PIVOT_SHEET

    Set cache = ThisWorkbook.PivotCaches.Create(SourceType:=xlDatabase, SourceData:=sourceAddress)
    Set pt = cache.CreatePivotTable(TableDestination:=pvtSheet.Range("A3"), TableName:="ptCountryYear")
    With pt
        .PivotFields("country").Orientation = xlRowField
        .PivotFields("iso_year").Orientation = xlColumnField
        .AddDataField .PivotFields("net_sales"), "Net sales", xlSum
        .DataFields("Net sales").NumberFormat = "#,##0"
        .PivotFields("country").AutoSort xlDescending, "Net sales"
        .RowAxisLayout xlTabularRow
    End With
    pvtSheet.Range("A1").Value = "Net sales by country and ISO year"
    pvtSheet.Range("A1").Font.Bold = True
End Sub


' Save the WBR sheet as WBR_<week>.pdf next to the workbook.
Public Sub ExportReportToPdf()
    Dim rep As Worksheet
    Dim pdfPath As String

    Set rep = ThisWorkbook.Worksheets(REPORT_SHEET)
    pdfPath = ThisWorkbook.Path & Application.PathSeparator & "WBR_" & CStr(rep.Range(WEEK_CELL).Value) & ".pdf"
    rep.ExportAsFixedFormat Type:=xlTypePDF, Filename:=pdfPath, Quality:=xlQualityStandard, _
                            IncludeDocProperties:=False, IgnorePrintAreas:=False, OpenAfterPublish:=False
End Sub


' ---------------------------------------------------------------- helpers

Private Function LastUsedRow(ByVal ws As Worksheet) As Long
    With ws.UsedRange
        LastUsedRow = .Row + .Rows.Count - 1
    End With
End Function


Private Function HeaderColumn(ByVal ws As Worksheet, ByVal header As String) As Long
    Dim found As Range
    Set found = ws.Rows(1).Find(What:=header, LookIn:=xlValues, LookAt:=xlWhole, MatchCase:=True)
    If found Is Nothing Then
        Err.Raise vbObjectError + 515, "HeaderColumn", "Column '" & header & "' not found on " & ws.Name & "."
    End If
    HeaderColumn = found.Column
End Function


Private Sub FormatColumnIfPresent(ByVal ws As Worksheet, ByVal header As String, ByVal numberFormat As String)
    Dim found As Range
    Set found = ws.Rows(1).Find(What:=header, LookIn:=xlValues, LookAt:=xlWhole, MatchCase:=True)
    If Not found Is Nothing Then ws.Columns(found.Column).NumberFormat = numberFormat
    ws.Cells(1, 1).EntireRow.NumberFormat = "General"
End Sub


Private Function KpiLastRow() As Long
    Dim rep As Worksheet
    Dim r As Long
    Set rep = ThisWorkbook.Worksheets(REPORT_SHEET)
    r = KPI_FIRST_ROW
    Do While Len(CStr(rep.Cells(r + 1, FIELD_COL).Value)) > 0
        r = r + 1
    Loop
    KpiLastRow = r
End Function


' Value from the KPI table for a metric field (e.g. "net_sales") and column.
Private Function KpiValue(ByVal field As String, ByVal col As Long) As Variant
    Dim rep As Worksheet
    Dim r As Long
    Set rep = ThisWorkbook.Worksheets(REPORT_SHEET)
    For r = KPI_FIRST_ROW To KpiLastRow()
        If CStr(rep.Cells(r, FIELD_COL).Value) = field Then
            KpiValue = rep.Cells(r, col).Value
            Exit Function
        End If
    Next r
    KpiValue = "n/a"
End Function


Private Function PctText(ByVal v As Variant) As String
    If IsNumberValue(v) Then
        PctText = Format$(v, "+0.0%;-0.0%;0.0%")
    Else
        PctText = "n/a"
    End If
End Function


Private Function PtsText(ByVal v As Variant) As String
    If IsNumberValue(v) Then
        PtsText = Format$(v, "+0.0;-0.0;0.0") & " pts"
    Else
        PtsText = "n/a"
    End If
End Function


Private Function IsNumberValue(ByVal v As Variant) As Boolean
    IsNumberValue = False
    If IsError(v) Or IsEmpty(v) Then Exit Function
    Select Case VarType(v)
        Case vbDouble, vbSingle, vbInteger, vbLong, vbCurrency, vbDecimal
            IsNumberValue = True
    End Select
End Function


Private Sub ColourStatus(ByVal cell As Range, ByVal status As String)
    Select Case status
        Case "On track"
            cell.Interior.Color = RGB(220, 252, 231)
        Case "Watch"
            cell.Interior.Color = RGB(254, 243, 199)
        Case "Off track"
            cell.Interior.Color = RGB(254, 226, 226)
        Case Else
            cell.Interior.Color = cell.Offset(0, -1).Interior.Color
    End Select
End Sub


Private Sub DeleteSheetIfPresent(ByVal sheetName As String)
    Dim ws As Worksheet
    For Each ws In ThisWorkbook.Worksheets
        If ws.Name = sheetName Then
            Application.DisplayAlerts = False
            ws.Delete
            Application.DisplayAlerts = True
            Exit For
        End If
    Next ws
End Sub
