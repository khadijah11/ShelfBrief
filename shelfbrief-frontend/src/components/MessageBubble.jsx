export default function MessageBubble({ message }) {
  const { role, text, refused, citations } = message;
  const isUser = role === "user";

  return (
    <div className={`message-row ${isUser ? "message-row--user" : ""}`}>
      {!isUser && <div className="avatar">S</div>}

      <div className="message-content">
        <div className={refused ? "message-text--refused" : "message-text"}>
          {text}
        </div>

        {!isUser && citations && citations.length > 0 && (
          <div className="citations">
            {[...new Set(citations)].map((citation, index) => (
              <span key={index} className="citation-chip">{citation}</span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}