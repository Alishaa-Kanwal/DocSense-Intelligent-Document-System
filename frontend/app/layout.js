// app/layout.js
import './globals.css'

export const metadata = {
  title: 'DocSense — Document Intelligence',
  description: 'Local AI-powered document understanding, classification and semantic search',
}

export default function RootLayout({ children }) {
  return (
    // NOTE: No "dark" class — this is a light theme
    <html lang="en">
      <body className="min-h-screen bg-background text-foreground antialiased">
        {children}
      </body>
    </html>
  )
}