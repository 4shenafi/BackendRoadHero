# RoadHero Backend - Complete Deployment Guide

## ⚠️ IMPORTANT: Read This First

This guide is for deploying the RoadHero Django backend to AWS EC2 with Namecheap domain configuration.

## Pre-Deployment Checklist

### 1. AWS Account Status
- Account ID: 124045327514
- Profile Name: `RoadHero`
- Region: `us-east-1`
- **Verify**: Run `aws sts get-caller-identity --profile RoadHero` to confirm access

### 2. Clean Up Existing Resources (Cost Saving)
```bash
# List all running/terminated instances
aws ec2 describe-instances --profile RoadHero --query 'Reservations[*].Instances[*].[InstanceId,State.Name,PublicIpAddress]' --output table

# Terminate any running instances (replace INSTANCE_ID)
aws ec2 terminate-instances --instance-ids INSTANCE_ID --profile RoadHero

# List and delete unused key pairs
aws ec2 describe-key-pairs --profile RoadHero
# aws ec2 delete-key-pair --key-name OLD_KEY --profile RoadHero

# Check for unused volumes (costs money)
aws ec2 describe-volumes --profile RoadHero --query 'Volumes[*].[VolumeId,State,Size]' --output table
# Delete unattached volumes: aws ec2 delete-volume --volume-id VOL_ID --profile RoadHero
```

### 3. Domain Configuration (Namecheap)
- Domain: `roadhero.online`
- Current DNS A Record: Point to new EC2 Public IP (will be created)
- **Action Required**: After EC2 creation, update A record in Namecheap DNS

---

## Step-by-Step Deployment

### Step 1: Create SSH Key Pair
```bash
# Create new key pair
aws ec2 create-key-pair \
  --key-name roadhero-key \
  --profile RoadHero \
  --query 'KeyMaterial' \
  --output text > ~/.ssh/roadhero-key.pem

chmod 400 ~/.ssh/roadhero-key.pem

# Verify fingerprint matches
ssh-keygen -lf ~/.ssh/roadhero-key.pem
aws ec2 describe-key-pairs --key-names roadhero-key --profile RoadHero --query 'KeyPairs[*].KeyFingerprint'
```

### Step 2: Get Security Group ID
```bash
# Find the existing security group
aws ec2 describe-security-groups \
  --filters Name=group-name,Values=RoadHero-Backend-SG \
  --profile RoadHero \
  --query 'SecurityGroups[*].[GroupId,GroupName]' \
  --output table

# Expected output: sg-0384283b1b1f06f3a
```

### Step 3: Create EC2 Instance with User Data
```bash
# Create user data script first
cat > /tmp/setup.sh << 'EOF'
#!/bin/bash
exec > /var/log/roadhero-setup.log 2>&1
set -e

echo "=== RoadHero Deployment Starting ==="

# Update system
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

# Install dependencies
apt-get install -y \
  python3-pip python3-venv python3-dev \
  build-essential libpq-dev nginx git \
  redis-server postgresql postgresql-contrib \
  postgis certbot python3-certbot-nginx

# Setup PostgreSQL
sudo -u postgres psql -c "CREATE DATABASE roadhero;" 2>/dev/null || true
sudo -u postgres psql -c "CREATE USER roadhero WITH PASSWORD 'roadhero_prod_password_1234!';" 2>/dev/null || true
sudo -u postgres psql -c "ALTER USER roadhero WITH SUPERUSER;" 2>/dev/null || true
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE roadhero TO roadhero;" 2>/dev/null || true
sudo -u postgres psql -d roadhero -c "CREATE EXTENSION IF NOT EXISTS postgis;" 2>/dev/null || true

# Setup Redis
systemctl enable redis
systemctl start redis

# Create project directory
mkdir -p /home/ubuntu/RoadHero-Backend
chown -R ubuntu:ubuntu /home/ubuntu/RoadHero-Backend

echo "=== Basic Setup Complete ==="
echo "Instance ready at $(date)"
EOF

# Launch instance
aws ec2 run-instances \
  --image-id ami-0c7217cdde317cfec \
  --instance-type t3.small \
  --key-name roadhero-key \
  --security-group-ids sg-0384283b1b1f06f3a \
  --profile RoadHero \
  --user-data file:///tmp/setup.sh \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=RoadHero-Backend-Beta},{Key=Project,Value=RoadHero}]' \
  --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":20,"VolumeType":"gp3"}}]' \
  --query 'Instances[0].InstanceId' \
  --output text
```

### Step 4: Wait for Instance Ready
```bash
# Get the new Instance ID from previous command output
INSTANCE_ID="i-XXXXXXXXXXXXXX"  # Replace with actual ID

# Wait for status checks to pass
aws ec2 wait instance-status-ok \
  --instance-ids $INSTANCE_ID \
  --profile RoadHero

# Get public IP
PUBLIC_IP=$(aws ec2 describe-instances \
  --instance-ids $INSTANCE_ID \
  --profile RoadHero \
  --query 'Reservations[0].Instances[0].PublicIpAddress' \
  --output text)

echo "Instance IP: $PUBLIC_IP"
```

### Step 5: Update Namecheap DNS
1. Login to Namecheap account
2. Go to Domain List → Manage for `roadhero.online`
3. Advanced DNS → Host Records
4. Update A Record:
   - Type: A Record
   - Host: @
   - Value: $PUBLIC_IP (from Step 4)
   - TTL: Automatic
5. Save changes

### Step 6: Deploy Application Code

#### 6.1 Copy Project Files to Server
```bash
# Variables
PUBLIC_IP="54.x.x.x"  # Replace with actual IP
LOCAL_PROJECT="/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend"

# Create archive of project (excluding .git, venv, etc.)
cd $LOCAL_PROJECT
tar czf /tmp/roadhero-backend.tar.gz \
  --exclude='.git' \
  --exclude='venv' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.env' \
  --exclude='*.log' \
  .

# Copy to server
scp -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  /tmp/roadhero-backend.tar.gz \
  ubuntu@$PUBLIC_IP:/tmp/

# Extract on server
ssh -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  ubuntu@$PUBLIC_IP "
    cd /home/ubuntu/RoadHero-Backend
    tar xzf /tmp/roadhero-backend.tar.gz
    chown -R ubuntu:ubuntu /home/ubuntu/RoadHero-Backend
  "
```

#### 6.2 Create Environment File
```bash
# Create .env file locally
cat > /tmp/.env << 'EOF'
DEBUG=False
SECRET_KEY=your-very-secret-key-here-change-this-in-production
DB_NAME=roadhero
DB_USER=roadhero
DB_PASSWORD=roadhero_prod_password_1234!
DB_HOST=localhost
DB_PORT=5432
REDIS_URL=redis://localhost:6379/0
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
AWS_STORAGE_BUCKET_NAME=roadhero-media-bucket
AWS_S3_REGION_NAME=us-east-1
CHAPA_SECRET_KEY=your-chapa-secret-key
CHAPA_WEBHOOK_SECRET=your-chapa-webhook-secret
EOF

# Copy to server
scp -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  /tmp/.env \
  ubuntu@$PUBLIC_IP:/home/ubuntu/RoadHero-Backend/.env
```

#### 6.3 Setup Application on Server
```bash
ssh -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  ubuntu@$PUBLIC_IP << 'REMOTESCRIPT'

# Create virtual environment
cd /home/ubuntu/RoadHero-Backend
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements/prod.txt

# Run migrations
python manage.py migrate

# Create superuser (if not exists)
python manage.py shell << 'PYEOF'
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.prod')
import django
django.setup()
from apps.users.models import User
if not User.objects.filter(phone_number='+251900000000').exists():
    User.objects.create_superuser(
        phone_number='+251900000000',
        password='Admin@123',
        full_name='System Admin',
        is_verified=True
    )
    print('Superuser created')
else:
    print('Superuser already exists')
PYEOF

# Collect static files
python manage.py collectstatic --noinput

# Seed reference data
python manage.py seed_data

echo "Application setup complete"
REMOTESCRIPT
```

### Step 7: Configure Gunicorn Systemd Service
```bash
ssh -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  ubuntu@$PUBLIC_IP << 'REMOTESCRIPT'

sudo tee /etc/systemd/system/gunicorn.service << 'EOF'
[Unit]
Description=RoadHero Gunicorn Daemon
After=network.target

[Service]
User=ubuntu
Group=www-data
WorkingDirectory=/home/ubuntu/RoadHero-Backend
Environment="DJANGO_SETTINGS_MODULE=config.settings.prod"
Environment="PYTHONUNBUFFERED=1"
ExecStart=/home/ubuntu/RoadHero-Backend/venv/bin/gunicorn \
  --access-logfile - \
  --workers 3 \
  --bind unix:/home/ubuntu/RoadHero-Backend/app.sock \
  config.wsgi:application
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl start gunicorn
sudo systemctl enable gunicorn
sudo systemctl status gunicorn --no-pager

REMOTESCRIPT
```

### Step 8: Configure Nginx
```bash
ssh -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  ubuntu@$PUBLIC_IP << 'REMOTESCRIPT'

sudo tee /etc/nginx/sites-available/roadhero << 'EOF'
server {
    listen 80;
    server_name roadhero.online www.roadhero.online;

    location = /favicon.ico { access_log off; log_not_found off; }
    
    location /static/ {
        alias /home/ubuntu/RoadHero-Backend/staticfiles/;
    }
    
    location /media/ {
        alias /home/ubuntu/RoadHero-Backend/media/;
    }
    
    location / {
        include proxy_params;
        proxy_pass http://unix:/home/ubuntu/RoadHero-Backend/app.sock;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/roadhero /etc/nginx/sites-enabled
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
sudo systemctl status nginx --no-pager

REMOTESCRIPT
```

### Step 9: Setup SSL with Let's Encrypt
```bash
ssh -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  ubuntu@$PUBLIC_IP << 'REMOTESCRIPT'

# Install SSL certificate
sudo certbot --nginx -d roadhero.online -d www.roadhero.online --non-interactive --agree-tos --email admin@roadhero.online

# Auto-renewal test
sudo certbot renew --dry-run

# Ensure auto-renewal is enabled
sudo systemctl enable certbot.timer
sudo systemctl start certbot.timer

REMOTESCRIPT
```

### Step 10: Seed Providers Data (Optional)
```bash
ssh -i ~/.ssh/roadhero-key.pem \
  -o StrictHostKeyChecking=no \
  ubuntu@$PUBLIC_IP << 'REMOTESCRIPT'

cd /home/ubuntu/RoadHero-Backend
source venv/bin/activate

# First seed reference data
python manage.py seed_data

# Then seed 20 providers with profiles
python manage.py seed_providers

REMOTESCRIPT
```

---

## Verification Steps

### 1. Test Application Health
```bash
# Test HTTP (should redirect to HTTPS)
curl -I http://roadhero.online/api/schema/

# Test HTTPS
curl -I https://roadhero.online/api/schema/

# Test Admin Login Page
curl -I https://roadhero.online/admin/login/
```

### 2. Verify Services Status
```bash
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "
  sudo systemctl is-active gunicorn
  sudo systemctl is-active nginx
  sudo systemctl is-active postgresql
  sudo systemctl is-active redis
"
```

### 3. Check Logs
```bash
# Gunicorn logs
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "sudo journalctl -u gunicorn -n 50"

# Nginx error logs
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "sudo tail -50 /var/log/nginx/error.log"

# Application logs
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "tail -50 /home/ubuntu/RoadHero-Backend/logs/django.log"
```

---

## Important Notes

### 1. Firebase FCM Removal
- **DONE**: Firebase FCM has been completely removed from:
  - `apps/core/push_utils.py` - FCM code replaced with simple in-app notifications
  - `apps/core/notification_utils.py` - Updated to not use FCM
  - `requirements/base.txt` - `firebase-admin` dependency removed
- Push notifications now only create in-app notifications (no Firebase)

### 2. Database Schema Fix
- **DONE**: Migration `0002_remove_providerprofile_business_license_and_more.py` created
- Fixes missing `email_notifications` column in `users_providerprofile` table

### 3. Admin Credentials
- Phone: `+251900000000`
- Password: `Admin@123`
- URL: `https://roadhero.online/admin/`

### 4. Security Group Ports (Already Configured)
- Port 22 (SSH): 0.0.0.0/0
- Port 80 (HTTP): 0.0.0.0/0
- Port 443 (HTTPS): 0.0.0.0/0

---

## Troubleshooting

### Issue: Permission Denied (SSH)
```bash
# Fix key permissions
chmod 400 ~/.ssh/roadhero-key.pem

# Check key fingerprint matches
ssh-keygen -lf ~/.ssh/roadhero-key.pem
aws ec2 describe-key-pairs --key-names roadhero-key --profile RoadHero
```

### Issue: 502 Bad Gateway
```bash
# Check Gunicorn is running
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "sudo systemctl restart gunicorn"

# Check socket file exists
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "ls -la /home/ubuntu/RoadHero-Backend/app.sock"
```

### Issue: Static Files Not Loading
```bash
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "
  cd /home/ubuntu/RoadHero-Backend
  source venv/bin/activate
  python manage.py collectstatic --noinput
  sudo systemctl restart nginx
"
```

### Issue: Database Connection Failed
```bash
# Verify PostgreSQL is running and accessible
ssh -i ~/.ssh/roadhero-key.pem ubuntu@$PUBLIC_IP "
  sudo systemctl status postgresql
  sudo -u postgres psql -d roadhero -c '\\dt' | head -5
"
```

---

## Cost Optimization Checklist

After deployment, verify only necessary resources are running:

```bash
# List all EC2 instances
aws ec2 describe-instances --profile RoadHero --query 'Reservations[*].Instances[*].[InstanceId,State.Name,InstanceType,PublicIpAddress]' --output table

# Should only have: 1 running t3.small instance

# List volumes
aws ec2 describe-volumes --profile RoadHero --query 'Volumes[*].[VolumeId,State,Size,Attachments[0].InstanceId]' --output table

# Delete unused volumes
aws ec2 delete-volume --volume-id vol-XXX --profile RoadHero

# Check for unused Elastic IPs
aws ec2 describe-addresses --profile RoadHero
```

---

## Files Modified in Local Project

These files contain important changes that must be deployed:

1. `/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend/apps/core/push_utils.py` - FCM removed
2. `/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend/apps/core/notification_utils.py` - Updated
3. `/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend/requirements/base.txt` - firebase-admin removed
4. `/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend/apps/core/management/commands/seed_providers.py` - Provider seeding command
5. `/home/ashu/Desktop/Projects/RoadHero/RoadHero-Backend/apps/users/migrations/0002_remove_providerprofile_business_license_and_more.py` - DB schema fix

---

## Next Agent Handoff Summary

**Current State:**
- AWS Account: Working (124045327514)
- Profile: RoadHero
- Previous instances: Terminated
- SSH Key: `~/.ssh/roadhero-key.pem` (may need regeneration)
- Domain: roadhero.online (Namecheap)

**Code Changes Complete:**
- ✅ Firebase FCM completely removed
- ✅ Database migration created for schema fix
- ✅ Provider seeding command ready
- ✅ Dependencies updated

**Remaining Tasks:**
1. Create new EC2 instance
2. Deploy code
3. Configure services (Gunicorn, Nginx, SSL)
4. Run migrations and seed data
5. Update Namecheap DNS
6. Verify deployment

**Estimated Time:** 20-30 minutes

---

End of Deployment Guide
