// components/FileUpload.js
'use client'

import { useRef, useState } from 'react'
import axios from 'axios'
import { FiUploadCloud, FiCheck, FiAlertCircle } from 'react-icons/fi'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

const API = 'http://localhost:8000'

export default function FileUpload({ onUploadSuccess }) {
  const [uploading, setUploading] = useState(false)
  const [status, setStatus]       = useState('idle')
  const inputRef = useRef(null)

  const resetStatus = () => setTimeout(() => setStatus('idle'), 3000)

  const handleFile = async (file) => {
    if (!file) return
    const ext = file.name.split('.').pop()?.toLowerCase()
    if (!['pdf', 'txt', 'docx'].includes(ext)) {
      alert('Unsupported file. Allowed formats: PDF, TXT, DOCX')
      return
    }
    setUploading(true)
    setStatus('idle')
    const formData = new FormData()
    formData.append('file', file)
    try {
      await axios.post(`${API}/documents/add`, formData, {
      })
      setStatus('success')
      onUploadSuccess?.()
      resetStatus()
    } catch (error) {
      const detail = error?.response?.data?.detail || error?.response?.data?.message
      if (detail) {
        alert(detail)
      }
      setStatus('error')
      resetStatus()
    } finally {
      setUploading(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    const file = e.dataTransfer.files[0]
    if (file) handleFile(file)
  }

  // FiUploadCloud is the professional cloud-upload icon from react-icons/fi
  const Icon =
    status === 'success' ? FiCheck :
    status === 'error'   ? FiAlertCircle :
    FiUploadCloud

  const label =
    status === 'success' ? 'Uploaded!' :
    status === 'error'   ? 'Failed' :
    uploading            ? 'Uploading…' :
    'Add Document'

  const btnClass =
    status === 'success' ? 'border-emerald-300 text-emerald-700 bg-emerald-50 hover:bg-emerald-100' :
    status === 'error'   ? 'border-red-300 text-red-700 bg-red-50 hover:bg-red-100' :
    'border-slate-200 text-slate-600 bg-white hover:bg-slate-50 hover:text-slate-900 shadow-sm'

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.txt,.docx"
        className="hidden"
        onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
      />
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="outline"
            size="sm"
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={handleDrop}
            disabled={uploading}
            className={`h-8 gap-2 text-xs font-medium border transition-all duration-200 ${btnClass}
              ${uploading ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`}
          >
            <Icon size={13} />
            <span className="hidden sm:block">{label}</span>
          </Button>
        </TooltipTrigger>
        <TooltipContent side="bottom">
          <p>Upload PDF, TXT, or DOCX · Drag and drop supported</p>
        </TooltipContent>
      </Tooltip>
    </>
  )
}