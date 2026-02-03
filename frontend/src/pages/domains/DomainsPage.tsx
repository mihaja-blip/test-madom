import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Plus, Search, Filter } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { api, PaginatedResponse } from '@/api/client'
import { formatDate } from '@/lib/utils'
import { cn } from '@/lib/utils'

interface Domain {
  id: string
  name: string
  tld: string
  registrar_name: string
  statuses: string[]
  expiration_date: string
  days_until_expiry: number
  is_expired: boolean
}

export default function DomainsPage() {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const { data, isLoading } = useQuery({
    queryKey: ['domains', page, search],
    queryFn: async () => {
      const response = await api.get<PaginatedResponse<Domain>>('/domains', {
        params: { page, page_size: 20, search: search || undefined },
      })
      return response.data
    },
  })

  const getStatusColor = (statuses: string[]) => {
    if (statuses.includes('ok')) return 'bg-green-100 text-green-800'
    if (statuses.includes('clientHold') || statuses.includes('serverHold'))
      return 'bg-red-100 text-red-800'
    if (statuses.includes('redemptionPeriod')) return 'bg-orange-100 text-orange-800'
    return 'bg-gray-100 text-gray-800'
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Domains</h1>
          <p className="text-muted-foreground">Manage domain registrations</p>
        </div>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          Register Domain
        </Button>
      </div>

      {/* Search and Filters */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search domains..."
                className="pl-9"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <Button variant="outline">
              <Filter className="mr-2 h-4 w-4" />
              Filters
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Domains Table */}
      <Card>
        <CardHeader>
          <CardTitle>Domain List</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="flex justify-center py-8">
              <div className="spinner h-8 w-8 text-primary" />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b">
                    <th className="text-left py-3 px-4 font-medium">Domain Name</th>
                    <th className="text-left py-3 px-4 font-medium">Registrar</th>
                    <th className="text-left py-3 px-4 font-medium">Status</th>
                    <th className="text-left py-3 px-4 font-medium">Expires</th>
                    <th className="text-left py-3 px-4 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data?.items.map((domain) => (
                    <tr key={domain.id} className="border-b hover:bg-muted/50">
                      <td className="py-3 px-4">
                        <Link
                          to={`/domains/${domain.id}`}
                          className="text-primary hover:underline font-medium"
                        >
                          {domain.name}.{domain.tld}
                        </Link>
                      </td>
                      <td className="py-3 px-4 text-muted-foreground">
                        {domain.registrar_name}
                      </td>
                      <td className="py-3 px-4">
                        <span
                          className={cn(
                            'px-2 py-1 rounded-full text-xs font-medium',
                            getStatusColor(domain.statuses)
                          )}
                        >
                          {domain.statuses[0]}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <span
                          className={cn(
                            domain.is_expired && 'text-destructive',
                            domain.days_until_expiry <= 30 &&
                              !domain.is_expired &&
                              'text-orange-600'
                          )}
                        >
                          {formatDate(domain.expiration_date)}
                        </span>
                        {domain.days_until_expiry <= 30 && !domain.is_expired && (
                          <span className="ml-2 text-xs text-orange-600">
                            ({domain.days_until_expiry} days)
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        <Button variant="ghost" size="sm">
                          Manage
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination */}
          {data && data.pages > 1 && (
            <div className="flex items-center justify-between mt-4">
              <p className="text-sm text-muted-foreground">
                Showing {(page - 1) * 20 + 1} to {Math.min(page * 20, data.total)} of{' '}
                {data.total} results
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page === 1}
                  onClick={() => setPage(page - 1)}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= data.pages}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
