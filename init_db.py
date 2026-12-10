"""
Kohisar Model School & College (KMS)
Automated Database Initialization Script
"""
import sys
import os

def check_and_create_db():
    print("[*] Checking PostgreSQL server connection...")
    pg_driver = None
    try:
        import psycopg as pg_driver
    except ImportError:
        try:
            import psycopg2 as pg_driver
        except ImportError:
            print("[!] PostgreSQL driver (psycopg2 / psycopg) is not installed yet.")
            sys.exit(1)

    db_name = os.environ.get('KMS_DB_NAME', 'kms_db')
    db_user = os.environ.get('KMS_DB_USER', 'postgres')
    db_pass = os.environ.get('KMS_DB_PASSWORD', 'postgres')
    db_host = os.environ.get('KMS_DB_HOST', '127.0.0.1')
    db_port = os.environ.get('KMS_DB_PORT', '5432')

    try:
        conn = pg_driver.connect(
            dbname="postgres",
            user=db_user,
            password=db_pass,
            host=db_host,
            port=db_port,
        )
        conn.autocommit = True
    except Exception as e:
        print(f"\n[ERROR] Could not connect to PostgreSQL server at {db_host}:{db_port}.")
        print(f"Details: {e}")
        print("\nPlease ensure:")
        print("1. PostgreSQL service is running.")
        print(f"2. User '{db_user}' exists with password '{db_pass}'.")
        print("   If you used a different password during PostgreSQL installation,")
        print("   please update DATABASES['default']['PASSWORD'] in school_app/settings.py.")
        sys.exit(1)

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (db_name,))
            exists = cur.fetchone()
            if not exists:
                print(f"[*] Database '{db_name}' does not exist. Creating database...")
                cur.execute(f'CREATE DATABASE "{db_name}" ENCODING "UTF8";')
                print(f"[OK] Database '{db_name}' created successfully.")
            else:
                print(f"[OK] Database '{db_name}' already exists.")
    finally:
        conn.close()

def ensure_superuser():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "school_app.settings")
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    User = get_user_model()
    if not User.objects.filter(is_superuser=True).exists():
        print("[*] Creating default admin superuser (admin / admin123)...")
        User.objects.create_superuser('admin', 'admin@kohisar.edu.pk', 'admin123')
        print("[OK] Superuser 'admin' created.")
    else:
        print("[OK] Superuser account already exists.")

def sync_sequences():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "school_app.settings")
    import django
    django.setup()
    try:
        from school.backup_utils import sync_all_postgresql_sequences
        sync_all_postgresql_sequences()
        print("[OK] PostgreSQL primary key sequences synchronized.")
    except Exception as e:
        print(f"[!] Sequence synchronization note: {e}")


def print_primary_lan_ip():
    """Print the primary Wi-Fi/LAN IPv4 address for mobile access (falls back to 127.0.0.1)."""
    import socket
    import subprocess

    candidates = []
    seen = set()

    if os.name == "nt":
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                (
                    "Get-NetIPAddress -AddressFamily IPv4 | "
                    "Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | "
                    "ForEach-Object { \"$($_.InterfaceAlias)|$($_.IPAddress)\" }"
                ),
            ]
            out = subprocess.check_output(cmd, text=True, timeout=3, stderr=subprocess.DEVNULL)
            for line in out.splitlines():
                if "|" not in line:
                    continue
                alias, ip = [p.strip() for p in line.split("|", 1)]
                if not ip or ip in seen or ip.startswith("127.") or ip.startswith("169.254."):
                    continue
                lower_alias = alias.lower()
                if any(v in lower_alias for v in ("vethernet", "wsl", "virtual", "vmware", "loopback", "docker")):
                    continue
                seen.add(ip)
                is_wifi = any(w in lower_alias for w in ("wi-fi", "wifi", "wireless", "wlan"))
                candidates.append((0 if is_wifi else 1, alias, ip))
        except Exception:
            pass

    if not candidates:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.3)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
                candidates.append((0, "Primary", ip))
        except Exception:
            pass

    if not candidates:
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if ip and ip not in seen and not ip.startswith("127.") and not ip.startswith("169.254."):
                    seen.add(ip)
                    candidates.append((1, "Local", ip))
        except Exception:
            pass

    candidates.sort(key=lambda item: (item[0], item[1]))
    print(candidates[0][2] if candidates else "127.0.0.1")


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--create-superuser':
        ensure_superuser()
    elif len(sys.argv) > 1 and sys.argv[1] == '--sync-sequences':
        sync_sequences()
    elif len(sys.argv) > 1 and sys.argv[1] == '--lan-ip':
        print_primary_lan_ip()
    else:
        check_and_create_db()

