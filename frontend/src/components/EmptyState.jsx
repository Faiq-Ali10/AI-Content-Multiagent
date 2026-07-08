import React from 'react';

export default function EmptyState() {
  return (
    <div className="empty-state" id="empty-state">
      <div className="empty-brand">
        <div className="empty-dot-lg"></div>
        <div className="empty-title">What can I create for you?</div>
      </div>
      <div className="tips-grid">
        <div className="tip-card"><div className="tip-label">Planner</div><div className="tip-text">"Help me brainstorm a video concept..."</div></div>
        <div className="tip-card"><div className="tip-label">Voice</div><div className="tip-text">"Read this script in a sweet voice"</div></div>
        <div className="tip-card"><div className="tip-label">SFX</div><div className="tip-text">"Add a massive cinematic explosion"</div></div>
        <div className="tip-card"><div className="tip-label">Image</div><div className="tip-text">"Generate a portrait image of..."</div></div>
        <div className="tip-card"><div className="tip-label">Music</div><div className="tip-text">"Add soft background music to this"</div></div>
        <div className="tip-card"><div className="tip-label">Subtitle</div><div className="tip-text">"Add soft subtitles at the top"</div></div>
      </div>
    </div>
  );
}
