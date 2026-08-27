export default function TypingIndicator() {
    return (
      <div className="message-row">
        <div className="avatar">S</div>
        <div className="typing-indicator">
          ShelfBrief is thinking
          <span className="typing-dots">
            <span /><span /><span />
          </span>
        </div>
      </div>
    );
  }