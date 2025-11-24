import { FormEvent, useEffect, useState } from 'react'
import api from '../lib/axios'

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

interface ChatResponse {
  answer: string
  retrieved_chunks?: { text: string; score: number; meta: any }[]
}

export default function Chat() {
  const [prompt, setPrompt] = useState('')
  const [useRag, setUseRag] = useState(true)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [chunks, setChunks] = useState<{ text: string; score: number; meta: any }[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const fetchHistory = async () => {
    const res = await api.get<ChatMessage[]>('/chat/history')
    setMessages(res.data)
  }

  useEffect(() => {
    fetchHistory()
  }, [])

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await api.post<ChatResponse>('/chat', { prompt, use_rag: useRag })
      setMessages((prev) => [...prev, { role: 'user', content: prompt, created_at: new Date().toISOString() }, { role: 'assistant', content: res.data.answer, created_at: new Date().toISOString() }])
      setChunks(res.data.retrieved_chunks || [])
      setPrompt('')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Chat failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="container-page grid md:grid-cols-3 gap-4">
      <section className="card p-6 md:col-span-2 flex flex-col gap-4">
        <div className="font-semibold">Conversation</div>
        <div className="flex-1 space-y-3 max-h-[60vh] overflow-y-auto">
          {messages.map((msg, idx) => (
            <div key={idx} className={`p-3 rounded-lg ${msg.role === 'user' ? 'bg-blue-50 dark:bg-blue-900/40' : 'bg-gray-100 dark:bg-slate-900'}`}>
              <div className="text-xs text-gray-500 mb-1">{msg.role === 'user' ? 'You' : 'Assistant'}</div>
              <div>{msg.content}</div>
            </div>
          ))}
        </div>
        {error && <div className="text-sm text-red-600">{error}</div>}
        <form className="space-y-3" onSubmit={handleSubmit}>
          <textarea
            className="w-full min-h-[100px] rounded-lg border border-gray-300 dark:border-slate-700 p-3 bg-white dark:bg-slate-900"
            placeholder="Ask your question"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            required
          />
          <div className="flex items-center justify-between">
            <label className="flex items-center gap-2 text-sm text-gray-600">
              <input type="checkbox" checked={useRag} onChange={(e) => setUseRag(e.target.checked)} /> Use RAG context
            </label>
            <button className="btn-primary" type="submit" disabled={loading}>
              {loading ? 'Sending...' : 'Send'}
            </button>
          </div>
        </form>
      </section>

      <section className="card p-6 space-y-3">
        <div className="font-semibold">Retrieved context</div>
        {chunks.length === 0 && <div className="text-sm text-gray-500">Context will appear after a RAG query.</div>}
        <div className="space-y-2">
          {chunks.map((chunk, idx) => (
            <div key={idx} className="p-3 rounded-lg bg-gray-50 dark:bg-slate-900 border border-gray-200 dark:border-slate-800">
              <div className="text-xs text-gray-500">File: {chunk.meta.file} • Page {chunk.meta.page} • Score {chunk.score.toFixed(3)}</div>
              <div className="text-sm mt-1">{chunk.text}</div>
            </div>
          ))}
        </div>
      </section>
    </main>
  )
}
