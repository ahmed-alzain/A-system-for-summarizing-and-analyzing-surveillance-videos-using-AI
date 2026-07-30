# Architecture & System Design

The repository is organized as a unified **Monorepo** with three core pillars:

1. **`apps/api` (FastAPI Backend)**:
   - Handles REST API & WebSockets authentication, user RBAC, camera stream configuration, audit logging, and core AI processing (MOG2 Video Summarization & YOLOX + ByteTrack Crowd Counting/Object Tracking).

2. **`apps/web` (Next.js 15 Frontend)**:
   - Modern dashboard interface for live camera feeds, summarization studio, crowd counting analytics charts, and camera administration.

3. **`sentrysearch` (Semantic Video Search Engine)**:
   - Independent & integrated video search engine enabling natural language and image queries over surveillance footage.
   - Utilizes overlapping chunking, multimodal video embeddings (Google Gemini, Qwen Cloud, or Local Qwen-VL), ChromaDB vector storage, reranking algorithms, and automatic FFmpeg clip trimming.

4. **Supporting Infrastructure**:
   - `data/`: Runtime AI artifacts, database files, and vector indices.
   - `docker/`: Container entrypoints and deployment manifests.
   - `scripts/`: Database setup, migration utilities, and helper tools.
   - `pretrained/`: Model weights (YOLOX / ByteTrack).

