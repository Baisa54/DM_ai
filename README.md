<p align="center">
  <img src="Vista/resources/images/dmai_small.png" alt="DM-AI Logo" width="240" />
</p>

# DM-AI: Multi-Agent AI Dungeon Master & d20 RPG Engine

[![CI](https://github.com/Baisa54/DM_ai/actions/workflows/ci.yml/badge.svg)](https://github.com/Baisa54/DM_ai/actions/workflows/ci.yml)
[![Paper PDF](https://img.shields.io/badge/Paper-CACIC%202026%20(PDF)-red.svg?logo=adobeacrobatreader&logoColor=white)](docs/paper/DM_AI_paper_CACIC.pdf)
[![Presentación PDF](https://img.shields.io/badge/Slides-CACIC%202026%20(PDF)-blue.svg?logo=adobeacrobatreader&logoColor=white)](docs/presentacion/DM_AI_presentacion_CACIC.pdf)
[![Release](https://img.shields.io/badge/Release-Cacic%202026-gold.svg)](https://github.com/Baisa54/DM_ai/releases/tag/v1.0.0-desktop)
[![Web Demo](https://img.shields.io/badge/Web%20Frontend-DM__ai--Web-1f6feb.svg)](https://baisa54.github.io/DM_ai-Web/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

> **Artículo y Repositorio Oficial de Investigación (UNLu — CACIC 2026)**  
> **Autores:** Salvador Baez, Juan Manuel Fernández (`totitobaez1011@gmail.com` | `jmfernandez@unlu.edu.ar`)  
> **Frontend Web:** [`Baisa54/DM_ai-Web`](https://github.com/Baisa54/DM_ai-Web) (React + TypeScript + Tailwind en GitHub Pages)  
> **Versión Desktop Original:** [`v1.0.0-desktop` ("Cacic 2026")](https://github.com/Baisa54/DM_ai/releases/tag/v1.0.0-desktop)

---

## Resumen

**DM-AI** es un Dungeon Master automatizado para juegos de rol narrativos con sistema de tiradas **d20**. Para evitar el *state drift* y las alucinaciones mecánicas de los LLMs monolíticos, descompone cada turno en un **pipeline de cinco agentes especializados** comunicados mediante *tool calling* / salidas estructuradas y validación determinística fuera del modelo.

```mermaid
flowchart LR
    J([Jugador]) -->|Accion natural| ARB[1. Arbitro de Accion]
    ARB -->|Riesgo: dificultad 5..20| D20[Dado d20 Deterministico]
    ARB -->|Trivial: dificultad 0| ORQ[2. Orquestador de Estado]
    D20 -->|pifia / fracaso / exito / critico| ORQ
    ORQ -->|Mutacion JSON| EST[(EstadoJuego)]
    ORQ --> NAR[3. Narrador]
    NAR -->|Si npc_habla| DIA[4. Dialogador NPC]
    NAR --> VER[5. Verificador de Finales]
    DIA --> VER
    VER -->|Respuesta / Epilogo| J
```

---

## Arquitectura y Modos de Ejecución

| Modo | Cliente / Stack | Proveedores IA | Uso principal |
| :--- | :--- | :--- | :--- |
| **Web (Portfolio)** | FastAPI (`api/`) + [`DM_ai-Web`](https://github.com/Baisa54/DM_ai-Web) (React + TS) | **Demo Offline**, **Groq**, **Gemini**, **OpenAI** (Env vars + **BYOK**) | Demo pública gratuita en Render Free + GitHub Pages |
| **Desktop Original** | Pygame (`Vista/`) + `main.py` | **Ollama** (Llama 3.1 local), **OpenAI**, **Gemini**, **HF SDXL** | Ejecución local offline presentada en CACIC 2026 |

### Gestión de IA Segura en la Web (Demo + BYOK)
- **Modo Demo Offline (`DemoAIClient`):** Simula los 5 agentes manteniendo el mapa de 3 salas (`entrada_cueva` → `puerta_goblins` → `sala_osgo`), inventario, diálogos, finales y **tiradas d20 reales** sin requerir API keys.
- **BYOK (*Bring Your Own Key*):** El navegador puede enviar `X-LLM-Provider`, `X-LLM-Model` y `X-LLM-Api-Key` por request; el backend instancia el cliente de forma efímera en memoria sin guardar ni loguear claves.

---

## API REST (FastAPI — Render Free)

| Método | Endpoint | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Estado del servicio y sesiones activas (`SessionStore` con TTL) |
| `GET` | `/api/meta` | Salas, personajes, ítems y proveedores configurados |
| `POST` | `/api/sessions` | Crea una nueva campaña |
| `GET` | `/api/sessions/{id}` | Obtiene el estado actual, narración y traza multi-agente |
| `POST` | `/api/sessions/{id}/action` | Ejecuta el Árbitro (y resuelve el turno si no requiere d20) |
| `POST` | `/api/sessions/{id}/roll` | Lanza el dado d20 y ejecuta `Orquestador → Narrador → Dialogador → Verificador` |
| `POST` | `/api/sessions/{id}/ending` | Genera el epílogo narrativo al alcanzar alguno de los 5 finales |
| `POST` | `/api/sessions/{id}/reset` | Reinicia la campaña manteniendo la sesión |

---

## Ejecución Local y Tests

### API Web + Tests (`pytest`)
```bash
pip install -r requirements-api.txt pytest httpx
pytest -v
uvicorn api.main:app --reload --port 8000
```

### Deploy en Render (Docker Free, 512 MB RAM)
El repositorio incluye [`Dockerfile`](Dockerfile) y [`render.yaml`](render.yaml) con `DEFAULT_LLM_PROVIDER=demo` y `ALLOWED_ORIGINS=https://baisa54.github.io`. Opcionalmente se pueden definir `GROQ_API_KEY`, `GEMINI_API_KEY` u `OPENAI_API_KEY` en el panel de Render.

### Aplicación Desktop Original (Pygame + Ollama)
```bash
pip install -r requirements.txt
python main.py
```
También dispone de lanzadores automáticos: `Jugar_Windows.bat`, `Jugar_Linux.sh` y `Jugar_macOS.command`.

---

## Publicación Científica y Citación

<p align="center">
  <img src="docs/assets/cacic_2026_logo.png" alt="CACIC 2026" width="240" />
</p>

```bibtex
@inproceedings{baez2026dmai,
  title       = {DM-AI: un director de juego multiagente basado en modelos de lenguaje para juegos de rol narrativos},
  author      = {Baez, Salvador and Fern{\'a}ndez, Juan Manuel},
  booktitle   = {Actas del Congreso Argentino de Ciencias de la Computaci{\'o}n (CACIC)},
  year        = {2026},
  institution = {Universidad Nacional de Luj{\'a}n}
}
```

* **Artículo completo:** [`docs/paper/DM_AI_paper_CACIC.pdf`](docs/paper/DM_AI_paper_CACIC.pdf)
* **Presentación de exposición (CACIC 2026):** [`docs/presentacion/DM_AI_presentacion_CACIC.pdf`](docs/presentacion/DM_AI_presentacion_CACIC.pdf)
