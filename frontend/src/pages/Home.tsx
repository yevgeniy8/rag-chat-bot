import { Link } from 'react-router-dom'

export default function Home() {
  return (
    <main className="container-page space-y-10">
      <section className="card p-8 flex flex-col gap-4">
        <div className="text-sm uppercase text-blue-600 font-semibold">LLM Chat Study</div>
        <h1 className="text-3xl md:text-4xl font-bold leading-tight">
          Discover how Retrieval-Augmented Generation transforms every conversation.
        </h1>
        <p className="text-lg text-gray-600 dark:text-gray-300 max-w-4xl">
          Upload documents, compare baseline and RAG-assisted answers, and chat with your personal knowledge base. This playground keeps metrics, history, and context visible so every response stays grounded.
        </p>
        <div className="grid md:grid-cols-2 gap-6 mt-4">
          <div className="card p-6 flex flex-col gap-3">
            <div className="font-semibold text-lg">Files — Knowledge Base Storage</div>
            <p className="text-gray-600 dark:text-gray-300">Curate the evidence your assistant can cite. Upload PDFs, DOCX, or TXT, then preview and ingest them into the RAG index.</p>
            <Link to="/files" className="btn-primary w-fit">Build the knowledge vault</Link>
          </div>
          <div className="card p-6 flex flex-col gap-3">
            <div className="font-semibold text-lg">Analysis — Baseline vs. RAG</div>
            <p className="text-gray-600 dark:text-gray-300">Trigger paired generations and measure latency, token counts, and alignment scores side by side.</p>
            <Link to="/analysis" className="btn-primary w-fit">Start comparing</Link>
          </div>
        </div>
      </section>
      <section className="card p-6 text-sm text-gray-600 dark:text-gray-300">
        Designed for the Master's thesis “LLM Chat with RAG vs No-RAG”.
      </section>
    </main>
  )
}
