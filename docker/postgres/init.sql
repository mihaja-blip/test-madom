-- MaDoM Database Initialization Script
-- This script runs when the PostgreSQL container is first created

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Create application user (if not exists)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'madom_app') THEN
        CREATE ROLE madom_app WITH LOGIN PASSWORD 'madom_app_secret';
    END IF;
END
$$;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE madom TO madom;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO madom;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO madom;

-- Set default privileges for future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL PRIVILEGES ON TABLES TO madom;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL PRIVILEGES ON SEQUENCES TO madom;

-- Create seed data for system roles
INSERT INTO roles (id, name, role_type, description, is_system, created_at, updated_at)
VALUES
    (gen_random_uuid(), 'System Administrator', 'system_admin', 'Full system access', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'Finance Administrator', 'finance_admin', 'Financial operations access', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'Registrar Administrator', 'registrar_admin', 'Registrar management access', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'Technical Staff', 'tech', 'Technical operations access', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'Billing Staff', 'billing', 'Billing operations access', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'Read Only', 'readonly', 'View-only access', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING;

-- Create default TLD
INSERT INTO tlds (id, name, description, is_active, is_open, min_length, max_length, default_create_price, default_renew_price, default_transfer_price, default_restore_price, created_at, updated_at)
VALUES
    (gen_random_uuid(), 'mg', 'Madagascar country code TLD', true, true, 2, 63, 50000, 50000, 50000, 100000, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'gov.mg', 'Madagascar Government domains', true, false, 2, 63, 0, 0, 0, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'com.mg', 'Madagascar Commercial domains', true, true, 2, 63, 40000, 40000, 40000, 80000, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'org.mg', 'Madagascar Organization domains', true, true, 2, 63, 40000, 40000, 40000, 80000, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'net.mg', 'Madagascar Network domains', true, true, 2, 63, 40000, 40000, 40000, 80000, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING;

-- Create system settings
INSERT INTO system_settings (id, key, value, value_type, description, category, is_sensitive, is_editable, created_at, updated_at)
VALUES
    (gen_random_uuid(), 'whois_server', 'whois.nic.mg', 'string', 'WHOIS server hostname', 'whois', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'whois_port', '43', 'int', 'WHOIS server port', 'whois', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'redemption_period_days', '30', 'int', 'Redemption grace period in days', 'domain', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'pending_delete_days', '5', 'int', 'Pending delete period in days', 'domain', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'max_registration_years', '10', 'int', 'Maximum registration period in years', 'domain', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'auth_code_validity_days', '30', 'int', 'Authorization code validity in days', 'domain', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'transfer_lock_days', '60', 'int', 'Transfer lock period after registration/transfer in days', 'domain', false, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING;

-- Create some reserved domains
INSERT INTO reserved_domains (id, name, tld, is_pattern, reservation_type, reason, is_active, created_at, updated_at)
VALUES
    (gen_random_uuid(), 'nic', 'mg', false, 'reserved', 'Registry operator domain', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'registry', 'mg', false, 'reserved', 'Registry operator domain', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'whois', 'mg', false, 'reserved', 'WHOIS service domain', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'www', 'mg', false, 'blocked', 'Generic web prefix', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'mail', 'mg', false, 'blocked', 'Generic mail prefix', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'ftp', 'mg', false, 'blocked', 'Generic FTP prefix', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    (gen_random_uuid(), 'localhost', 'mg', false, 'blocked', 'Reserved hostname', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING;

-- Create email templates
INSERT INTO email_templates (id, code, name, subject, body_text, description, category, is_active, created_at, updated_at)
VALUES
    (gen_random_uuid(), 'domain_registered', 'Domain Registration', 'Domain {domain_name} Successfully Registered',
     'Dear {registrant_name},

Your domain {domain_name} has been successfully registered.

Registration Date: {registration_date}
Expiration Date: {expiration_date}

Thank you for choosing MaDoM Registry.

Best regards,
MaDoM Registry Team',
     'Sent when a domain is registered', 'domain', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

    (gen_random_uuid(), 'domain_expiring', 'Domain Expiration Warning', 'Domain {domain_name} Expiring Soon',
     'Dear {registrant_name},

Your domain {domain_name} will expire on {expiration_date}.

Please renew your domain to avoid losing it.

Best regards,
MaDoM Registry Team',
     'Sent when a domain is about to expire', 'domain', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

    (gen_random_uuid(), 'low_balance', 'Low Balance Alert', 'Low Balance Alert for {registrar_name}',
     'Dear {registrar_name},

Your account balance is low: {balance} {currency}

Please add funds to continue domain operations.

Best regards,
MaDoM Registry Team',
     'Sent when registrar balance is low', 'finance', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING;

COMMIT;
