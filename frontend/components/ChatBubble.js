// components/ChatBubble.js
'use client'

import Image from 'next/image'
import ReactMarkdown from 'react-markdown'
import { FiUser } from 'react-icons/fi'
import SourceCard from './SourceCard'

export default function ChatBubble({ message }) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex items-start gap-3 msg-appear ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>

      {/* Avatar */}
      <div
        className={`w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 mt-0.5 shadow-sm
          ${isUser
            ? 'bg-slate-100 border border-slate-200'
            : 'overflow-hidden bg-white border border-slate-200 shadow-slate-200/70'
          }`}
      >
        {isUser
          ? <FiUser size={14} className="text-slate-500" />
          : <Image src="/logo.png" alt="DocSense" width={32} height={32} className="h-full w-full object-cover" />
        }
      </div>

      {/* Bubble */}
      <div className={`flex flex-col gap-2 max-w-[80%] ${isUser ? 'items-end' : 'items-start'}`}>
        {isUser ? (
          <div
            className="px-4 py-3 rounded-2xl rounded-tr-sm shadow-sm w-fit max-w-full border"
            style={{ backgroundColor: '#2563eb', borderColor: '#1d4ed8', color: '#ffffff' }}
          >
            <div className="text-sm leading-relaxed whitespace-pre-wrap break-words font-medium">
              {message.content}
            </div>
          </div>
        ) : (
          <div className="px-4 py-3 bg-white text-foreground border border-slate-200 rounded-2xl rounded-tl-sm shadow-sm w-fit max-w-full">
            {message.isLoading ? (
              <div className="flex items-center gap-1.5 h-5 px-1">
                <span className="w-2 h-2 rounded-full bg-slate-300 dot-1" />
                <span className="w-2 h-2 rounded-full bg-slate-300 dot-2" />
                <span className="w-2 h-2 rounded-full bg-slate-300 dot-3" />
              </div>
            ) : (
              <div className="text-sm leading-relaxed prose-chat text-foreground">
                <ReactMarkdown>{message.content}</ReactMarkdown>
              </div>
            )}
          </div>
        )}

        {/* Source citations */}
        {!isUser && !message.isLoading && message.sources && message.sources.length > 0 && (
          <div className="w-full space-y-1.5">
            <p className="text-[11px] font-medium text-muted-foreground px-1 flex items-center gap-1.5">
              <span className="w-3 h-px bg-slate-200 inline-block" />
              Referenced from
              <span className="w-3 h-px bg-slate-200 inline-block" />
            </p>
            <div className="flex flex-wrap gap-2">
              {message.sources.map((src, i) => (
                <SourceCard key={i} source={src} />
              ))}
            </div>
          </div>
        )}
      </div>

    </div>
  )
}