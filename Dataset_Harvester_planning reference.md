Competing with a 300B–700B parameter Mixture-of-Experts (MoE) model using **Gemma + 128+ NCM specialists** requires a different knowledge distribution than a monolithic frontier model. In a standard MoE (like DeepSeek-V3 or Qwen 2.5/3), the model must spend roughly half its capacity learning general language, world knowledge, and conversational fluency from scratch. In your hybrid stack, **Gemma already supplies general language, broad world knowledge, and high-level planning**—meaning your 128+ NCM slots should be heavily skewed toward **high-precision, structurally bounded, verifiable domains** (code, math, STEM, DSLs, and formal formats) where parallel coarse-to-fine generation and deterministic sandbox verification give you the biggest lift.

---

## 1. Typical Frontier Model Pre-Training Mix

Modern frontier models (such as Llama 3, DeepSeek-V3, Qwen 2.5/3, and Microsoft's MAI-Thinking-1) are trained on 15T–20T+ tokens using a multi-stage curriculum. While exact ratios are proprietary, open technical reports from 2024–2026 converge on a consistent baseline mix—followed by a "mid-training" (annealing) phase that ramps math and code up to **~70%** of the late-stage tokens:

| Knowledge Category | Typical Pre-Training Share | Primary Data Sources | Role in Frontier Capability |
| --- | --- | --- | --- |
| **General Web & Books** | **45% – 55%** | Filtered Common Crawl (e.g., FineWeb), Wikipedia, licensed books | World knowledge, reading comprehension, stylistic fluency, common sense. |
| **Code & Software** | **15% – 25%** | Licensed GitHub repos, StackExchange, synthetic code | Disproportionately boosts general reasoning, structured output, and instruction following. |
| **Math & Reasoning** | **10% – 25%** | arXiv math, competition math, synthetic Chain-of-Thought (CoT) | Multi-step logic, symbolic manipulation, constraint satisfaction. |
| **STEM & Academic** | **5% – 15%** | arXiv, PubMed, S2ORC, patents, engineering textbooks | Technical precision in physics, chemistry, biology, and engineering. |
| **Multilingual** | **8% – 15%** | Non-English web crawls, parallel corpora (higher in Qwen, ~8% in Llama 3) | Cross-lingual transfer and global language coverage. |
| **Synthetic & Curated QA** | **5% – 15%** | Frontier-distilled reasoning traces, expert demonstrations, SFT/RL | Alignment, tool-calling reliability, and hard-negative edge cases. |

---

## 2. Recommended Mix for Your 128-Specialist NCM Roster

Because Gemma covers the ~50% "General Web, Books & Multilingual" layer, you can allocate almost all 128 NCM specialists to the **high-leverage technical, analytical, and structural execution layers**. At ~75 MB per Stage 2 checkpoint, all 128 specialists occupy **~9.6 GB on disk** while only loading the active 5–15 experts (~1–1.5 GB VRAM) needed for a given session.

| Domain Cluster | Slots | Share | Specialist Breakdown (Examples) |
| --- | --- | --- | --- |
| **1. Software Engineering & Code** | **44** | **34%** | • **Python Ecosystem (12):** Core/Stdlib, Pandas/Polars, NumPy/SciPy, PyTorch/ML, FastAPI/Backend, Async/Concurrency, Plotting (Matplotlib/Seaborn), Data Scraping, Regex/Parsing, CLI/Scripting.<br>

<br>• **Web & Full-Stack (10):** HTML5/CSS3/Tailwind, Vanilla JS/DOM, TypeScript, React/Vue, Canvas/WebGL, SQL/Postgres, GraphQL/REST.<br>

<br>• **Systems & Game Dev (12):** Java, C, C++, Rust, Go, C#/.NET, Godot 4.7 GDScript, Bash/PowerShell, Assembly/Low-Level.<br>

<br>• **DevOps & Config DSLs (10):** Docker/Compose, Kubernetes YAML, Terraform/IaC, GitHub Actions CI/CD, Nginx/Networking, JSON/YAML/TOML schemas. |
| **2. Hard Sciences & Engineering** | **28** | **22%** | • **Electrical & Power Systems (8):** Power Flow/Y-Bus, Fault Analysis, `pandapower`/`PyPSA`, Circuit Analysis (SPICE), Electromagnetics, MATLAB/Octave Sim, Verilog/VHDL.<br>

<br>• **Physics (6):** Classical Mechanics, Thermodynamics, Quantum/Optics, Fluid Dynamics, Solid State.<br>

<br>• **Chemistry & Materials (6):** Stoichiometry/Equilibrium, Organic/SMILES, Biochemistry, Materials Science.<br>

<br>• **Biology & Medicine (4):** Bioinformatics, Molecular Biology, Biostatistics, Physiology.<br>

<br>• **Mechanical & Civil (4):** Statics/Dynamics, Structural/FEA, Heat Transfer, CAD/Geometry scripting. |
| **3. Math, Logic & Quantitative** | **24** | **19%** | • **Core Math (10):** Linear Algebra, Calculus/ODEs/PDEs, Probability/Stats, Discrete Math/Graphs, Convex/Linear Optimization, Number Theory.<br>

<br>• **Symbolic & Formal (8):** SymPy/CAS derivations, LaTeX equation synthesis, Formal Proofs (Lean/Z3), Constraint Satisfaction (SAT/CSP).<br>

<br>• **Applied Quantitative (6):** Numerical Methods (RK4/FEM), Signal Processing (FFT/Filters), Control Theory, Financial/Actuarial Math. |
| **4. Structured Reports & Data** | **16** | **12.5%** | • **Technical Reports (6):** Executive Summaries, Engineering Specs, API Docs, Markdown/LaTeX Tables, Incident Post-Mortems.<br>

<br>• **Data & Analytics (6):** SQL Query Optimization, ETL Pipelines, Time-Series Forecasting, Excel/Sheets Formulas.<br>

<br>• **Business & Compliance (4):** Financial Modeling (DCF/P&L), Contract Clause Extraction, Regulatory Checklists, Accounting Rules. |
| **5. Meta-Cognitive & Verification** | **16** | **12.5%** | • **Adversarial Test Writers (6):** Edge-case `pytest`, JS/JSDOM, JUnit, and Octave assertion generators.<br>

<br>• **Refactoring & Security Infillers (6):** Loop vectorization, deprecation migration, SQLi/XSS security patching, type-hinting.<br>

<br>• **Orchestration & Formatting (4):** Strict JSON/MCP tool-call formatting, rubric scoring, schema repair. |

---

## 3. Architectural Grouping: 5 Shared Stage 1 VQ-VAE Families

To prevent vocabulary fragmentation while keeping your `CrossDomainNCMRouter` able to branch between specialists seamlessly, do not train 128 separate tokenizers. Group the 128 Stage 2 generators under **5 frozen Stage 1 VQ-VAE families**:

1. **`vq_python_sci` ($L=256$):** Shared by all Python, Data Science, SymPy, and Power Systems (`pandapower`/`PyPSA`) experts.
2. **`vq_web_systems` ($L=512$):** Shared by HTML/CSS, JS/TS, Java, C++/Rust, Godot 4.7, and DevOps/YAML experts.
3. **`vq_math_stem` ($L=256$):** Shared by LaTeX equations, Physics, Chemistry, Electrical, and MATLAB/Octave experts.
4. **`vq_structured_prose` ($L=512$):** Shared by Technical Reports, Executive Summaries, API Docs, and Business/Legal templates.
5. **`vq_meta_verify` ($L=256$):** Shared by Unit Test generators, Refactoring infillers, and JSON/MCP schema validators.

This mirrors how frontier labs achieve high capability without brute-force parameter bloat: Gemma acts as the high-level executive planner, while your 128 specialists act as ultra-fast, verifiable muscle memory across every technical domain.

Would you like to prioritize the **first 16–20 highest-leverage specialists** to add to your `categories.yaml` harvester config next, or map out the exact shared Stage 1 VQ-VAE training mix for the first two families?