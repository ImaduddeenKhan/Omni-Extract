"""OmniExtract — Unified Local Web Dashboard (Streamlit)."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import streamlit as st

import extractors  # noqa: F401  (registers all built-in plugins)
from core.base import registry
from core.cache import LocalCache
from core.config import Config
from core.exporter import MultiFormatExporter
from core.models import ExtractionBundle, ExtractorCategory
from core.presets import TARGET_PRESETS, FeatureTarget

st.set_page_config(
    page_title="OmniExtract — Universal Data Extractor",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    .main-title {
        font-size: 2.3rem;
        font-weight: 800;
        background: linear-gradient(135deg, #1E3A8A 0%, #3B82F6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.15rem;
    }
    .sub-title {
        opacity: 0.78;
        font-size: 1.02rem;
        margin-bottom: 1.2rem;
    }
    .badge-free {
        display: inline-block;
        background: #DCFCE7;
        color: #166534;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .badge-key {
        display: inline-block;
        background: #FEF3C7;
        color: #92400E;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
    }
</style>
""",
    unsafe_allow_html=True,
)

MIME_TYPES = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".json": "application/json",
    ".jsonl": "application/x-ndjson",
    ".md": "text/markdown",
    ".db": "application/octet-stream",
}

if "last_bundle" not in st.session_state:
    st.session_state["last_bundle"] = None
if "last_run_dir" not in st.session_state:
    st.session_state["last_run_dir"] = None


def _build_config(
    selected_model: str,
    manual_api_key: str,
    respect_robots: bool,
    headless: bool,
    enable_cache: bool,
) -> Config:
    cfg = Config.load()
    cfg.llm_model = selected_model
    cfg.crawler_respect_robots = respect_robots
    cfg.crawler_headless = headless
    cfg.enable_cache = enable_cache
    if manual_api_key.strip():
        cfg.set_api_key_for_model(selected_model, manual_api_key.strip())
    return cfg


def _render_result(bundle: ExtractionBundle, run_dir: Path | None) -> None:
    if bundle.errors:
        st.error(f"Extraction finished with {len(bundle.errors)} error(s):")
        for err in bundle.errors:
            st.write(f"- {err}")
    elif bundle.warnings:
        st.warning(
            f"Completed in {bundle.elapsed_seconds:.2f}s with {len(bundle.warnings)} warning(s)."
        )
        for w in bundle.warnings:
            st.write(f"- {w}")
    else:
        st.success(f"Extraction completed in {bundle.elapsed_seconds:.2f}s!")

    m1, m2, m3 = st.columns(3)
    m1.metric("Total Records", bundle.total_records)
    m2.metric("Datasets / Tabs", len(bundle.datasets))
    m3.metric("Elapsed Time", f"{bundle.elapsed_seconds:.2f}s")

    if run_dir:
        st.caption(f"Saved to: `{run_dir}`")

    if bundle.exported_files:
        st.markdown("### 📥 Download Exported Files")
        num_cols = max(1, min(len(bundle.exported_files), 4))
        cols = st.columns(num_cols)
        for idx, file_path in enumerate(bundle.exported_files):
            if not file_path.exists():
                continue
            with cols[idx % num_cols]:
                data_bytes = file_path.read_bytes()
                mime = MIME_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
                st.download_button(
                    label=f"⬇️ {file_path.name}",
                    data=data_bytes,
                    file_name=file_path.name,
                    mime=mime,
                    key=f"dl_{file_path.name}_{idx}",
                    use_container_width=True,
                )

    st.markdown("### 🔍 Data Preview")
    non_empty = {k: v for k, v in bundle.datasets.items() if v}
    if not non_empty:
        st.info("No records matched the current query or URL.")
        return

    tab_labels = []
    for k, rows in non_empty.items():
        if k in FeatureTarget._value2member_map_:
            label = TARGET_PRESETS[FeatureTarget(k)]["title"]
        else:
            label = k.replace("_", " ").title()
        tab_labels.append(f"{label} ({len(rows)})")

    tabs = st.tabs(tab_labels)
    for tab, (k, rows) in zip(tabs, non_empty.items()):
        with tab:
            df = pd.DataFrame(rows)
            st.dataframe(df, use_container_width=True)


# ---------------------------------------------------------------------
# Sidebar: Niche Picker + Global Settings
# ---------------------------------------------------------------------
base_cfg = Config.load()

with st.sidebar:
    st.markdown("## 🧭 Extractors")
    grouped = registry.list_by_category()
    categories = [c for c in ExtractorCategory if c in grouped]
    selected_cat = st.selectbox(
        "Category / Niche",
        options=categories,
        format_func=lambda c: c.value,
    )
    plugins_in_cat = grouped[selected_cat]
    selected_plugin = st.selectbox(
        "Extractor Module",
        options=plugins_in_cat,
        format_func=lambda p: f"{p.meta.icon} {p.meta.name}",
    )

    st.divider()
    st.subheader("📁 Export Formats")
    export_master = st.checkbox("Master Excel (.xlsx)", value=True)
    export_csv = st.checkbox("CSV (per dataset)", value=False)
    export_json = st.checkbox("JSON (.json)", value=True)
    export_jsonl = st.checkbox("JSONL (.jsonl)", value=False)
    export_sqlite = st.checkbox("SQLite (.db)", value=False)
    export_md = st.checkbox("Markdown KB (.md)", value=True)
    export_indiv = st.checkbox("Individual Excel files", value=False)

    st.divider()
    st.subheader("⚙️ Crawler & AI Settings")
    model_options = [
        "gemini/gemini-2.5-flash",
        "gemini/gemini-2.5-pro",
        "openai/gpt-4o-mini",
        "openai/gpt-4o",
        "groq/llama-3.3-70b-versatile",
        "anthropic/claude-3-5-sonnet-20241022",
        "deepseek/deepseek-chat",
        "openrouter/openai/gpt-4o-mini",
        "ollama/llama3.2",
    ]
    default_model_idx = (
        model_options.index(base_cfg.llm_model) if base_cfg.llm_model in model_options else 0
    )
    selected_model = st.selectbox("LLM Model (AI Extractor only)", options=model_options, index=default_model_idx)
    active_key_present = bool(base_cfg.get_active_api_key(selected_model))
    provider_name = base_cfg.get_provider(selected_model)
    key_placeholder = (
        "Not needed for local Ollama"
        if provider_name == "ollama"
        else ("Loaded from .env" if active_key_present else f"Paste {provider_name.upper()} key")
    )
    manual_api_key = st.text_input(
        "API Key Override (Optional)",
        value="",
        type="password",
        placeholder=key_placeholder,
        disabled=(provider_name == "ollama"),
    )
    respect_robots = st.checkbox("Respect robots.txt", value=base_cfg.crawler_respect_robots)
    headless = st.checkbox(
        "Headless browser",
        value=base_cfg.crawler_headless,
        help="Turn off to open a visible browser window when a site requires manual sign-in or verification.",
    )
    enable_cache = st.checkbox("Cache crawled pages locally", value=base_cfg.enable_cache)


# ---------------------------------------------------------------------
# Main Area
# ---------------------------------------------------------------------
st.markdown('<div class="main-title">⚡ OmniExtract</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Open-source, modular, free-API-first extractor for Web, Maps, Documents, Apps, Research & Jobs</div>',
    unsafe_allow_html=True,
)

main_tab, history_tab, catalog_tab = st.tabs(["🚀 Extract", "🕒 History", "🧩 All Plugins"])

with main_tab:
    meta = selected_plugin.meta
    st.markdown(f"### {meta.icon} {meta.name}")
    badge_cls = "badge-key" if meta.requires_api_key else "badge-free"
    st.markdown(f'<span class="{badge_cls}">{meta.api_key_note}</span>', unsafe_allow_html=True)
    st.write(meta.description)

    params: Dict[str, Any] = {}
    uploaded_file_obj = None

    for spec in meta.fields:
        widget_key = f"{meta.id}__{spec.name}"
        if spec.field_type == "text":
            params[spec.name] = st.text_input(
                spec.label,
                value=str(spec.default or ""),
                placeholder=spec.placeholder,
                help=spec.help_text or None,
                key=widget_key,
            )
        elif spec.field_type == "textarea":
            params[spec.name] = st.text_area(
                spec.label,
                value=str(spec.default or ""),
                placeholder=spec.placeholder,
                help=spec.help_text or None,
                key=widget_key,
            )
        elif spec.field_type == "number":
            params[spec.name] = st.number_input(
                spec.label,
                min_value=int(spec.min_value) if spec.min_value is not None else 1,
                max_value=int(spec.max_value) if spec.max_value is not None else 10000,
                value=int(spec.default or 1),
                help=spec.help_text or None,
                key=widget_key,
            )
        elif spec.field_type == "select":
            default_idx = spec.options.index(spec.default) if spec.default in spec.options else 0
            params[spec.name] = st.selectbox(
                spec.label,
                options=spec.options,
                index=default_idx,
                help=spec.help_text or None,
                key=widget_key,
            )
        elif spec.field_type == "checkbox":
            params[spec.name] = st.checkbox(
                spec.label,
                value=bool(spec.default),
                help=spec.help_text or None,
                key=widget_key,
            )
        elif spec.field_type == "file":
            uploaded_file_obj = st.file_uploader(
                "Upload a document (PDF, DOCX, CSV, XLSX, JSON, TXT, MD, PNG/JPG)",
                key=f"{widget_key}_upload",
            )
            params[spec.name] = st.text_input(
                "Or enter local file path",
                value="",
                placeholder=spec.placeholder,
                key=widget_key,
            )

    # Extra feature selector for AI Website Extractor
    if meta.id == "web_ai":
        st.markdown("#### 🎯 Select AI Extraction Targets")
        selected_feats: List[FeatureTarget] = []
        feat_cols = st.columns(4)
        for idx, (target_enum, preset_meta) in enumerate(TARGET_PRESETS.items()):
            with feat_cols[idx % 4]:
                if st.checkbox(
                    preset_meta["title"],
                    value=preset_meta["default_enabled"],
                    key=f"ai_feat_{target_enum.value}",
                    help=preset_meta["description"],
                ):
                    selected_feats.append(target_enum)
        params["selected_features"] = selected_feats

    run_clicked = st.button("🚀 Run Extraction", type="primary", use_container_width=True)

    if run_clicked:
        cfg = _build_config(selected_model, manual_api_key, respect_robots, headless, enable_cache)

        # Save uploaded file to a temporary path for the document extractor
        tmp_path: Path | None = None
        if uploaded_file_obj is not None and meta.id == "documents":
            suffix = Path(uploaded_file_obj.name).suffix
            tmp_dir = Path(tempfile.gettempdir()) / "omniextract_uploads"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            tmp_path = tmp_dir / uploaded_file_obj.name
            tmp_path.write_bytes(uploaded_file_obj.getvalue())
            params["file_path"] = str(tmp_path)

        export_formats: List[str] = []
        if export_master:
            export_formats.append("master_excel")
        if export_indiv:
            export_formats.append("individual_excels")
        if export_csv:
            export_formats.append("csv")
        if export_json:
            export_formats.append("json")
        if export_jsonl:
            export_formats.append("jsonl")
        if export_sqlite:
            export_formats.append("sqlite")
        if export_md:
            export_formats.append("markdown")

        progress_bar = st.progress(0.0)
        status_text = st.empty()

        def update_progress(msg: str, frac: float) -> None:
            progress_bar.progress(min(1.0, max(0.0, float(frac))))
            status_text.markdown(f"**Status:** {msg}")

        try:
            with st.spinner(f"Running {meta.name}..."):
                bundle = selected_plugin.run(params, cfg, progress_callback=update_progress)

            run_dir = None
            if export_formats and (bundle.datasets or bundle.total_records > 0):
                exporter = MultiFormatExporter(cfg.output_dir)
                run_dir, files = exporter.export_all_requested(
                    extracted_data=bundle.datasets,
                    export_formats=export_formats,
                    source=bundle.source,
                    run_prefix=meta.id,
                    use_timestamped_dir=True,
                )
                bundle.exported_files = files

            cache = LocalCache(cfg.cache_dir)
            cache.record_run(
                extractor_id=bundle.extractor_id,
                source=bundle.source,
                total_records=bundle.total_records,
                elapsed_seconds=bundle.elapsed_seconds,
                status="error" if bundle.errors else "ok",
                output_dir=str(run_dir or ""),
                exported_files=[str(f) for f in bundle.exported_files],
                created_at=bundle.created_at,
            )

            st.session_state["last_bundle"] = bundle
            st.session_state["last_run_dir"] = run_dir
        except Exception as exc:
            st.error(f"Unexpected error: {exc}")
            st.exception(exc)

    if st.session_state["last_bundle"] is not None:
        st.divider()
        prev_bundle = st.session_state["last_bundle"]
        hdr_l, hdr_r = st.columns([5, 1])
        with hdr_l:
            st.caption(f"Showing results from **`{prev_bundle.extractor_id}`** — `{prev_bundle.source}`")
        with hdr_r:
            if st.button("Clear results", key="clear_last_bundle"):
                st.session_state["last_bundle"] = None
                st.session_state["last_run_dir"] = None
                st.rerun()
        if st.session_state["last_bundle"] is not None:
            _render_result(st.session_state["last_bundle"], st.session_state["last_run_dir"])

with history_tab:
    st.markdown("### 🕒 Recent Extraction Runs")
    cache = LocalCache(base_cfg.cache_dir)
    runs = cache.list_runs(limit=30)
    if not runs:
        st.info("No extraction runs recorded yet.")
    else:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Created At": r["created_at"],
                        "Extractor": r["extractor_id"],
                        "Source": r["source"],
                        "Records": r["total_records"],
                        "Status": r["status"],
                        "Time (s)": round(r["elapsed_seconds"], 2),
                        "Output Folder": r["output_dir"],
                    }
                    for r in runs
                ]
            ),
            use_container_width=True,
        )

with catalog_tab:
    st.markdown("### 🧩 All Available Extractor Plugins")
    rows = [
        {
            "Category": p.meta.category.value,
            "ID": p.meta.id,
            "Name": f"{p.meta.icon} {p.meta.name}",
            "API Key Required": "Yes (or Ollama)" if p.meta.requires_api_key else "No (Free)",
            "Description": p.meta.description,
        }
        for p in registry.list_all()
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)
