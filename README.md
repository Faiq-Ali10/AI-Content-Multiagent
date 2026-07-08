# 🎬 Dottie AI Creative Studio

An intelligent multi-agent system for automated AI-powered content generation. Dottie orchestrates specialized agents to create synchronized music, images, videos, voice-overs, subtitles, and sound effects from simple text prompts.

## 🎯 Project Overview

Dottie AI Creative Studio is a full-stack application that leverages LangGraph and specialized AI models to generate complete multimedia content. The system uses a router agent that coordinates multiple specialized agents to work together seamlessly.

### Key Features

- **🎵 Music Generation**: AI-powered music composition and generation
- **🖼️ Image Creation**: Intelligent image generation from text descriptions
- **🎥 Video Production**: Automatic video synthesis and editing
- **🎙️ Voice-Over Generation**: Natural voice synthesis for narration using Edge TTS
- **📝 Subtitle Generation**: Automatic subtitle creation and synchronization using Whisper
- **🔊 Sound Effects**: Context-aware SFX generation
- **🧠 Smart Planning**: Multi-step content planning with safety checks using LLM Guard

## 🏗️ Architecture

### System Components

```text
┌─────────────────────────────────────────┐
│     Frontend (Vite/React)               │
│  Dottie AI Creative Studio UI           │
└────────────────┬────────────────────────┘
                 │ HTTP/REST API
┌────────────────▼────────────────────────┐
│     FastAPI Backend (main.py)           │
│  - CORS enabled for frontend            │
│  - Static media serving                 │
│  - Media cleanup janitor                │
└────────────────┬────────────────────────┘
                 │ Orchestration
┌────────────────▼────────────────────────┐
│   Router Agent (LangGraph)              │
│  - Routes requests to agents            │
│  - Coordinates agent workflows          │
└─────┬──────┬──────┬──────┬────────┬─────┘
      │      │      │      │        │
  ┌───▼─┐ ┌──▼──┐ ┌─▼───┐ ┌─▼───┐ ┌─▼────┐
  │Plan │ │Music│ │Image│ │Video│ │Voice │
  └─────┘ └─────┘ └─────┘ └─────┘ └──────┘
      │      │      │      │      │
 ┌────▼──────▼──────▼──────▼──────▼────┐
 │    Specialized Models & APIs        │
 │ - HuggingFace Transformers          │
 │ - Groq LLM API                      │
 │ - Pexels Image API                  │
 │ - Pollinations API                  │
 │ - OpenAI Whisper / Edge TTS         │
 └─────────────────────────────────────┘
```

### Backend Structure

```text
backend/
├── main.py                # FastAPI application entry point
├── config.py              # Configuration and API keys
├── agents/                # Specialized AI agents
│   ├── router_agent.py          # Orchestrates all agents
│   ├── planner_agent.py         # Content planning
│   ├── music_agent.py           # Music generation
│   ├── image_agent.py           # Image creation
│   ├── video_agent.py           # Video synthesis
│   ├── voice_over_agent.py      # Voice synthesis
│   ├── subtitle_agent.py        # Subtitle generation
│   └── sfx_agent.py             # Sound effects
├── models/                # AI models and LLM interfaces
│   ├── llm.py                   # LLM model wrapper
│   ├── image_gen.py             # Image generation models
│   └── music.py                 # Music generation models
├── prompts/               # System prompts for agents
├── exception/             # Custom exception handling
├── logger/                # Application logging
├── schemas/               # Pydantic validation models
├── utils/                 # Utility functions
├── tests/                 # Unit and integration tests
├── generated_media/       # Output directory for generated content
└── requirements.txt       # Python dependencies
```

### Frontend Structure

```text
frontend/
├── src/
│   ├── components/      # React UI components (ChatArea, InputBar, etc.)
│   ├── App.jsx          # Main application component
│   ├── main.jsx         # React application entry point
│   └── index.css        # Application styles
├── index.html           # HTML template
├── package.json         # NPM dependencies and scripts
└── vite.config.js       # Vite build configuration
```

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- Node.js 18+ and npm
- FFmpeg (must be installed on your system)
- API Keys for:
  - Groq API (for LLM)
  - HuggingFace Token (for transformers)
  - Pexels API (for image search)
  - Pollinations API (for image generation)
  - Google API (for various services)

### Installation

1. **Clone or setup the project**
   ```bash
   cd Multiagent-AI-Studio
   ```

2. **Configure API keys**
   Create a `.env` file in the `backend/` directory:
   ```env
   GROQ_API_KEY=your_groq_key
   HF_TOKEN=your_huggingface_token
   PEXELS_API_KEY=your_pexels_key
   POLLINATIONS_API_KEY=your_pollinations_key
   GOOGLE_API_KEY=your_google_key
   ```

3. **Backend Setup**
   ```bash
   cd backend
   python -m venv .venv
   
   # Activate virtual environment
   .venv\Scripts\activate      # On Windows
   source .venv/bin/activate   # On macOS/Linux
   
   pip install -r requirements.txt
   ```

4. **Frontend Setup**
   ```bash
   cd ../frontend
   npm install
   ```

### Running the Application

You will need two terminal windows to run both servers concurrently.

1. **Start the backend server (Terminal 1)**
   ```bash
   cd backend
   .venv\Scripts\activate
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```
   The API will be available at `http://localhost:8000`

2. **Start the frontend server (Terminal 2)**
   ```bash
   cd frontend
   npm run dev
   ```
   Access the frontend at `http://localhost:5173`

3. **Generate content**
   Submit a prompt through the React UI, and Dottie will orchestrate the agents to create your multimedia content.

## 📋 API Endpoints

The backend provides REST API endpoints for content generation. Check the FastAPI documentation at `/docs` (Swagger UI) or `/redoc` (ReDoc) when the server is running.

### Main Workflow

1. **User submits prompt** → Frontend sends to backend `/api/generate`
2. **Backend receives request** → FastAPI processes it
3. **Router Agent** analyzes request and creates a workflow plan
4. **Planner Agent** breaks down the task with safety checks
5. **Specialized Agents execute**:
   - Music Agent generates soundtrack
   - Image Agent creates visuals
   - Video Agent synthesizes video
   - Voice Agent generates narration
   - Subtitle Agent creates captions
   - SFX Agent adds sound effects
6. **Generated media** is stored in `generated_media/`
7. **Response** is streamed back to frontend with status updates and final media URLs

## 🔧 Configuration

### Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `GROQ_API_KEY` | Groq LLM API key | `gsk_...` |
| `HF_TOKEN` | HuggingFace API token | `hf_...` |
| `PEXELS_API_KEY` | Pexels image API key | `...` |
| `POLLINATIONS_API_KEY` | Pollinations image generation key | `...` |
| `GOOGLE_API_KEY` | Google API key | `...` |

### Backend Settings

Located in `backend/config.py`:
- `MAX_FILE_AGE_SECONDS`: Auto-cleanup timeout for generated media (default: 100s)
- `MEDIA_DIR`: Output directory for generated content (default: `generated_media/`)

## 📦 Dependencies

### Backend
- **FastAPI** / **Uvicorn**: Web framework and ASGI server
- **LangChain** / **LangGraph**: LLM and agent graph orchestration
- **LLM-Guard**: Security and prompt safety validation
- **Transformers** / **Torch**: Deep learning and Hugging Face models
- **OpenAI Whisper**: Speech recognition and subtitle generation
- **Edge-TTS**: Text-to-speech synthesis
- **FFmpeg-Python**: Audio/Video processing
- **Gradio Client**: For interfacing with remote Gradio models

### Frontend
- **React 18** / **ReactDOM**: UI Framework
- **Vite**: Build tool and dev server
- **Marked**: Markdown parsing for chat messages

## 🎨 Agent Details

### Router Agent
- Analyzes incoming prompts
- Routes requests to the appropriate specialized agent
- Coordinates multi-step workflows with safety checks

### Planner Agent
- Analyzes incoming prompts
- Creates multi-step execution plans
- Performs safety violation checks
- Generates context for other agents

### Music Agent
- Generates music tracks based on mood/style
- Uses advanced AI models for composition
- Refines prompts for optimal output

### Image Agent
- Creates images from text descriptions
- Uses multiple image generation APIs
- Refines prompts iteratively

### Video Agent
- Synthesizes videos from images and audio
- Handles video composition and effects
- Manages video attachments via `/api/upload_video`

### Voice Agent
- Generates natural voice-overs via Edge TTS
- Supports multiple languages and voices
- Parses and formats voice requirements

### Subtitle Agent
- Generates accurate subtitles via OpenAI Whisper
- Synchronizes with video timeline
- Supports multiple languages

### SFX Agent
- Generates contextual sound effects
- Parses SFX requirements
- Integrates with audio pipeline

## 🧹 Media Cleanup

The backend includes an automatic janitor service that:
- Runs periodically in the background
- Removes generated media files older than the specified age limit
- Prevents disk space overflow

## 🔐 Security Considerations

- API keys should never be committed to version control
- Use environment variables for sensitive data
- CORS is configured for secure cross-origin requests from the React frontend
- Input validation is performed by Pydantic models
- LLM Guard is used for prompt sanitization

## 🐛 Troubleshooting

### Port Already in Use
```bash
# On Windows, find process using port 8000
netstat -ano | findstr :8000
# Kill the process
taskkill /PID <PID> /F
```

### FFmpeg Not Found Error
- Ensure FFmpeg is installed and added to your system's PATH.

### Module Import Errors
```bash
# Reinstall dependencies
pip install --upgrade -r backend/requirements.txt
```

## 📖 Documentation

- **API Docs**: Available at `http://localhost:8000/docs` (Swagger UI)
- **Agent Prompts**: System prompts located in `backend/prompts/`

## 🤝 Contributing

When contributing to this project:
1. Follow the existing code structure
2. Add new agents under `backend/agents/`
3. Add system prompts under `backend/prompts/`
4. Update requirements/package.json if adding dependencies
5. Test with the FastAPI and Vite development servers

## 📄 License

Specify your project license here.

---

**Dottie AI Creative Studio** - Empowering creators with AI 🚀
