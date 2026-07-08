import React, { useState } from 'react';
import { marked } from 'marked';

export default function MessageBubble({ role, content, mediaType, mediaUrl, videoName, isTyping, statusMessage }) {
  const [copied, setCopied] = useState(false);

  const isUser = role === 'user';

  const handleCopy = () => {
    navigator.clipboard.writeText(content).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const renderMedia = () => {
    if (!mediaUrl) return null;
    
    if (mediaType === 'audio') {
      return (
        <div className="media-area">
          <audio controls src={mediaUrl}></audio>
          <a className="ui-btn" style={{ marginTop: '6px' }} href={mediaUrl} download="audio.wav">⬇ Download Audio</a>
        </div>
      );
    }
    if (mediaType === 'image') {
      return (
        <div className="media-area">
          <img src={mediaUrl} alt="Generated" />
          <a className="ui-btn" style={{ marginTop: '6px' }} href={mediaUrl} download="image.jpg">⬇ Download Image</a>
        </div>
      );
    }
    if (mediaType === 'video') {
      return (
        <div className="media-area">
          <video controls src={mediaUrl}></video>
          <a className="ui-btn" style={{ marginTop: '6px' }} href={mediaUrl} download="video.mp4">⬇ Download Video</a>
        </div>
      );
    }
    return null;
  };

  return (
    <div className={`msg-wrap ${isUser ? 'user' : ''}`}>
      <div className={`avatar ${isUser ? 'user' : 'ai'}`}>
        {isUser ? 'U' : 'D'}
      </div>
      <div className={`bubble ${isUser ? 'user' : 'ai'}`}>
        {isTyping ? (
          <>
            <span className="status_text_element status-fade" style={{ color: '#f97316' }}>
              {statusMessage || 'Processing...'}
            </span>
            <div className="dots" style={{ display: 'inline-block', marginLeft: '8px' }}>
              <span></span><span></span><span></span>
            </div>
          </>
        ) : (
          <>
            {isUser ? (
              <>
                {content}
                {videoName && <div className="attach-badge">📎 {videoName}</div>}
              </>
            ) : (
              <>
                <div dangerouslySetInnerHTML={{ __html: marked.parse(content || '') }} />
                {content && (
                  <div className="ai-actions">
                    <button 
                      type="button" 
                      className={`copy-icon-btn ${copied ? 'copied' : ''}`} 
                      onClick={handleCopy} 
                      title="Copy Text"
                    >
                      {copied ? (
                        <svg viewBox="0 0 24 24"><path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/></svg>
                      ) : (
                        <svg viewBox="0 0 24 24"><path d="M16 1H4c-1.1 0-2 .9-2 2v14h2V3h12V1zm3 4H8c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2V7c0-1.1-.9-2-2-2zm0 16H8V7h11v14z"/></svg>
                      )}
                    </button>
                  </div>
                )}
                {renderMedia()}
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}
