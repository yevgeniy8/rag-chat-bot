import { FormEvent, useEffect, useState } from 'react'
import api from '../lib/axios'

interface AnswerPayload {
  answer: string
  latency: number
  tokens: number
}

interface MetricsPayload {
  cosine_similarity: number
  avg_retrieved_similarity: number
}

interface AnalysisResponse {
  baseline: AnswerPayload
  rag: AnswerPayload
  metrics: MetricsPayload
  retrieved_chunks: { text: string; score: number; meta: any }[]
}

interface HistoryItem {
  id: number
  prompt: string
  created_at: string
  cosine_similarity: number
  avg_retrieved_similarity: number
}

export default function Analysis() {
  const [prompt, setPrompt] = useState('')
  const [topK, setTopK] = useState(8)
  const [result, setResult] = useState<AnalysisResponse | null>(null)
  const [history, setHistory] = useState<HistoryItem[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const fetchHistory = async () => {
    const res = await api.get<HistoryItem[]>('/analysis/history')
    setHistory(res.data)
  }

  useEffect(() => {
    fetchHistory()
  }, [])

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await api.post<AnalysisResponse>('/analysis/compare', { prompt, top_k: topK })
      setResult(res.data)
      fetchHistory()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Comparison failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="container-page space-y-6">
      <section className="card p-6 space-y-4">
        <div className="flex flex-col md:flex-row gap-4">
          <form className="flex-1 space-y-3" onSubmit={handleSubmit}>
            <label className="text-sm text-gray-600">Research prompt</label>
            <textarea
              className="w-full min-h-[120px] rounded-lg border border-gray-300 dark:border-slate-700 p-3 bg-white dark:bg-slate-900"
              placeholder="Ask something your thesis corpus should answer"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              required
            />
            <div className="flex items-center gap-3">
              <label className="text-sm text-gray-600">Top-k chunks</label>
              <input
                type="number"
                min={1}
                className="w-20 rounded-lg border border-gray-300 dark:border-slate-700 p-2 bg-white dark:bg-slate-900"
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
              />
              <button className="btn-primary" type="submit" disabled={loading}>
                {loading ? 'Running...' : 'Compare answers'}
              </button>
            </div>
            {error && <div className="text-sm text-red-600">{error}</div>}
          </form>
          <div className="w-full md:w-80 card p-4 space-y-2">
            <div className="text-sm text-gray-600">Metrics will appear once a comparison has executed.</div>
            {result && (
              <div className="space-y-2 text-sm">
                <div>Cosine similarity: {result.metrics.cosine_similarity.toFixed(3)}</div>
                <div>Avg retrieved similarity: {result.metrics.avg_retrieved_similarity.toFixed(3)}</div>
              </div>
            )}
          </div>
        </div>
      </section>

      {result && (
        <section className="grid md:grid-cols-2 gap-4">
          <div className="card p-6 space-y-2">
            <div className="font-semibold">Baseline</div>
            <div className="text-sm text-gray-500">Latency: {result.baseline.latency.toFixed(2)}s • Tokens: {result.baseline.tokens}</div>
            <p className="text-gray-700 dark:text-gray-200 whitespace-pre-wrap">{result.baseline.answer}</p>
          </div>
          <div className="card p-6 space-y-2">
            <div className="font-semibold">RAG</div>
            <div className="text-sm text-gray-500">Latency: {result.rag.latency.toFixed(2)}s • Tokens: {result.rag.tokens}</div>
            <p className="text-gray-700 dark:text-gray-200 whitespace-pre-wrap">{result.rag.answer}</p>
          </div>
        </section>
      )}

      {result && (
        <section className="card p-6 space-y-3">
          <h3 className="font-semibold">Retrieved context</h3>
          <div className="space-y-2">
            {result.retrieved_chunks.map((chunk, idx) => (
              <div key={idx} className="p-3 rounded-lg bg-gray-50 dark:bg-slate-900 border border-gray-200 dark:border-slate-800">
                <div className="text-sm text-gray-500">File: {chunk.meta.file} • Page {chunk.meta.page} • Score {chunk.score.toFixed(3)}</div>
                <p className="text-sm mt-1">{chunk.text}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="card p-6 space-y-3">
        <div className="font-semibold">Previous comparisons</div>
        <div className="space-y-2">
          {history.map((item) => (
            <div key={item.id} className="p-3 rounded-lg bg-gray-50 dark:bg-slate-900 border border-gray-200 dark:border-slate-800">
              <div className="font-semibold">{item.prompt}</div>
              <div className="text-sm text-gray-500">Cosine: {item.cosine_similarity?.toFixed(3)} • Avg sim: {item.avg_retrieved_similarity?.toFixed(3)}</div>
            </div>
          ))}
        </div>
      </section>
    </main>
  )
}
