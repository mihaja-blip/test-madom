import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Globe, Calendar, Shield, Server, Users } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { api } from '@/api/client'
import { formatDate, cn } from '@/lib/utils'

export default function DomainDetailPage() {
  const { id } = useParams<{ id: string }>()

  const { data: domain, isLoading } = useQuery({
    queryKey: ['domain', id],
    queryFn: async () => {
      const response = await api.get(`/domains/${id}`)
      return response.data
    },
  })

  if (isLoading) {
    return (
      <div className="flex justify-center py-16">
        <div className="spinner h-8 w-8 text-primary" />
      </div>
    )
  }

  if (!domain) {
    return (
      <div className="text-center py-16">
        <h2 className="text-2xl font-bold">Domain not found</h2>
        <Link to="/domains" className="text-primary hover:underline">
          Back to domains
        </Link>
      </div>
    )
  }

  const getStatusBadge = (status: string) => {
    const colors: Record<string, string> = {
      ok: 'bg-green-100 text-green-800',
      clientHold: 'bg-red-100 text-red-800',
      serverHold: 'bg-red-100 text-red-800',
      redemptionPeriod: 'bg-orange-100 text-orange-800',
      pendingDelete: 'bg-red-100 text-red-800',
    }
    return colors[status] || 'bg-gray-100 text-gray-800'
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link to="/domains">
          <Button variant="ghost" size="icon">
            <ArrowLeft className="h-4 w-4" />
          </Button>
        </Link>
        <div className="flex-1">
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Globe className="h-8 w-8 text-primary" />
            {domain.name}.{domain.tld}
          </h1>
          <p className="text-muted-foreground">Domain Details</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline">Renew</Button>
          <Button variant="outline">Edit</Button>
        </div>
      </div>

      {/* Status Badges */}
      <div className="flex gap-2 flex-wrap">
        {domain.statuses.map((status: string) => (
          <span
            key={status}
            className={cn(
              'px-3 py-1 rounded-full text-sm font-medium',
              getStatusBadge(status)
            )}
          >
            {status}
          </span>
        ))}
      </div>

      {/* Info Cards */}
      <div className="grid gap-6 md:grid-cols-2">
        {/* Registration Info */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Calendar className="h-5 w-5" />
              Registration Info
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Registered</span>
              <span>{formatDate(domain.registration_date)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Expires</span>
              <span className={cn(domain.is_expired && 'text-destructive')}>
                {formatDate(domain.expiration_date)}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Last Renewed</span>
              <span>
                {domain.last_renewed_at ? formatDate(domain.last_renewed_at) : 'Never'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Auto-Renew</span>
              <span>{domain.auto_renew ? 'Enabled' : 'Disabled'}</span>
            </div>
          </CardContent>
        </Card>

        {/* Registrar Info */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Shield className="h-5 w-5" />
              Registrar
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Name</span>
              <span>{domain.registrar_name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">WHOIS Privacy</span>
              <span>{domain.whois_privacy ? 'Enabled' : 'Disabled'}</span>
            </div>
          </CardContent>
        </Card>

        {/* Contacts */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Users className="h-5 w-5" />
              Contacts
            </CardTitle>
            <CardDescription>Domain contact assignments</CardDescription>
          </CardHeader>
          <CardContent>
            {domain.contacts?.length > 0 ? (
              <div className="space-y-3">
                {domain.contacts.map((contact: any) => (
                  <div key={contact.contact_id} className="flex justify-between items-center">
                    <div>
                      <span className="font-medium">{contact.name}</span>
                      <span className="text-muted-foreground ml-2">({contact.handle})</span>
                    </div>
                    <span className="text-xs bg-muted px-2 py-1 rounded">
                      {contact.contact_type}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-muted-foreground">No contacts assigned</p>
            )}
          </CardContent>
        </Card>

        {/* Nameservers */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-5 w-5" />
              Nameservers
            </CardTitle>
            <CardDescription>DNS configuration</CardDescription>
          </CardHeader>
          <CardContent>
            {domain.hosts?.length > 0 ? (
              <div className="space-y-3">
                {domain.hosts.map((host: any) => (
                  <div key={host.host_id}>
                    <span className="font-mono">{host.hostname}</span>
                    {host.ipv4_addresses?.length > 0 && (
                      <p className="text-sm text-muted-foreground">
                        IPv4: {host.ipv4_addresses.join(', ')}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-muted-foreground">No nameservers configured</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* DNSSEC */}
      {domain.dnssec_records?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Shield className="h-5 w-5" />
              DNSSEC
            </CardTitle>
            <CardDescription>DNS Security Extensions</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {domain.dnssec_records.map((ds: any) => (
                <div key={ds.id} className="font-mono text-sm bg-muted p-3 rounded">
                  <p>Key Tag: {ds.key_tag}</p>
                  <p>Algorithm: {ds.algorithm_name}</p>
                  <p>Digest Type: {ds.digest_type_name}</p>
                  <p className="break-all">Digest: {ds.digest}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
