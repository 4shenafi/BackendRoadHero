# RoadHero Backend - Agent Handoff Guide

## AWS Account Access

**Profile**: `RoadHero`  
**Account ID**: 124045327514  
**Region**: us-east-1  

Verify access:
```bash
aws sts get-caller-identity --profile RoadHero
```

---

## Pre-Deployment: Clean Up Resources

**Goal**: Remove all existing resources to avoid costs and start fresh.

### 1. Terminate All EC2 Instances
- List all instances
- Terminate any running or stopped instances
- Wait for termination to complete

### 2. Delete Unused Key Pairs
- Remove old key pairs except `roadhero-key` (create new if needed)

### 3. Clean Up Volumes
- List all EBS volumes
- Delete any unattached volumes (these cost money)

### 4. Check Elastic IPs
- Release any unused Elastic IPs (they cost when not attached)

---

## Deployment Steps

### Step 1: Create EC2 Instance
- **AMI**: Ubuntu 22.04 LTS (ami-0c7217cdde317cfec)
- **Type**: t3.small
- **Key**: roadhero-key
- **Security Group**: sg-0384283b1b1f06f3a (already configured with ports 22, 80, 443)
- **User Data**: Use setup script to install dependencies (PostgreSQL, Redis, Nginx, Python, etc.)
- **Storage**: 20GB gp3

Wait for instance status checks to pass.

### Step 2: Update Namecheap DNS
- Domain: `roadhero.online`
- Update A record to new EC2 Public IP
- Wait for DNS propagation

### Step 3: Copy Project Files
Transfer the entire project from local workspace to `/home/ubuntu/RoadHero-Backend/` on the server.

**Important files that must be included:**
- `apps/core/push_utils.py` (FCM removed)
- `apps/core/notification_utils.py` (updated)
- `requirements/base.txt` (firebase-admin removed)
- `apps/core/management/commands/seed_providers.py` (provider seeding)
- `apps/users/migrations/0002_remove_providerprofile_business_license_and_more.py` (DB fix)
- `config/settings/prod.py` (production settings)

### Step 4: Setup Environment
Create `.env` file on server with production variables:
- Database credentials
- AWS S3 credentials
- Chapa payment keys
- Django secret key
- Redis URL

### Step 5: Deploy Application
On the server:
1. Create Python virtual environment
2. Install production dependencies (`requirements/prod.txt`)
3. Run database migrations
4. Create superuser (phone: +251900000000, password: Admin@123)
5. Collect static files
6. Seed reference data (`seed_data` command)

### Step 6: Configure Services
1. **Gunicorn**: Create systemd service for Django app
2. **Nginx**: Configure reverse proxy to Gunicorn socket
3. **SSL**: Use Certbot for Let's Encrypt certificate

### Step 7: Seed Providers (Optional)
Run `seed_providers` command to create 20 providers with complete profiles around Akaki Kality.

---

## Code Changes Summary

### 1. Firebase FCM Removed
- **push_utils.py**: Completely rewritten - now only creates in-app notifications
- **notification_utils.py**: Updated to use new push_utils
- **requirements/base.txt**: Removed `firebase-admin` dependency

### 2. Database Fix
- Migration `0002_remove_providerprofile_business_license_and_more.py` adds missing `email_notifications` column

### 3. Provider Seeding
- `seed_providers.py` command creates 20 professional garage providers with:
  - Full profiles (no null fields)
  - Locations around Akaki Kality, Addis Ababa
  - Spare parts inventory
  - Subscription records
  - Verification documents

---

## Verification Checklist

After deployment, verify:
- [ ] HTTPS working: https://roadhero.online/api/schema/ returns 200
- [ ] Admin login: https://roadhero.online/admin/login/ loads
- [ ] SSL certificate valid
- [ ] Gunicorn service running
- [ ] Nginx serving static files
- [ ] Database migrations applied
- [ ] Providers seeded (if requested)

---

## Admin Credentials

- **URL**: https://roadhero.online/admin/
- **Phone**: +251900000000
- **Password**: Admin@123

---

## Cost Check After Deployment

Ensure only these resources are running:
- 1 x t3.small EC2 instance (running)
- 1 x 20GB EBS volume (attached to instance)
- 1 x Elastic IP (optional, attached to instance)

Delete any unused:
- Terminated instance volumes
- Unattached Elastic IPs
- Old snapshots
- Unused key pairs

---

## Files Ready for Deployment

Location: `/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend/`

Key modified files:
- `apps/core/push_utils.py`
- `apps/core/notification_utils.py`
- `requirements/base.txt`
- `apps/core/management/commands/seed_providers.py`
- `apps/users/migrations/0002_remove_providerprofile_business_license_and_more.py`

---

**Status**: Ready for deployment
**Estimated Time**: 30-45 minutes
**Next Step**: Clean up AWS resources and create new EC2 instance
