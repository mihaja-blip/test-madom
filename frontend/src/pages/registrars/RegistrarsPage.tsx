import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Plus } from 'lucide-react'

export default function RegistrarsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Registrars</h1>
          <p className="text-muted-foreground">Manage registrar accounts</p>
        </div>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          Add Registrar
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Registrar List</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground">Registrar management interface coming soon.</p>
        </CardContent>
      </Card>
    </div>
  )
}
