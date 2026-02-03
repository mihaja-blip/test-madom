import { Outlet, Navigate } from 'react-router-dom'
import { Globe } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'

export default function AuthLayout() {
  const { isAuthenticated, isLoading } = useAuth()

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="spinner h-8 w-8 text-primary"></div>
      </div>
    )
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  return (
    <div className="min-h-screen flex">
      {/* Left side - Branding */}
      <div className="hidden lg:flex lg:w-1/2 bg-primary text-primary-foreground flex-col justify-center items-center p-12">
        <div className="max-w-md text-center">
          <Globe className="h-20 w-20 mx-auto mb-8" />
          <h1 className="text-4xl font-bold mb-4">MaDoM</h1>
          <p className="text-xl mb-8">Malagasy Domain Manager</p>
          <p className="text-primary-foreground/80">
            A complete ccTLD Registry System for managing domain names, registrars,
            contacts, and DNS infrastructure.
          </p>
        </div>
      </div>

      {/* Right side - Form */}
      <div className="flex-1 flex flex-col justify-center items-center p-8 bg-background">
        <div className="w-full max-w-md">
          <div className="lg:hidden text-center mb-8">
            <Globe className="h-12 w-12 mx-auto mb-4 text-primary" />
            <h1 className="text-2xl font-bold">MaDoM</h1>
          </div>
          <Outlet />
        </div>
      </div>
    </div>
  )
}
