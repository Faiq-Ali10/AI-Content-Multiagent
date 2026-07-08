import React, { useState, useEffect, useRef } from 'react';
import Topbar from './components/Topbar';
import ChatArea from './components/ChatArea';
import InputBar from './components/InputBar';

const BACKEND_URL = 'http://localhost:8000/api/generate';
const UPLOAD_URL  = 'http://localhost:8000/api/upload_video';
const SS_KEY      = 'dottie_state';

function loadState() {
  try { 
    const r = sessionStorage.getItem(SS_KEY); 
    return r ? JSON.parse(r) : null; 
  }
  catch(e) { return null; }
}

function saveState(s) {
  try { 
    sessionStorage.setItem(SS_KEY, JSON.stringify(s)); 
  } catch(e) { 
    console.warn("Storage full or blocked, skipping cache."); 
  }
}

export default function App() {
  const [chatHistory, setChatHistory] = useState([]);
  const [isTyping, setIsTyping] = useState(false);
  const [statusMessage, setStatusMessage] = useState('Processing...');
  const [errorMsg, setErrorMsg] = useState(null);

  // Core application state
  const appState = useRef(loadState() || {
    chatHistory:      [],
    musicContext:     '',
    imageContext:     '',
    voiceContext:     '',
    sfxContext:       '',
    videoContext:     '',
    lastActiveAgent:  'None',
    sizeChoice:       3,
    targetDuration:   null,
    previousSettings: {},
    plannerSummary:   '',
    videoSessionId:   '',
    videoFilename:    'video.mp4',
  });

  // Initialize history on mount
  useEffect(() => {
    setChatHistory(appState.current.chatHistory);
  }, []);

  const handleSend = async (prompt, attachedFile) => {
    if (!prompt && !attachedFile) return;

    setIsTyping(true);
    setErrorMsg(null);
    setStatusMessage('Processing...');

    const videoAttached = !!attachedFile;
    const videoName = attachedFile ? attachedFile.name : appState.current.videoFilename;

    // Immediately add the user's message to the UI
    const userEntry = {
      id: Date.now(), // Temporary ID for rendering key (though array index is used in ChatArea currently)
      prompt: prompt,
      uploadedNow: videoAttached,
      videoName: videoName,
    };
    
    // We don't push userEntry to appState.chatHistory yet because the backend provides the completed entry.
    // However, to show the user message immediately, we can append it to the rendered history temporarily,
    // or just let the API response overwrite it. The original code added user message, then added an AI typing message.
    // The final step pushed a combined object to the array.
    setChatHistory(prev => [...prev, userEntry]);

    try {
      if (videoAttached) {
        const fd = new FormData();
        fd.append('file', attachedFile, attachedFile.name);
        const ur = await fetch(UPLOAD_URL, { method: 'POST', body: fd });
        if (ur.ok) {
          const ud = await ur.json();
          appState.current.videoSessionId = ud.session_id;
          appState.current.videoFilename  = ud.filename;
        }
      }

      const recent = appState.current.chatHistory.slice(-6);
      const chatContext = [];
      for (const m of recent) {
        chatContext.push({ role: 'user',      content: m.prompt   });
        chatContext.push({ role: 'assistant', content: m.reasoning });
      }

      const payload = {
        input:             prompt,
        chat_context:      chatContext,
        planner_summary:   appState.current.plannerSummary,
        last_active_agent: appState.current.lastActiveAgent,
        previous_music:    appState.current.musicContext,
        previous_image:    appState.current.imageContext,
        previous_voice:    appState.current.voiceContext,
        previous_sfx:      appState.current.sfxContext,
        previous_video:    appState.current.videoContext,
        size_choice:       appState.current.sizeChoice,
        target_duration:   appState.current.targetDuration,
        previous_settings: appState.current.previousSettings,
      };
      if (appState.current.videoSessionId) payload.session_id = appState.current.videoSessionId;

      const resp = await fetch(BACKEND_URL, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(payload),
      });

      if (!resp.ok) {
        throw new Error(`Server returned HTTP status ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf8");
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        
        if (value) {
          buffer += decoder.decode(value, { stream: true });
        }
        
        if (done) {
          buffer += decoder.decode(); 
          if (buffer.trim() && !buffer.endsWith('\n')) buffer += '\n'; 
        }

        if (buffer.includes('\n')) {
          const lines = buffer.split('\n');
          buffer = lines.pop(); 
          
          for (const line of lines) {
            if (!line.trim()) continue;
            
            let chunk;
            try {
              chunk = JSON.parse(line);
            } catch(e) {
              continue; 
            }
            
            if (chunk.type === "status") {
               setStatusMessage(chunk.message);
            } else if (chunk.type === "error") {
               setErrorMsg(chunk.message);
               setIsTyping(false);
               // Add the error message as a system entry
               setChatHistory(prev => [
                 ...prev, 
                 { reasoning: `Server Error: ${chunk.message}` }
               ]);
               return; 
               
            } else if (chunk.type === "final") {
               const data = chunk.data;
               
               const finalEntry = {
                 id:            appState.current.chatHistory.length,
                 prompt:        prompt,
                 reasoning:     data.reasoning  || '',
                 mediaUrl:      data.media_url || null,
                 mediaType:     data.media_type || null,
                 hasVideo:      videoAttached || !!appState.current.videoSessionId,
                 uploadedNow:   videoAttached,
                 videoName:     videoName,
               };

               appState.current.musicContext     = data.refined_music      ?? appState.current.musicContext;
               appState.current.imageContext     = data.refined_image      ?? appState.current.imageContext;
               appState.current.voiceContext     = data.refined_voice      ?? appState.current.voiceContext;
               appState.current.sfxContext       = data.refined_sfx        ?? appState.current.sfxContext;
               appState.current.videoContext     = data.refined_video      ?? appState.current.videoContext;
               appState.current.lastActiveAgent  = data.last_active_agent  ?? appState.current.lastActiveAgent;
               appState.current.sizeChoice       = data.size_choice        ?? appState.current.sizeChoice;
               appState.current.targetDuration   = data.target_duration    ?? appState.current.targetDuration;
               appState.current.previousSettings = data.previous_settings  ?? appState.current.previousSettings;
               appState.current.plannerSummary   = data.planner_summary    ?? appState.current.plannerSummary;
               appState.current.videoSessionId   = data.session_id         || '';
               
               if (!appState.current.videoSessionId) appState.current.videoFilename = 'video.mp4';

               appState.current.chatHistory.push(finalEntry);
               saveState(appState.current);
               
               // Replace the temporary user entry with the completed final entry
               setChatHistory([...appState.current.chatHistory]);
               setIsTyping(false);
            }
          }
        }
        if (done) break;
      }

    } catch (err) {
      console.error("System Crash:", err);
      setIsTyping(false);
      setChatHistory(prev => [
        ...prev, 
        { reasoning: "<b>System Error:</b> Could not connect to Dottie. Check your terminal!" }
      ]);
    }
  };

  return (
    <>
      <Topbar />
      <div className="main">
        <ChatArea 
          chatHistory={chatHistory} 
          isTyping={isTyping} 
          statusMessage={statusMessage} 
        />
        <InputBar onSend={handleSend} disabled={isTyping} />
      </div>
    </>
  );
}
