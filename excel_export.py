"""Minimal XLSX export using the Python standard library (no macros or formulas)."""
from io import BytesIO
import json
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape

def _cell(value):
    text=str(value if value is not None else "")
    # Excel text-cell max length and XML 1.0 controls.
    text="".join(ch for ch in text[:32767] if ord(ch)>=32 or ch in "\t\n\r")
    return '<c t="inlineStr"><is><t xml:space="preserve">'+escape(text)+'</t></is></c>'

def responses_workbook(form, records):
    fields=json.loads(form["fields_json"])
    columns=[("submission_id","Submission ID"),("submitted_by","Submitted by"),
             ("created_at","Submitted at"),("status","Review status")]
    columns.extend((f["id"],f["label"]) for f in fields if f["type"]!="file")
    rows=[[label for _,label in columns]]
    for r in records:
        answers=json.loads(r["answers_json"])
        system={"submission_id":r["id"],"submitted_by":r["submitted_name"],
                "created_at":r["created_at"],"status":r["status"]}
        rows.append([system[key] if key in system else answers.get(key,"")
                     for key,_ in columns])
    xml='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+ "".join('<row r="%d">'%(i+1)+"".join(_cell(value) for value in row)+'</row>'
                     for i,row in enumerate(rows))+'</sheetData></worksheet>'
    stream=BytesIO()
    with ZipFile(stream,"w",ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",'<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n<Default Extension="xml" ContentType="application/xml"/>\n<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>\n<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n</Types>')
        z.writestr("_rels/.rels",'<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>\n</Relationships>')
        z.writestr("xl/workbook.xml",'<?xml version="1.0" encoding="UTF-8"?>\n<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"\n xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">\n<sheets><sheet name="Responses" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",'<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>\n</Relationships>')
        z.writestr("xl/worksheets/sheet1.xml",xml)
    return stream.getvalue()
