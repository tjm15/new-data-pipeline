# Ingestion Pipeline Specification

## 0. Purpose & scope

**Goal:** Turn raw planning PDFs (Local Plans, Evidence Base, SPDs, design codes, site allocations docs, etc.) into:

* Structured document trees (sections, policies, tables, figures)
* Clean text chunks for embeddings and hybrid search
* Extracted tables as proper tabular data
* Extracted images for VLM interpretation
* Full provenance and geometry (page, bbox, source file)

All of this lives in PostgreSQL (+ pgvector) and plugs into:

* **The Planner’s Assistant** (policy search, reasoning, officer reports, local plan mode)
* **Spatial Ledger** (statistics, “hypocrisy” metrics, per-LPA dashboards)

Primary extractor: **Marker**
Fallback: **pdfplumber + layoutparser + Camelot/tabula + OCR**

---

## 1. High-level architecture

In words, the pipeline is:

1. **File Registration**
2. **Document Classification**
3. **Primary Layout Extraction (Marker)**
4. **Fallback Extraction (pdfplumber + layoutparser)**
5. **Table Extraction (Camelot / tabula)**
6. **Image Extraction (for VLM)**
7. **Canonical Normalisation → `ParsedDocument`**
8. **Chunking → `DocumentChunk`**
9. **Embeddings → `ChunkEmbedding` (pgvector)**
10. **AI Enrichment Hooks (optional, later)**

### 1.1 Core data model (canonical)

You already have similar things, but this is the canonical target schema:

* `documents`

  * `id` (uuid)
  * `slug`
  * `lpa_code`
  * `title`
  * `document_type` (local_plan, evidence_base, design_code, spd, etc.)
  * `source_path` (filesystem or object storage URI)
  * `status` (registered, parsed, failed)
  * `metadata` JSONB (adopted_date, plan_period, etc., when known)

* `document_sections` (hierarchical tree)

  * `id`, `document_id`
  * `parent_id` (nullable)
  * `level` (1=Part, 2=Chapter, 3=Section, 4=Policy, etc.)
  * `label` (“3.2”, “Policy H5”)
  * `title`
  * `page_start`, `page_end`
  * `order_index`
  * `layout_metadata` JSONB (source extractor IDs, bboxes)

* `document_blocks`

  * `id`, `document_id`, `section_id`
  * `block_type` (paragraph, list, table, figure, caption, header, footer, footnote)
  * `page`
  * `bbox` (JSONB: x0,y0,x1,y1 in PDF coords)
  * `text` (for paragraph/list/caption)
  * `table_id` (FK if block_type=table)
  * `figure_id` (FK if block_type=figure)
  * `raw_extractor_payload` JSONB

* `document_tables`

  * `id`, `document_id`, `section_id`
  * `caption`
  * `page`
  * `bbox` JSONB
  * `n_rows`, `n_cols`
  * `data` JSONB (array-of-arrays + header map)
  * `source` (marker, camelot, etc.)

* `document_figures`

  * `id`, `document_id`, `section_id`
  * `page`
  * `bbox` JSONB
  * `image_path` (extracted file)
  * `caption`
  * `figure_type` (map, diagram, photo, unknown; optionally VLM-labeled later)

* `document_chunks`

  * `id`, `document_id`, `section_id`
  * `chunk_type` (text, table, caption, hybrid)
  * `text` (LLM-facing text representation)
  * `token_count`
  * `order_index`
  * `source_block_ids` (array of `document_block.id`)
  * `metadata` JSONB (page_range, headings_path, policy_id guess, etc.)

* `chunk_embeddings`

  * `id`, `chunk_id`
  * `embedding` (pgvector)
  * `model`
  * `created_at`

That’s your “north star” schema. Extraction is just a messy road to get there.

---

## 2. Stage-by-stage pipeline

### 2.1 File Registration

**Input:** path to PDF (e.g. `local_plan_docs/richmond/lp_adopted_2020.pdf`).
**Output:** `documents` row with `status = 'registered'`.

Implementation:

* CLI: `tpa-doc register PATH --lpa=RCH --type=local_plan --slug=richmond-local-plan-2020`
* Stores basic guesses:

  * title from filename
  * `lpa_code` from folder or CLI flag
  * `document_type` from folder/flag

No parsing yet; just a registry.

---

### 2.2 Document Classification

**Goal:** Decide:

* born-digital vs scanned vs hybrid
* layout complexity (simple, multi-column, figure-heavy)
* table/map density

**Steps:**

1. **PDF attributes:**

   * Check if there are text objects (pdfminer) vs everything raster.
2. **Sample pages (e.g., 3 pages):**

   * `pdfplumber` → count text boxes, layouts.
   * Detect clear signs of 2-column layout (two dense vertical bands).
3. **Heuristics:**

   * If no text objects → `scan_mode = true` (OCR required).
   * If many images and few text boxes → hybrid.
   * If horizontal gap between left and right text clusters is consistent → `two_column = true`.

**Store results in `documents.metadata`**:

```json
{
  "scan_mode": false,
  "two_column": true,
  "figure_heavy": true,
  "estimated_pages": 312
}
```

Downstream services can adapt thresholds based on this.

---

### 2.3 Primary Layout Extraction – **Marker**

**When:** default for all PDFs; you only bypass if classification says “pure scanned and Marker is known to fail” (optional).

**Service:** `marker-extractor` (stateless, containerised; can be a CLI call per doc or per batch).

**Output format:** Marker JSON (sections, blocks, tables, figures) → convert to `ParsedDocument` schema.

**Spec:**

* For each PDF:

  * Call Marker with options tuned for:

    * reading order
    * table detection
    * figure detection
  * Capture full JSON.
  * Mark document as `status = 'parsed_primary'` on success.

**Error handling:**

* If Marker fails or produces clearly broken layout (e.g. no sections, 90% of text in single block), mark in `metadata`:

```json
{
  "marker_failed": true,
  "marker_issue": "single_block_layout"
}
```

* Then enqueue **Fallback Extraction**.

---

### 2.4 Fallback Extraction – pdfplumber + layoutparser (+ OCR where needed)

**When:**

* `marker_failed = true`, or
* Document flagged as scan-heavy, or
* Quality checks fail (e.g. heuristics: too-low block count, insane line lengths).

**Components:**

1. **Text/geometry:** `pdfplumber`
2. **Region segmentation:** `layoutparser` (deep model on each page)
3. **OCR:**

   * If `scan_mode = true` or per-page heuristics say “no text present”
   * Use Tesseract or PaddleOCR/DocTR

**Algorithm per page:**

* Extract all text with coords (`pdfplumber`).
* Run layoutparser model → get regions (text, title, list, figure, table).
* Associate text objects to nearest region.
* Build blocks:

  * merge text objects into lines by vertical proximity
  * merge lines into paragraphs by `line_margin`-like thresholds.

Use tuning reminiscent of earlier LAParams guidance:

* Character merging: char distance threshold ~2–3 px
* Line merging: gap threshold based on median line spacing per page
* Column detection:

  * group text boxes by x-centroids → treat each group as a column, sort by top-to-bottom within each.

**Outputs:** `document_blocks` for all text; `document_figures` placeholders for figure/table regions (tables will be filled in later).

---

### 2.5 Table Extraction – Camelot / tabula

Tables are central for:

* Housing trajectories
* Monitoring reports
* Infrastructure schedules
* Trajectory vs target comparisons for Spatial Ledger

**Strategy:**

* For each page:

  * If Marker returned tables → parse Marker’s table representation and store directly as `document_tables`.
  * Else:

    * If layoutparser region labelled as `table`:

      * Crop that region and pass to Camelot (`lattice` or `stream` depending on presence of rules).
      * On success, map back to page/bbox.
    * If still nothing: optional “brute-force” Camelot over full page with heuristics.

**Validation:**

* Reject tables with:

  * < 2 rows, or
  * clearly garbled content (e.g. >50% empty cells, weird duplication).
* Keep rejected tables for logging but don’t promote to `document_tables`.

**Storage:**

* Write to `document_tables` with:

  * `data` as array-of-rows JSON
  * `n_rows`, `n_cols`
  * `source = 'marker' | 'camelot' | 'tabula'`
  * `section_id` guessed from nearest heading above.

---

### 2.6 Image Extraction – for VLM & design code work

**Goal:** Extract all visual assets that might matter later for:

* Design codes (street sections, frontage types, rooflines)
* Proposals and masterplans
* Character assessments
* Scheduled maps

**Steps:**

1. Use something like `pdfimages`/`pikepdf` to extract images per page:

   * normalise to PNG or JPEG
   * store under a deterministic path:
     `images/{document_id}/{page}_{index}.png`

2. Link to layout:

   * Use pdfplumber/layoutparser figure regions.
   * For each extracted image, find closest figure bbox.
   * Create `document_figures` rows with:

     * `image_path`
     * `page`, `bbox`
     * `section_id` by nearest heading
     * optional Marker caption text.

3. Tag candidates for later VLM analysis:

   * `figure_type = 'map'` when aspect ratio + colour estimate suggests map.
   * `figure_type = 'diagram'` else.

No VLM yet, just metadata so you can queue them later.

---

## 3. Canonical Normalisation → `ParsedDocument`

Now we have extractor-specific JSON and tables/images; we need a single internal view.

### 3.1 Section tree construction

Whether from Marker or fallback, you want:

* Root → Parts → Chapters → Sections → Policies

**Heuristics:**

* Marker headings map directly to sections with a level.
* Fallback:

  * Heading detection using font size + bold + regex for:

    * `^Policy\s+[A-Z0-9]+`
    * `^\d+(\.\d+)*\s+.+`
  * Build a hierarchy by:

    * font size (higher size = higher in tree)
    * numbering depth (1, 1.1, 1.1.1, etc.)

Create `document_sections` with `order_index` following document order.

### 3.2 Block association

For each block (paragraph/list/table/figure):

* Find `section_id` whose page range and vertical region it falls into.
* Assign `order_index` within section.
* Record `page` and `bbox` on `document_blocks`.

---

## 4. Chunking → `document_chunks`

Now we create **LLM-facing chunks**. This is where you encode your reasoning biases.

### 4.1 Chunking principles

* Respect sections and policy boundaries.
* Avoid cross-policy chunks if possible.
* Keep chunks to ~500–800 tokens each.
* Tables:

  * either one chunk per table
  * or table + explanatory caption + one or two sentences of surrounding text.

### 4.2 Chunking algorithm

Per `document_section`:

1. Gather all `document_blocks` in order.
2. Start a new chunk:

   * Initialise with section path, e.g.
     `Path: Part 3 → Housing → Policy H5: Affordable Housing`
3. Accumulate paragraph/list blocks, concatenating with line breaks, until:

   * token budget nearly full, OR
   * next block is a different policy heading (stop early).
4. When a `table` block occurs:

   * Close current text chunk.
   * Create a table chunk:

     * serialise table to markdown-ish or pipe-delimited text.
     * include caption, page, intro line:
       “This is Table 3.5: Housing Trajectory for 2020–2035 (Policy H1).”
5. Create `document_chunks` with:

   * `chunk_type`
   * `text`
   * `token_count`
   * `source_block_ids`
   * `metadata`:

     * section path
     * policy guess (e.g. `policy_id: "H5"`)
     * `page_range`
     * `document_type`, `lpa_code`

This is the key interface to embeddings & RAG.

---

## 5. Embeddings → `chunk_embeddings` (pgvector)

**Service:** `embedding-worker` (can be Celery worker).

For each `document_chunk` without an embedding:

* Compute vector using your chosen model.
* Write to `chunk_embeddings` with:

  * `embedding`
  * `model`
  * `created_at`

You already know this part; the important thing is that chunks now carry robust metadata and provenance so retrieval & reasoning can respect planning structure.

---

## 6. Operational spec (how it runs)

### 6.1 Services / workers

You can have a few discrete workers:

1. `doc-register` (CLI / small API)
2. `doc-classifier` (fast)
3. `doc-extractor-primary` (Marker)
4. `doc-extractor-fallback` (pdfplumber/layoutparser/OCR)
5. `doc-tables` (Camelot, etc.)
6. `doc-images` (image extraction)
7. `doc-normaliser` (build sections & blocks)
8. `doc-chunker`
9. `doc-embedder`

Or group them into 3–4 coarse stages if you prefer less granularity.

All run off a `document_jobs` queue table or Celery routing keys, with statuses logged back to `documents.status` and `documents.metadata`.

### 6.2 CLI entrypoints

Examples:

```bash
# One-shot ingest of a single PDF
tpa-doc ingest local_plan_docs/richmond/lp_2020.pdf \
  --lpa RCH \
  --type local_plan \
  --slug richmond-local-plan-2020

# Batch ingest for a whole LPA folder
tpa-doc ingest-batch local_plan_docs/richmond/ --lpa RCH --type local_plan

# Re-run fallback extraction for docs where Marker failed
tpa-doc reprocess --reason marker_failed
```

---

## 7. Integration with TPA & Spatial Ledger

### 7.1 For TPA (planning assistant)

* Policy search:

  * Hybrid search across `document_chunks` limited to `document_type in ('local_plan', 'spd', 'design_code')`.

* Policy metadata extraction:

  * Run your existing Gemini “Extract Structured Policy Metadata” prompt over:

    * chunks tagged with `policy_id` guess, or
    * sections recognised as policy headings.
  * Store into `policies` table referencing `document_sections`.

* Reasoning:

  * When assessing an application, retrieval uses:

    * `lpa_code`, `document_type`, and `policy_id` to filter.
    * embedding similarity over chunks.

### 7.2 For Spatial Ledger

* Local Plan Hypocrisy Index & stats:

  * Use `document_tables` to extract:

    * housing requirement
    * housing trajectory
    * 5YHLS figures
  * Use `document_chunks` for narrative extraction:

    * plan promises, targets, commitments.
  * All with full provenance (document + section + page + table id).

* React infographics:

  * Can precompute per-LPA summary JSON from parsed tables and policy metadata.

---

## 8. Guardrails & quality checks

Add some automatic checks so you don’t silently ingest garbage:

* Document-level:

  * % of pages with any blocks > threshold.
  * Number of sections > 0.
  * Ratio of text to images reasonable.

* Chunk-level:

  * No chunk with > N tokens.
  * Each chunk has at least one heading in metadata.

* Table-level:

  * Flag tables where all numeric columns are empty.
  * Log high-failure LPAs for manual triage.
