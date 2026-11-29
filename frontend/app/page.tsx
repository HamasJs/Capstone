import { AgentConsole } from "@/components/agent-console";

export default function Home() {
  return (
    <main>
      <header className="topbar">
        <div className="brand"><span className="brand-mark">E</span> Enterprise AI</div>
        <div className="environment"><span /> Online</div>
      </header>

      <section className="hero">
        <p className="eyebrow">YOUR COMPANY ASSISTANT</p>
        <h1>Ask a question.<br /><em>Get a clear answer.</em></h1>
        <p className="lede">
          Ask about company documents, analyze business data, or prepare an action.
        </p>
      </section>

      <section className="workspace">
        <AgentConsole />
      </section>
    </main>
  );
}
