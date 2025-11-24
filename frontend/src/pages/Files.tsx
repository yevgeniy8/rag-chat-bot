import { useEffect, useState } from 'react'
import api from '../lib/axios'
import { useAuth } from '../lib/auth'
import { Document, Page, pdfjs } from 'react-pdf'

pdfjs.GlobalWorkerOptions.workerSrc = `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.js`

interface FileItem {
  id: number
  original_name: string
  size_bytes: number
  mime_type: string
  created_at: string
  ingested: boolean
}

interface Preview {
  kind: 'pdf' | 'docx' | 'txt'
  url?: string
  html?: string
  text?: string
}

export default function Files() {
  const [files, setFiles] = useState<FileItem[]>([])
  const [uploading, setUploading] = useState(false)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [selectedFileId, setSelectedFileId] = useState<number | null>(null)
  const { token } = useAuth()

  const fetchFiles = async () => {
    const res = await api.get<FileItem[]>('/files')
    setFiles(res.data)
  }

  useEffect(() => {
    if (token) fetchFiles()
  }, [token])

  const handleUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    setUploading(true)
    const form = new FormData()
    form.append('uploaded_file', file)
    try {
      const res = await api.post<FileItem>('/files/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      await api.post(`/files/${res.data.id}/ingest`)
      await fetchFiles()
    } catch (err) {
      console.error(err)
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = async (id: number) => {
    await api.delete(`/files/${id}`)
    fetchFiles()
  }

  const handlePreview = async (id: number) => {
    setSelectedFileId(id)
    const res = await api.get<Preview>(`/files/${id}/preview`)
    setPreview(res.data)
  }

  return (
    <main className="container-page space-y-6">
      <section className="card p-6 space-y-4">
        <div>
          <h2 className="text-xl font-semibold">Prepare Retrieval Corpus</h2>
          <p className="text-gray-600 dark:text-gray-300">Upload PDFs, Word documents, or text files to ingest into FAISS.</p>
        </div>
        <label className="border-2 border-dashed border-gray-300 dark:border-slate-700 rounded-xl p-6 text-center flex flex-col gap-3 items-center cursor-pointer">
          <span className="font-semibold">Drag & drop or click to select files</span>
          <input type="file" className="hidden" onChange={handleUpload} accept=".pdf,.doc,.docx,.txt" />
          <span className="text-sm text-gray-500">Supported: PDF, DOCX, DOC, TXT</span>
          {uploading && <span className="text-blue-600">Uploading & ingesting...</span>}
        </label>
      </section>

      <section className="card p-6 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold">Knowledge Base Files</h3>
          <button className="btn-secondary" onClick={fetchFiles}>Refresh</button>
        </div>
        <div className="divide-y divide-gray-200 dark:divide-slate-800">
          {files.map((file) => (
            <div key={file.id} className="py-3 flex items-center justify-between">
              <div>
                <div className="font-semibold">{file.original_name}</div>
                <div className="text-sm text-gray-500">{(file.size_bytes / 1024).toFixed(1)} KB • {file.ingested ? 'Ingested' : 'Pending'}</div>
              </div>
              <div className="flex gap-2">
                <button className="btn-secondary" onClick={() => handlePreview(file.id)}>Preview</button>
                <button className="btn-secondary" onClick={() => handleDelete(file.id)}>Delete</button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {preview && (
        <section className="card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="font-semibold">Preview</div>
            {selectedFileId && (
              <a className="text-blue-600 text-sm" href={`http://localhost:8000/files/${selectedFileId}/download`} target="_blank" rel="noreferrer">
                Download
              </a>
            )}
          </div>
          {preview.kind === 'pdf' && preview.url && (
            <div className="border rounded-lg overflow-hidden">
              <Document file={`http://localhost:8000${preview.url}`}>
                <Page pageNumber={1} width={800} />
              </Document>
            </div>
          )}
          {preview.kind === 'docx' && preview.html && (
            <div className="bg-white dark:bg-slate-900 p-4 rounded-lg shadow-inner prose prose-sm max-w-none" dangerouslySetInnerHTML={{ __html: preview.html }} />
          )}
          {preview.kind === 'txt' && preview.text && <pre className="bg-gray-100 dark:bg-slate-800 p-4 rounded-lg whitespace-pre-wrap">{preview.text}</pre>}
        </section>
      )}
    </main>
  )
}
