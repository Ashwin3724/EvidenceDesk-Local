# Audit and implemented changes

| Original issue | Change |
| --- | --- |
| Hard-coded FastAPI source files | User-controlled uploads, local file paths, pasted text, and a fictional sample; SQLite stores each document independently |
| Extractive output felt like a failed AI call | Relevant source sentences are shown as the primary result; the mode is clearly labeled offline/extractive |
| MkDocs include markers in output | Markdown preprocessing removes standalone `{* ... *}` include directives and `///` admonition markers |
| Hashed bag-of-words called semantic | Removed. Optional BGE/FastEmbed embeddings run locally, combined with keyword ranking; keyword-only remains the offline default |
| No `.env` support | Reads `.env` with python-dotenv; shell variables take precedence |
| Minimal interface | Document library, upload/paste/path options, mode and privacy notices, citations, responsive layout, and source cards |
| Demo-key and cloud assumptions | Removed authentication and deployment machinery; loopback local single-user workflow |

## Deliberate boundaries

- The initial dependency installation and optional embedding-model download need internet. Once installed/cached, extractive mode and local semantic search can work offline.
- The optional semantic model is English-focused. PDF extraction does not include OCR.
- AI-provider adapters were tested with mocks, not live credentials. Provider quotas and compatibility may change.
- Citation IDs are verified, but answer support is not automatically proven.
- This demo is not hardened for public or multi-user deployment. Do not expose it to the network.
