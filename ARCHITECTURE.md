
# ReliefWeave AI – System Architecture

## 1. Project Overview

ReliefWeave AI is an Agentic AI-powered Emergency Response and Resource Coordination Platform.

The system collects information from multiple sources, analyses available evidence, identifies emergency needs and coordinates available resources to support informed disaster-response decisions.

The initial implementation focuses on Chennai flood-response scenarios using sample datasets.

## 2. System Architecture

The system consists of five logical layers.

### 2.1 Presentation Layer
- Streamlit
- Hospital Portal
- Stakeholder Portal
- Emergency Coordinator Dashboard

### 2.2 Backend Layer
- FastAPI
- Authentication
- Role-Based Access Control (RBAC)
- Request validation using Pydantic
- API and service integration

### 2.3 AI Orchestration Layer
- LangGraph Supervisor
- Incident Agent
- Resource Agent
- RAG Agent
- Impact Agent

### 2.4 Evidence Intelligence Layer
- Multi-source evidence fusion
- Evidence provenance and freshness
- Contradiction detection
- Dynamic source reliability
- Uncertainty propagation
- Scenario comparison

### 2.5 Data Layer
- SQLite – Structured operational data
- FAISS – Semantic document retrieval
- BM25 – Keyword-based retrieval
- Document Store – Emergency guidelines and reports

## 3. Data Flows

### 3.1 Operational Data Flow

Hospital / PWD / Disaster Management Portals
→ FastAPI
→ Authentication and Authorization
→ Pydantic Validation
→ SQLite
→ Controlled retrieval tools
→ AI Agents

### 3.2 Knowledge Document Flow

PDF / DOCX / TXT
→ Document Loader
→ Text Splitter
→ Embeddings
→ FAISS Index

Documents are also indexed using BM25 for keyword retrieval.

Hybrid retrieval combines semantic and keyword search, followed by reranking.

### 3.3 Agentic Workflow

Coordinator Query
→ FastAPI
→ LangGraph Supervisor
→ Relevant Agents and Tools
→ Evidence Intelligence
→ Recommendation
→ Coordinator Review and Approval

## 4. Agent Responsibilities

### Supervisor
- Coordinates agent execution.
- Routes tasks to relevant agents.
- Maintains shared workflow state.
- Combines agent results.

### Incident Agent
- Retrieves incident reports.
- Identifies affected locations.
- Analyses road conditions and incident severity.
- Identifies conflicting incident information.

### Resource Agent
- Retrieves hospital capacity.
- Checks shelter availability.
- Identifies available supplies and rescue resources.
- Evaluates resource constraints.

### RAG Agent
- Retrieves emergency guidelines and reports.
- Performs hybrid retrieval.
- Provides relevant document citations.

### Impact Agent
- Analyses dependencies between incidents and resources.
- Identifies cascading impacts.
- Compares response scenarios.

## 5. Evidence Intelligence Engine

The Evidence Intelligence Engine evaluates information collected from multiple sources.

Its responsibilities include:

- Tracking evidence sources and timestamps.
- Evaluating source reliability and freshness.
- Detecting contradictory reports.
- Preserving uncertainty in downstream recommendations.
- Comparing alternative response scenarios.

## 6. Human Approval

The platform provides decision support rather than autonomous emergency dispatch.

Emergency coordinators review AI-generated recommendations and approve or reject them.

Critical decisions remain under human control.

## 7. Technology Stack

| Component | Technology |
|---|---|
| Programming | Python |
| Backend | FastAPI |
| Validation | Pydantic |
| Agent orchestration | LangGraph |
| LLM integration | LangChain |
| Vector retrieval | FAISS |
| Sparse retrieval | BM25 |
| Reranking | Cross-Encoder |
| Database | SQLite / SQLAlchemy |
| UI | Streamlit |
| Testing | Pytest |
| Deployment | Docker |


## Knowledge Graph and Graph RAG

`src/knowledge_graph/` builds a NetworkX graph from the live database and the knowledge-base documents, with no LLM calls.

- **Nodes:** incident, hospital, shelter, resource, location, category (food, water, medical, shelter, volunteer), evidence and document.
- **Edges:** `LOCATED_IN`, `NEEDS`, `PROVIDES`, `COVERS`, `HAS_EVIDENCE`, and `NEAR` (haversine distance, within 25 km, nearest 3 per type).
- **Graph RAG** (`graph_rag.py`): find seed entities in the question, spread 1-4 hops with score decay, then return numbered entities (`[N1]`) and relationships (`[R1]`) that can be cited.
- **API:** `/knowledge-graph` (summary), `/export`, `/node/{id}`, `/query` (optional `generate_answer`), `/rebuild`. Permissions are `graph:read` (Coordinator, Stakeholder) and `graph:build` (Coordinator).
- **Agents:** `/emergency/coordinate` adds graph facts to the Analysis and Validation agents (`graph_context`).
- The graph is cached for 30 seconds and rebuilt from the database after that.


## Multimodal RAG

Uploaded images, video keyframes and documents become searchable text units that are embedded and stored in `evidence_chunks` (caption-then-embed).

- **Index:** `POST /attachments/{id}/index` (`evidence:index`, Coordinator) extracts units with `media_analysis.extract_index_units` and embeds them. Re-indexing replaces the old chunks, and a failed run keeps the old index. `DELETE /attachments/{id}/index` removes it. Deleting an attachment removes its chunks.
- **Search:** `POST /evidence/search` ranks chunks across all modalities by 0.75 × cosine similarity + 0.25 × keyword overlap. It supports `modality`, `incident_id` and `top_k` filters, and each result carries a locator (`page 3`, `t=12s`). `GET /evidence/index` shows index status. Chunks built with a different embedding model are flagged stale and skipped.
- **Agents:** `/emergency/coordinate` adds relevant indexed evidence to `media_evidence`, so agents and the validator treat it as AI-extracted, unverified data. Nothing is embedded when the index is empty.


## Audit, human approval and system status

- **Audit log** (`audit_logs` table): sign-ins, failed sign-ins, every POST/PUT/PATCH/DELETE request (user, role, path, status) and every review decision. Reads are not logged and a logging failure never affects a request. `GET /audit` (Coordinator).
- **Human approval:** `POST /emergency/review` records that the coordinator approved or rejected an AI recommendation. The system never dispatches.
- **System status:** `GET /system/status` (Coordinator) shows models, retrieval weights, MCP catalog and data counts. It never returns secrets. `GET /me/permissions` shows the current role's permissions.
- **Startup:** missing tables are created automatically. Existing tables and data are untouched.
