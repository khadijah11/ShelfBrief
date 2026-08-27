const SUGGESTIONS = [
    "How many earned leave days do full-time employees get?",
    "Who handles a SEV1 incident?",
    "What is the VPN access process?",
    "What expenses can be reimbursed?",
  ];
  
  export default function WelcomeScreen({ onSuggestionClick }) {
    return (
      <div className="welcome">
        <h1 className="welcome-title">Hi, I'm ShelfBrief.</h1>
        <p className="welcome-subtitle">
          Ask me anything about your company knowledge base — policies, processes, or procedures.
        </p>
  
        <div className="suggestions">
          {SUGGESTIONS.map((question) => (
            <button
              key={question}
              className="suggestion-chip"
              onClick={() => onSuggestionClick(question)}
            >
              {question}
            </button>
          ))}
        </div>
      </div>
    );
  }