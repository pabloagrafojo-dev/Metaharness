import zipfile
from pathlib import Path

import pytest

from agro.tools import documents
from agro.tools.base import ToolError
from agro.workspace.project import Workspace

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def package(path: Path, parts: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in parts.items():
            archive.writestr(name, content)


def test_word_keeps_headings_and_paragraphs(tmp_path: Path) -> None:
    package(tmp_path / "informe.docx", {"word/document.xml": f'<w:document {W}><w:body>'
            '<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>Resumen</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Todo </w:t></w:r><w:r><w:t>en orden.</w:t></w:r></w:p></w:body></w:document>'})
    text = documents.read_document(Workspace("P", tmp_path), {"path": "informe.docx"})
    assert text.endswith("## Resumen\nTodo en orden.")


def test_excel_gives_one_table_per_sheet(tmp_path: Path) -> None:
    package(tmp_path / "cuentas.xlsx", {
        "xl/workbook.xml": f'<workbook {S} {R}><sheets><sheet name="Gastos" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
        'relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/sharedStrings.xml": f'<sst {S}><si><t>Luz</t></si></sst>',
        "xl/worksheets/sheet1.xml": f'<worksheet {S}><sheetData><row><c r="A1" t="s"><v>0</v></c>'
        '<c r="C1"><v>42.5</v></c></row></sheetData></worksheet>'})
    text = documents.read_document(Workspace("P", tmp_path), {"path": "cuentas.xlsx"})
    assert "## Hoja: Gastos\nLuz\t\t42.5" in text


def test_html_drops_scripts(tmp_path: Path) -> None:
    (tmp_path / "pagina.html").write_text("<h1>Hola</h1><script>alert(1)</script><p>Mundo</p>", encoding="utf-8")
    text = documents.read_document(Workspace("P", tmp_path), {"path": "pagina.html"})
    assert "Hola" in text and "Mundo" in text and "alert" not in text


def test_pdf_and_doctype_are_refused_honestly(tmp_path: Path) -> None:
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.7")
    package(tmp_path / "b.docx", {"word/document.xml": '<!DOCTYPE x [<!ENTITY a "b">]><x/>'})
    workspace = Workspace("P", tmp_path)
    with pytest.raises(ToolError, match="librería"):
        documents.read_document(workspace, {"path": "a.pdf"})
    with pytest.raises(ToolError, match="DOCTYPE"):
        documents.read_document(workspace, {"path": "b.docx"})


def test_a_doctype_hidden_after_a_long_comment_is_still_refused(tmp_path: Path) -> None:
    hidden = "<!--" + "x" * 5000 + '--><!DOCTYPE w [<!ENTITY a "aaaa">]><w:document xmlns:w="' \
             'http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>'
    workspace = office(tmp_path, "trampa.docx", {"word/document.xml": hidden})
    with pytest.raises(ToolError, match="DOCTYPE"):
        documents.read_document(workspace, {"path": "trampa.docx"})


def test_pieces_are_read_with_a_real_limit(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(documents, "MAX_PART_BYTES", 1000)
    big = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' + " " * 5000 \
          + "</w:document>"
    workspace = office(tmp_path, "grande.docx", {"word/document.xml": big})
    with pytest.raises(ToolError, match="demasiado grande"):
        documents.read_document(workspace, {"path": "grande.docx"})


def test_absurd_excel_columns_do_not_eat_the_memory(tmp_path: Path) -> None:
    sheet_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    parts = {
        "xl/workbook.xml": f'<workbook xmlns="{sheet_ns}" xmlns:r="{rel_ns}"><sheets><sheet name="H" r:id="r1"/>'
                           '</sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                                      'relationships"><Relationship Id="r1" Target="worksheets/s.xml"/>'
                                      '</Relationships>',
        "xl/worksheets/s.xml": f'<worksheet xmlns="{sheet_ns}"><sheetData><row><c r="A1"><v>1</v></c>'
                               f'<c r="ZZZZZZ1"><v>2</v></c></row></sheetData></worksheet>'}
    workspace = office(tmp_path, "raro.xlsx", parts)
    assert "1" in documents.read_document(workspace, {"path": "raro.xlsx"})


def office(tmp_path: Path, name: str, parts: dict[str, str]) -> Workspace:
    package(tmp_path / name, parts)
    return Workspace("demo", tmp_path)
