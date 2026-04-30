# Migration Plan to Next.js + FastAPI Architecture

## Project context

This project is currently an MVP focused on surveillance video summarization.
The current codebase is a script-based Python application with these active parts:

- `main.py`: entry point for batch summarization
- `evaluate.py`: entry point for evaluation
- `core/motion_detector.py`: motion detection and segment extraction
- `core/evaluator.py`: summarization evaluation
- `Videos/` and `results/`: runtime input/output folders

The graduation-project goal is bigger than summarization only. The planned product also includes:

- video summarization
- crowd counting
- video search

Because of that, the right move is not a direct rewrite. The safer move is a staged migration into a monorepo with:

- `apps/web` for the frontend using Next.js
- `apps/api` for the backend using FastAPI
- shared runtime folders for AI/video outputs and embeddings

## Target architecture decision

The repository root itself should become the `project/` root from the proposed structure.
That means we should not create another nested `project` folder.

High-level target:

```text
apps/
  web/    -> Next.js frontend
  api/    -> FastAPI backend
data/     -> runtime outputs, cache, embeddings, vectordb
docker/   -> Dockerfiles
scripts/  -> setup and utility scripts
docs/     -> architecture and API documentation
```

## Mapping from current code to future structure

### Current -> Future backend mapping

- `main.py` -> `apps/api/app/main.py` plus `apps/api/features/ai/router.py`
- `evaluate.py` -> `apps/api/features/ai/service.py` or a worker task
- `core/motion_detector.py` -> `apps/api/features/ai/service.py` first, then split into:
  - `apps/api/ai/processing/`
  - `apps/api/ai/inference/`
- `core/evaluator.py` -> `apps/api/features/ai/service.py` first, then move evaluation logic into:
  - `apps/api/ai/inference/response_parser.py` if parsing-related
  - `apps/api/features/ai/service.py` if business-use-case related
  - or `apps/api/workers/tasks/ai_tasks.py` if async evaluation is needed

### Product feature mapping

- Summarization -> `apps/api/features/ai/`
- Crowd counting -> `apps/api/features/dashboard/` or `apps/api/features/ai/` depending on whether it is analytics or AI inference driven
- Video search -> `apps/api/features/ai/` with RAG/search-style retrieval support

Recommendation:
Keep all video intelligence features under `apps/api/features/ai/` in phase 1.
Later, if the project grows, split into:

- `features/video_summarization/`
- `features/crowd_counting/`
- `features/video_search/`

For a graduation project, keeping them under one AI feature first is faster and cleaner.

## Migration phases

## Phase 0 - Freeze the current MVP

Goal: preserve the working summarization system before restructuring.

Tasks:

1. Keep the current Python MVP runnable as-is.
2. Add a short baseline section in documentation describing:
   - how to run summarization
   - how to run evaluation
   - what outputs are generated
3. Define the three official product capabilities:
   - summarization
   - crowd counting
   - video search
4. Agree as a team that FastAPI becomes the only backend entry point going forward.

Deliverable:

- stable baseline branch or commit for the current MVP

## Phase 1 - Create the monorepo skeleton

Goal: create the new folder layout without rewriting everything at once.

Tasks:

1. Create:
   - `apps/web`
   - `apps/api`
   - `data/cache`
   - `data/embeddings`
   - `data/vectordb`
   - `docker`
   - `scripts`
2. Move backend-related code under `apps/api`.
3. Keep the current `Videos/` folder temporarily at root during migration.
4. Add root files:
   - `.env.example`
   - `docker-compose.yml`
5. Split backend startup files:
   - `app/main.py`
   - `app/config.py`
   - `app/dependencies.py`
   - `app/lifespan.py`

Deliverable:

- repository matches the new top-level structure

## Phase 2 - Wrap current summarization inside FastAPI

Goal: expose the existing summarization feature as API endpoints before building the UI.

Tasks:

1. Create `apps/api/features/ai/router.py`.
2. Create `apps/api/features/ai/service.py`.
3. Create `apps/api/features/ai/schema.py`.
4. Move the current summarization flow from `main.py` into service functions:
   - discover videos
   - process video
   - export timeline
   - run evaluation
5. Add API endpoints such as:
   - `POST /ai/summarize`
   - `POST /ai/evaluate`
   - `GET /ai/results/{video_name}`
6. Keep logic simple at first: call the existing OpenCV code directly.

Deliverable:

- the current summarization system works through HTTP API, not only CLI

## Phase 3 - Introduce feature modules for the other graduation-project capabilities

Goal: fit crowd counting and video search into the same architecture.

Tasks:

1. Add backend modules for:
   - summarization
   - crowd counting
   - video search
2. Keep them all under `features/ai/` initially using service-layer subfunctions:
   - `summarize_video(...)`
   - `count_crowd(...)`
   - `search_video(...)`
3. If video search uses embeddings, start implementing:
   - `ai/rag/embedder.py`
   - `ai/rag/vector_store.py`
   - `ai/rag/retriever.py`
4. If crowd counting uses YOLO or detector models, place model adapters under:
   - `ai/core/`
   - or `infrastructure/external/`

Deliverable:

- one FastAPI backend serving the three core product features

## Phase 4 - Build the Next.js frontend

Goal: create a presentable graduation-project UI connected to the API.

Suggested pages:

1. Landing/dashboard page
2. Upload or select video page
3. Summarization results page
4. Crowd counting results page
5. Video search page

Suggested frontend structure:

```text
apps/web/app/
apps/web/features/auth/
apps/web/features/dashboard/
apps/web/features/ai/
```

Recommended first frontend features under `apps/web/features/ai/`:

- `api.ts`: call backend endpoints
- `hooks.ts`: fetch and mutation hooks
- `components/UploadForm.tsx`
- `components/SummaryResult.tsx`
- `components/CrowdCountPanel.tsx`
- `components/VideoSearchPanel.tsx`

Deliverable:

- web interface that demonstrates all graduation-project features

## Phase 5 - Separate core engine layers

Goal: clean the backend after the product works end-to-end.

Tasks:

1. Move reusable low-level logic into `apps/api/ai/`.
2. Use this rule:
   - `features/` = business use cases and API behavior
   - `ai/` = engine internals and reusable AI/video logic
3. Example split:
   - frame processing and chunking -> `ai/processing/`
   - retrieval and embeddings -> `ai/rag/`
   - model wrappers -> `ai/core/`
   - inference orchestration -> `ai/inference/`

Deliverable:

- clearer architecture, easier presentation, and easier maintenance

## Phase 6 - Async jobs, storage, and tests

Goal: make the project production-like and presentation-ready.

Tasks:

1. Add background jobs for long video processing:
   - `workers/celery_app.py`
   - `workers/tasks/ai_tasks.py`
2. Store long-running outputs under `data/`.
3. Add tests:
   - `tests/unit/`
   - `tests/integration/`
   - `tests/ai/`
4. Add Docker support for:
   - web
   - api
   - worker

Deliverable:

- architecture that looks complete and scales better for demos

## Recommended implementation order for your team

This is the best order for a graduation project with limited time:

1. Create the folder skeleton.
2. Move current summarization into FastAPI.
3. Keep CLI compatibility temporarily.
4. Add crowd counting endpoint.
5. Add video search endpoint.
6. Build the Next.js dashboard.
7. Add async workers only if needed.
8. Add Docker and final documentation.

## Practical directory plan for the first implementation

If you want the fastest clean start, begin with this reduced version instead of building the full target tree on day one:

```text
apps/
  api/
    app/
    features/ai/
    tests/
    requirements.txt
  web/
    app/
    features/ai/
    package.json
data/
docs/
scripts/
docker/
Videos/
results/
```

This reduced version is enough to:

- preserve the current MVP
- add API endpoints
- add a frontend
- keep room for crowd counting and video search

## Risks to avoid

1. Do not rewrite all code before exposing it through FastAPI.
2. Do not split into too many modules too early.
3. Do not build the frontend before the API contract is clear.
4. Do not move runtime folders aggressively until the pipeline is stable.
5. Do not add RAG abstractions unless video search really needs embeddings.

## Final recommendation

For this project, the architecture is good, but it should be applied in stages.

The correct first milestone is:

- create `apps/api`
- migrate summarization into FastAPI
- define placeholders for crowd counting and video search
- then build `apps/web`

That gives you:

- a cleaner graduation-project architecture
- a backend ready for expansion
- a frontend suitable for demo day
- a safe migration path from the current MVP
