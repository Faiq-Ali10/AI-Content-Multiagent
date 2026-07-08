import React, { useState, useRef } from 'react';

export default function InputBar({ onSend, disabled }) {
  const [inputVal, setInputVal] = useState('');
  const [attachedFile, setAttachedFile] = useState(null);
  const fileInputRef = useRef(null);
  const textareaRef = useRef(null);

  const isReady = inputVal.trim().length > 0 || attachedFile !== null;

  const handleFileSelect = (e) => {
    const f = e.target.files[0];
    if (f) setAttachedFile(f);
  };

  const removeAttachment = () => {
    setAttachedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSend = () => {
    if (!isReady || disabled) return;
    onSend(inputVal.trim(), attachedFile);
    setInputVal('');
    setAttachedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (textareaRef.current) textareaRef.current.style.height = '36px';
  };

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const autoResize = (e) => {
    const el = e.target;
    setInputVal(el.value);
    el.style.height = '36px';
    el.style.height = Math.min(el.scrollHeight, 120) + 'px';
  };

  return (
    <div className="bottom-bar">
      {attachedFile && (
        <div className="attach-preview" style={{ display: 'flex' }}>
          <span>📎 {attachedFile.name}</span>
          <button type="button" className="attach-remove" onClick={removeAttachment} title="Remove">✕</button>
        </div>
      )}
      <div className="input-row">
        <button 
          type="button" 
          className="attach-btn" 
          onClick={() => fileInputRef.current?.click()} 
          title="Attach video"
        >
          +
        </button>
        <input 
          type="file" 
          ref={fileInputRef} 
          style={{ display: 'none' }} 
          accept=".mp4,.mov,.avi,.mkv" 
          onChange={handleFileSelect} 
        />
        <textarea
          className="chat-input"
          ref={textareaRef}
          placeholder="Ask anything or generate media…"
          rows="1"
          value={inputVal}
          onChange={autoResize}
          onKeyDown={handleKey}
        ></textarea>
        <button 
          type="button" 
          className={`send-btn ${isReady ? 'ready' : ''}`} 
          onClick={handleSend} 
          disabled={disabled || !isReady}
          title="Send"
        >
          <svg viewBox="0 0 24 24"><path d="M2 21l21-9L2 3v7l15 2-15 2z"/></svg>
        </button>
      </div>
    </div>
  );
}
