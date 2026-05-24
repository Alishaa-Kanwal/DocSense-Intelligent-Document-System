// components/EmptyState.js
'use client'

import { FiFileText, FiBriefcase, FiZap, FiFile } from 'react-icons/fi'
import LogoMark from './LogoMark'

const FEATURES = [
  {
    icon:   FiFileText,
    color:  'text-amber-600',
    bg:     'bg-amber-50',
    border: 'border-amber-100',
    title:  'Invoice Analysis',
    desc:   'Extract invoice numbers, amounts, dates and company details',
  },
  {
    icon:   FiBriefcase,
    color:  'text-blue-600',
    bg:     'bg-blue-50',
    border: 'border-blue-100',
    title:  'Resume Parsing',
    desc:   'Pull names, emails, experience years and contact info',
  },
  {
    icon:   FiZap,
    color:  'text-emerald-600',
    bg:     'bg-emerald-50',
    border: 'border-emerald-100',
    title:  'Utility Bills',
    desc:   'Read account numbers, usage in kWh and amounts due',
  },
  {
    icon:   FiFile,
    color:  'text-violet-600',
    bg:     'bg-violet-50',
    border: 'border-violet-100',
    title:  'Any Document',
    desc:   'Semantic search across all your uploaded documents',
  },
]

export default function EmptyState({ docCount }) {
  return (
    <div className="flex flex-col items-center text-center max-w-xl w-full px-4">

      {/* Logo */}
      <div className="relative mb-6">
        <LogoMark size={64} className="shadow-xl shadow-slate-200/80" showStatusDot />
      </div>

      {/* Title */}
      <h2 className="text-2xl font-bold text-foreground tracking-tight">Welcome to DocSense</h2>
      <p className="text-sm text-muted-foreground mt-2 max-w-sm leading-relaxed">
        {docCount > 0
          ? `${docCount} document${docCount > 1 ? 's' : ''} indexed and ready. Ask me anything about them.`
          : 'Upload your documents and ask questions. I answer only from your content — no hallucination.'
        }
      </p>

      {/* Feature grid */}
      <div className="grid grid-cols-2 gap-3 mt-8 w-full">
        {FEATURES.map((f) => (
          <div
            key={f.title}
            className={`flex items-start gap-3 p-3.5 rounded-xl border bg-white hover:shadow-sm transition-all duration-200 text-left ${f.border}`}
          >
            <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${f.bg}`}>
              <f.icon size={15} className={f.color} />
            </div>
            <div>
              <p className="text-xs font-semibold text-foreground">{f.title}</p>
              <p className="text-[11px] text-muted-foreground mt-0.5 leading-relaxed">{f.desc}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Hint */}
      <p className="text-[11px] text-slate-400 mt-6">
        Supports PDF · TXT · DOCX · Runs 100% offline
      </p>
    </div>
  )
}