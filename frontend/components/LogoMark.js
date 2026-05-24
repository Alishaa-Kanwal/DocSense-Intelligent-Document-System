'use client'

import Image from 'next/image'

export default function LogoMark({ size = 40, className = '', showStatusDot = false }) {
  return (
    <div
      className={`relative overflow-hidden rounded-2xl bg-white ring-1 ring-slate-200 shadow-sm ${className}`}
      style={{ width: size, height: size }}
    >
      <Image
        src="/logo.png"
        alt="DocSense logo"
        fill
        sizes={`${size}px`}
        className="object-cover"
        priority={false}
      />
      {showStatusDot && (
        <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-emerald-500 border-2 border-white" />
      )}
    </div>
  )
}