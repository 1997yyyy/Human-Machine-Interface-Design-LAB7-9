# -*- coding: utf-8 -*-
"""Сборка отчёта ЛР 7–9 и экспорт PDF (Word COM обновляет оглавление)."""
import os
import shutil
from pathlib import Path

import report

ROOT = Path(__file__).resolve().parent.parent
FINAL = ROOT / "report" / "Отчет_ЛР7-9_Zeng_Yaoxin.docx"
TMP = ROOT / "report" / "_build_tmp.docx"

report.OUT = TMP
report.main()

import win32com.client as win32

word = win32.Dispatch("Word.Application")
word.Visible = False
word.DisplayAlerts = 0
doc = word.Documents.Open(str(TMP))
try:
    for i in range(1, doc.TablesOfContents.Count + 1):
        doc.TablesOfContents(i).Update()
    doc.Fields.Update()
    doc.Repaginate()
    print("pages:", doc.ComputeStatistics(2))
    doc.Save()
    doc.SaveAs2(str(FINAL.with_suffix(".pdf")), FileFormat=17)
finally:
    doc.Close(False)
    word.Quit()

try:
    os.replace(TMP, FINAL)
    print("docx ->", FINAL)
except PermissionError:
    alt = ROOT / "report" / "Отчет_ЛР7-9_Zeng_Yaoxin_new.docx"
    shutil.copyfile(TMP, alt)
    TMP.unlink()
    print("исходный docx заблокирован, копия ->", alt)
