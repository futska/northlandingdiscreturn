import { Outlet, useLocation } from 'react-router-dom'
import { Navbar } from './Navbar'
import { Toaster } from '@/components/ui/sonner'
import { cn } from '@/lib/utils'

// The admin disc table has many columns, so it gets a wider container.
const WIDE_PATHS = ['/admin/discs']

export function Layout() {
  const { pathname } = useLocation()
  const wide = WIDE_PATHS.includes(pathname)
  return (
    <div className="min-h-screen bg-muted/30">
      <Navbar />
      <main className={cn('mx-auto px-4 py-8 sm:px-6 lg:px-8', wide ? 'max-w-screen-2xl' : 'max-w-6xl')}>
        <Outlet />
      </main>
      <Toaster richColors position="top-right" />
    </div>
  )
}
