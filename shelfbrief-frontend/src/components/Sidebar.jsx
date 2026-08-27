import { PlusIcon } from "../icons";

export default function Sidebar({ onNewChat }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">S</div>
        <span className="brand-name">ShelfBrief</span>
      </div>

      <button className="new-chat-btn" onClick={onNewChat}>
        <PlusIcon />
        New chat
      </button>

      <div className="sidebar-footer">Internal Knowledge Assistant</div>
    </aside>
  );
}