// components/SourceCard.js
'use client'

import { useState } from 'react'
import { FiFileText, FiBriefcase, FiZap, FiFile, FiChevronDown, FiChevronUp } from 'react-icons/fi'
import { HiOutlineDocumentText } from 'react-icons/hi'
import { Badge } from '@/components/ui/badge'
import { Card } from '@/components/ui/card'

const CLASS_CONFIG = {
  'Invoice': {
    icon:        FiFileText,
    badge:       'bg-amber-50 text-amber-700 border-amber-200',
    iconColor:   'text-amber-600',
    borderColor: 'border-amber-200',
  },
  'Resume': {
    icon:        FiBriefcase,
    badge:       'bg-blue-50 text-blue-700 border-blue-200',
    iconColor:   'text-blue-600',
    borderColor: 'border-blue-200',
  },
  'Utility Bill': {
    icon:        FiZap,
    badge:       'bg-emerald-50 text-emerald-700 border-emerald-200',
    iconColor:   'text-emerald-600',
    borderColor: 'border-emerald-200',
  },
  'Other': {
    icon:        FiFile,
    badge:       'bg-violet-50 text-violet-700 border-violet-200',
    iconColor:   'text-violet-600',
    borderColor: 'border-violet-200',
  },
  'Unclassifiable': {
    icon:        HiOutlineDocumentText,
    badge:       'bg-slate-50 text-slate-600 border-slate-200',
    iconColor:   'text-slate-400',
    borderColor: 'border-slate-200',
  },
}

export default function SourceCard({ source }) {
  const [expanded, setExpanded] = useState(false)
  const cfg = CLASS_CONFIG[source.doc_class] || CLASS_CONFIG['Other']
  const Icon = cfg.icon
  const relevancePercent = Math.round(source.score * 100)

  return (
    <Card
      onClick={() => setExpanded((p) => !p)}
      className={`cursor-pointer border bg-white hover:bg-slate-50 transition-all duration-200
        ${cfg.borderColor}
        ${expanded ? 'w-full shadow-md' : 'w-auto max-w-xs shadow-sm'}
      `}
    >
      <div className="flex items-center gap-2 px-3 py-2">
        <Icon size={13} className={`${cfg.iconColor} flex-shrink-0`} />
        <span className="text-xs font-medium text-foreground truncate max-w-[140px]">
          {source.filename}
        </span>
        <Badge
          variant="outline"
          className={`text-[10px] px-1.5 py-0 h-4 flex-shrink-0 border font-medium ${cfg.badge}`}
        >
          {source.doc_class}
        </Badge>
        <span className="text-[10px] text-muted-foreground ml-auto flex-shrink-0 font-mono">
          {relevancePercent}%
        </span>
        <span className="text-slate-400 flex-shrink-0">
          {expanded ? <FiChevronUp size={11} /> : <FiChevronDown size={11} />}
        </span>
      </div>

      {expanded && (
        <div className="px-3 pb-3 pt-0">
          <div className="h-px bg-slate-100 mb-2" />
          <p className="text-xs text-muted-foreground leading-relaxed">{source.snippet}</p>
        </div>
      )}
    </Card>
  )
}