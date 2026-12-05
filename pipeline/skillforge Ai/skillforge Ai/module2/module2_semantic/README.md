# Module 2 Semantic Pipeline

This folder exposes backward-compatible Module 2 semantic entrypoints backed by unified shared OOD modules in [`shared/`](../../shared/). Both the resume flow (`Module 2`) and the JD requirement scoring flow (`Module 3`) reuse these shared implementations without duplicating semantic logic.

## Canonical Shared Modules & Compatibility Shims

Canonical implementations in `pipeline/skillforge Ai/skillforge Ai/shared/`:

- `shared/taxonomy.py`: `SkillTaxonomy` loader, alias map, pattern resolution, and metadata lookup over `skill_taxonomy_500plus(1).json` (1,564 canonical skills).
- `shared/embedding_utils.py`: Singleton `SentenceTransformer("all-MiniLM-L6-v2")` loader with CPU/CUDA selection.
- `shared/similarity.py`: Vectorized NumPy cosine similarity utility.
- `shared/semantic_matcher.py`: Cached `.npz` taxonomy embedding store (`SkillStore`) and sentence/phrase semantic matching.
- `shared/fusion.py`: `SkillSignalFusion` and `fuse_skill_outputs` merging keyword and semantic signals.
- `shared/semantic_pipeline.py`: `SemanticPipeline`, `run_semantic_pipeline`, and `build_semantic_payload`.

Compatibility files in `module2/module2_semantic/`:

- `embedding_utils.py`, `similarity.py`, `semantic_matcher.py`, `fusion.py`, `personB_pipeline.py`: Thin module re-exports / shims delegating to `shared/` so legacy imports and test monkeypatches share one singleton model and skill store.
- `generate_resume_skill_json.py`: Standalone CLI generator delegating to `SkillTaxonomy` and `SemanticPipeline`.

## Input Format

`run_semantic_pipeline` expects:

```python
text: str
keyword_output: dict
```

Example:

```python
{
    "python": {
        "keyword_score": 1.0,
        "mentions": 3,
        "contexts": ["skills", "project"],
    }
}
```

## Output Format

`run_semantic_pipeline` returns only the strict fusion schema:

```python
{
    "python": {
        "confidence": 0.92,
        "source": ["keyword", "semantic"],
    }
}
```

Rules:

- All output skill keys are lowercase canonical names.
- No extra fields are returned in `run_semantic_pipeline` output (full Layer-A metadata and `__cgpa__` are attached by `SemanticPipeline.build_semantic_payload`).
- Skills outside `shared/skills.py` are ignored.

## Matching & Fusion Logic

1. Split input text into sentences and clause phrases via `_split_sentences_by_section`.
2. Embed informative text units with `all-MiniLM-L6-v2`.
3. Reuse the `.npz`-cached canonical skill embedding matrix once per process.
4. Compute cosine similarity and retain top semantic matches above threshold (`0.65`).
5. Fuse keyword and semantic confidence scores (`0.6 * keyword_score + 0.4 * semantic_score` with extra match boosts via `SkillSignalFusion`).

## Usage

```python
from module2.module2_semantic.personB_pipeline import run_semantic_pipeline

text = "Built REST APIs with Python and FastAPI. Deployed services on AWS."
keyword_output = {
    "python": {
        "keyword_score": 1.0,
        "mentions": 2,
        "contexts": ["skills"],
    }
}

result = run_semantic_pipeline(text, keyword_output)
print(result)
```

### CLI Generator (Layer-A Style JSON)

From the repository root, run `generate_resume_skill_json.py` to generate semantic Layer-A JSON with `confidence`, `source`, `mentions`, `contexts`, taxonomy labels, and `__cgpa__`:

```bash
.venv/bin/python "pipeline/skillforge Ai/skillforge Ai/module2/module2_semantic/generate_resume_skill_json.py" \
  --resume-pdf pipeline/main_Resume-2.pdf \
  --output /tmp/layer_a_semantic_resume.json
```

Other input options:

```bash
.venv/bin/python "pipeline/skillforge Ai/skillforge Ai/module2/module2_semantic/generate_resume_skill_json.py" --resume-json /path/to/resume_data.json
.venv/bin/python "pipeline/skillforge Ai/skillforge Ai/module2/module2_semantic/generate_resume_skill_json.py" --text-file /path/to/input.txt
```

Device control:

```bash
--device auto   # default
--device cpu
--device cuda
```
