// components/DocumentSidebar.js
'use client'

import { useEffect, useState } from 'react'
import axios from 'axios'
import {
  FiChevronLeft, FiChevronRight,
  FiFileText, FiBriefcase, FiZap, FiFile, FiTrash2, FiRefreshCw,
} from 'react-icons/fi'
import { HiOutlineDocumentDuplicate } from 'react-icons/hi'
import { MdOutlineElectricBolt } from 'react-icons/md'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

const API = 'http://localhost:8000'

// Light-theme document type color map
const CLASS_CONFIG = {
  'Invoice':        { icon: FiFileText,  color: 'text-amber-600',   bg: 'bg-amber-50'   },
  'Resume':         { icon: FiBriefcase, color: 'text-blue-600',    bg: 'bg-blue-50'    },
  'Utility Bill':   { icon: FiZap,       color: 'text-emerald-600', bg: 'bg-emerald-50' },
  'Other':          { icon: FiFile,      color: 'text-violet-600',  bg: 'bg-violet-50'  },
  'Unclassifiable': { icon: FiFile,      color: 'text-slate-400',   bg: 'bg-slate-100'  },
}

function getClassCounts(docs) {
  return docs.reduce((acc, doc) => {
    const cls = inferDocClass(doc)
    acc[cls] = (acc[cls] || 0) + 1
    return acc
  }, {})
}

function inferDocClass(doc) {
  const filename = (doc.filename || '').toLowerCase()

  if (filename.includes('resume')) return 'Resume'
  if (filename.includes('invoice')) return 'Invoice'
  if (filename.includes('utility') || filename.includes('bill')) return 'Utility Bill'
  if (filename.includes('contract') || filename.includes('agreement')) return 'Other'

  return doc.doc_class || 'Other'
}

export default function DocumentSidebar({ open, onToggle, refreshKey, onDocCountChange }) {
  const [docs, setDocs]         = useState([])
  const [loading, setLoading]   = useState(false)
  const [deleting, setDeleting] = useState(null)

  const fetchDocs = async () => {
    setLoading(true)
    try {
      const { data } = await axios.get(`${API}/documents`)
      setDocs(data.documents)
      onDocCountChange?.(data.documents.length)
    } catch {
      setDocs([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const loadDocuments = async () => {
      setLoading(true)
      try {
        const { data } = await axios.get(`${API}/documents`)
        setDocs(data.documents)
        onDocCountChange?.(data.documents.length)
      } catch {
        setDocs([])
      } finally {
        setLoading(false)
      }
    }

    loadDocuments()
  }, [refreshKey, onDocCountChange])

  const handleDelete = async (filename) => {
    if (!confirm(`Remove "${filename}" from the index?`)) return
    setDeleting(filename)
    try {
      await axios.delete(`${API}/documents/${encodeURIComponent(filename)}`)
      await fetchDocs()
    } catch {
      alert('Failed to remove document.')
    } finally {
      setDeleting(null)
    }
  }

  const counts = getClassCounts(docs)

  return (
    <aside
      className={`relative flex flex-col border-r border-slate-200 bg-white transition-all duration-300 overflow-hidden flex-shrink-0 shadow-sm
        ${open ? 'w-[260px]' : 'w-0'}`}
    >
      {/* Toggle button */}
      <button
        onClick={onToggle}
        className="absolute -right-3 top-5 z-20 w-6 h-6 rounded-full bg-white border border-slate-200 flex items-center justify-center hover:bg-slate-50 transition-colors shadow-md"
      >
        {open
          ? <FiChevronLeft  size={12} className="text-slate-400" />
          : <FiChevronRight size={12} className="text-slate-400" />
        }
      </button>

      {/* Sidebar header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100 flex-shrink-0">
        <div className="flex items-center gap-2">
          <HiOutlineDocumentDuplicate size={15} className="text-primary" />
          <span className="text-sm font-semibold text-foreground">Documents</span>
        </div>
        <div className="flex items-center gap-1.5">
          <Badge className="bg-primary/10 text-primary border-0 text-xs px-2 py-0 h-5 font-semibold">
            {docs.length}
          </Badge>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6 text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                onClick={fetchDocs}
              >
                <FiRefreshCw size={11} className={loading ? 'animate-spin' : ''} />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right"><p>Refresh</p></TooltipContent>
          </Tooltip>
        </div>
      </div>

      {/* Class summary strip */}
      {docs.length > 0 && (
        <div className="px-3 py-2 flex flex-wrap gap-1 border-b border-slate-100 flex-shrink-0 bg-slate-50/80">
          {Object.entries(counts).map(([cls, count]) => {
            const cfg = CLASS_CONFIG[cls] || CLASS_CONFIG['Other']
            return (
              <span
                key={cls}
                className={`inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded-md font-medium ${cfg.color} ${cfg.bg}`}
              >
                <cfg.icon size={9} />
                {count} {cls}
              </span>
            )
          })}
        </div>
      )}

      {/* Document list */}
      <ScrollArea className="flex-1">
        <div className="p-2 space-y-1">

          {loading && docs.length === 0 && (
            <div className="flex flex-col items-center justify-center py-10 gap-2">
              <FiRefreshCw size={18} className="text-slate-400 animate-spin" />
              <p className="text-xs text-muted-foreground">Loading…</p>
            </div>
          )}

          {!loading && docs.length === 0 && (
            <div className="flex flex-col items-center justify-center py-10 px-4 text-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-slate-100 flex items-center justify-center">
                <HiOutlineDocumentDuplicate size={20} className="text-slate-400" />
              </div>
              <div>
                <p className="text-xs font-medium text-foreground">No documents yet</p>
                <p className="text-xs text-muted-foreground mt-0.5">Upload a file to get started</p>
              </div>
            </div>
          )}

          {docs.map((doc) => {
            const docClass = inferDocClass(doc)
            const cfg = CLASS_CONFIG[docClass] || CLASS_CONFIG['Other']
            const isDeleting = deleting === doc.filename
            return (
              <div
                key={doc.filename}
                className="group flex items-start gap-2.5 px-2.5 py-2 rounded-xl hover:bg-slate-50 transition-colors relative"
              >
                <div className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5 ${cfg.bg}`}>
                  <cfg.icon size={13} className={cfg.color} />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-foreground truncate leading-snug">
                    {doc.filename}
                  </p>
                  <p className={`text-[10px] mt-0.5 ${cfg.color}`}>
                    {docClass}
                    <span className="text-muted-foreground"> · {doc.chunks} chunks</span>
                  </p>
                </div>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => handleDelete(doc.filename)}
                      disabled={isDeleting}
                      className="h-6 w-6 opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0 text-slate-400 hover:text-red-600 hover:bg-red-50"
                    >
                      <FiTrash2 size={11} className={isDeleting ? 'animate-spin' : ''} />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="right"><p>Remove from index</p></TooltipContent>
                </Tooltip>
              </div>
            )
          })}
        </div>
      </ScrollArea>

      {/* Sidebar footer */}
      <Separator className="bg-slate-100" />
      <div className="px-4 py-3 flex-shrink-0 bg-slate-50/60">
        <div className="flex items-center gap-2 text-[10px] text-muted-foreground">
          <MdOutlineElectricBolt size={11} className="text-amber-500" />
          <span>ChromaDB · all-MiniLM-L6-v2</span>
        </div>
      </div>
    </aside>
  )
}