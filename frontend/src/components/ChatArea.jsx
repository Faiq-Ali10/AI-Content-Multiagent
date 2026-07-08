import React, { useEffect, useRef } from 'react';
import MessageBubble from './MessageBubble';
import EmptyState from './EmptyState';

export default function ChatArea({ chatHistory, isTyping, statusMessage }) {
  const containerRef = useRef(null);

  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [chatHistory, isTyping, statusMessage]);

  return (
    <div className="chat-messages" id="chat-messages" ref={containerRef}>
      {chatHistory.length === 0 && !isTyping ? (
        <EmptyState />
      ) : (
        <>
          {chatHistory.map((msg, index) => (
            <React.Fragment key={index}>
              {msg.prompt !== undefined && (
                <MessageBubble 
                  role="user" 
                  content={msg.prompt} 
                  videoName={msg.uploadedNow ? msg.videoName : null} 
                />
              )}
              {msg.reasoning !== undefined && (
                <MessageBubble 
                  role="assistant" 
                  content={msg.reasoning} 
                  mediaType={msg.mediaType}
                  mediaUrl={msg.mediaUrl}
                />
              )}
            </React.Fragment>
          ))}
          {isTyping && (
            <MessageBubble 
              role="assistant" 
              isTyping={true} 
              statusMessage={statusMessage} 
            />
          )}
        </>
      )}
    </div>
  );
}
