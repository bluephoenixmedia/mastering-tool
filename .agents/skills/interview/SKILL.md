---
name: interview
description: Relentless stateful interview to sharpen a plan or design against the project lexicon and ADRs, updating them inline when in a repository.
metadata:
  commitment: orient
  scale: epic,spec
---

Run a relentless interview to reach shared understanding on a plan, design, or decision.

**Context-first:** if you are inside a repository, read `docs/agents/mycelium.md` if present and query Mycelium before reading raw source files (fall back silently if absent; never probe for servers). Always read `LEXICON.md` and relevant ADRs on disk directly.

**Biomimetic model:** evaluate the prompt against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`), apply the fitting model's operating rule, and declare it on the first line of your output (`> **Biomimetic model:** <Model>: <how it shapes this step>`, or `none (mechanical task)`).

- **In a working directory:** call the Skill tool twice, for `"inquire"` and `"define"`, so the interview walks the design tree in numbered rounds with recommended answers while sharpening `LEXICON.md` and `docs/adr/` inline.
- **Outside a working directory (no repo open):** call the Skill tool for `"inquire"` only and write no files.
