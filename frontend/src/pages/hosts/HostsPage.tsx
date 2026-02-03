import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Plus } from 'lucide-react'

export default function HostsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Hosts</h1>
          <p className="text-muted-foreground">Manage nameserver records</p>
        </div>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          Create Host
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Host List</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground">Host management interface coming soon.</p>
        </CardContent>
      </Card>
    </div>
  )
}
