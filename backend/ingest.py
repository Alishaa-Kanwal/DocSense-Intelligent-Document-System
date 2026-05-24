"""
ingest.py — CLI entry point for full document ingestion pipeline.

Usage:
    python ingest.py                  # ingest all docs in /documents folder
    python ingest.py --reset          # wipe vector DB first, then re-ingest
    python ingest.py --file foo.pdf   # ingest a single file

This script:
  1. Loads all documents from /documents
  2. Classifies each document
  3. Extracts structured fields
  4. Chunks + embeds + stores in ChromaDB
  5. Writes output.json to project root
  6. Prints output.json to terminal (pretty-printed)
"""

import argparse
import json
import sys
from pathlib import Path

try:
    from rich import print as rprint
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
except Exception:
    rprint = print

    class Console:
        def print(self, *args, **kwargs):
            print(*args)

    class Table:
        def __init__(self, *args, **kwargs):
            self.title = kwargs.get("title", "")
            self.rows = []

        def add_column(self, *args, **kwargs):
            return None

        def add_row(self, *args):
            self.rows.append(args)

        def __str__(self):
            lines = [self.title] if self.title else []
            for row in self.rows:
                lines.append(" | ".join(str(item) for item in row))
            return "\n".join(lines)

    class Panel:
        @staticmethod
        def fit(text, subtitle=None):
            return f"{text}\n{subtitle}" if subtitle else text

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from config import DOCUMENTS_DIR, OUTPUT_JSON
from document_loader import load_all_documents, load_document
from classifier import classify_all, classify_document
from extractor import extract_all, extract_fields
from vector_store import add_all_documents, add_document, reset_collection

console = Console()


def build_output_json(docs: list[dict]) -> dict:
    """Build the output.json structure per the spec."""
    output = {}
    for doc in docs:
        entry = {"class": doc.get("class")}
        doc_class = doc.get("class")

        if doc_class == "Invoice":
            for key in ["invoice_number", "date", "company", "total_amount"]:
                entry[key] = doc.get(key)
        elif doc_class == "Resume":
            for key in ["name", "email", "phone", "experience_years"]:
                entry[key] = doc.get(key)
        elif doc_class == "Utility Bill":
            for key in ["account_number", "date", "usage_kwh", "amount_due"]:
                entry[key] = doc.get(key)

        output[doc["filename"]] = entry
    return output


def print_results_table(docs: list[dict]) -> None:
    """Print a Rich table summarizing classification + extraction."""
    table = Table(title="DocSense — Document Processing Results", show_lines=True)
    table.add_column("File", style="cyan", no_wrap=True)
    table.add_column("Class", style="magenta")
    table.add_column("Key Field", style="green")
    table.add_column("Value", style="yellow")

    for doc in docs:
        dc = doc.get("class", "Unknown")
        if dc == "Invoice":
            kf, val = "invoice_number", doc.get("invoice_number")
        elif dc == "Resume":
            kf, val = "name", doc.get("name")
        elif dc == "Utility Bill":
            kf, val = "account_number", doc.get("account_number")
        else:
            kf, val = "—", "—"

        table.add_row(
            doc["filename"][:40],
            dc,
            kf,
            str(val) if val else "[dim]not found[/dim]",
        )

    console.print(table)


def main():
    parser = argparse.ArgumentParser(description="DocSense Ingestion Pipeline")
    parser.add_argument("--reset", action="store_true",
                        help="Wipe ChromaDB before ingesting (for fresh dataset swap)")
    parser.add_argument("--file", type=str, default=None,
                        help="Ingest a single file instead of the whole folder")
    args = parser.parse_args()

    console.print(Panel.fit(
        "[bold cyan]DocSense[/bold cyan] — Document Intelligence Pipeline",
        subtitle="Local RAG · Offline · Open Source",
    ))

    # ── Reset if requested ────────────────────────────────────────────────────
    if args.reset:
        console.print("[yellow]⚠ Resetting vector database...[/yellow]")
        reset_collection()

    # ── Load ──────────────────────────────────────────────────────────────────
    if args.file:
        fp = Path(args.file)
        docs = [load_document(fp)] if load_document(fp) else []
    else:
        docs = load_all_documents(DOCUMENTS_DIR)

    if not docs:
        console.print("[red]No documents found. Add files to /documents folder.[/red]")
        sys.exit(1)

    # ── Classify ──────────────────────────────────────────────────────────────
    classify_all(docs)

    # ── Extract ───────────────────────────────────────────────────────────────
    extract_all(docs)

    # ── Index into ChromaDB ───────────────────────────────────────────────────
    add_all_documents(docs)

    # ── Build & save output.json ──────────────────────────────────────────────
    output = build_output_json(docs)

    # Merge with existing output.json if it exists and we're not resetting
    if not args.reset and OUTPUT_JSON.exists():
        try:
            existing = json.loads(OUTPUT_JSON.read_text())
            existing.update(output)
            output = existing
        except Exception:
            pass

    OUTPUT_JSON.write_text(json.dumps(output, indent=2, ensure_ascii=False))

    # ── Print results ─────────────────────────────────────────────────────────
    print_results_table(docs)

    console.print("\n[bold green]✓ output.json[/bold green]\n")
    # Pretty-print JSON to terminal (as required)
    rprint(output)

    console.print(f"\n[dim]Saved to: {OUTPUT_JSON}[/dim]")
    console.print("[bold green]✓ Ingestion complete![/bold green]")


if __name__ == "__main__":
    main()