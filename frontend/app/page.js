// app/page.js
'use client'

import { useState, useRef, useEffect } from 'react'
import axios from 'axios'
import { FiArrowUpRight } from 'react-icons/fi'
import { HiOutlineDocumentText } from 'react-icons/hi'
import { MdOutlineElectricBolt } from 'react-icons/md'
import { Separator } from '@/components/ui/separator'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import ChatBubble from '@/components/ChatBubble'
import DocumentSidebar from '@/components/DocumentSidebar'
import FileUpload from '@/components/FileUpload'
import EmptyState from '@/components/EmptyState'
import LogoMark from '@/components/LogoMark'

const API = 'http://localhost:8000'

const WELCOME = {
  id: 'welcome',
  role: 'assistant',
  content:
    "Hello! I'm **DocSense**, your local document intelligence assistant.\n\n" +
    "Upload your documents using the **Add Document** button and ask me anything about them. " +
    "I'll answer strictly from your document content and show you exactly which file my answer came from.",
  sources: [],
}

export default function Home() {
  const [messages, setMessages]       = useState([WELCOME])
  const [input, setInput]             = useState('')
  const [loading, setLoading]         = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [docsRefresh, setDocsRefresh] = useState(0)
  const [docCount, setDocCount]       = useState(0)

  const bottomRef   = useRef(null)
  const inputRef    = useRef(null)
  const textareaRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 120) + 'px'
    }
  }, [input])

  const sendMessage = async () => {
    const q = input.trim()
    if (!q || loading) return

    const userMsg    = { id: Date.now().toString(),           role: 'user',      content: q }
    const loadingMsg = { id: Date.now().toString() + '_load', role: 'assistant', content: '', isLoading: true }

    setMessages((prev) => [...prev, userMsg, loadingMsg])
    setInput('')
    setLoading(true)

    try {
      const { data } = await axios.post(`${API}/query`, { query: q })
      setMessages((prev) =>
        prev.map((m) =>
          m.isLoading ? { ...m, content: data.answer, sources: data.sources, isLoading: false } : m
        )
      )
    } catch (error) {
      const detail = error?.response?.data?.detail
      const status = error?.response?.status
      const message = detail
        ? `⚠️ ${detail}`
        : status
          ? `⚠️ Request failed with status ${status}.`
          : '⚠️ Could not reach the backend. Make sure FastAPI is running.'

      setMessages((prev) =>
        prev.map((m) =>
          m.isLoading
            ? { ...m, content: message, isLoading: false }
            : m
        )
      )
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() }
  }

  const chatStarted = messages.length > 1

  return (
    <TooltipProvider>
      <div className="flex h-screen overflow-hidden bg-background">

        {/* Sidebar */}
        <DocumentSidebar
          open={sidebarOpen}
          onToggle={() => setSidebarOpen((p) => !p)}
          refreshKey={docsRefresh}
          onDocCountChange={setDocCount}
        />

        {/* Main panel */}
        <div className="flex flex-col flex-1 min-w-0 overflow-hidden">

          {/* ── Header ───────────────────────────────────────── */}
          <header className="flex items-center justify-between px-6 py-3 border-b border-slate-200 bg-white/90 backdrop-blur-sm shadow-sm">

            {/* Brand */}
            <div className="flex items-center gap-3">
              <LogoMark size={36} showStatusDot />
              <div className="hidden sm:block">
                <h1 className="text-sm font-bold tracking-tight text-foreground">DocSense</h1>
                <p className="text-xs text-muted-foreground leading-none mt-0.5">Local Document Intelligence</p>
              </div>
            </div>

            {/* Status badge */}
            <Badge
              variant="outline"
              className="hidden md:flex items-center gap-1.5 border-emerald-300 text-emerald-700 bg-emerald-50 text-xs py-1 font-medium"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              Offline · All Local
            </Badge>

            {/* Right actions */}
            <div className="flex items-center gap-2">
              <FileUpload onUploadSuccess={() => setDocsRefresh((n) => n + 1)} />
              <Tooltip>
                <TooltipTrigger asChild>
                  <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 text-xs text-slate-500 cursor-default">
                    <MdOutlineElectricBolt size={13} className="text-amber-500" />
                    <span className="hidden sm:block font-medium">phi3:mini</span>
                  </div>
                </TooltipTrigger>
                <TooltipContent side="bottom"><p>Running locally via Ollama</p></TooltipContent>
              </Tooltip>
            </div>
          </header>

          {/* ── Messages area ─────────────────────────────────── */}
          <div className="flex-1 overflow-y-auto bg-slate-50/60">
            {!chatStarted ? (
              <div className="flex flex-col items-center justify-center h-full px-4">
                <EmptyState docCount={docCount} />
                <div className="w-full max-w-2xl mt-6">
                  <ChatBubble message={WELCOME} />
                </div>
              </div>
            ) : (
              <div className="max-w-3xl mx-auto px-4 py-6 space-y-6">
                {messages.map((msg) => (
                  <ChatBubble key={msg.id} message={msg} />
                ))}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          <Separator className="bg-slate-200" />

          {/* ── Input bar ─────────────────────────────────────── */}
          <div className="px-4 py-4 bg-white/95 backdrop-blur-sm">
            <div className="max-w-3xl mx-auto">
              <div className="flex items-end gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm transition-all duration-200 focus-within:border-primary/50 focus-within:shadow-md">
                <HiOutlineDocumentText size={18} className="text-slate-400 flex-shrink-0 mb-1" />
                <textarea
                  ref={(el) => { textareaRef.current = el; inputRef.current = el }}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask anything about your documents…"
                  rows={1}
                  className="flex-1 resize-none bg-transparent outline-none text-sm leading-relaxed text-foreground placeholder:text-slate-400"
                  style={{ maxHeight: '120px' }}
                />
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      onClick={sendMessage}
                      disabled={loading || !input.trim()}
                      size="icon"
                      className="h-9 w-9 rounded-xl flex-shrink-0 bg-blue-600 hover:bg-blue-700 text-white shadow-sm shadow-blue-300/60 disabled:opacity-30 disabled:cursor-not-allowed transition-all duration-200"
                    >
                      <FiArrowUpRight size={15} />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="top"><p>Send (Enter)</p></TooltipContent>
                </Tooltip>
              </div>
              <p className="text-center text-xs text-slate-400 mt-2">
                Answers are grounded in your documents only · Press Shift+Enter for new line
              </p>
            </div>
          </div>

        </div>
      </div>
    </TooltipProvider>
  )
}