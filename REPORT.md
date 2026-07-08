# Do code-context tools actually cut agent tokens? A 9-tool benchmark

**serena vs graphify vs CodeGraph vs archex vs rtk vs Pare vs caveman vs Ponytail vs lazy-cat vs a no-tool baseline** — measured on a real codebase with the real tools.

_Generated 2026-07-08 · tokenizer: tiktoken o200k_base · 9 tools (+ two stacked combos) vs a no-tool baseline · 8 comprehension tasks + 1 code-gen task · 7 tools run for real, 2 (Ponytail, lazy-cat) modeled._

## TL;DR

Nine tools claim to cut the tokens an AI coding agent burns. They attack **different layers** of the bill, so we measured each on the layer it actually targets, across an 8-task comprehension suite over a ~30-file Python app (plus a code-generation task for the two tools that need it). Totals across the comprehension suite (input context + generated output), vs the no-tool baseline:

| Tool | Layer it targets | Total tokens | Δ vs baseline |
|------|------------------|-------------:|:-------------:|
| **baseline** (no tool) | — | 8,564 | — |
| **serena** | code-read **input** (LSP symbols) | 2,906 | -66.1% |
| **graphify** | code-read **input** (code graph) | 2,951 | -65.5% |
| **CodeGraph** | code-read **input** (indexed graph) | 3,932 | -54.1% |
| **archex** | code-read **input** (retrieval bundles) | 9,910 | +15.7% |
| **rtk** | command-output **input** | 8,148 | -4.9% |
| **Pare** | command-output **input** (structured MCP) | 8,580 | +0.2% |
| **caveman** | generated **prose output** | 8,505 | -0.7% |
| **stacked** (serena + rtk + caveman) | three layers at once | 2,602 | -69.6% |
| **stacked-pare** (serena + Pare + caveman) | three layers at once (Pare variant) | 2,847 | -66.8% |
| **Ponytail** | generated **code output** | n/a here | 0% (no code generated) |
| **lazy-cat** | generated **code output** | n/a here | 0% (no code generated) |

**Headline:** a semantic code-retrieval tool is by far the biggest single lever — serena **-66.1%**, graphify **-65.5%**, CodeGraph **-54.1%** in aggregate. The three *overlap* (all shrink code-read input — pick one), but they split the wins by question type: serena on broad comprehension, graphify on call-path tracing, CodeGraph on pinpoint caller lookups. The newest code-read entrant, **archex** (**+15.7%**), *loses* on this small repo: its retrieval bundles carry a fixed overhead (file tree + multi-chunk context) built for large codebases, and here that overhead exceeds simply reading the files. rtk (**-4.9%** overall) and caveman (**-0.7%**) look small in aggregate **only because they target narrow slices** — but they're nearly free and stack cleanly: serena + rtk + caveman hits **-69.6%**. **Pare**, the structured-command newcomer, posts the single best command result (the test run, −72%) but *adds* tokens on listings/greps, so rtk keeps the layer overall. **Ponytail** and **lazy-cat** are invisible on this suite (they cut *generated code*, which comprehension tasks don't produce); on the code-gen task Ponytail and lazy-cat each trimmed a verbose implementation by **~40–45%** in our illustration (authoring-dependent — see the code-generation section). Tools are complementary, not competing — except within a layer, where they're mutually redundant.

## The nine tools (and the four layers)

Token cost splits into four layers; a different tool owns each. The first two are *input* (what enters context); the last two are *output* (what the model writes back).

| Tool | Type | Layer | How we ran it |
|------|------|-------|---------------|
| **serena** ([oraios/serena](https://github.com/oraios/serena)) | MCP server (LSP) | input: code | Drove its MCP tools `get_symbols_overview` / `find_symbol` / `find_referencing_symbols` over a stdio client instead of reading files. |
| **graphify** ([safishamsi/graphify](https://github.com/safishamsi/graphify)) | CLI + code graph | input: code | Built the graph once with `graphify update` (tree-sitter, no LLM), then `query` / `explain` / `path`. |
| **CodeGraph** ([colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)) | CLI + indexed graph (SQLite) | input: code | Indexed once with `codegraph init`, then `node` / `callers` / `impact` / `explore`. |
| **archex** ([Mathews-Tom/archex](https://github.com/Mathews-Tom/archex)) | CLI + local retrieval index (BM25F, tree-sitter) | input: code | Indexed once with `archex index`, then `query --budget --format markdown` / `symbol`. |
| **rtk** ([rtk-ai/rtk](https://github.com/rtk-ai/rtk)) | Rust CLI proxy | input: command output | Ran commands through `rtk read` / `rtk grep` / `rtk test` / `rtk find`. |
| **Pare** ([Dave-London/Pare](https://github.com/Dave-London/Pare)) | MCP servers wrapping dev tools | input: command output | Drove `@paretools/python` (pytest) and `@paretools/search` (ripgrep/fd) over a stdio client instead of raw commands. |
| **caveman** ([juliusbrussee/caveman](https://github.com/juliusbrussee/caveman)) | output-style compressor | output: prose | Compressed each answer with caveman's real compressor (its prompt + the `claude` CLI). |
| **Ponytail** ([DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)) | behavioural plugin (rules) | output: code | Applied its real "lazy senior dev" rule text to a fixed verbose implementation via the `claude` CLI (modeled — no headless CLI). |
| **lazy-cat** ([albertobarnabo/lazy-cat](https://github.com/albertobarnabo/lazy-cat)) | behavioural skill (rules) | output: code | Applied its real "think-twice" + "surgical" rule texts the same way, with the identical prompt framing (modeled). |

The key insight: **serena / graphify / CodeGraph / archex / rtk / Pare shrink what goes *into* the context; caveman, Ponytail and lazy-cat shrink what the model writes *out* — caveman for prose, Ponytail/lazy-cat for code.** Comparing them fairly means splitting every task's cost into an input component and an output component, and letting each tool change only the component it targets.

## Methodology

We do **not** run a live paid LLM (no API key). Instead we model the realistic agent workflow for each task and **measure the real artifact each tool produces**, counted with one consistent tokenizer.

For each task and scenario:

```
total = input_tokens + output_tokens
Δ%   = (total_tool − total_baseline) / total_baseline
```

Each tool only changes its own component; the rest is held equal to baseline, which isolates each tool's true contribution and makes the stack additive. **Tokenizer:** `tiktoken o200k_base`, applied identically to every scenario — absolute counts are tokenizer-dependent, but the *ratios* we report are robust.

**What "run for real" means per tool:**

- **serena, graphify, CodeGraph, archex, rtk, Pare** — installed and executed; we count their actual output. Fully deterministic. Pare runs as MCP servers (like serena) driven over a stdio client; it replaces *commands only* (pytest/rg/fd), so baseline file reads are kept in its scenario.

- **caveman** — its mechanism *is* an LLM, so we ran the real compressor via the `claude` CLI and committed the outputs as fixtures (`benchmark/fixtures/caveman/`); the measurement reproduces without re-invoking a model.

- **Ponytail** — ships **no headless CLI**; it is a behavioural plugin (a rules prompt that biases an agent toward minimal code). We therefore **model** it: feed its *real* rule text plus a fixed, representative verbose implementation to the `claude` CLI and ask it to apply that philosophy, then commit the result as a fixture (`benchmark/fixtures/ponytail/`). This is a comparison of two non-equivalent solutions (verbose vs. minimal) — softer than the deterministic cells — so we keep it out of the headline aggregate and flag it as illustrative.

- **lazy-cat** — the same treatment as Ponytail: its real "think-twice" + "surgical" SKILL texts (vendored at `benchmark/fixtures/lazycat/`) are applied to the *identical* verbose baseline with the *identical* prompt framing, so the Ponytail-vs-lazy-cat comparison is apples-to-apples even though both are modeled.

**One-time costs (not counted as context tokens):** graphify builds a graph once (`graph.json`, 159 KB), CodeGraph an SQLite index once (`.codegraph/`, 412 KB), and archex a local index once (`.archex/`, 1444 KB) — none is ingested; only query results enter context. serena indexes via its language server once at startup. rtk, Pare, caveman, Ponytail and lazy-cat need no build.

## The codebase & tasks

`taskflow` is a deliberately realistic ~30-file Python task-manager (REST API + CLI) with a strict `api/cli → services → repositories → db` layering, inheritance (`BaseModel`, `BaseRepository`), cross-module call chains, a deprecated function, scattered TODO/FIXME comments, and a green pytest suite. The comprehension suite spans three categories; one code-generation task is added for the output-code layer:

| # | Category | Task |
|---|----------|------|
| A1 | Navigation | Locate a class and list its methods — Find the TaskService class and enumerate its public methods. |
| A2 | Navigation | Find all callers of a symbol — Find every place that calls NotificationService.notify. |
| A3 | Navigation | Trace a call path API -> DB — Trace how creating a task via the API reaches the database write. |
| B1 | Commands | Run the test suite and summarize — Run the pytest suite and report pass/fail. |
| B2 | Commands | List the project structure — List all Python source files in the project. |
| B3 | Commands | Grep for deprecated API and TODOs — Find the deprecated old_token_hash function and all TODO/FIXME comments. |
| C1 | Explanation | Explain the architecture — Explain the overall architecture and how the modules interact. |
| C2 | Explanation | Describe adding a feature end-to-end — Describe how to add a due-date field to tasks across all layers. |
| D1 | Code generation | Implement a due-date field across all layers — Write the code that adds a due_date field to tasks end-to-end. |

## Results — comprehension suite (8 tasks)

### Aggregate

| Scenario | Input | Output | Total | Δ total |
|----------|------:|-------:|------:|:-------:|
| baseline (no tool) | 7,560 | 1,004 | 8,564 | — |
| serena | 1,902 | 1,004 | 2,906 | -66.1% |
| graphify | 1,947 | 1,004 | 2,951 | -65.5% |
| CodeGraph | 2,928 | 1,004 | 3,932 | -54.1% |
| archex | 8,906 | 1,004 | 9,910 | +15.7% |
| rtk | 7,144 | 1,004 | 8,148 | -4.9% |
| Pare | 7,576 | 1,004 | 8,580 | +0.2% |
| caveman | 7,560 | 945 | 8,505 | -0.7% |
| stacked (serena + rtk + caveman) | 1,657 | 945 | 2,602 | -69.6% |
| stacked-pare (serena + Pare + caveman) | 1,902 | 945 | 2,847 | -66.8% |
| Ponytail | 7,560 | 1,004 | 8,564 | +0.0% |
| lazy-cat | 7,560 | 1,004 | 8,564 | +0.0% |

Where the savings come from — **code-read input** dropped -74.8% (serena) / -74.2% (graphify) / -61.3% (CodeGraph), while archex *added* +17.8% (bundle overhead on a small repo); **command input** -5.5% (rtk) vs +0.2% (Pare — one big win, two small losses); **prose output** -5.9% (caveman). Ponytail and lazy-cat are flat here (no code to minimise). Input is ~88% of the baseline bill on this suite, which is why the code-read tools dominate.

### By category (total tokens, Δ vs baseline)

| Scenario | A · Navigation | B · Commands | C · Explanation |
|----------|:--------------:|:------------:|:---------------:|
| baseline (abs) | 2,934 | 678 | 4,952 |
| serena | -58.6% | +0.0% | -79.6% |
| graphify | -75.1% | +0.0% | -68.8% |
| codegraph | -64.6% | +0.0% | -55.3% |
| archex | +41.1% | +0.0% | +2.8% |
| rtk | -1.9% | -36.1% | -2.3% |
| pare | +0.5% | +0.0% | +0.0% |
| caveman | -0.9% | +0.7% | -0.7% |
| stacked | -59.5% | -35.4% | -80.3% |
| stacked_pare | -59.5% | +0.7% | -80.3% |

The real story: **navigation (A) → the established code-read tools split it** (serena best at listing a class's members, CodeGraph best at callers, graphify best at call paths — archex trails all three here); **explanation (C) → serena/graphify**; **commands (B) → rtk overall, Pare on the test run**; everything else is ~0 for the tool outside its niche.

### Per task (total tokens; Δ% vs baseline)

| Task | Baseline | serena | graphify | CodeGraph | archex | rtk | Pare | caveman | stacked |
|------|---------:|:------:|:--------:|:---------:|:------:|:---:|:----:|:-------:|:-------:|
| A1 Locate a class and list its methods | 565 | -71.3% | -44.6% | -38.6% | -6.4% | -1.4% | +0.0% | -0.9% | -72.2% |
| A2 Find all callers of a symbol | 607 | -38.2% | -63.3% | -78.4% | +126.7% | -1.2% | +2.6% | -1.8% | -40.0% |
| A3 Trace a call path API -> DB | 1,762 | -61.5% | -89.0% | -68.2% | +26.8% | -2.3% | +0.0% | -0.6% | -62.1% |
| B1 Run the test suite and summarize | 176 | +0.0% | +0.0% | +0.0% | +0.0% | -65.3% | -72.2% | -0.6% | -65.9% |
| B2 List the project structure | 336 | +0.0% | +0.0% | +0.0% | +0.0% | -38.4% | +32.1% | +3.6% | -34.8% |
| B3 Grep for deprecated API and TODOs | 166 | +0.0% | +0.0% | +0.0% | +0.0% | -0.6% | +11.4% | -3.6% | -4.2% |
| C1 Explain the architecture | 3,521 | -85.4% | -64.0% | -45.0% | -24.3% | -2.1% | +0.0% | -0.4% | -85.8% |
| C2 Describe adding a feature end-to-end | 1,431 | -65.2% | -80.7% | -80.5% | +69.5% | -2.8% | +0.0% | -1.6% | -66.8% |

## Results — code generation (Ponytail's and lazy-cat's home turf)

Task **D1 — Write the code that adds a due_date field to tasks end-to-end.** The output here is *generated code*, not prose. The baseline is a representative verbose implementation (684 output tokens) — the kind a default agent emits: an unrequested `is_overdue` property, an overdue-query helper threaded through service + repo, defensive parsing, and a multi-assert test. Three output tools then act on that fixed artifact:

| Scenario | Input | Output | Total | Δ total | What changed |
|----------|------:|-------:|------:|:-------:|--------------|
| baseline | 1,229 | 684 | 1,913 | — |  |
| serena | 296 | 684 | 980 | -48.8% | output unchanged |
| graphify | 74 | 684 | 758 | -60.4% | output unchanged |
| codegraph | 77 | 684 | 761 | -60.2% | output unchanged |
| archex | 2,224 | 684 | 2,908 | +52.0% | output unchanged (bundle overhead) |
| caveman | 1,229 | 681 | 1,910 | -0.2% | keeps code blocks ~verbatim |
| ponytail | 1,229 | 400 | 1,629 | -14.8% | drops unrequested scope |
| lazycat | 1,229 | 373 | 1,602 | -16.3% | drops unrequested scope |
| stacked | 296 | 400 | 696 | -63.6% | both layers |

On the **output component alone**, Ponytail cut the implementation **684 → 400 tokens (-41.5%)** by deleting the speculative helpers and derived property the feature never asked for; **lazy-cat**, given the identical prompt framing, cut it to **373 tokens (-45.5%)**. The gap between the two is single-sample LLM noise, not signal — treat them as equivalent on this artifact. **caveman barely moved it (-0.4%)** because it compresses prose and leaves code blocks intact. That is the mirror image of the comprehension suite, where caveman helps and the code-minimisers don't — they own different *output* layers (prose vs. code). The code-read tools still help on the *input* side of a codegen task, so the best stack here is a code-read tool **+ Ponytail** (**-63.6%**).

> ⚠️ **This number is illustrative, not a clean measurement.** Both sides are choices we made: we *authored* the verbose baseline to contain typical scope creep, and the size of Ponytail's cut depends on how much removable scope we assumed and how the rule prompt is framed. Concretely, a "preserve the existing behaviour" framing trimmed only **−1.6%**, while a "deliver only the requested feature" framing (the realistic one for a YAGNI plugin) trimmed **−41.5%** — a 25× swing. We report the latter because it matches how Ponytail is meant to be used (and its own "~54% less code" claim), but the honest read is *direction and rough magnitude*, not a deterministic figure like the other tools'.

## Key findings

1. **Semantic code retrieval is the big lever.** serena, graphify and CodeGraph each cut comprehension-suite tokens by ~66/66/54% — an order of magnitude more than the output/command tools — because reading whole files to answer a question is the single most wasteful thing an agent does. On the trace-a-call-path task, graphify replaced **1,633 tokens of file reads with a 65-token path query (−89%)**.

2. **The three code-read tools overlap but split the wins by question type.** They reduce the *same* layer, so installing more than one is mostly redundant — but each has a best event: **serena** on listing a class's members (A1 -71.3%) and whole-architecture explanation (C1 -85.4%); **graphify** on call-path tracing (A3 -89.0%); **CodeGraph** on pinpoint caller lookups (A2 -78.4%, the best single result on that task).

3. **CodeGraph trades broad-query leanness for fewer follow-ups.** Its aggregate (-54.1%) trails serena/graphify because its `explore` command returns *verbatim source* inline (C1 -45.0%, vs serena's outline-only −85%). That's a deliberate design choice — it hands back the code so the agent doesn't re-read — and our "one retrieval per task" rule doesn't credit the follow-up reads it saves. On targeted lookups (`node`/`callers`/`impact`) it's right there with the others.

4. **archex shows that 'newer' isn't 'leaner' — retrieval bundles have a floor.** archex aggregates **+15.7%** on this suite because every bundle ships a file tree plus several ranked source chunks — machinery built to pay off on repos too big to read, not a ~30-file app. Its best cells (A1 -6.4% via `symbol`, C1 -24.3%) are still behind serena/graphify. On a monorepo the calculus may flip; here it never does.

5. **rtk keeps the command layer; Pare wins one event convincingly.** rtk does ~nothing on code-comprehension (-1.9% on navigation) but owns command output: **-36.1% on the command category** (−65% on the test run, −38% on the structure listing). Pare's structured `pytest` posts the single best command cell (**−72%** on the test run — `pytest: 13 passed`, 5 tokens) but its `find`/`search` return *more* tokens than terse Unix output on a clean repo (B2 +32.1%, B3 +11.4%), so it nets **+0.0%** on the category. Both tools' wins scale with output *verbosity* — a clean green repo is a lower bound for both; on failing test dumps Pare's structured summary and rtk's filtering would both widen.

6. **caveman and the code-minimisers are mirror-image output tools.** caveman compresses *prose* (~6% on answers, and it can even *add* tokens on terse/list output by wrapping items in markdown). Ponytail and lazy-cat minimise *code* (**~40–45%** in our illustration, authoring-dependent — see the caveat in the code-generation section) and are invisible on prose. Given the identical framing they landed within noise of each other on the same artifact — pick either; Ponytail adds intensity levels and explicit don't-simplify guardrails. Route by whether the output is prose or code.

7. **The layers are additive.** Because each tool reduces a different component, stacking one per layer beats any single tool: serena + rtk + caveman = **-69.6%** on comprehension (the Pare variant lands at -66.8%); a code-read tool + Ponytail ≈ **-63.6%** on code generation (the code-read half is measured; the Ponytail half is the illustrative cut above) — with no double-counting.

## Which combination — and what to avoid

**Would a combination beat a single tool?** Yes. The tools sit on four independent layers (code-read input / command-output input / prose output / code output), so combining one-per-layer is strictly additive:

- 🥇 **Comprehension / navigation work:** *(serena **or** graphify **or** CodeGraph)* + **rtk** + **caveman**. Best measured result (**-69.6%**). Each owns a distinct slice; rtk and caveman cost ~zero to add. Swapping rtk for Pare lands at -66.8% — worse here, though Pare wins if your loop is dominated by test runs.

- 🥇 **Code-generation work:** *(a code-read tool)* + **Ponytail** (≈**-63.6%** on the codegen task, with Ponytail's share illustrative) — swap caveman→Ponytail because the output is code, not prose. lazy-cat performed equivalently on the identical artifact; Ponytail keeps the recommendation for its intensity levels and don't-simplify guardrails, not its token score.

- 🥈 **Just one tool? Pick a code-retrieval one** (serena / graphify / CodeGraph) — it alone gets you ~66% and is the only lever that moves the dominant (code-reading) cost.

- **Choosing among the code-read tools:** graphify for *navigation* (impact, call paths, 'who calls X'); serena for *broad reading + editing* (it also does semantic edits/renames the graph tools can't); CodeGraph for a *batteries-included single binary* that returns source inline (fewer follow-up reads). archex only makes sense on repos big enough that its bundle overhead amortises — measure before adopting. They're read-mostly; graphify/CodeGraph/archex need a rebuild on code change, serena needs a language server.

**What to avoid:**

- ❌ **Don't run more than one code-read tool** (serena / graphify / CodeGraph / archex) — they reduce the same component, so you pay N integrations for one benefit. Pick one.

- ❌ **Don't reach for rtk to fix comprehension cost** — it's ~0% there. Add it *for* command-heavy loops (tests, builds, git, greps).

- ❌ **Don't expect caveman to shrink code, or Ponytail to shrink prose** — each is ~0% (or worse) outside its output lane.

- ❌ **Don't expect either output tool to move an input-heavy bill** — when you're reading lots of code, output is a small share; the code-read tool is what matters.

## Appendix: real before/after artifacts

**A1 — "list TaskService's methods."** Baseline reads the whole file (458 tokens). serena returns:

```json
{"Class": [{"TaskService": {"Method": ["__init__", "create_task", "assign_task", "complete_task", "open_tasks"]}}]}
```

That's ~55 tokens — same answer, **−71%**.

**A2 — "who calls notify?"** Baseline reads the file (525 tokens). CodeGraph returns just the call sites (~49 tokens, **−78%**):

```
Callers of "notify" (3):
  method create_task   services/task_service.py:21
  method assign_task   services/task_service.py:34
  method complete_task services/task_service.py:41
```

**A3 — "trace create-task to the DB write."** Baseline reads 5 files across 4 layers (1,633 tokens). graphify returns a path (~65 tokens, **−89%**):

```
Shortest path (3 hops):
  .create_task() <--method-- TaskService <--calls-- build_services() --references--> Database
```

**D1 — "add a due_date field."** Ponytail rewrites the verbose implementation, deleting the unrequested `is_overdue` property and `overdue_tasks`/`list_overdue` helpers:

> _before:_ model property + service helper + repo helper + defensive parsing + 3-assert test (684 tokens)

> _after:_ field + passthrough + 2-assert test (400 tokens, **-41.5%** — illustrative; see the code-generation caveat)

## Reproduce it yourself

```bash
# 1. Harness deps
uv venv .venv && uv pip install --python .venv/bin/python tiktoken pytest

# 2. Install the tools
uv tool install graphifyy
uv tool install --python 3.13 serena-agent
uv tool install archex && archex init && archex index
npm i -g @colbymchenry/codegraph
brew install fd ripgrep   # Pare's search server shells out to fd/rg
#   Pare's MCP servers (@paretools/python, @paretools/search) start via npx -y.
curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh
curl -fsSL https://raw.githubusercontent.com/JuliusBrussee/caveman/main/install.sh | bash
#   Ponytail and lazy-cat are behavioural plugins; their rule texts are vendored at
#   benchmark/fixtures/ponytail/rules.md and benchmark/fixtures/lazycat/*.md.

# 3. Run + report
PATH="$HOME/.local/bin:$PATH" .venv/bin/python -m benchmark.run_benchmark
.venv/bin/python -m benchmark.make_report
```

Results are written to `results/results.json` and `results/results.csv`; this report is regenerated from them. caveman/Ponytail/lazy-cat outputs reuse committed fixtures unless you pass `--regenerate-caveman` / `--regenerate-ponytail` / `--regenerate-lazycat` (requires the `claude` CLI).

## Limitations (read before believing the numbers)

- **Modeled, not metered.** Token usage is computed from the *real artifacts each tool produces*, not metered from a live LLM session. Real agents add reasoning, retries, and non-determinism; exact totals will differ, but the relative picture is what we claim.

- **Ponytail and lazy-cat are doubly modeled, and their % is authoring-dependent.** Neither has a headless CLI, so we apply their real rules to a fixed verbose baseline via the `claude` CLI and compare two non-equivalent solutions. Worse, *we* wrote the baseline's scope creep and *we* framed the rule prompt — and those choices set the magnitude: a "preserve behaviour" framing gave −1.6% for Ponytail, a "deliver only what was requested" framing gave −41.5%. We report the latter as it matches both tools' intended use (and frame the two identically so their head-to-head is fair), but treat it as directional illustration, not a measurement on par with the deterministic tools.

- **archex is measured out of its element.** Its bundles (file tree + ranked chunks + budget accounting) are designed to replace *many* file reads in large repos. On a ~30-file app the fixed overhead dominates, so its numbers here are a small-repo lower bound, not a general verdict.

- **Pare replaces commands only.** Its scenario keeps baseline file reads (it wraps pytest/rg/fd, not reads), so its aggregate mixes an unchanged component with its real wins — read its per-task B cells, not the aggregate.

- **One small, clean codebase.** ~30 files, all tests green. This **understates rtk** (short command output) and **understates caveman** (concise answers). Bigger/noisier repos would widen their wins.

- **CodeGraph's `explore` returns source by design.** That inflates its single-call cost on broad-comprehension tasks but saves follow-up reads our one-retrieval-per-task rule doesn't count — so its aggregate here is a conservative read of its real-session value.

- **One tokenizer; reference answers are ours.** Absolute counts vary by tokenizer (ratios are stable); every input-side scenario shares one canonical answer so the input comparison is apples-to-apples.

- **One retrieval per task; single run.** We count one tool call (or file-read set) per task. Deterministic for the input tools; caveman/Ponytail outputs are fixed via committed fixtures.

