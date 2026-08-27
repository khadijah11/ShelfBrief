import { useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import MessageInput from "./components/MessageInput";
import { askQuestion } from "./api";
import "./index.css";

export default function App() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleSend(query) {
    setError(null);
    setMessages((prev) => [...prev, { role: "user", text: query }]);
    setIsLoading(true);

    try {
      const result = await askQuestion(query);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: result.answer,
          refused: result.refused,
          citations: result.citations,
        },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }

  function handleNewChat() {
    setMessages([]);
    setError(null);
  }

  return (
    <div className="app-shell">
      <Sidebar onNewChat={handleNewChat} />

      <div className="main">
        <header className="header">
          <div className="mobile-brand">
            <div className="brand-mark brand-mark--sm">S</div>
            <span className="brand-name">ShelfBrief</span>
          </div>
          <div className="header-text">
            <h1>ShelfBrief</h1>
            <p>Your internal knowledge assistant</p>
          </div>
          <div className="status">
            <span className="status-dot" />
            Knowledge base ready
          </div>
        </header>

        {error && (
          <div className="error-banner">
            Something went wrong: {error}
          </div>
        )}

        <ChatWindow
          messages={messages}
          isLoading={isLoading}
          onSuggestionClick={handleSend}
        />

        <MessageInput onSend={handleSend} disabled={isLoading} />
      </div>
    </div>
  );
}