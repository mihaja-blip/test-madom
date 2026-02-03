# MaDoM Database Schema

## Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : has
    USERS ||--o{ USER_SESSIONS : has
    USERS ||--o{ AUDIT_LOGS : creates
    USERS ||--o{ LOGIN_LOGS : generates
    USERS }o--|| REGISTRARS : belongs_to

    ROLES ||--o{ USER_ROLES : assigned_to

    REGISTRARS ||--o{ USERS : has
    REGISTRARS ||--o{ DOMAINS : manages
    REGISTRARS ||--o{ CONTACTS : manages
    REGISTRARS ||--o{ HOSTS : manages
    REGISTRARS ||--o{ FINANCIAL_TRANSACTIONS : has
    REGISTRARS ||--o{ INVOICES : receives
    REGISTRARS ||--o{ PRICE_GRIDS : has_custom

    DOMAINS ||--o{ DOMAIN_CONTACTS : has
    DOMAINS ||--o{ DOMAIN_HOSTS : has
    DOMAINS ||--o{ DNSSEC_RECORDS : has

    CONTACTS ||--o{ DOMAIN_CONTACTS : assigned_to

    HOSTS ||--o{ DOMAIN_HOSTS : assigned_to

    INVOICES ||--o{ INVOICE_ITEMS : contains
    INVOICES ||--o{ FINANCIAL_TRANSACTIONS : linked_to

    TLDS ||--o{ PRICE_GRIDS : has_pricing

    USERS {
        uuid id PK
        string email UK
        string username UK
        string password_hash
        string first_name
        string last_name
        string phone
        boolean is_active
        boolean is_verified
        boolean is_superuser
        string totp_secret
        boolean totp_enabled
        datetime totp_verified_at
        datetime password_changed_at
        datetime password_expires_at
        int failed_login_attempts
        datetime locked_until
        uuid registrar_id FK
        datetime last_login_at
        inet last_login_ip
        datetime created_at
        datetime updated_at
    }

    ROLES {
        uuid id PK
        string name UK
        enum role_type
        text description
        text permissions
        boolean is_system
        datetime created_at
        datetime updated_at
    }

    USER_ROLES {
        uuid id PK
        uuid user_id FK
        uuid role_id FK
        uuid granted_by FK
        datetime granted_at
        datetime created_at
        datetime updated_at
    }

    USER_SESSIONS {
        uuid id PK
        uuid user_id FK
        string token_hash UK
        inet ip_address
        text user_agent
        datetime expires_at
        boolean is_active
        datetime last_activity_at
        datetime created_at
        datetime updated_at
    }

    REGISTRARS {
        uuid id PK
        string name UK
        string code UK
        enum status
        string organization
        text address
        string city
        string country_code
        string postal_code
        string email
        string phone
        string fax
        string website
        string tech_email
        string tech_phone
        string abuse_email
        string abuse_phone
        string epp_username UK
        string epp_password_hash
        text epp_certificate
        datetime epp_certificate_expiry
        string api_key_hash
        string api_key_prefix
        text allowed_ips
        decimal balance
        decimal credit_limit
        decimal low_balance_threshold
        string currency
        string billing_email
        string billing_contact
        string tax_id
        int max_domains
        int max_contacts
        int max_hosts
        datetime activated_at
        datetime suspended_at
        text suspension_reason
        datetime terminated_at
        text termination_reason
        text internal_notes
        datetime created_at
        datetime updated_at
    }

    DOMAINS {
        uuid id PK
        string name
        string name_idn
        string tld
        uuid registrar_id FK
        text statuses
        datetime registration_date
        datetime expiration_date
        datetime last_renewed_at
        datetime last_transferred_at
        datetime deleted_at
        datetime redemption_expires_at
        datetime pending_delete_at
        datetime purge_date
        string auth_code
        datetime auth_code_expires_at
        datetime transfer_lock_until
        uuid pending_transfer_registrar_id FK
        datetime transfer_requested_at
        boolean whois_privacy
        boolean auto_renew
        datetime zone_updated_at
        int zone_serial
        datetime created_at
        datetime updated_at
    }

    CONTACTS {
        uuid id PK
        string handle UK
        uuid registrar_id FK
        text statuses
        string contact_type
        string name
        string organization
        string street1
        string street2
        string street3
        string city
        string state_province
        string postal_code
        string country_code
        string email
        string phone
        string phone_ext
        string fax
        string fax_ext
        string name_loc
        string organization_loc
        string street1_loc
        string street2_loc
        string street3_loc
        string city_loc
        string state_province_loc
        boolean email_verified
        datetime email_verified_at
        boolean phone_verified
        datetime phone_verified_at
        string id_type
        string id_number
        boolean id_verified
        datetime id_verified_at
        string auth_code
        boolean disclose_name
        boolean disclose_organization
        boolean disclose_address
        boolean disclose_phone
        boolean disclose_fax
        boolean disclose_email
        datetime created_at
        datetime updated_at
    }

    DOMAIN_CONTACTS {
        uuid id PK
        uuid domain_id FK
        uuid contact_id FK
        enum contact_type
        datetime created_at
        datetime updated_at
    }

    HOSTS {
        uuid id PK
        string name UK
        uuid registrar_id FK
        text statuses
        text ipv4_addresses
        text ipv6_addresses
        boolean is_glue
        string parent_domain
        datetime created_at
        datetime updated_at
    }

    DOMAIN_HOSTS {
        uuid id PK
        uuid domain_id FK
        uuid host_id FK
        int sort_order
        datetime created_at
        datetime updated_at
    }

    DNSSEC_RECORDS {
        uuid id PK
        uuid domain_id FK
        int key_tag
        int algorithm
        int digest_type
        string digest
        int flags
        int protocol
        text public_key
        datetime created_at
        datetime updated_at
    }

    FINANCIAL_TRANSACTIONS {
        uuid id PK
        uuid registrar_id FK
        enum transaction_type
        decimal amount
        string currency
        decimal balance_before
        decimal balance_after
        string reference UK
        text description
        string related_object_type
        uuid related_object_id
        string related_object_name
        uuid invoice_id FK
        uuid processed_by
        text notes
        datetime created_at
        datetime updated_at
    }

    INVOICES {
        uuid id PK
        uuid registrar_id FK
        string invoice_number UK
        enum status
        decimal subtotal
        decimal tax_rate
        decimal tax_amount
        decimal total
        decimal amount_paid
        string currency
        datetime issue_date
        datetime due_date
        datetime paid_date
        string billing_name
        text billing_address
        string billing_email
        string tax_id
        text notes
        text internal_notes
        boolean pdf_generated
        string pdf_path
        datetime created_at
        datetime updated_at
    }

    INVOICE_ITEMS {
        uuid id PK
        uuid invoice_id FK
        string description
        int quantity
        decimal unit_price
        decimal total
        string related_object_type
        uuid related_object_id
        datetime created_at
        datetime updated_at
    }

    PRICE_GRIDS {
        uuid id PK
        uuid registrar_id FK
        string tld
        decimal create_price
        decimal renew_price
        decimal transfer_price
        decimal restore_price
        boolean price_per_year
        string currency
        datetime effective_from
        datetime effective_to
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    TLDS {
        uuid id PK
        string name UK
        text description
        boolean is_active
        boolean is_open
        int min_length
        int max_length
        string allowed_chars_regex
        boolean requires_local_presence
        boolean requires_trademark
        decimal default_create_price
        decimal default_renew_price
        decimal default_transfer_price
        decimal default_restore_price
        string primary_ns
        text secondary_ns
        boolean dnssec_required
        string whois_server
        datetime created_at
        datetime updated_at
    }

    AUDIT_LOGS {
        uuid id PK
        uuid user_id FK
        string username
        uuid registrar_id
        enum action
        string resource_type
        uuid resource_id
        string resource_name
        text description
        text old_values
        text new_values
        text metadata
        inet ip_address
        text user_agent
        boolean success
        text error_message
        datetime created_at
        datetime updated_at
    }

    LOGIN_LOGS {
        uuid id PK
        uuid user_id FK
        string username
        string email
        boolean success
        string failure_reason
        inet ip_address
        text user_agent
        string country_code
        boolean totp_used
        boolean totp_success
        datetime created_at
        datetime updated_at
    }

    SYSTEM_SETTINGS {
        uuid id PK
        string key UK
        text value
        string value_type
        text description
        string category
        boolean is_sensitive
        boolean is_editable
        datetime created_at
        datetime updated_at
    }

    RESERVED_DOMAINS {
        uuid id PK
        string name
        string tld
        boolean is_pattern
        string reservation_type
        decimal premium_price
        text reason
        uuid allowed_registrar_id
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    IP_WHITELISTS {
        uuid id PK
        string ip_address
        boolean is_cidr
        string scope
        uuid registrar_id
        uuid user_id
        text description
        boolean is_active
        datetime valid_from
        datetime valid_until
        datetime created_at
        datetime updated_at
    }

    EMAIL_TEMPLATES {
        uuid id PK
        string code UK
        string name
        string subject
        text body_text
        text body_html
        text description
        text variables
        string category
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    DOCUMENTS {
        uuid id PK
        string owner_type
        uuid owner_id
        string document_type
        string title
        text description
        string file_name
        string file_path
        int file_size
        string mime_type
        string checksum
        uuid uploaded_by
        boolean is_verified
        uuid verified_by
        datetime verified_at
        datetime valid_from
        datetime valid_until
        boolean is_active
        datetime created_at
        datetime updated_at
    }
```

## Table Descriptions

### Core Tables

| Table | Description |
|-------|-------------|
| `users` | System users (admins, registrar staff) |
| `roles` | RBAC roles |
| `user_roles` | User-role assignments |
| `user_sessions` | Active user sessions |
| `registrars` | Registrar accounts |

### Domain Objects

| Table | Description |
|-------|-------------|
| `domains` | Domain name registrations |
| `contacts` | Contact records (registrant, admin, tech, billing) |
| `hosts` | Nameserver (host) records |
| `domain_contacts` | Domain-contact associations |
| `domain_hosts` | Domain-host associations (nameservers) |
| `dnssec_records` | DNSSEC DS records |

### Financial

| Table | Description |
|-------|-------------|
| `financial_transactions` | All financial transactions |
| `invoices` | Invoices |
| `invoice_items` | Invoice line items |
| `price_grids` | Pricing by TLD and registrar |

### System Configuration

| Table | Description |
|-------|-------------|
| `tlds` | TLD configuration |
| `system_settings` | Key-value system settings |
| `reserved_domains` | Reserved/blocked/premium domains |
| `ip_whitelists` | IP access control |
| `email_templates` | Email notification templates |

### Audit & Logging

| Table | Description |
|-------|-------------|
| `audit_logs` | Full audit trail |
| `login_logs` | Login attempt logs |

### Documents

| Table | Description |
|-------|-------------|
| `documents` | File attachments and documents |

## Indexes

Key indexes for performance:

```sql
-- Users
CREATE INDEX ix_users_email ON users(email);
CREATE INDEX ix_users_username ON users(username);
CREATE INDEX ix_users_registrar_id ON users(registrar_id);

-- Domains
CREATE UNIQUE INDEX ix_domains_name_tld ON domains(name, tld);
CREATE INDEX ix_domains_registrar_id ON domains(registrar_id);
CREATE INDEX ix_domains_expiration_date ON domains(expiration_date);
CREATE INDEX ix_domains_tld ON domains(tld);

-- Contacts
CREATE UNIQUE INDEX ix_contacts_handle ON contacts(handle);
CREATE INDEX ix_contacts_registrar_id ON contacts(registrar_id);
CREATE INDEX ix_contacts_email ON contacts(email);

-- Hosts
CREATE UNIQUE INDEX ix_hosts_name ON hosts(name);
CREATE INDEX ix_hosts_registrar_id ON hosts(registrar_id);

-- Transactions
CREATE INDEX ix_financial_transactions_registrar_id ON financial_transactions(registrar_id);
CREATE INDEX ix_financial_transactions_type ON financial_transactions(transaction_type);
CREATE INDEX ix_financial_transactions_created_at ON financial_transactions(created_at);

-- Audit
CREATE INDEX ix_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX ix_audit_logs_action ON audit_logs(action);
CREATE INDEX ix_audit_logs_resource ON audit_logs(resource_type, resource_id);
CREATE INDEX ix_audit_logs_created_at ON audit_logs(created_at);
```

## Constraints

All tables use UUID primary keys with `gen_random_uuid()` default.

Foreign key constraints use appropriate `ON DELETE` actions:
- `CASCADE` for child records that should be deleted with parent
- `RESTRICT` for preventing deletion when references exist
- `SET NULL` for optional references
