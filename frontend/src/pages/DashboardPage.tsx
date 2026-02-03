import { useQuery } from '@tanstack/react-query'
import { Globe, Users, Server, CreditCard, AlertTriangle, ArrowUpRight } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from '@/contexts/AuthContext'
import { api } from '@/api/client'
import { formatCurrency } from '@/lib/utils'

export default function DashboardPage() {
  const { user } = useAuth()

  const { data: stats } = useQuery({
    queryKey: ['dashboard-stats'],
    queryFn: async () => {
      const response = await api.get('/reports/registrar-stats')
      return response.data
    },
  })

  const { data: balance } = useQuery({
    queryKey: ['registrar-balance'],
    queryFn: async () => {
      if (!user?.registrar_id) return null
      const response = await api.get(`/registrars/${user.registrar_id}/balance`)
      return response.data
    },
    enabled: !!user?.registrar_id,
  })

  const statCards = [
    {
      title: 'Total Domains',
      value: stats?.total_domains || 0,
      icon: Globe,
      description: 'Active domain registrations',
      color: 'text-blue-500',
    },
    {
      title: 'Total Contacts',
      value: stats?.total_contacts || 0,
      icon: Users,
      description: 'Contact records',
      color: 'text-green-500',
    },
    {
      title: 'Total Hosts',
      value: stats?.total_hosts || 0,
      icon: Server,
      description: 'Nameserver records',
      color: 'text-purple-500',
    },
    {
      title: 'Expiring Soon',
      value: stats?.expiring_domains_30d || 0,
      icon: AlertTriangle,
      description: 'Domains expiring in 30 days',
      color: 'text-orange-500',
    },
  ]

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold">Dashboard</h1>
        <p className="text-muted-foreground">
          Welcome back, {user?.first_name}! Here's an overview of your registry.
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {statCards.map((stat) => (
          <Card key={stat.title}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">{stat.title}</CardTitle>
              <stat.icon className={`h-4 w-4 ${stat.color}`} />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stat.value.toLocaleString()}</div>
              <p className="text-xs text-muted-foreground">{stat.description}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Balance Card (for registrar users) */}
      {balance && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CreditCard className="h-5 w-5" />
              Account Balance
            </CardTitle>
            <CardDescription>Your current account balance and credit</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <p className="text-sm text-muted-foreground">Current Balance</p>
                <p className="text-2xl font-bold">
                  {formatCurrency(balance.balance, balance.currency)}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Credit Limit</p>
                <p className="text-2xl font-bold">
                  {formatCurrency(balance.credit_limit, balance.currency)}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Available Balance</p>
                <p className="text-2xl font-bold text-green-600">
                  {formatCurrency(balance.available_balance, balance.currency)}
                </p>
              </div>
            </div>
            {balance.is_low_balance && (
              <div className="mt-4 p-4 bg-destructive/10 text-destructive rounded-lg flex items-center gap-2">
                <AlertTriangle className="h-4 w-4" />
                <span>Your balance is low. Please add funds to continue operations.</span>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Quick Actions */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <Card className="cursor-pointer hover:bg-accent transition-colors">
          <CardHeader>
            <CardTitle className="flex items-center justify-between">
              Register Domain
              <ArrowUpRight className="h-4 w-4" />
            </CardTitle>
            <CardDescription>Create a new domain registration</CardDescription>
          </CardHeader>
        </Card>
        <Card className="cursor-pointer hover:bg-accent transition-colors">
          <CardHeader>
            <CardTitle className="flex items-center justify-between">
              Check Availability
              <ArrowUpRight className="h-4 w-4" />
            </CardTitle>
            <CardDescription>Check if a domain is available</CardDescription>
          </CardHeader>
        </Card>
        <Card className="cursor-pointer hover:bg-accent transition-colors">
          <CardHeader>
            <CardTitle className="flex items-center justify-between">
              Create Contact
              <ArrowUpRight className="h-4 w-4" />
            </CardTitle>
            <CardDescription>Add a new contact record</CardDescription>
          </CardHeader>
        </Card>
      </div>
    </div>
  )
}
