"""Local Documents, Spreadsheets & OCR extractor (100% local, zero API keys)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec


def extract_document_file(path: Path) -> tuple[Dict[str, List[Dict[str, Any]]], List[str]]:
    """Parses PDF, DOCX, CSV, TSV, XLSX, JSON, JSONL, TXT, MD, or images (OCR) locally."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    suffix = path.suffix.lower()
    warnings: List[str] = []

    if suffix in (".csv", ".tsv"):
        sep = "\t" if suffix == ".tsv" else ","
        df = pd.read_csv(path, sep=sep)
        return {"rows": df.fillna("").to_dict(orient="records")}, warnings

    if suffix in (".xlsx", ".xls"):
        excel = pd.read_excel(path, sheet_name=None)
        datasets = {
            str(sheet_name): df.fillna("").to_dict(orient="records")
            for sheet_name, df in excel.items()
            if not df.empty
        }
        return datasets, warnings

    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return {"records": [p if isinstance(p, dict) else {"value": p} for p in payload]}, warnings
        if isinstance(payload, dict):
            # If values are lists of dicts, split into separate sheets
            if payload and all(isinstance(v, list) for v in payload.values()):
                return {
                    k: [x if isinstance(x, dict) else {"value": x} for x in v]
                    for k, v in payload.items()
                }, warnings
            return {"records": [payload]}, warnings
        return {"records": [{"value": payload}]}, warnings

    if suffix == ".jsonl":
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                item = json.loads(line)
                rows.append(item if isinstance(item, dict) else {"value": item})
        return {"records": rows}, warnings

    if suffix in (".txt", ".md"):
        text = path.read_text(encoding="utf-8", errors="replace")
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        return {
            "content": [
                {"section": idx, "word_count": len(p.split()), "text": p}
                for idx, p in enumerate(paragraphs, 1)
            ]
        }, warnings

    if suffix == ".pdf":
        return _extract_pdf(path), warnings

    if suffix == ".docx":
        return _extract_docx(path), warnings

    if suffix in (".png", ".jpg", ".jpeg", ".webp", ".tiff", ".bmp"):
        return _extract_image_ocr(path)

    raise ValueError(
        f"Unsupported file type '{suffix}'. Supported: PDF, DOCX, CSV, TSV, XLSX, JSON, JSONL, TXT, MD, PNG/JPG/WEBP."
    )


def _extract_pdf(path: Path) -> Dict[str, List[Dict[str, Any]]]:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = []
        for idx, page in enumerate(reader.pages, 1):
            text = (page.extract_text() or "").strip()
            pages.append({"page": idx, "word_count": len(text.split()), "text": text})
        meta = reader.metadata or {}
        meta_rows = [{"key": str(k).lstrip("/"), "value": str(v)} for k, v in meta.items() if v]
        out: Dict[str, List[Dict[str, Any]]] = {"pdf_pages": pages}
        if meta_rows:
            out["metadata"] = meta_rows
        return out
    except ImportError:
        pass

    try:
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        pages = []
        for idx, page in enumerate(doc, 1):
            text = page.get_text("text").strip()
            pages.append({"page": idx, "word_count": len(text.split()), "text": text})
        doc.close()
        return {"pdf_pages": pages}
    except ImportError as exc:
        raise RuntimeError(
            "PDF extraction requires 'pypdf' or 'PyMuPDF'. Install via: pip install omniextract[docs]"
        ) from exc


def _extract_docx(path: Path) -> Dict[str, List[Dict[str, Any]]]:
    try:
        import docx
    except ImportError as exc:
        raise RuntimeError(
            "DOCX extraction requires 'python-docx'. Install via: pip install omniextract[docs]"
        ) from exc

    document = docx.Document(str(path))
    paragraphs = [
        {"index": idx, "style": p.style.name if p.style else "", "text": p.text.strip()}
        for idx, p in enumerate(document.paragraphs, 1)
        if p.text.strip()
    ]
    tables_rows = []
    for t_idx, table in enumerate(document.tables, 1):
        if not table.rows:
            continue
        headers = [c.text.strip() or f"col_{i+1}" for i, c in enumerate(table.rows[0].cells)]
        for r_idx, row in enumerate(table.rows[1:], 1):
            item: Dict[str, Any] = {"table_index": t_idx, "row_index": r_idx}
            for c_idx, cell in enumerate(row.cells):
                col = headers[c_idx] if c_idx < len(headers) else f"col_{c_idx+1}"
                item[col] = cell.text.strip()
            tables_rows.append(item)

    datasets: Dict[str, List[Dict[str, Any]]] = {}
    if paragraphs:
        datasets["paragraphs"] = paragraphs
    if tables_rows:
        datasets["tables"] = tables_rows
    return datasets


def _extract_image_ocr(path: Path) -> tuple[Dict[str, List[Dict[str, Any]]], List[str]]:
    warnings: List[str] = []
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "Image inspection requires Pillow. Install via: pip install omniextract[ocr]"
        ) from exc

    img = Image.open(path)
    meta = [
        {
            "filename": path.name,
            "format": img.format or path.suffix.lstrip("."),
            "width": img.width,
            "height": img.height,
            "mode": img.mode,
        }
    ]
    datasets: Dict[str, List[Dict[str, Any]]] = {"image_metadata": meta}

    try:
        import pytesseract

        text = pytesseract.image_to_string(img).strip()
        datasets["ocr_text"] = [{"filename": path.name, "word_count": len(text.split()), "text": text}]
    except Exception as exc:
        warnings.append(
            f"OCR skipped ({exc}). Install 'pytesseract' and the Tesseract OCR system binary to extract text from images."
        )
    return datasets, warnings


class DocumentsExtractor(BaseExtractor):
    """Extracts structured data from local PDFs, Word docs, spreadsheets, JSON, text, and images."""

    meta = ExtractorMeta(
        id="documents",
        name="Documents, Spreadsheets & OCR",
        category=ExtractorCategory.DOCUMENTS,
        description="Extracts text, tables, and metadata from PDF, DOCX, CSV, TSV, XLSX, JSON/JSONL, TXT/MD, and images (local OCR with Tesseract when installed).",
        icon="📄",
        requires_api_key=False,
        api_key_note="100% Free & Offline — zero API keys required",
        tags=["pdf", "docx", "csv", "excel", "ocr", "offline"],
        fields=[
            FieldSpec(
                name="file_path",
                label="Local File Path (or upload below in UI)",
                field_type="file",
                placeholder="C:/path/to/report.pdf",
                required=True,
            ),
        ],
    )

    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        start = time.time()
        file_path_raw = str(params.get("file_path", "")).strip()
        if not file_path_raw:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source="",
                errors=["Please provide or upload a document file."],
            )
        path = Path(file_path_raw)
        if progress_callback:
            progress_callback(f"Parsing {path.name}...", 0.4)
        try:
            datasets, warnings = extract_document_file(path)
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=str(path),
                errors=[str(exc)],
                elapsed_seconds=time.time() - start,
            )
        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=str(path.name),
            datasets=datasets,
            warnings=warnings,
            elapsed_seconds=time.time() - start,
        )
