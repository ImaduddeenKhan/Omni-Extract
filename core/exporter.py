"""Multi-format export engine: Styled Excel (.xlsx), CSV, JSON, JSONL, SQLite (.db), and Markdown."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .presets import TARGET_PRESETS, FeatureTarget


def _safe_filename(name: str, max_len: int = 40) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (name or "").strip()).strip("_").lower()
    return (cleaned[:max_len] or "export")


def _stringify_cell(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _flatten_dataframe(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    for col in df.columns:
        if df[col].apply(lambda x: isinstance(x, (dict, list))).any():
            df[col] = df[col].apply(_stringify_cell)
    return df


def _resolve_sheet_name(target_id: str) -> str:
    if target_id in FeatureTarget._value2member_map_:
        preset = TARGET_PRESETS.get(FeatureTarget(target_id))
        if preset:
            return preset["sheet_name"][:31]
    safe = re.sub(r"[:\\/?*\[\]]+", "_", target_id).strip()
    return (safe or "Data")[:31]


def _resolve_title(target_id: str) -> str:
    if target_id in FeatureTarget._value2member_map_:
        preset = TARGET_PRESETS.get(FeatureTarget(target_id))
        if preset:
            return preset["title"]
    return target_id.replace("_", " ").title()


class MultiFormatExporter:
    """Exports structured data into styled Excel, CSV, JSON, JSONL, SQLite, and Markdown."""

    def __init__(self, output_dir: Path | str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def create_run_dir(self, prefix: str = "run") -> Path:
        """Creates a timestamped run subdirectory so consecutive extractions never overwrite."""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        run_dir = self.output_dir / f"{_safe_filename(prefix)}_{stamp}"
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def style_worksheet(self, ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
        """Applies executive styling: Navy headers, zebra stripes, clean borders, and auto widths."""
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        zebra_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
        regular_font = Font(name="Calibri", size=10)
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )

        if ws.max_row >= 1:
            ws.row_dimensions[1].height = 28
            for col_num in range(1, ws.max_column + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = thin_border
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions

        for row_num in range(2, ws.max_row + 1):
            is_even = row_num % 2 == 0
            ws.row_dimensions[row_num].height = 22
            for col_num in range(1, ws.max_column + 1):
                cell = ws.cell(row=row_num, column=col_num)
                cell.font = regular_font
                cell.border = thin_border
                if is_even:
                    cell.fill = zebra_fill
                cell.alignment = Alignment(vertical="center", wrap_text=True)

        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val = str(cell.value or "")
                first_line = val.split("\n")[0]
                max_len = max(max_len, len(first_line))
            ws.column_dimensions[col_letter].width = max(14, min(max_len + 4, 48))

    def export_master_excel(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        filename: str = "Master_Extraction_Database.xlsx",
        target_dir: Optional[Path] = None,
    ) -> Path:
        """Saves all extracted datasets into a single multi-tab styled Excel workbook."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        file_path = out_dir / filename

        with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
            has_sheets = False
            used_names: set[str] = set()
            for target_id, rows in extracted_data.items():
                if not rows:
                    continue
                sheet_name = _resolve_sheet_name(target_id)
                base_name = sheet_name
                counter = 2
                while sheet_name in used_names:
                    suffix = f"_{counter}"
                    sheet_name = f"{base_name[: 31 - len(suffix)]}{suffix}"
                    counter += 1
                used_names.add(sheet_name)

                df = _flatten_dataframe(rows)
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                has_sheets = True

            if not has_sheets:
                pd.DataFrame([{"Message": "No data extracted."}]).to_excel(
                    writer, sheet_name="Summary", index=False
                )

        wb = openpyxl.load_workbook(file_path)
        for s_name in wb.sheetnames:
            self.style_worksheet(wb[s_name])
        wb.save(file_path)
        return file_path

    def export_individual_excels(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        target_dir: Optional[Path] = None,
    ) -> List[Path]:
        """Exports each dataset into its own standalone styled Excel file."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        generated_paths: List[Path] = []
        for target_id, rows in extracted_data.items():
            if not rows:
                continue
            preset = (
                TARGET_PRESETS.get(FeatureTarget(target_id))
                if target_id in FeatureTarget._value2member_map_
                else None
            )
            file_name = preset["file_name"] if preset else f"{_safe_filename(target_id)}.xlsx"
            sheet_name = _resolve_sheet_name(target_id)

            path = out_dir / file_name
            with pd.ExcelWriter(path, engine="openpyxl") as writer:
                df = _flatten_dataframe(rows)
                df.to_excel(writer, sheet_name=sheet_name, index=False)

            wb = openpyxl.load_workbook(path)
            self.style_worksheet(wb.active)
            wb.save(path)
            generated_paths.append(path)

        return generated_paths

    def export_csvs(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        target_dir: Optional[Path] = None,
    ) -> List[Path]:
        """Exports each non-empty dataset as a UTF-8 CSV file."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        paths: List[Path] = []
        for target_id, rows in extracted_data.items():
            if not rows:
                continue
            path = out_dir / f"{_safe_filename(target_id)}.csv"
            df = _flatten_dataframe(rows)
            df.to_csv(path, index=False, encoding="utf-8-sig")
            paths.append(path)
        return paths

    def export_json(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        filename: str = "extracted_data.json",
        target_dir: Optional[Path] = None,
    ) -> Path:
        """Exports data to formatted JSON."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / filename
        path.write_text(json.dumps(extracted_data, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def export_jsonl(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        filename: str = "extracted_data.jsonl",
        target_dir: Optional[Path] = None,
    ) -> Path:
        """Exports all records into a flat JSONL file tagged with ``_dataset``."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / filename
        with path.open("w", encoding="utf-8") as fh:
            for target_id, rows in extracted_data.items():
                for row in rows:
                    record = {"_dataset": target_id, **row}
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return path

    def export_sqlite(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        filename: str = "extracted_data.db",
        target_dir: Optional[Path] = None,
    ) -> Path:
        """Exports each dataset as a table in a standalone SQLite database."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / filename
        if path.exists():
            path.unlink()
        with closing(sqlite3.connect(path)) as conn:
            has_tables = False
            for target_id, rows in extracted_data.items():
                if not rows:
                    continue
                table_name = _safe_filename(target_id, max_len=50)
                if table_name and table_name[0].isdigit():
                    table_name = f"t_{table_name}"
                df = _flatten_dataframe(rows)
                df.to_sql(table_name, conn, if_exists="replace", index=False)
                has_tables = True
            if not has_tables:
                conn.execute("CREATE TABLE summary (message TEXT)")
                conn.execute("INSERT INTO summary (message) VALUES ('No data extracted.')")
            conn.commit()
        return path

    def export_markdown_knowledge_base(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        website_url: str = "",
        filename: str = "knowledge_base.md",
        target_dir: Optional[Path] = None,
    ) -> Path:
        """Creates a clean Markdown knowledge base suitable for docs, RAG, or review."""
        out_dir = target_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / filename
        lines = [
            "# Structured Extraction Knowledge Base",
            f"- **Source:** {website_url}",
            f"- **Generated At:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "\n---\n",
        ]

        heading_keys = ("name", "question", "title", "branch_or_department_name", "plan_name")

        for target_id, rows in extracted_data.items():
            title = _resolve_title(target_id)
            lines.append(f"## {title} ({len(rows)} items)\n")

            if not rows:
                lines.append("_No entries found._\n")
                continue

            for idx, item in enumerate(rows, 1):
                chosen_key = next((hk for hk in heading_keys if item.get(hk)), None)
                heading = str(item[chosen_key]) if chosen_key else f"Item {idx}"
                lines.append(f"### {idx}. {heading}")
                for k, v in item.items():
                    if k == chosen_key or v in (None, "", [], {}):
                        continue
                    formatted = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
                    lines.append(f"- **{k.replace('_', ' ').title()}:** {formatted}")
                lines.append("")

        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def export_all_requested(
        self,
        extracted_data: Dict[str, List[Dict[str, Any]]],
        export_formats: List[str],
        source: str = "",
        run_prefix: str = "run",
        use_timestamped_dir: bool = True,
    ) -> tuple[Path, List[Path]]:
        """Exports requested formats into a timestamped subdirectory (or output_dir directly)."""
        target_dir = self.create_run_dir(run_prefix) if use_timestamped_dir else self.output_dir
        files: List[Path] = []
        if "master_excel" in export_formats:
            files.append(self.export_master_excel(extracted_data, target_dir=target_dir))
        if "individual_excels" in export_formats:
            files.extend(self.export_individual_excels(extracted_data, target_dir=target_dir))
        if "csv" in export_formats:
            files.extend(self.export_csvs(extracted_data, target_dir=target_dir))
        if "json" in export_formats:
            files.append(self.export_json(extracted_data, target_dir=target_dir))
        if "jsonl" in export_formats:
            files.append(self.export_jsonl(extracted_data, target_dir=target_dir))
        if "sqlite" in export_formats:
            files.append(self.export_sqlite(extracted_data, target_dir=target_dir))
        if "markdown" in export_formats:
            files.append(
                self.export_markdown_knowledge_base(
                    extracted_data, website_url=source, target_dir=target_dir
                )
            )
        return target_dir, files
