"""Creates the THROWAWAY test instance: database dolibarr_test (copy of the final seeded dump), a test conf.php, a documents dir.
Re-running resets the test database to the seeded state. Never touches the real `dolibarr` database or dolibarr-src."""
import re, subprocess
from pathlib import Path

ERP = Path("D:/ERP")
MYSQL = r"C:\xampp\mysql\bin\mysql.exe"
ROOTCNF = "--defaults-extra-file=D:\\ERP\\secrets\\root.cnf"
DUMP = ERP / "backups" / "dolibarr_final-seeded.sql"
BASE = ERP / "dolibarr-test"
real = (ERP / "dolibarr-src" / "htdocs" / "conf" / "conf.php").read_text(encoding="utf-8")
user = re.search(r"\$dolibarr_main_db_user='([^']*)'", real).group(1)


def sql(q, db=None, stdin=None):
    cmd = [MYSQL, ROOTCNF] + ([db] if db else []) + ["--default-character-set=utf8mb4", "-e", q] if stdin is None else [MYSQL, ROOTCNF, db, "--default-character-set=utf8mb4"]
    r = subprocess.run(cmd, input=stdin, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(r.stderr[:400])
    return r.stdout


sql("DROP DATABASE IF EXISTS dolibarr_test; CREATE DATABASE dolibarr_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
for host in ("localhost", "127.0.0.1"):
    sql(f"GRANT ALL PRIVILEGES ON dolibarr_test.* TO '{user}'@'{host}'; FLUSH PRIVILEGES;")
sql(None, "dolibarr_test", stdin=DUMP.read_text(encoding="utf-8")) if False else subprocess.run(
    [MYSQL, ROOTCNF, "dolibarr_test", "--default-character-set=utf8mb4"], stdin=open(DUMP, "rb"), check=True)
conf = real
conf = re.sub(r"(\$dolibarr_main_db_name=)'[^']*'", r"\1'dolibarr_test'", conf)
conf = re.sub(r"(\$dolibarr_main_url_root=)'[^']*'", r"\1'http://localhost:8081'", conf)
conf = re.sub(r"(\$dolibarr_main_data_root=)(['\"])[^'\"]*\2", r"\1'D:/ERP/dolibarr-test/documents'", conf)
conf = re.sub(r"(\$dolibarr_main_url_root=)(['\"])[^'\"]*\2", r"\1'http://localhost:8081'", conf)
assert "dolibarr-documents" not in conf and "dolibarr_test" in conf and "8081" in conf, "test conf still points at the real instance"
(BASE / "inc" / "conf").mkdir(parents=True, exist_ok=True)
(BASE / "documents").mkdir(exist_ok=True)
(BASE / "documents" / "api" / "temp").mkdir(parents=True, exist_ok=True)
(BASE / "documents" / "install.lock").write_text("", encoding="utf-8")
(BASE / "inc" / "conf" / "conf.php").write_text(conf, encoding="utf-8")
print("test instance ready: db=dolibarr_test, conf=", BASE / "inc" / "conf" / "conf.php")
# payments can only be deleted when the Accounting module's tables exist
subprocess.run([r"C:\xampp\php\php.exe", "-d", "include_path=D:/ERP/dolibarr-test/inc;.;C:/xampp/php/PEAR",
                str(Path(__file__).with_name("enable_accounting_test.php"))], check=True)
